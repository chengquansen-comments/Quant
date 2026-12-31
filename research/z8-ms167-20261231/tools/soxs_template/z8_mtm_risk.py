"""MS166. Match risk without extrapolating a P&L multiplier. Audit complete executions."""
from .z8_mtm_rounds_r1 import *
paired=home/'05a-locked'
priority=[*stages,'dir','gear','pair','innerLag','innerPartial']
def subject():return leadersM()[-1]
def intr(c,k):return sleeve(staged,c,k)if k==B else sleeve(mpath(k),c,k)
def train_match(c):
    out=[]
    for k in trials:
        x=pathM(c,k);y=pathM(c,B)
        high=k if vol(x)>=vol(y)else B
        target=min(vol(x),vol(y));gap=max(vol(x),vol(y))/target-1
        a0=1.075;log=[[a0,gap]]
        best=(gap,a0,None)
        for j in range(4):
            if best[0]<=.005:break
            slope=(1.+gap)/a0
            if j:
                prior,before=log[-2]
                slope=float(np.clip((gap-before)/(a0-prior),.15,2.))
            a0=float(np.clip(a0-gap/slope,.8,1.075))
            if min(abs(a0-w[0])for w in log)<1.e-9:break
            trial=simulateM(c,high,intr(c,high),a0)
            gap=vol(trial[0])/target-1
            log.append([a0,gap])
            if abs(gap)<best[0]:best=abs(gap),a0,trial
        er,f,v=best
        if v is not None:persist(paired,c,k,'matched',*v)
        out.append(dict(cost=c,key=k,high=high,scale=f if high==k else 1.075,base=f if high==B else 1.075,gap=er,matched=int(er<=.005),trials=log))
    save(paired,'fit-'+c,out)
def fit(c,k):return only(table(paired,'fit-'+c),key=k)
def pair_path(c,k,b=False,use='risk'):
    if use=='risk':
        rec=fit(c,k)
        if float(rec['base'if b else 'scale'])!=1.075:return load(file(paired,c,k,'matched'))
    return pathM(c,B if b else k)
def sourceM(c,k,sc):
    if k==B:
        if sc in ('dir','gear','pair'):
            return load(file(timing,c,sc,'raw')),load(timing/f'{c}-{sc}-raw-minutes.npz')
        return basic(c,k,sc)
    assert sc=='normal'
    return pathM(c,k),load(mpath(k)/f'{c}-{k}-raw-minutes.npz')
def pressure_worker(c):
    leader=subject()
    match=fit(c,leader)
    rows=[];daily=[];shock=[];audit=[]
    for sc in priority:
        internal=sc not in stages;session='normal' if internal else sc
        mode={'innerLag':'delay','innerPartial':'partial'}.get(sc,sc)
        worlds={}
        for k in [B,leader]:
            a0=float(match['base' if k==B else 'scale'])
            inner=None
            if not internal:inner=intr(c,k)
            elif k!=B or a0!=1.075:inner=run_inner(c,k+'-'+sc,params(k),riskM,mode)[0]
            if sc=='normal' or k==B:raw=sourceM(c,k,sc)
            else:
                x,t,m=simulateM(c,k,inner,mode=session)
                persist(riskM,c,k,sc,x,t,m)
                raw=(x,m)
            worlds['raw',k]=raw
            if a0==1.075:worlds['risk',k]=raw
            elif sc=='normal':worlds['risk',k]=pair_path(c,leader,k==B),load(paired/f'{c}-{leader}-matched-minutes.npz')
            else:
                x,t,m=simulateM(c,k,inner,a0,session)
                persist(riskM,c,k+'-risk',sc,x,t,m)
                worlds['risk',k]=x,m
            if k==B:continue
            x,mm=raw
            z.capital(x,session)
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
                rows.append(dict(key=k,case=sc,cost=c,series=use,phase=ph,refCM=metric(fo,fo,l,r)["calmar"],refdd=metric(fo,fo,l,r)["dd"],pressure=v[worst],pressureDay=dates[cut+worst],stage=max(parts,key=lambda j:parts[j][worst]),hits=sum(v[i:h]>=1.),heavy=sum(q['fixed'][i:h]>=1.),**rec))

        print('checked',c,sc,flush=True)
    for lab,rr in [('scenes',rows),('shocks',shock),('daily',daily),('integrity',audit)]:save(riskM,lab+'-'+c,rr)
def run():
    assert all(check(d)for d in rounds)
    with ProcessPoolExecutor(2)as pool:
        for f,t,fn,ps in [(paired,'166-fit',train_match,[planM,*rounds]),(riskM,'166-stress',pressure_worker,[paired,timing,last.pressure])]:
            if check(f):continue
            freeze(f,t,ps,dict(selected=subject(),clock=priority,training=train,match='高侧降至误差0.5%以内，保留残差和全部尝试。原倍率六项和扩展五项，调整后同情景复算。'))
            try:
                list(pool.map(fn,costs))
                end(f,'选定后复核，不重选。',selected=subject())
            except Exception as e:failed(f,e);raise
if __name__=='__main__':run()
