"""Strict identical order-level pressure; do not count upstream guard twice."""
from .z8_mtt_fit import *
from .z8_mtt_challenge import one,pick
def replay_stage(job):
    c,sc=job;paths={};rows=[];guarded=[];stats=[];days0=[];refs={}
    def get(k,mode):
        alpha=1.075 if k!=B or mode=='raw'else float(info(c,mode)['base'])
        if (k,alpha)in paths:return paths[k,alpha]
        src='fresh'
        if sc=='normal':
            src='01b-02'
            if k==B:x,m=ref(c,mode),ref(c,mode,True)
            else:x,m=[load(fp(raw,c,k,label))for label in ('normal','normal-mm')]
        elif k==B and mode=='raw':
            x,m=j.compare(c,sc)
            src='official'
        elif k!=B and sc in scenes[2:6]:
            x=load(j.pf(j.T,c,k+'-'+sc));m=load(j.pf(j.T,c,k+'-'+sc+'-minute'))
            data=load(j.pf(norm.U0,c,k+'-'+sc))
            for f,v in data.items():
                if f!='data':np.testing.assert_allclose(x[f],v,rtol=1.e-10,atol=1.e-9)
            x['internal']=x['limits'][:,4].copy()
            np.testing.assert_allclose(x['internal'],data['data'][:,2],rtol=1.e-10)
            x['limits'][:,4]=data['data'][:,0];src='07b'
        else:
            x,m=replay(c,j.intent(c,k),alpha,sc,guard=k!=B)
            storex(stress,c,k,x,m,sc+'-'+mode)
            if k!=B and sc=='single':
                orig=load(j.pf(j.T,c,k+'-single'))
                for f in ('nav','cal','goal','order','third','book','rights'):np.testing.assert_allclose(x[f],orig[f],rtol=1.e-10,atol=1.e-9)
        if k==B:x['internal']=x['limits'][:,4].copy()
        r,p,hg=j.checks.stress(x,m)
        ext=j.checks.invariant(x)
        intr=np.maximum(p,x['internal'])
        q=a.pair.sheet(dict(x,nav=x['nav'][cut:]),1.1)
        assert min(x['decision'][:,22]-np.maximum(x['third'],x['prior']))>=-1.e-8
        label=k if k!=B else B+'-'+mode
        refs[k,alpha]=label
        stats.append(dict(key=label,cost=c,scene=sc,scale=alpha,sourceType=src,internal=max(intr),alarm=int(sum(intr>=1.)),mild=max(q['fixed']),**r,**ext))
        for i,day in enumerate(dates[cut:-1]):
            days0.append(dict(key=label,cost=c,scene=sc,day=day,common=p[i],heavy=hg[i],internal=intr[i],submit=x['limits'][i,4],held=m['peak_equity'][i],pending=m['peak_pending'][i],first=m['peak_buy_first'][i],tie=m['peak_tie_first'][i]))
        for ph in ('full','actual','late','dual','post','native94'):
            l,e=phases[ph];sl=slice(max(l-cut,0),e-cut)
            guarded.append(dict(key=label,cost=c,scene=sc,phase=ph,peak=max(p[sl]),heavy=int(sum(hg[sl]>=1.)),hits=int(sum(p[sl]>=1.))))
        paths[k,alpha]=(x,label)
        return paths[k,alpha]
    for mode in ('raw','joint','clean'):
        b,name=get(B,mode)
        for k in cand:
            v,_=get(k,'raw')
            for ph in ('full','actual','late','dual','post','native94'):
                l,r=phases[ph];baseline=a.metric(b,b,l,r)
                rows.append(dict(key=k,cost=c,scene=sc,mode=mode,ref=name,phase=ph,refCM=baseline['calmar'],refDD=baseline['dd'],**a.metric(v,b,l,r)))
    for k,tbl in [('comparison',rows),('guards',guarded),('audit',stats),('pressure',days0)]:csvout(stress,c+'-'+sc+'-'+k,tbl)
    print('stress',c,sc,flush=True)
def collect(k):
    return sum([table(stress,c+'-'+sc+'-'+k) for c in costs for sc in scenes],[])
def combine():
    out=[]
    for name in ['comparison','guards','audit']:csvout(stress,name,collect(name))
    for c in costs:
        buffer={};ids0=set()
        for sc in scenes:
            for r in table(stress,c+'-'+sc+'-pressure'):
                ids0.add(r['key']);buffer.setdefault((r['key'],sc),[]).append([float(r[q]) for q in ['common','heavy','internal','held','pending','first','tie']])
        for k in sorted(ids0):
            for n in (6,8):
                v=np.array([buffer[k,sc]for sc in scenes[:n]])
                assert v.shape==(n,1300,7)
                for ph in ('actual','late','dual','post','native94'):
                    l,r=phases[ph];t=v[:,l-cut:r-cut,:]
                    merged=t.max(axis=0)
                    i,slot=np.unravel_index(t[:,:,0].argmax(),t[:,:,0].shape)
                    critical=np.where(merged[:,0]>=1.)[0]
                    out.append(dict(cost=c,key=k,phase=ph,count=n,peak=max(merged[:,0]),day=dates[l+slot],scene=scenes[i],hits=len(critical),heavy=int(sum(merged[:,1]>=1.)),alarms=int(sum(merged[:,2]>=1.)),held=max(merged[:,3]),pending=max(merged[:,4]),first=max(merged[:,5]),tie=max(merged[:,6]),breaches='|'.join(dates[l+w]for w in critical)))
                    if n==6 and k in cand and ph=='actual':
                        u=one(table(norm.W0,'summary'),key=k,cost=c,mode='raw')
                        assert abs(float(u['peak'])-max(merged[:,0]))<1.e-9 and int(u['heavy'])==sum(merged[:,1]>=1.)
    csvout(stress,'union',out)
def run():
    if sealed(stress):return
    assert sealed(fit)
    freeze(stress,[raw,fit,j.T,norm.U0,norm.W0,a.pressureN],dict(role='正式原倍率重用已核验的原路径，统一配平两档重算。候选常规及延迟重跑，双半量、阻塞、去油按已冻结逐字段对账路径读取，增加仅慢卖和慢买。内部下单缓冲与真实占用分列。压力只在1300期计算。'))
    try:
        jobs=[(c,sc)for sc in scenes for c in costs]
        with ProcessPoolExecutor(int(os.getenv('MTT_N','3')))as pool:list(pool.map(replay_stage,jobs))
        combine();end(stress,scenes=scenes)
    except Exception:fail(stress);raise
if __name__=='__main__':run()