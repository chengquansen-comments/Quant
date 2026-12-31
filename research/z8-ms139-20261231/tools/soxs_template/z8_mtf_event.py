"""Point intervention diagnostic, explicitly not a tradable exception."""
from .z8_mtf_proof import *
probe=home/'05c-causal'
def run():
    if check(probe):return
    assert check(d5) and lead()=='134C'
    events=[('134C','half','2025-05-07','2025-05-08'),('133D','normal','2024-02-28','2024-02-29')]
    seal(probe,'135-c',[plan,d4,d5],dict(posthoc='从已见超限日倒查前期，单期恢复防守母版，其他决策沿用原规则，跟踪后续全组合反馈。仅解释因果链条，不形成特定日期交易规则，也不改变验收。',events=events),{k:cfg(k)for k in ('134C','133D','129E')})
    try:
        logs=[]
        for k,sc,start,end in events:
            i=dates.index(start)-cut;j=dates.index(end)-cut
            assert j==i+1
            for c in costs:
                plan0=[cfg(k)]*1300
                plan0[i]=cfg('129E')
                out,quotes,mm=simulate(c,k,cfg(k),scene=sc,route=plan0,minute=True)
                x=stresspath(c,k,sc);orig=load(mfile(c,k,sc))
                np.testing.assert_array_equal(x['nav'][:i+cut+1],out['nav'][:i+cut+1])
                np.testing.assert_array_equal(x['goal'][:i],out['goal'][:i])
                np.testing.assert_allclose(x['release'][i,13:20],out['goal'][i],atol=1.e-10)
                z.store(probe/f'{c}-{k}-withdraw.npz',nav=out['nav'],cal=out['cal'],goal=out['goal'],rows=out['rows'],**mm)
                stages0=['equity','pending','buy_first','tie_first']
                def peak(q):return np.maximum.reduce([q['peak_'+v]for v in stages0])
                p0=peak(orig);p1=peak(mm)
                logs.append(dict(cost=c,key=k,case=sc,remove=start,measure=end,amount=S*sum(abs(x['goal'][i,4:])-abs(out['goal'][i,4:])),peak=p0[j],without=p1[j],hits=sum(p0>=1),remaining=sum(p1>=1),v7=orig['v7_gross'][j],v7After=mm['v7_gross'][j],terminalAfter=out['nav'][-1]/x['nav'][-1]-1,held=orig['peak_equity'][j],afterHeld=mm['peak_equity'][j]))
        save(probe,'causal',logs)
        finish(probe,selected=lead())
    except Exception as e:failed(probe,e);raise
if __name__=='__main__':run()
