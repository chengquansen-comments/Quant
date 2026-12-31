"""Supplementary diagnostic for the two pre-existing perturbations. No selection."""
from .z8_mtr_risk import *
here=home/'09b-neighbor'
def run_cost(c):
    data=[];inner=officialM(c);reg=spec(subject())
    for k,w in nears.items():
        mod=replace(reg,cap=reg.cap+w)
        for sc in ['normal','single']:
            x,j,m=replayN(c,k,mod,inner,sc=sc)
            if sc=='normal':
                prev=load(checksN/(c+'-'+k+'.npz'))
                for fld in ['nav','cal','core','approval','decision']:
                    np.testing.assert_array_equal(x[fld],prev[fld])
            persist(here,c,k,sc,x,j,m)
            base=basic(c,B,sc)[0]
            assert sum(m['minutes'])==2723100
            groups,overall=downside(x,m)
            idx=int(overall.argmax());stage=max(groups,key=lambda z:groups[z][idx])
            heavy=pair.sheet(dict(x,nav=x['nav'][cut:]),1.5)['fixed']
            peaks=x['approval'][:,11:13].max(1)-1.
            high=np.flatnonzero(peaks>=mod.cap-1.e-8)
            data.append(dict(key=k,cost=c,case=sc,cap=mod.cap,stage=stage,day=dates[cut+idx],end=dates[cut+idx+1],hits=sum(overall>=1.),pressure=max(overall),heavy=sum(heavy>=1.),touch=len(high),clusters=int(len(high)>0)+sum(np.diff(high)>21),overlap=m['peak_buy_first'][520],prior=x['prior'][520],thirdReserve=x['decision'][520,22],**metric(x,base,0,N)))
    save(here,'boundary-'+c,data)
def run():
    if check(here):return
    assert check(rounds[-1]) and subject()=='180C-30'
    note=dict(revision='仅更名与汇总表重名的 thirdReserve 列，保留首次失败。',previous=digest(home/'09-neighbor/failed_run.json'),source=subject(),file=Path(__file__).name,code=digest(Path(__file__)),priorTest=digest(checksN/'protocol.json'),probes={k:asdict(replace(spec(subject()),cap=spec(subject()).cap+w))for k,w in nears.items()},ids={k:diag(k)for k in nears},notes='看到主阶梯及邻档净值后，补算两项原定邻档在常规及整体延迟一期下的原倍率1.3倍资金线。两档成本回核常规申请与持仓。按2023年10月31日共同日定位。不得用于重选，未加新参数或候选。')
    freeze(here,'183-neighbor-minute',[planN,*rounds,pathN(subject())],note)
    try:
        with ProcessPoolExecutor(2)as pool:list(pool.map(run_cost,costs))
        end(here,'原有邻档成交压力检查。',selected='none')
    except Exception as e:failed(here,e);raise
if __name__=='__main__':run()
