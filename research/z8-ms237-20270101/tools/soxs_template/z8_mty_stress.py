"""Matched and original sleeve stresses, pressure de-duplicated at actual approved amounts."""
from .z8_mty_fit import *
def targets():return [*controls,selected()]
def sample(c,k,sc,mode):
    lev=scale(c,k,mode)
    if sc=='normal':return book(c,k,mode),book(c,k,mode,True),'baseline'
    if k in (B,D,J) and lev==1.075:
        if k==B:
            x,m=j.compare(c,sc)
            x['internal']=x['limits'][:,4].copy()
        elif sc in scenes[2:6]:
            x=load(j.pf(j.T,c,k+'-'+sc));m=load(j.pf(j.T,c,k+'-'+sc+'-minute'))
            alt=load(j.pf(norm.U0,c,k+'-'+sc))
            for f,v in alt.items():
                if f!='data':np.testing.assert_allclose(x[f],v,rtol=1.e-10,atol=1.e-9)
            x['internal']=x['limits'][:,4].copy()
            x['limits'][:,4]=alt['data'][:,0]
        else:
            x,m=[load(fp(prior.stress,c,k,sc+'-raw'+suffix))for suffix in ['','-mm']]
        return x,m,'verified'
    if k in controls and lev==lastStudy.scale(c,k,mode):
        label=sc+'-'+('raw' if lev==1.075 else mode)
        x,m=[load(fp(lastStudy.stress,c,k,label+suffix))for suffix in ('','-mm')]
        return x,m,'MS202-verified'
    x,m=sim(c,k,lev,sc,True)
    storex(stress,c,k,x,m,sc+'-'+mode)
    return x,m,'replay'
def run_scenario(job):
    c,sc,k=job;rows=[];daily=[];checks=[];seen={}
    for mode in ['raw','risk']:
        level=scale(c,k,mode)
        if level not in seen:seen[level]=sample(c,k,sc,mode)
        v,m,origin=seen[level]
        info,p,hg=j.checks.stress(v,m);ix=j.checks.invariant(v)
        warning=np.maximum(p,v['internal'])
        checks.append(dict(key=k,cost=c,case=sc,mode=mode,sourcePath=origin,scale=level,maxWarning=max(warning),alert=sum(warning>=1.),**info,**ix))
        for i,day in enumerate(dates[cut:-1]):
            daily.append(dict(key=k,cost=c,case=sc,mode=mode,day=day,peak=p[i],heavy=hg[i],alert=warning[i],pending=m['peak_pending'][i],equity=m['peak_equity'][i],first=m['peak_buy_first'][i],tie=m['peak_tie_first'][i]))
        for ph in ['actual','late','dual','post','native94','lateTwo']:
            l,h=phases[ph];r=a.metric(v,v,l,h);sl=slice(l-cut,h-cut)
            rows.append(dict(key=k,cost=c,case=sc,mode=mode,phase=ph,**r,stress=max(p[sl]),hits=sum(p[sl]>=1.),heavy=sum(hg[sl]>=1.)))
    csvout(stress,c+'-'+sc+'-'+k,daily)
    print(c,k,sc,flush=True)
    return rows,checks
def combine():
    rows=[]
    for c in costs:
        for k in targets():
            state=defaultdict(list)
            for sc in scenes:
                for q in table(stress,c+'-'+sc+'-'+k):
                    state[q['mode'],sc].append([float(q[v])for v in ['peak','heavy','alert','pending','equity','first','tie']])
            for mode in ['raw','risk']:
                for n in (6,8):
                    data=np.array([state[mode,sc]for sc in scenes[:n]])
                    assert data.shape==(n,1300,7)
                    for ph in ['actual','late','dual','post','native94']:
                        l,h=phases[ph];s0=data[:,l-cut:h-cut];me=s0.max(0);wi,ii=np.unravel_index(s0[:,:,0].argmax(),s0[:,:,0].shape)
                        got=lambda col:[dates[l+t]for t in np.where(me[:,col]>=1.)[0]]
                        rows.append(dict(key=k,cost=c,mode=mode,n=n,phase=ph,peak=max(me[:,0]),day=dates[l+ii],scene=scenes[wi],hits=len(got(0)),heavy=len(got(1)),alarms=len(got(2)),pending=max(me[:,3]),equity=max(me[:,4]),first=max(me[:,5]),tie=max(me[:,6]),breaches='|'.join(got(0)),severe='|'.join(got(1))))
                        if k in (B,D,J) and mode=='raw':
                            u=one(table(prior.stress,'union'),cost=c,key=k if k!=B else B+'-raw',phase=ph,count=n)
                            assert abs(float(u['peak'])-max(me[:,0]))<1.e-9 and int(u['heavy'])==len(got(1))
    for q in rows:
        v=one(rows,key=D,cost=q['cost'],mode=q['mode'],phase=q['phase'],n=q['n'])
        q['added']='|'.join(sorted(set(q['severe'].split('|'))-set(v['severe'].split('|'))-{''}))
    csvout(stress,'union',rows)
def run():
    if sealed(stress):return
    assert sealed(matched)
    freeze(stress,[matched,lastStudy.stress,prior.stress,j.T,norm.U0],dict(winner=selected(),scenarios=scenes,scope='原与等风险完整八场景，原对照逐日核实上次数据，1.3倍在途与同分钟、全部新仓先成取严。1.5倍固定本金缺口总数和新增日期分列。内部缓冲报警与可比占用分开。'))
    try:
        jobs=[(c,sc,k)for k in targets()[::-1]for sc in scenes for c in costs]
        with ProcessPoolExecutor(int(os.getenv('MTY_N','4')))as pool:out=list(pool.map(run_scenario,jobs))
        csvout(stress,'compare',sum((q[0]for q in out),[]));csvout(stress,'sanity',sum((q[1]for q in out),[]));combine()
        end(stress,winner=selected(),scenarios=scenes)
    except Exception:fail(stress);raise
if __name__=='__main__':run()