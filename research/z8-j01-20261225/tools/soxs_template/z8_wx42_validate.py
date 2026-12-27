"""WX44B. Equal-exposure comparisons, warning asymmetry, conditional losses and robustness."""
from .z8_wx42_action import *
F44=dest('wx44-validation')
def protocol44b():
    p=read_json(S44/'protocol.json')
    p.update(strategy_id='Z8.WX44B-validation',data_visibility=dict(parents={f.name:verified(f)for f in [S44,P42,Q43]},script=digest(Path(__file__))))
    p['parameters'].update(audit='事后诊断。将双成本各路径按J01上涨和下跌期、三仓对数贡献、J01尾部与修复期拆分。三仓每期收益按组合对数与简单收益之比缩放后相加。相对等名义比较时继续使用J01划分涨跌。预警按21期风险分位不低于75%，分别统计全部可见日期、创历史新高日的后续风险与上涨，不挑出事后峰值。未来路径仅用同段内，重叠只作描述。按每次首次5%回撤判断同一轮最终是否扩大至10%，跨段或未恢复的未定样本剔除。PBO和DSR只计算本轮10个可交易研究干预及J01，不把按事后均值拟合的常数对照当可交易候选。')
    return p
def load44(c,k,s='normal'):return dict(np.load(S44/f'{c}-{s}-{k}.npz'))
def contrib(x):
    r=x['book'][:,1:4]/size;total=r.sum(1);net=np.diff(np.log(x['nav']))
    np.testing.assert_allclose(net,np.log1p(total),atol=1.e-10)
    return r*np.divide(net,total,where=abs(total)>1.e-12,out=np.ones_like(net))[:,None]
def run():
    F44.mkdir(exist_ok=True);freeze(F44,protocol44b());print('sealed',flush=True)
    z=dict(np.load(P42/'paths.npz'));ds=z['ds'].tolist()
    family=['J']+trials
    ret={};attr=[];alerts=[];check=[];time=[];detail=[];progress=[];slices=[]
    for c in cost:
        books={k:load44(c,k)for k in family+['flat-'+k for k in models]}
        base=books['J'];p=base['nav'];r=np.diff(np.log(p));peak=p>=np.maximum.accumulate(p)
        ret[c]=np.column_stack([np.expm1(np.diff(np.log(books[k]['nav'][504:])))for k in family])
        events=drawdowns(np.log(p),ds)
        for ph,l,h in periods0:
            area=np.arange(l,h)
            for k in models:
                flag=z[c+'21'+k][:,3]>=.75
                for mode in ['all','high']:
                    ids=np.arange(l,h-20)
                    if mode=='high':ids=ids[peak[ids]]
                    for fired in [True,False]:
                        u=ids[flag[ids]==fired];b=z[c+'21'][u]
                        alerts.append(dict(cost=c,phase=ph,key=k,mode=mode,fired=int(fired),n=len(u),down=b[:,0].mean(),up=b[:,1].mean(),net=b[:,2].mean(),loss10=(b[:,0]>=-np.log(.9)).mean(),gain10=(b[:,1]>=np.log(1.1)).mean()))
                for e in events:
                    i=e['hits'].get(5)
                    if i is None or not l<=i<h:continue
                    ten=e['hits'].get(10);rec=e['recovery']
                    truth=1 if ten is not None and ten<=h else 0 if rec is not None and rec<=h else ''
                    progress.append(dict(cost=c,phase=ph,key=k,hit=ds[i],alert=int(flag[i]),escalate=truth,jumped=int(i==ten)))
            for k in trials:
                a=books[k]
                for ref in (['J','flat-'+k]if k in models else ['J']):
                    b=books[ref];con=contrib(a)-contrib(b);gap=np.diff(np.log(a['nav']/b['nav']))
                    np.testing.assert_allclose(gap,con.sum(1),atol=1.e-9)
                    v=gap[l:h];g=r[l:h];leg=con[l:h].sum(0)
                    neg=g<0;tail=np.argsort(g)[:int(np.ceil(len(g)*.05))]
                    attr.append(dict(cost=c,phase=ph,key=k,ref=ref,grossGap=(a['book'][l:h,8]-b['book'][l:h,8]).mean()/size,net=v.sum(),relative=np.expm1(v.sum()),up=v[~neg].sum(),down=v[neg].sum(),tail=v[tail].sum(),recover=v[(~peak[l:h])&(~neg)].sum(),
                        crypto=leg[0],v7=leg[1],third=leg[2],fees=(a['book'][l:h,14]-b['book'][l:h,14]).sum()))
        for i,k in enumerate(family):
            a=books[k];u=a['nav'][504:];v=p[504:];out={}
            for h,t in product([126,252],[False,True]):
                w=rb.windows(ds[504:],u,v,h,t)
                for q in w['rows']:time.append(dict(cost=c,key=k,width=h,tail=int(t),**q))
                out[str(h)+('T'if t else 'H')]=w['wins']/w['count']
            path=np.diff(np.log(u/v));con={}
            for ph,l,h in periods:
                for t in range(l,h,21):
                    end=min(h,t+21);val=path[t-504:end-504].sum()
                    con[str(t)]=val;slices.append(dict(cost=c,phase=ph,key=k,start=ds[t],end=ds[end],log=val))
            for y in sorted(set(t[:4]for t in ds[505:])):
                flag=np.array([d0[:4]==y for d0 in ds[505:]])
                detail.append(dict(cost=c,key=k,year=y,relative=np.expm1(path[flag].sum()),exYear=np.expm1(path[~flag].sum())))
            def ex(x,n):
                return np.expm1(sum(x.values())-sum(sorted([max(v,0.)for v in x.values()])[-n:]))
            oldg=funds.core.groups(a,base);conc=rb.concentration(con);g0=rb.concentration(oldg)
            check.append(dict(cost=c,key=k,**out,**rb.dsr(ret[c],i,len(family)),**conc,ex1=ex(con,1),ex3=ex(con,3),archiveEx3=ex(oldg,3),archiveTop3=g0['top3']))
    pbo=[dict(blocks=n,pbo=rb.audit.pbo(ret,n,family)['pbo'])for n in [6,8]]
    for name,items in [('attribution',attr),('signals',alerts),('audit',check),('windows',time),('years',detail),('progression',progress),('events',slices),('pbo',pbo)]:rowsave(F44,name+'.csv',items)
    finish(F44,dict(orders=False,forward=0,qualified=[]));print(verified(F44))
if __name__=='__main__':run()
