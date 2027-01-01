"""Post-hoc composition sensitivity on signal observations. No order, portfolio replay or reselection."""
from .z8_mtz_fit import *
out=home/'15-members'
cases=['observed','omitETH','omitSOL','omitHYPE']
legs=['ETH','SOL','HYPE']
def run():
    if sealed(out):return
    assert sealed(coverage)
    freeze(out,[coverage,archive.coverage],dict(scope='观察入篮前后同步走弱的条件收益差后，按同一时段逐一撤销成分，只作价格诊断，不重算仓位或组合净值。依次比较全体、固定两币和相同三币触发日的两币收益。正式版原申请不因删币而改变。',variants={s:'MS210-observe-'+s+'@0.1.0'for s in cases},horizon=[5,20],thinning='保留最早事件，并跳过到观察期结束前所有新观察。另按21期分段。'))
    try:
        f=features('main');ok,st,p=[f[q]for q in ['ok','phase','price']]
        base=load(archive.coverage/'main.npz')['request']>1.e-10
        rows=[];details=[]
        for ph in ('dual','post'):
            l,r=phases[ph];l-=cut;r-=cut
            for width in (5,20):
                for kind in ('all','request'):
                    for state in (0,7):
                        for i,key in enumerate(cases):
                            if ph=='dual' and i:continue
                            valid=ok.copy()
                            if i:valid[:,i-1]=False
                            for joint in ([False,True]if i else [False]):
                                signal=ok if joint else valid
                                got=[];ix=[];ind=[]
                                for n in range(l,min(r-width,len(p)-width)):
                                    mask=valid[n]&(base[n]if kind=='request'else True)&ok[n+width]
                                    if not mask.any()or not np.all(st[n,signal[n]]==state):continue
                                    rel=(p[n+width,mask]/p[n,mask]-1.).mean()
                                    ix.append(n);got.append(rel)
                                    use=not ind or n>=ix[ind[-1]]+width
                                    if use:ind.append(len(ix)-1)
                                    details.append(dict(phase=ph,cov=kind,width=width,state=state,members=key,trigger='full'if joint else 'own',day=dates[n+cut],end=dates[n+cut+width],selected=use,gain=rel))
                                v=np.array(got);nv=v[ind]if ind else np.array([])
                                def stat(a):return np.mean(a)if len(a)else ''
                                rows.append(dict(phase=ph,cov=kind,width=width,state=state,members=key,trigger='full'if joint else 'own',n=len(ix),clusters=int(len(ix)>0)+sum(np.diff(ix)>21),mean=stat(v),win=stat(v>0.),median=np.median(v)if len(v)else '',apart=len(nv),apartMean=stat(nv),apartWin=stat(nv>0.)))
        csvout(out,'returns',rows);csvout(out,'details',details);end(out,diagnostic=True)
    except Exception:fail(out);raise
if __name__=='__main__':run()