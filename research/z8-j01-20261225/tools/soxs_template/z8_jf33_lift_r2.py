"""JF33-R. Verify incremental roles of activity, signed pressure, and observed response on identical dates."""
import sys
sys.setrecursionlimit(max(5000,sys.getrecursionlimit()))
from .z8_jf33_response import *
lift=root.with_name('z8-jf33-lift_20261226')
failedlift=lift
lift=root.with_name('z8-jf33-lift-r2_20261226')
def make(ds,tapes,signal,task,h):
    out=[];fold=[];obs=[]
    for j,d in enumerate(signal):
        flag=(d['uptrend'] if task=='top' else d['downtrend'] if task=='bottom' else d['bounce'])&d['eligible']
        for i in np.flatnonzero(flag):
            if i+h>=len(ds) or i<982<i+h:continue
            ret=response(tapes[j],d,task,i,h)
            scale=1 if task=='top'else -1
            q=d['q'][i]*scale;z=d['z'][i]*scale;side=d['buy'if task=='top'else 'sell'][i]
            risk=(ret['ret']<0 if task=='top'else ret['stop'])
            pulse=d['top']if task=='top'else d['bottom']
            peer=d['peer_top'] if task=='top'else d['peer_bottom']
            features=[d[k][i]for k in ('prior','momentum','last','z','rv')]+[abs(z),q,d['flow'][i],np.log(side),d['old'][i]*scale,
                q-z,(q-z)*np.sign(q),abs(q),abs(z)*np.log(side),pulse[i],np.any(pulse[max(0,i-4):i+1]),peer[i]]
            obs.append((j,i,int(risk),features,i==0 or not flag[i-1]))
    t=np.array([r[1]for r in obs]);y=np.array([r[2]for r in obs]);x=np.array([r[3]for r in obs],float)
    assert np.isfinite(x).all()

    return dict(j=np.array([r[0]for r in obs]),t=t,y=y,first=np.array([r[4]for r in obs])),dict(price=x[:,:6],net=x[:,[0,1,2,3,4,5,6,7,9]],side=x[:,[0,1,2,3,4,5,8]],flow=x[:,:10],response=x)
def run():
    write_frozen(failedlift/'failed_run.json',dict(protocol=digest(failedlift/'protocol.json'),error='固定组的日期序号读为浮点，无法按日期计数；修订为整数序号，分组、模型和原组合净值不变。'))
    lift.mkdir(exist_ok=True)
    p=read_json(scan/'protocol.json')
    p.update(strategy_id='Z8.JF33-lift-r2',variants={f'Z8.JF33-{n}@0.1.0':n for n in ['net','side','flow','response']},
       scoring='事后诊断。对全价量预测拆输入。相同训练、目标与共同日。冻结非负趋势21期上涨组5期末下跌、下降组和反弹组10期止跌。检验净主动、单侧成交量及交互增量。逐币重估、连续区块和原生合约口径。固定入组首日去重后拆净方向与双边放量。',
       data_visibility=dict(previous=digest(failedlift/'failed_run.json'),code=digest(Path(__file__)),source=verified(scan)))
    freeze(lift,p)
    ds,tapes=raw_inputs();summary0=[];folds=[];blocks=[];cal=[];fixed=[]
    rng=np.random.default_rng(3338)
    for spec0,g,q in [('main',3,False),('short',1,False),('long',5,False),('perp',3,True)]:
        sig=signals(tapes,g,1.25,.5,q)
        for task,h in [('top',5),('bottom',10),('rebound',10)]:
            a,x=make(ds,tapes,sig,task,h)
            for x0 in (['all',*coins]if spec0=='main'else ['all']):
                sel=np.ones(len(a['t']),bool)if x0=='all'else a['j']!=coins.index(x0)
                b={k:v[sel]for k,v in a.items()};m={k:v[sel]for k,v in x.items()};t=b['t']
                for tr in ([0,504]if x0=='all' else [0]):
                    pred,fold=ml.predict(b,m,h,tr,.05,list(m))
                    for ph,l,r in spans:
                        for subset in (['all','first']if spec0=='main'and x0=='all'else ['all']):
                            mask=(t>=max(l,504))&(t+h<=r)
                            if subset=='first':mask&=b['first']
                            if not mask.any():continue
                            for before,after in [('price','net'),('price','side'),('price','flow'),('flow','response')]:
                                meta=dict(task=task,variation=spec0,phase=ph,omit=x0,train=tr,subset=subset,base=before,added=after)
                                row=prev32.diff(b,pred,before,after,mask)
                                summary0.append(dict(meta,**row))
                                if spec0=='main' and x0=='all'and tr==0 and subset=='all':
                                    d=prev32.calendar(b,pred,before,after,mask,len(ds))[max(l,504):r-h+1]
                                    for n in (63,126):blocks.append(dict(meta,block=n,**prev32.uncertainty(d,n,rng)))
    cases=data(scan,'cases')
    for side in ['top','bottom','net_top','net_bottom']:
        for h in (5,10):
            z=[r for r in cases if r['cost']=='main' and r['signal']==side and int(r['h'])==h]
            for ph,l,u in spans:
                for group in ['all','aligned','against','both','single','held']:
                    e=[]
                    for r in z:
                        i=int(r['i']);direction=1 if 'top'in side else -1
                        if not l<=i<u:continue
                        aligned=float(r['q'])*direction>0;both=int(r['joint'])>0
                        if dict(all=True,aligned=aligned,against=not aligned,both=both,single=not both,held=int(r['held'])>0)[group]:
                            e.append({k:(i if k=='i'else float(r[k]))for k in ['i','ret','held','money','low','high','broken','stop','joint']})
                    fixed.append(dict(signal=side,h=h,phase=ph,filter=group,**summary(e)))
    for n,v in [('models',summary0),('blocks',blocks),('fixed',fixed)]:rowsave(lift,n+'.csv',v)
    finish(lift,dict(count=len(summary0),forward=0));print(verified(lift))
if __name__=='__main__':run()
