"""JD/JH signals, no modification to registered plans."""
from .z8_jd00_scan import *
failed_inputs=inp
inp=root.with_name('z8-jd01-input-r2_20261226')
def policy(x,market,mode,grid,w,dates):
    hype=market in ('hype','relative')
    side=np.sign(-w[:,4]+w[:,5]) if market=='v7'else (w[:,3]>1.e-10).astype(float)if hype else (w[:,:4].sum(1)>1.e-10).astype(float)
    def on(name):
        return np.stack([x[f'{market}_{grid}_{j}_{name}']for j in range(3)]).T[:len(w)]
    multi=mode in ('multi','both','v7')
    sel=lambda n:on(n).sum(1)>=2 if multi else on(n)[:,0]
    a,b0=sel('top'),sel('bottom')
    if mode=='ma':a,b0=sel('maweak'),sel('marepair')
    if mode=='strict':a,b0=sel('high'),sel('low')
    if mode=='shock':a,b0=sel('accel'),sel('hot')
    bad=np.where(side<0,b0,a);good=np.where(side<0,a,b0)
    right=np.where(side<0,sel('negative'),sel('confirm'))
    cut=0;age=0;down=False;last=0;out=np.ones(len(side));reason=np.zeros(len(side),int)
    for i,d in enumerate(dates):
        if not side[i] or side[i]!=last:cut=0;age=0;down=False
        last=side[i]
        if not side[i]:continue
        if i and d==dates[i-1]:out[i]=1-cut*(.025 if hype else .05);continue
        if bad[i]:
            old=cut;cut=min(3,cut+(2 if down else 1));age=0
            reason[i]=1 if cut>old else 2
        elif cut:
            age+=1
            if right[i]or (mode!='right'and good[i]) or age>=21:
                reason[i]=3 if right[i]else 4 if mode!='right'and good[i]else 5
                cut-=1
        down=bad[i]
        out[i]=1-cut*(.025 if hype else .05)
    return out,reason
def coefs(A,P,mode,grid):
    syms=st.pct.events0.syms;model=bt.jm.source_tool()
    low,high=[dict.fromkeys(syms,v)for v in (.25,.38)]
    weight=[.5,.25,.75][grid];last=0.;delta=0.;record=[];seen={};result={}
    days=sorted(t for t,s in A if s==syms[2]and b.HYPE<=t<='2026-12-10')
    for t in days:
        m=t[:7]+'-01'
        if m not in seen:
            ds=[str(date.fromisoformat(m)-timedelta(days=j))for j in range(60,-1,-1)]
            px=np.array([[P[s][d][0]for d in ds]for s in syms])
            ret=np.diff(np.log(px),axis=1);h=ret[2];sig=ret.std(1,ddof=1)
            v={'down':2*np.mean(np.minimum(h,0)**2),'upside':2*np.mean(h.clip(0)**2),'residual':np.var(h-ret[:2].mean(0),ddof=1),'shortvol':np.var(h[-21:],ddof=1)}[mode]
            orig=np.array([float(A[t,s]['coef']) for s in syms])
            sig[2]=np.sqrt((1-weight)*sig[2]**2+weight*v)
            u=1/np.maximum(sig,1.e-6);want=model.bounds.bounded(dict(zip(syms,u/u.sum())),low,high)
            change=want[syms[2]]-orig[2]
            if change*delta<0:delta=0.
            else:
                step=.02 if change*last>0 else .01
                delta+=np.clip(change-delta,-step,step)
            sizeh=np.clip(orig[2]+delta,.25,.38)
            # Bound all legs by moving only along the feasible coefficient segment.
            target=np.array([want[s]for s in syms])
            factor=np.clip((sizeh-orig[2])/change,0.,1.)if abs(change)>1.e-12 else 0.
            chosen=orig+factor*(target-orig);delta=chosen[2]-orig[2];last=change
            assert abs(chosen.sum()-1)<1.e-10 and min(chosen)>.25-1.e-10 and max(chosen)<.38+1.e-10
            seen[m]=chosen
            record.append(dict(month=m,original=orig[2],target=target[2],actual=chosen[2],eth=chosen[0],sol=chosen[1],side=np.sqrt(v),total=h.std(ddof=1)))
        for j,s in enumerate(syms):result[t,s]=seen[m][j]
    return result,record
def run():
    write_frozen(failed_inputs/'failed_run.json',dict(protocol=digest(failed_inputs/'protocol.json'),error='截断前缀检验的特征长度不一致，未生成净值。修正检验长度后按原方案重建。'))
    inp.mkdir(exist_ok=True)
    p=read_json(scan/'protocol.json')
    p.update(strategy_id='Z8.JD01-JH05-inputs-r2',data_visibility=dict(previous=digest(failed_inputs/'failed_run.json'),parent=verified(scan),script=digest(Path(__file__)),basis=verified(priorT.inp),post=digest(Path(source.__file__))))
    freeze(inp,p);print('frozen',flush=True)
    features=dict(np.load(scan/'features.npz'));ds=features['dates'].tolist()
    logs=[];stats=[];history=[]
    for c in cost:
        raw,s=assets(c);F,A,P,R,_=st.pct.events0.load(c)
        dates=np.array([u['cut']for u in F[:len(ds)]])
        assert np.all(dates<=np.array(ds))
        coeff(A,P,'down',0)
        with np.load(priorT.inp/(c+'.npz'))as file:
            assert file['dates'].tolist()==ds and file['keys'].tolist()[:2]==controls
            original={k:{n:file[n][i]for n in file.files if n not in ('keys','dates')} for i,k in enumerate(controls)}
        basis={}
        for base,side,mix in [(j1,'down',0),(up,'up',100)]:
            q=capital(c,raw,s,side,mix);plan,semi,fac=coreplan(c,s,raw,q)
            np.testing.assert_allclose(post(c,F,A,P,R,{},plan,fac,None),original[base]['dyn25'],atol=1.e-10,rtol=0)
            basis[base]=plan,fac
        v={};inverse={q:k for k,q in paired.items()}
        for k in allkeys+attr:
            base=up if k==up or k in attr else j1
            cur=dict(original[base]);w=cur['dyn25'];cut=np.ones((len(ds),4))
            if k not in controls:
                mode,grid=specs[inverse.get(k,k)]
                if mode in ('down','upside','residual','shortvol'):
                    co,records=coefs(A,P,mode,grid)
                    logs.extend(dict(key=k,cost=c,**r)for r in records)
                    plan,fac=basis[base]
                    adjusted=post(c,F,A,P,R,co,plan,fac,None)
                    np.testing.assert_allclose(adjusted[:hstart],w[:hstart],atol=1.e-10)
                    adjusted[:hstart]=w[:hstart]
                    cur['dyn25']=adjusted
                else:
                    markets0=['crypto','v7']if mode=='both'else ['v7']if mode=='v7'else ['hype']if mode in ('single','shock')else ['relative']if mode=='relative'else ['crypto']
                    for market in markets0:
                        days=ds if market=='v7'else dates
                        a,why=policy(features,market,mode,grid,w,days)
                        np.testing.assert_array_equal(a[:1104],policy(features,market,mode,grid,w[:1104],days[:1104])[0])
                        if market=='v7':cur['v7']=a
                        elif market=='crypto':cut[:,:]=a[:,None]
                        else:cut[:,3]=a
                        for ph,l,h in spans:
                            stats.append(dict(key=k,market=market,cost=c,phase=ph,limited=sum(a[l:h]<1),groups=len(runs(a[l:h]<1)),cuts=sum(why[l:h]==1),right=sum(why[l:h]==3),left=sum(why[l:h]==4),expired=sum(why[l:h]==5)))
                        if k in primary:
                            history.extend(dict(key=k,market=market,cost=c,day=ds[i],cut=days[i],reason=why[i],scale=a[i])for i in np.flatnonzero(why[:-1]))
            v[k]=dict(cur,lim=cut)
        store(inp/(c+'.npz'),dates=ds,keys=allkeys+attr,**{n:np.stack([v[k][n]for k in allkeys+attr])for n in v[j1]})
        print(c,'verified',flush=True)
    for name,records in [('monthly',logs),('counts',stats),('changes',history)]:rowsave(inp,name+'.csv',records)
    finish(inp,dict(paths=len(v)*2,forward=0));print(verified(inp))
if __name__=='__main__':run()
