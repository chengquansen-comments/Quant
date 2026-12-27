"""WX38B. Family-wide paired functional changes, cross-effects and block tests."""
from .z8_wx38_switches import *
from .z8_wx35_decision import holm,signprob
import time
tags=['repair','expand','fade','shrink']
edges=[(a,(a+h)%5,1 if h==1 else -1)for h in [1,2]for a in range(5)]
direction=[1,-1,1,1,1]
def pairs(i):
    b=1<<i
    return [(k,k+b)if i!=1 else(k+b,k)for k in range(32)if not k&b]
def configB():
    p=read_json(A/'protocol.json')
    p.update(strategy_id='Z8.WX38-pairs',data_visibility=dict(parent=verified(A),script=digest(Path(__file__)),measure=digest(Path(duty.__file__))))
    p['parameters'].update(links='每个开关16组配对先按主责和其他四项变化逐项计算，不把同一历史上的配置当独立选票。相生期望目标能力提高，相克期望下降。另报目标实际改善同时符合期望的数量。用J01相同仓位比例线性缩放净收益作等总名义归因，仅做反证。对照原价格点同日同任务较小金额的减仓兑现率。两两交互=同时开启相对两单开之和多出的对数收益或风险改善。只要开关本身没有完成主责，记录失败，不给抽象关系定性。', 
      check='按各阶段从首端切126期，不重叠窗口分别复算全部16对的平均差异，五主责与十条方向一次单侧符号检验，按成本分别校正15项。末端、252期及均线5/21、42/126重算。两成本两段符号、主责、一致性、去掉最大3块、校正后显著均保留为条件。后段窗口不够单独确认。')
    return p
def read(c,k,case='normal'):
    return dict(np.load(A/f'{c}-{case}-{k}.npz'))
def stack(batch,ds):
    ns=['nav','cal','book','order','flow','inv'];q={k:np.stack([z[k]for z in batch])for k in ns}
    q.update(requests=q['order'][:,:,:,0],timely=q['flow'][:,:,:,0],stale=q['inv'][:,:,4],dates=ds,D=old.core.days if hasattr(old,'core')else funds.core.days)
    np.testing.assert_allclose(q['nav'],q['cal'][:,q['D']],rtol=1.e-10)
    return q
def rate(q,ids,l,h):
    amt=q['requests'][ids,l:h,1:];val=q['timely'][ids,l:h,1:]
    w=amt.min(0)
    if w.sum()<1.e-6:return np.full(len(ids),np.nan)
    return (w*np.divide(val,amt,out=np.zeros_like(val),where=amt>1.e-9)).sum((1,2))/w.sum()
def measure(q,m,l,h,band=21):
    q['ref']=np.zeros(len(q['nav']),int)
    a=duty.measures(q,m,l,h,band);book=q['book'][:,l:h]
    a.update(feeAdj=book[:,:,16].sum(1),reserve=book[:,:,4].mean(1)/size,combined=(book[:, :, 8]/size).mean(1))
    return a
def dif(q,a,i,j,l,h):
    z={k:a[k][j]-a[k][i]for k in names+['net','gross','reserve','old','turn','fee','fund','feeAdj','peak','maxdd','ulcer','es','woodLog','fireLog','weakenLog','declineLog']}
    equal=rate(q,[i,j],l,h)
    z['water']=equal[1]-equal[0]
    x=q['nav'][i,l:h+1];r=np.diff(x)/x[:-1];f=a['gross'][j]/a['gross'][i]
    b=np.diff(q['cal'][i,q['D'][l]:q['D'][h]+1])/q['cal'][i,q['D'][l]:q['D'][h]]
    s=np.r_[1.,np.cumprod(1+f*b)]
    z.update(matchedNet=a['growth'][j]-np.log1p(f*r).sum(),matchedMetal=old.review.worst(f*r)-a['es'][j],
      matchedEarth=np.sqrt(np.mean((1-s/np.maximum.accumulate(s))**2))-a['ulcer'][j])
    assert abs(sum(z[k]for k in ['woodLog','fireLog','weakenLog','declineLog'])-z['net'])<1.e-9
    return z
def run():
    B.mkdir(exist_ok=True)
    while not (A/'results.json').exists():time.sleep(2)
    for k in range(45):
        try:p=configB();break
        except (KeyError,AssertionError):time.sleep(2)
    freeze(B,p);print('sealed',flush=True)
    m=dict(np.load(study/'clock.npz'));ds=m['dates'].tolist();tables={k:[]for k in ['pairs','effects','interactions','test','windows','metrics','check','regimes','folds']}
    def add(n,**v):tables[n].append(duty.clean(v))
    ret={}
    for c in cost:
        q=stack([read(c,k)for k in range(32)],ds)
        ret[c]=np.diff(q['nav'],axis=1).T/q['nav'][:,:-1].T
        for ph,l,h in spans:
            for band in [5,21,42]:
                a=measure(q,m,l,h,band)
                for i in range(5):
                    values=[]
                    for u,v in pairs(i):
                        y=dif(q,a,u,v,l,h);values.append(y)
                        add('pairs',cost=c,phase=ph,band=band,source=names[i],base=label(u),target=label(v),**y)
                    for key in values[0]:
                        z=np.array([r[key]for r in values]);good=np.array([r[names[i]]>1.e-10 for r in values])
                        add('effects',cost=c,phase=ph,band=band,source=names[i],target=key,avg=z.mean(),median=np.median(z),plus=sum(z>1.e-10),minus=sum(z< -1.e-10),zero=sum(abs(z)<=1.e-10),whenOwn=z[good].mean()if good.any()else None,nOwn=good.sum())
                if band==21:
                    for i,j0,sign in edges:
                        y=[]
                        for u,v in pairs(i):
                            if bool(u&(1<<j0))!=(j0==1):continue
                            x=[u,v,u^(1<<j0),v^(1<<j0)]
                            vals={k:a[k][x]for k in names+['net','peak','maxdd']}
                            vals['water']=rate(q,x,l,h)
                            y.append({k:row[0]+row[3]-row[1]-row[2]for k,row in vals.items()})
                        assert len(y)==8
                        for key in y[0]:
                            v=np.array([r[key]for r in y])
                            add('interactions',cost=c,phase=ph,source=names[i],target=names[j0],metric=key,mean=v.mean(),positive=sum(v>1.e-10),negative=sum(v< -1.e-10))
                for role,who in enumerate(names):
                    for k in range(4):
                        sel=m['mix'+str(band)][l:h]==k;v=ret[c][l:h][sel];period=np.log1p(v);days=np.flatnonzero(sel)+l
                        increments=np.stack([period[:,b]-period[:,a0]for a0,b in pairs(role)])
                        delta=increments.mean(0)
                        loss=v[:,0]<0
                        add('regimes',cost=c,phase=ph,band=band,role=who,stage=tags[k],days=len(days),groups=sum(np.diff(np.r_[-5,days])>1),total=delta.sum(),perday=delta.mean(),down=delta[loss].sum(),up=delta[~loss].sum(),positive=sum(increments.sum(1)>1.e-10))
        for ph,l,h in spans[1:]:
            for width in (126,252):
                for anchor in ('head','tail'):
                    lo=l if anchor=='head'else h-(h-l)//width*width
                    for t in range(lo,h-width+1,width):
                        a=measure(q,m,t,t+width)
                        for i,goal,sign in edges+[(i,i,1)for i in range(5)]:
                            if goal==0:
                                vals=[np.diff(rate(q,[x,y],t,t+width))[0]for x,y in pairs(i)]
                            else:vals=[a[names[goal]][y]-a[names[goal]][x]for x,y in pairs(i)]
                            add('windows',cost=c,phase=ph,anchor=anchor,width=width,start=ds[t],end=ds[t+width],source=names[i],target=names[goal],sign=sign,avg=np.mean(vals))
        for s in cases:
            for k in range(32)if s=='normal'else singles+[31]:
                x=read(c,k,s);ref=read(c,0,s)
                for ph,l,h in spans:
                    z=funds.core.stats(x,ref,l,h);b=x['book'][l:h]
                    add('metrics',cost=c,phase=ph,case=s,key=label(k),**z,pressure=b[:,22].max(),gross=b[:,8].mean()/size,turn=b[:,10].sum(),fees=b[:,14].sum(),fund=b[:,15].sum())
        print(c,flush=True)
    for c in cost:
        tests=[]
        for i,j0,sign in edges+[(i,i,1)for i in range(5)]:
            rows=[r for r in tables['windows']if r['source']==names[i]and r['target']==names[j0]and r['cost']==c and r['anchor']=='head'and r['width']==126 and r['avg']is not None]
            x=np.array([r['avg']*sign for r in rows]);x=x[abs(x)>1.e-10];n=len(x);wins=int(sum(x>0))
            tests.append(dict(cost=c,source=names[i],target=names[j0],sign=sign,n=n,wins=wins,p=signprob(n,wins),drop3=float(np.sort(x)[:-3].mean())if n>3 else None))
        holm(tests);tables['test']+=tests
    pbo={n:rb.audit.pbo(ret,n,[label(i)for i in range(32)])['pbo']for n in [6,8]}
    for c in cost:
        for k in range(32):
            a=read(c,k);b=read(c,0);z=rb.concentration(funds.core.groups(a,b))
            windows={str(h)+s:rb.windows(ds,a['nav'],b['nav'],h,s=='T') for s in ['H','T']for h in [126,252]}
            f,delta,mc=funds.core.matched(a,b)
            add('check',cost=c,key=label(k),pbo6=pbo[6],pbo8=pbo[8],dsr=rb.dsr(ret[c],k,32)['adjusted'],matched=delta,top1=z['top1'],top3=z['top3'],effective=z['effective'],positive=z['positive'],negative=z['negative_sum'],**{t:q['wins']/q['count']for t,q in windows.items()})
    for n,z in tables.items():rowsave(B,n+'.csv',z)
    finish(B,dict(paths=len(tables['metrics'])//3,forward=0));print(verified(B))
if __name__=='__main__':run()
