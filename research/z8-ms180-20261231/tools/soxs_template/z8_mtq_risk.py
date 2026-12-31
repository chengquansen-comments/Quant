"""Same-scenario stock and margin stresses for the locked development winner."""
from .z8_mtq_train import *
priority=[*stages,'slow','entry']
def subject():return elected()[-1]
def oldcase(c,sc,use):
    if sc in ('slow','entry'):return older(c,P,sc,use)
    if sc=='normal':
        if use=='raw':return normal(c,P)
        return pair_path(c,P),load(parentDir/f'{c}-{P}-matched-minutes.npz')
    tag=P if use=='raw' else P+'-risk'
    return load(file(refdir,c,tag,sc)),load(refdir/f'{c}-{tag}-{sc}-minutes.npz')
def pressure_worker(c):
    leader=subject()
    match=fit(c,leader)
    rows=[];daily=[];shock=[];audit=[]
    inner=officialM(c)
    for sc in priority:
        session=sc
        worlds={(use,P):oldcase(c,sc,use)for use in ('raw','risk')}
        for k in [B,leader]:
            a0=float(match['base' if k==B else 'scale'])
            if k==B and sc in ('slow','entry'):raw=older(c,k,sc)
            elif sc=='slow':raw=(load(file(pathN(k),c,k,'slow')),load(pathN(k)/f'{c}-{k}-slow-minutes.npz'))
            elif sc=='normal' or k==B:raw=basic(c,k,sc) if k==B else normal(c,k)
            else:
                x,t,m=replayN(c,k,spec(k),inner,sc=session)
                persist(pressureN,c,k,sc,x,t,m)
                raw=(x,m)
            worlds['raw',k]=raw
            if a0==spec(k).scale:worlds['risk',k]=raw
            elif sc=='slow':worlds['risk',k]=(load(file(pathN(leader),c,leader,'slowfit')),load(pathN(leader)/f'{c}-{leader}-slowfit-minutes.npz'))
            elif sc=='normal':worlds['risk',k]=pair_path(c,leader,k==B),load(pathN(leader)/f'{c}-{leader}-matched-minutes.npz')
            else:
                x,t,m=replayN(c,k,spec(k),inner,a0,session)
                persist(pressureN,c,k+'-risk',sc,x,t,m)
                worlds['risk',k]=x,m
            if k==B:continue
            x,mm=raw
            z.capital(x,'normal' if session in ('slow','entry')else session)
            stamp=x['rights'];np.testing.assert_array_equal(stamp[1:,:7],stamp[:-1,7:14])
            for pos in (x['approval'][:,31:38],np.zeros_like(x['goal']),-x['approval'][:,31:38],x['approval'][:,31:38]*.01):
                for i in range(1300):assert np.array_equal(rights.priority_mask(stamp[i,:7],stamp[i,7:14],pos[i],x['approval'][i,17:24],'both'),stamp[i,14:21].astype(bool))
            assert np.max(abs(x['goal'])-abs(stamp[:,7:14]))<1.e-8
            paid=ledger(x,inner,1.075)
            b=x['book'];o=x['order']
            audit.append(dict(case=sc,cost=c,maxError=max(abs(paid.sum(1)-b[:,2]+b[:,16])),minClaim=min(x['decision'][:,22]-np.maximum(x['third'],x['prior'])),trials=36400,fill=o[:,:,1].sum()/o[:,:,0].sum(),reduce=o[:,1:,1].sum()/o[:,1:,0].sum(),fees=b[:,[14,16,17]].sum(),transfer=b[:,16].sum(),fund=b[:,15].sum(),minutes=sum(mm['minutes'])))
        for (use,k),(x,mm) in worlds.items():
            fo=worlds[use,B][0]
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
                rows.append(dict(key=k,case=sc,cost=c,series=use,phase=ph,vs168=rel(worlds[use,P][0]),cm168=metric(worlds[use,P][0],worlds[use,P][0],l,r)['calmar'],refCM=metric(fo,fo,l,r)["calmar"],refdd=metric(fo,fo,l,r)["dd"],pressure=v[worst],pressureDay=dates[cut+worst],stage=max(parts,key=lambda j:parts[j][worst]),hits=sum(v[i:h]>=1.),heavy=sum(q['fixed'][i:h]>=1.),**rec))

        print('checked',c,sc,flush=True)
    for lab,rr in [('scenes',rows),('shocks',shock),('daily',daily),('integrity',audit)]:save(pressureN,lab+'-'+c,rr)

def run():
    if check(pressureN):return
    assert all(check(d)for d in rounds)
    freeze(pressureN,'179-pressure',[*rounds,priorM.last.pressure,refdir,priorSlow],dict(selected=subject(),cases=priority,role='同一原始增强方案与波动配平六场景加两项单侧半量，分钟在途、先买覆盖及未平权益。'))
    try:
        with ProcessPoolExecutor(2)as pool:list(pool.map(pressure_worker,costs))
        end(pressureN,'极端压力与成交反证。',selected=subject())
    except Exception as e:failed(pressureN,e);raise
if __name__=='__main__':run()


