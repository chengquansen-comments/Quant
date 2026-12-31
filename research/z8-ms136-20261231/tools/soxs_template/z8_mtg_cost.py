"""Post-hoc, not used for selection. Stress the most expensive protection interval."""
from .z8_mtg_run_r1 import *
probe=home/'02c-cost'
def main():
    if check(probe):return
    assert check(two)
    rs={c:table(two,'withdraw-'+c)for c in costs}
    label=max(masks(),key=lambda j:min(float(pick(rs[c],event=j)[0]['turnBack'])for c in costs))
    [(l,r)]=masks()[label]
    sealrun(probe,'137-risk',[plan,two],dict(event=label,start=dates[l],end=dates[r],reason='事后选取双成本切回收益增幅较小值最高的单段。沿用同一版本，重演常规分钟压力，只作区间归因，禁止选参。'))
    try:
        rows=[]
        for c in costs:
            schedule=[parentRun.cfg('129E')]*1300;schedule[l-cut:r-cut]=[parentRun.cfg('124E')]*(r-l)
            x,_,m=parentRun.simulate(c,'129E',parentRun.cfg('129E'),route=schedule,minute=True)
            original=load(two/(c+'-'+label+'.npz'))
            for field,arr in original.items():np.testing.assert_array_equal(arr,x[field])
            z.store(probe/(c+'-minutes.npz'),**m)
            for name,mm in [(label,m),('129E',load(E0.mfile(c,'129E','normal'))),('124E',load(E0.mfile(c,'124E','normal')))]:
                for ph,sl in [('full',slice(0,1300)),('within',slice(l-cut,r-cut))]:
                    v=mm['peak_pending'][sl]
                    rows.append(dict(cost=c,phase=ph,key=name,peak=max(v),hits=sum(v>=1.),date=dates[cut+sl.start+int(v.argmax())],overMinutes=sum(mm['pending_minutes'][sl]),held=max(mm['peak_equity'][sl]),buys=max(mm['peak_buy_first'][sl])))
        save(probe,'cost',rows);finish(probe,selected='129E')
    except Exception as e:failed(probe,e);raise
if __name__=='__main__':main()
