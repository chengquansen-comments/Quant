"""MS159 execution and MS160 neighboring first-step controls."""
from .z8_mtl_run import *
from . import z8_mtg_review_r1 as stressbase
allcases=[*stages,'innerLag','innerPartial']
def various(c,tag,sc,use):
    if tag=='157T':
        if sc=='normal':return read_fixed(c,tag,use),fixed_min(c,tag,use)
        return load(file(pressure,c,use,sc)),load(pressure/f'{c}-{use}-{sc}-minutes.npz')
    if tag=='157E':
        if sc=='normal':return read_fixed(c,tag,use),fixed_min(c,tag,use)
        return load(file(pressureDir,c,use,sc)),load(pressureDir/f'{c}-{use}-{sc}-minutes.npz')
    assert tag=='129E'
    if sc.startswith('inner'):
        return load(file(pressure,c,'parent-'+use,sc)),load(pressure/f'{c}-parent-{use}-{sc}-minutes.npz')
    if use=='raw':return stressbase.case(c,'129E',sc)
    return load(file(hist.deep,c,tag,sc)),load(hist.deep/f'{c}-{tag}-{sc}-minutes.npz')
def replay_stress(c):
    rows=[];shock=[];daily=[];audit=[]
    for sc in allcases:
        internal=sc.startswith('inner');session='normal' if internal else sc
        t0='delay'if sc=='innerLag' else 'partial'
        current=innerpass(pressure,c,'159-'+sc,[single]*1300,t0)if internal else sleeve(staged,c,'157T')
        if internal:base=innerpass(pressure,c,'parent-'+sc,[Rule()]*1300,t0)
        for use,alpha in [('raw',1.075),('risk',size(c))]:
            if sc!='normal':
                x,logs,mm=execute_book(c,'157T',single,current,alpha,session,True)
                persist(pressure,c,use,sc,x,logs,mm)
                if internal:
                    bsize=1.075 if use=='raw'else scales(c,'129E')[0]
                    bx,lg,bm0=execute_book(c,'129E',Rule(),base,bsize,'normal',True)
                    persist(pressure,c,'parent-'+use,sc,bx,lg,bm0)
            worlds={k:various(c,k,sc,use)for k in ('157T','129E','157E')}
            fo=F.stresspath(c,'E',session)
            for k,(x,mm)in worlds.items():
                assert mm is not None and sum(mm['minutes'])==2723100
                assert max(mm['submit_error'])<1.e-5 and max(mm['close_error'])<1.e-5
                parts,v=downside(x,mm)
                for power in (1.1,1.3,1.5):
                    q=pair.sheet(dict(x,nav=x['nav'][cut:]),power)
                    for label,seq in q.items():
                        if label!='upper':shock.append(dict(key=k,case=sc,cost=c,series=use,power=power,stage=label,hits=sum(seq>=1.),peak=max(seq),day=dates[cut+int(seq.argmax())]))
                for label,seq in parts.items():
                    if label.startswith('minute'):shock.append(dict(key=k,case=sc,cost=c,series=use,power=1.3,stage=label,hits=sum(seq>=1.),peak=max(seq),day=dates[cut+int(seq.argmax())]))
                for i,w in enumerate(v):daily.append(dict(key=k,case=sc,cost=c,series=use,day=dates[cut+i],pressure=w,heavy=q['fixed'][i]))
                for ph in ('full','pre','post','late'):
                    l,r=segments[ph];i=max(0,l-cut);h=r-cut
                    worst=int(v[i:h].argmax())+i
                    rec=metric(x,fo,l,r)
                    rel=lambda b:(x['nav'][r]/x['nav'][l])/(b['nav'][r]/b['nav'][l])-1.
                    rows.append(dict(key=k,case=sc,cost=c,series=use,phase=ph,vs129=rel(worlds['129E'][0]),vs157E=rel(worlds['157E'][0]),pressure=v[worst],pressureDay=dates[cut+worst],stage=max(parts,key=lambda j:parts[j][worst]),hits=sum(v[i:h]>=1.),heavy=sum(q['fixed'][i:h]>=1.),**rec))
                if k!='157T':continue
                z.capital(x,session)
                stamp=x['rights'];np.testing.assert_array_equal(stamp[1:,:7],stamp[:-1,7:14])
                for s0 in (x['approval'][:,31:38],np.zeros_like(x['goal']),-x['approval'][:,31:38],x['approval'][:,31:38]*.01):
                    for i in range(1300):assert np.array_equal(rights.priority_mask(stamp[i,:7],stamp[i,7:14],s0[i],x['approval'][i,17:24],'both'),stamp[i,14:21].astype(bool))
                paid=ledger(x,current,alpha)
                b=x['book'];o=x['order']
                assert np.max(abs(x['goal'])-abs(stamp[:,7:14]))<1.e-8
                audit.append(dict(case=sc,cost=c,series=use,maxError=max(abs(paid.sum(1)-b[:,2]+b[:,16])),minClaim=min(x['decision'][:,22]-np.maximum(x['third'],x['prior'])),trials=36400,fill=o[:,:,1].sum()/o[:,:,0].sum(),reduce=o[:,1:,1].sum()/o[:,1:,0].sum(),fees=b[:,[14,16,17]].sum(),transfer=b[:,16].sum(),fund=b[:,15].sum(),minutes=sum(mm['minutes'])))
        print('checked',c,sc,flush=True)
    for lab,rr in [('scenes',rows),('shocks',shock),('daily',daily),('integrity',audit)]:save(pressure,lab+'-'+c,rr)
def nearby(c):
    results=[]
    for key,step in neighbors.items():
        original=build.boost
        def level(model,initial,yesterday,facts):
            default=original(model,initial,yesterday,facts)
            return step if default!=initial else default
        with patch.object(build,'boost',level):
            u=innerpass(neighbor,c,key,[single]*1300)
        verify_inner(c,key,u,neighbor)
        before=sleeve(staged,c,'157T')
        diff=np.flatnonzero(u['gear'][:,0]!=before['gear'][:,0])
        assert set(diff)=={i for g in clusters(c)for i in g}
        for use,alpha in [('raw',1.075),('risk',size(c))]:
            x,t,mm=execute_book(c,key,single,u,alpha,minute=True)
            persist(neighbor,c,key,use,x,t,mm)
            _,v=downside(x,mm)
            for row in case_rows(x,c,key,'neighbor',use):results.append(dict(row,peakRisk=max(v),hits=sum(v>=1)))
    save(neighbor,'sensitivity-'+c,results)
def run():
    assert check(protocol)and check(may)
    with ProcessPoolExecutor(2)as pool:
        step_run(neighbor,'160-neighbor',nearby,pool,[protocol,may],dict(controls=neighbors),'仅改变首档倍率，沿用中心风险校准，不回选。')
        step_run(pressure,'159-pressure',replay_stress,pool,[protocol,may],dict(execution=allcases,source='MS157E 使用原冻结压力路径，MS129E 补做半导体内层两项同条件对照。正式 MS109b 仅六项同场景。'),'压力强度、未退和先成交同时核验，分列真实时钟与反事实。')
if __name__=='__main__':run()
