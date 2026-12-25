"""Post hoc attribution, same-period removal and paired moving-block sensitivity."""
from .z8_j17_segments_r2 import *
extra17=root.with_name('z8-j15-17-evidence_20261225')
def blocks(v,n,rng,rep=5000):
    size=len(v)
    ids=rng.integers(0,size-n+1,(rep,int(np.ceil(size/n))))
    cs=np.r_[0.,np.cumsum(v)]
    widths=np.full(ids.shape[1],n);widths[-1]=size-n*(ids.shape[1]-1)
    return np.expm1((cs[ids+widths]-cs[ids]).sum(1))
def run():
    extra17.mkdir(exist_ok=True)
    p=read_json(root/'protocol.json')
    p.update(strategy_id='Z8.J15-J17-evidence',data_visibility=dict(sources={q.name:verified(q)for q in [root,seg,testdir,history,audit,native_dir]},code=digest(Path(__file__))),
       scoring='事后归因，不改候选与判据。分段拆开三仓对数收益差、撤销已冻结13段、分离HYPE承接权和部分留现影响、63及126期配对移动区块重抽5000次，固定种子171225。重抽只用共同收盘收益，不重造信号与成交，非独立样本外。')
    freeze(extra17,p)
    a=data(root,'metrics');z=dict(np.load(root/'paths.npz'));ds=z['dates'].tolist()
    g=data(testdir,'contrast')
    with np.load(testdir/'contrast.npz')as u:nav=u['nav']
    idx={(q['cost'],q['key']):i for i,q in enumerate(a)if q['scenario']=='normal'}
    spans=[('all',0,1300),('pre',0,982),('post',982,1300)]
    impacts=[];deltas=[];resampling=[];restore=[];coverage=[]
    for c in cost:
        with np.load(root/(c+'_targets.npz'))as t:raw=dict(zip(t['keys'].tolist(),t['targets']))
        for k in primary:
            change=raw[k][982:-1,3]-raw['dyn25'][982:-1,3]
            coverage.append(dict(key=k,cost=c,days=sum(change>1.e-9),episodes=sum(np.diff(np.r_[0,(change>1.e-9)*1])>0),largest=max(change)))
        for phase,l,r in spans:
            j=idx[c,j1];base=z['nav'][j,l:r+1]
            def parts(m):
                v=z['nav'][m,l:r+1];rates=np.diff(v)/v[:-1]
                return (z['legs'][m,l:r]/v[:-1,None]*np.divide(np.log1p(rates),rates,out=np.ones_like(rates),where=rates!=0)[:,None]).sum(0)
            for k in family:
                i=idx[c,k];y=z['nav'][i,l:r+1]
                diff=np.diff(np.log(y/base))
                f=parts(i)-parts(j)
                assert abs(sum(f)-sum(diff))<1.e-9
                impacts.append(dict(key=k,cost=c,phase=phase,relative=np.expm1(sum(diff)),log=sum(diff),crypto=f[0],v7=f[1],third=f[2]))
                if k in primary:
                    for n in [63,126]:
                        sample=blocks(diff,n,np.random.default_rng(171225))
                        resampling.append(dict(key=k,cost=c,phase=phase,width=n,positive=np.mean(sample>1.e-10),p05=np.quantile(sample,.05),median=np.median(sample),p95=np.quantile(sample,.95)))
            for i,q in enumerate(g):
                if q['cost']!=c or not q['tag'].startswith(j1+'/'):continue
                subset=[int(x)for x in q['tag'].split('/')[1].split('-')]
                if not any(groups()[s][0]<r and groups()[s][1]>l for s in subset):continue
                v=nav[i,l:r+1]
                restore.append(dict(key=q['key'],cost=c,phase=phase,blocks=q['tag'].split('/')[1],count=len(subset),relative=v[-1]/v[0]/(base[-1]/base[0])-1,delta_calmar=gate.engine.nav_stats(v,ds[l:r+1])['calmar']-gate.engine.nav_stats(base,ds[l:r+1])['calmar']))
            for k in family[-3:]:
                y,other=z['nav'][[idx[c,primary[-1]],idx[c,k]],l:r+1]
                deltas.append(dict(key=k,cost=c,phase=phase,j17_vs_other=y[-1]/y[0]/(other[-1]/other[0])-1))
    for kind,rows in [('contribution',impacts),('paired',resampling),('withdrawals',restore),('components',deltas),('coverage',coverage)]:rowsave(extra17,kind+'.csv',rows)
    finish(extra17,dict(repeats=5000,posthoc=True,forward=0));print(verified(extra17))
if __name__=='__main__':run()
