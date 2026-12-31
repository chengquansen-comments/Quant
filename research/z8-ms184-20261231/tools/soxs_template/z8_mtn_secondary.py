"""Same-scenario stock and margin stresses for the locked development winner."""
from .z8_mtn_train import *
priority=list(stages)
side=home/'04b-confirm'
def subject():return '168C'
def pressure_worker(c):
    leader=subject()
    match=fit(c,leader)
    rows=[];daily=[];shock=[];audit=[]
    inner=officialM(c)
    for sc in priority:
        session=sc
        worlds={}
        for k in [B,leader]:
            a0=float(match['base' if k==B else 'scale'])
            if sc=='normal' or k==B:raw=basic(c,k,sc) if k==B else normal(c,k)
            else:
                x,t,m=replayN(c,k,spec(k),inner,sc=session)
                persist(side,c,k,sc,x,t,m)
                raw=(x,m)
            worlds['raw',k]=raw
            if a0==spec(k).scale:worlds['risk',k]=raw
            elif sc=='normal':worlds['risk',k]=pair_path(c,leader,k==B),load(pathN(leader)/f'{c}-{leader}-matched-minutes.npz')
            else:
                x,t,m=replayN(c,k,spec(k),inner,a0,session)
                persist(side,c,k+'-risk',sc,x,t,m)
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
    for lab,rr in [('scenes',rows),('shocks',shock),('daily',daily),('integrity',audit)]:save(side,lab+'-'+c,rr)

def maskM():
    out={f'169E{n+1:02}':[(i,j)]for n,(i,j)in enumerate(breaks)}
    for c in costs:
        diff=np.diff(np.log(pathM(c,subject())['nav']/pathM(c,B)['nav']))
        best=sorted([(i,j)for i,j in breaks if i>=cut and diff[i:j].sum()>1.e-10],key=lambda p:-diff[slice(*p)].sum())
        for n in [1,3]:
            if len(best)>=n:out[c+str(n)]=sorted(best[:n])
    return out
def validation(c):
    key=subject();reg=spec(key)
    x=pathM(c,key);y=pathM(c,B)
    inner=officialM(c)
    reports=[];cache={(reg,)*1300:(x,key),(Limit(),)*1300:(y,B)}
    def solve(label,typ,seq):
        sig=tuple(seq)
        if sig not in cache:
            v=replayN(c,label,reg,inner,minute=False,route=seq)[0]
            ix=next((i for i,s0 in enumerate(seq)if s0!=reg),1300)
            np.testing.assert_allclose(v['nav'][:cut+ix+1],x['nav'][:cut+ix+1],rtol=1.e-10)
            storepath(side,c+'-'+label,v)
            cache[sig]=(v,label)
            print(c,label,flush=True)
        v,name=cache[sig]
        count=sum(z0!=reg for z0 in seq)
        for ph,(l,r)in segments.items():
            info=metric(v,y,l,r);other=metric(y,y,l,r)
            reports.append(dict(cost=c,case=label,typ=typ,path=name,ref=B,phase=ph,steps=count,baseDD=other['dd'],refCM=other['calmar'],refCAGR=other['cagr'],**info))
    for label,pairs in maskM().items():
        if label.startswith('169E'):continue
        seq=[reg]*1300
        for i,j in pairs:
            l=max(i,cut);r=max(j,cut)
            seq[l-cut:r-cut]=[Limit()]*(r-l)
        solve(label,'event' if label.startswith('169E')else 'best',seq)
    save(side,'test-'+c,reports)

def worker2(c):
    pressure_worker(c)
    validation(c)
def run():
    if check(side):return
    assert all(check(p)for p in rounds)and check(pressureN)
    details=maskM()
    freeze(side,'169-confirm-review',[planN,*rounds,pressureN],dict(diagnostic=True,selected=subject(),original=elected()[-1],notes='第二轮代表双成本全窗配平表现较好，事后追加同六情景及原倍率撤最佳、前三，保持原入选及验收结论。未另行调参。',blocks=details,ids={k:diag("169C-"+k)for k in details if not k.startswith("169E")}))
    try:
        if subject()==elected()[-1]:
            end(side,'与原代表相同，无重复路径。',shared=True)
            return
        with ProcessPoolExecutor(2)as pool:list(pool.map(worker2,costs))
        end(side,'仅列事后第二轮代表的反证，无独立晋升结论。',selected=subject(),diagnostic=True)
    except Exception as e:failed(side,e);raise
if __name__=='__main__':run()
