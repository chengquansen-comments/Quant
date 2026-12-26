"""JF33-38: independent market effects and chronological predictions. Informational only."""
from .z8_jf33_inputs import *
from . import z8_jf30_models as ml
def eligible(d):
    a=d['top'];b=d['bottom'];valid=d['eligible']
    return {k:v&valid for k,v in dict(top=a,bottom=b,net_top=d['net_top'],net_bottom=d['net_bottom'],
        top_positive=a&(d['q']>0),bottom_negative=b&(d['q']<0),
        top_other=a&(d['q']<=0),bottom_other=b&(d['q']>=0),
        clean_top=a&(d['sell']<1.25),clean_bottom=b&(d['buy']<1.25),
        both_top=a&(d['sell']>=1.25),both_bottom=b&(d['buy']>=1.25),
        price_top=d['uptrend']&d['pause']&~d['buying'],price_bottom=d['downtrend']&d['pause']&~d['selling'],
        push=d['buying']&(d['z']>.5),drop=d['selling']&(d['z']<-.5),
        vanish=d['buying']&(d['z']<-.5),lift=d['selling']&(d['z']>.5),
        breadth_top=a&d['peer_top'],breadth_bottom=b&d['peer_bottom'],
        up_failure=earlier0(a,5)&d['flip_down'],down_repair=earlier0(b,5)&d['flip_up'],
        rebound=d['bounce'],rebound_support=d['bounce']&earlier0(b,5),
        stalled_buy=(d['q']>=1)&(d['z']<=0)&d['uptrend'],stalled_sell=(d['q']<=-1)&(d['z']>=0)&d['downtrend']).items()}
def summary(group):
    if not group:return dict(count=0,days=0)
    dates=np.array([r['i']for r in group]);weights=ml.balance(dates)
    avg=lambda k:np.average([r[k]for r in group],weights=weights)
    v=np.array([r['ret']for r in group]);x=np.unique(dates)
    values=np.array([v[dates==t].mean()for t in x])
    return dict(count=len(v),days=len(x),mean=avg('ret'),median=np.median(values),positive=np.average(v>0,weights=weights),
         held=avg('held'),net=avg('money'),low=avg('low'),high=avg('high'),broken=avg('broken'),stop=avg('stop'),joint=avg('joint'),
         exbest=np.mean(np.delete(values,np.argmax(abs(values))))if len(x)>1 else None)
def response(z,d,flag,i,h):
    dates,px,vol,buy,mark,loc=z
    a,b=loc[i],loc[i+h]
    r=px[a:b+1];floor=min(px[a-5:a+1]);breach=min(r)<floor
    return dict(ret=np.expm1(r[-1]-r[0]),low=np.expm1(min(r)-r[0]),high=np.expm1(max(r)-r[0]),broken=int(breach),stop=int(not breach and r[-1]>r[0]),joint=int(min(d['sell'][i],d['buy'][i])>=1.25))
def test(ds,tapes,signal,task,h):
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
            obs.append((j,i,int(risk),features))
    t=np.array([r[1]for r in obs]);y=np.array([r[2]for r in obs]);x=np.array([r[3]for r in obs],float)
    assert np.isfinite(x).all()
    mats=dict(price=x[:,:6],flow=x[:,:10],response=x)
    for train in [0,504]:
        pred,trace=ml.predict(dict(t=t,y=y),mats,h,train,.05,['rate',*mats])
        fold.extend(dict(task=task,train=train,**r)for r in trace)
        for ph,l,r in spans:
            sel=(t>=max(l,504))&(t+h<=r)
            w=ml.balance(t[sel]);scores={k:ml.score(y[sel],p[sel],w)for k,p in pred.items()}
            for name,p in scores.items():
                out.append(dict(task=task,h=h,phase=ph,train=train,model=name,days=len(set(t[sel])),count=sum(sel),
                    vs_price=1-p['brier']/scores['price']['brier'],vs_flow=1-p['brier']/scores['flow']['brier'],**p))
    return out,fold
def run():
    scan.mkdir(exist_ok=True)
    p=read_json(inp/'protocol.json')
    p.update(strategy_id='Z8.JF33-response',data_visibility=dict(input=verified(inp),code=digest(Path(__file__)),panel=verified(prices.panel)),
      scoring='只检验价格和信号，单币同类首日后5及10期不重叠，跨段标签剔除，组内按同日等权。止跌沿用JF31，最近6根最低收盘未破且终点更高。后验诊断比较同一历史价格与总量、加入主动差、再加入价量背离与广度的时间外推。训练扩展或504期，隔离标签后每126期刷新。上升组预测未来5共同期下跌，下降与反弹组预测10期止跌。')
    freeze(scan,p)
    ds,tapes=raw_inputs();ref=prices.f22.reference(ds)
    stats=[];cases=[];model=[];folds=[]
    for g in [1,3,5]:
        d0=signals(tapes,g,1.25,.5)
        for h in [5,10]:
            pool=[]
            for j,d in enumerate(d0):
                for kind,flag in eligible(d).items():
                    last=-1
                    for i in runs(flag):
                        if i<last or i+h>=len(ds) or i<hstart<i+h:continue
                        last=i+h
                        row=dict(i=int(i),day=ds[i],end=ds[i+h],asset=coins[j],g=g,signal=kind,h=h,
                            **{k:d[k][i]for k in ('q','z','buy','sell','prior','old','flow')},**response(tapes[j],d,kind,i,h))
                        for c in cost:
                            cash,w=ref[c,j1]
                            pool.append(dict(**row,cost=c,held=int(w[i,j]>1.e-10),money=cash[i:i+h,j].sum()))
            if g==3:cases.extend(pool)
            for c in cost:
                for ph,l,r in spans:
                    for kind in eligible(d0[0]):
                        part=[q for q in pool if q['signal']==kind and q['cost']==c and l<=q['i']<r]
                        for held in [0,1]:
                            chosen=[q for q in part if not held or q['held']]
                            stats.append(dict(h=h,g=g,cost=c,phase=ph,signal=kind,only_held=held,**summary(chosen)))
        if g==3:
            for task,h in [('top',5),('bottom',10),('rebound',10)]:
                q,r=test(ds,tapes,d0,task,h);model.extend(q);folds.extend(r)
    for n,r in [('cases',cases),('stats',stats),('models',model),('folds',folds)]:rowsave(scan,n+'.csv',r)
    finish(scan,dict(count=len(cases),forward=0));print(verified(scan))
if __name__=='__main__':run()
