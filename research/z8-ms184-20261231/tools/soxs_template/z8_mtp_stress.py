"""MS176. Full six-scene audit for the precommitted proposals, no retrospective substitutions."""
from .z8_mtp_controls import *
def pressure_worker(c):
    primary=subject()
    union=[];rows=[];daily=[];shock=[];audit=[]
    inner=officialM(c)
    for sc in stages:
        session='normal' if sc=='omit' else sc
        worlds={}
        for k in dict.fromkeys([B,P,primary,*elected().values()]):
            for use in ['risk','raw']:
                if use=='raw' and k not in (B,P,primary):continue
                s=1.075 if use=='raw' or k==B else sizeP(c,k)
                if k==B:x,m=basic(c,k,sc)
                elif k==P:
                    if use=='raw':x,m=oldcase(c,sc,'raw')
                    else:
                        assert s==1.065
                        x=load(file(refStress,c,k,sc));m=load(refStress/f'{c}-{k}-{sc}-minutes.npz')
                elif use=='raw' and sizeP(c,k)==s:x,m=worlds['risk',k]
                else:
                    x,t,m=branch(c,k,s,sc)
                    persist(stressdir,c,k+'-'+use,sc,x,t,m)
                worlds[use,k]=x,m
                if sc=='normal':compare_path(x,bank(c,k,s))
                if k!=primary:continue
                mm=m
                z.capital(x,session)
                stamp=x['rights'];np.testing.assert_array_equal(stamp[1:,:7],stamp[:-1,7:14])
                for pos in (x['approval'][:,31:38],np.zeros_like(x['goal']),-x['approval'][:,31:38],x['approval'][:,31:38]*.01):
                    for i in range(1300):assert np.array_equal(rights.priority_mask(stamp[i,:7],stamp[i,7:14],pos[i],x['approval'][i,17:24],'both'),stamp[i,14:21].astype(bool))
                assert np.max(abs(x['goal'])-abs(stamp[:,7:14]))<1.e-8
                paid=ledger(x,inner,s)
                b=x['book'];o=x['order']
                audit.append(dict(series=use,case=sc,cost=c,maxError=max(abs(paid.sum(1)-b[:,2]+b[:,16])),minClaim=min(x['decision'][:,22]-np.maximum(x['third'],x['prior'])),trials=36400,fill=o[:,:,1].sum()/o[:,:,0].sum(),reduce=o[:,1:,1].sum()/o[:,1:,0].sum(),fees=b[:,[14,16,17]].sum(),transfer=b[:,16].sum(),fund=b[:,15].sum(),minutes=sum(mm['minutes'])))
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
    for lab,rr in [('scenes',rows),('shocks',shock),('daily',daily),('integrity',audit)]:save(stressdir,lab+'-'+c,rr)


    for use in ['risk','raw']:
        for k in sorted({v['key']for v in daily if v['series']==use}):
            for ph in ['full','pre','post','late']:
                l,r=segments[ph]
                rr=[q for q in daily if q['key']==k and q['series']==use and dates[l]<=q['day']<dates[r]]
                assert len(rr)==6*(r-max(l,cut))
                worst=max(rr,key=lambda x:x['pressure'])
                def excess(col):return sorted({q['day']for q in rr if q[col]>=1.})
                p,h=excess('pressure'),excess('heavy')
                union.append(dict(cost=c,key=k,phase=ph,series=use,hits=len(p),heavy=len(h),peak=worst['pressure'],case=worst['case'],day=worst['day'],breaches='|'.join(p),severe='|'.join(h)))
    save(stressdir,'union-'+c,union)
def run():
    if check(stressdir):return
    assert check(refStress) and check(lock)
    freeze(stressdir,'176-stress',[lock,refStress,grid,prev.last.pressure,refdir],dict(models=elected(),cases=stages,scope='主线、两基准原始及等风险，单项开发方案按等风险走六情景。每档成本独立重建，跨情景日期去重。'))
    try:
        with ProcessPoolExecutor(2)as pool:list(pool.map(pressure_worker,costs))
        end(stressdir,'六情景在相同倍率和相同交易受限条件下成对比较，日线决策不变。',selected=subject())
    except Exception as e:failed(stressdir,e);raise
if __name__=='__main__':run()
