"""Rerun the original engine. Overlays change only free reservation, approved new demand and its extra guard."""
from .z8_mtu_plan import *
wtr=home/'01b-water'
stages=[wtr,metal,fire,lean]
def folder(k):return prior.raw if k in controls else next(p for p,g in zip(stages,groups)if k in g)
def path(c,k,mm=False):return load(fp(folder(k),c,k,'normal-mm' if mm else 'normal'))
@lru_cache(100)
def inputs(c,key,mult=1.):
    if key in controls:
        g=ex.cushion(c)if key!=B else np.zeros(N+1)
        return j.intent(c,key),g,np.zeros((N+1,4))
    w0,base,states,cushion=source(c)
    w=base.copy();b=cushion.copy();detail=np.zeros((N+1,4))
    w[cut:],b[cut:],detail[cut:]=rules.proposals(w0[cut:],base[cut:],states[cut:],cushion[cut:],rules.RULES[key],mult)
    return w,b,detail
def sim(c,k,scale=1.075,sc='normal',minute=True,route=None,strength=1.):
    seq=tuple(route)if route is not None else (k,)*(N+1)
    assert len(seq)==N+1
    data={key:inputs(c,key,strength)for key in set(seq)}
    w,buffer,detail=[np.stack([data[key][j0][i]for i,key in enumerate(seq)])for j0 in range(3)]
    note=np.zeros((1300,11));lag=int(sc=='single')
    cls=core.F.Combined
    original,release=cls.decide,cls.adjust
    def decide(self,i,output,old,recipe,limit):
        v=original(self,i,output,old,recipe,limit)
        owner=self.owner;ix=cut+max(0,i-lag);code=rules.RULES.get(seq[ix],'')
        gap,rate,repair,power=detail[ix]
        amount=gap*scale
        before=sum(v)
        if owner>=0:
            held=old[owner]
            v[owner]=rules.park(v[owner],held,limit,sum(old),amount,rate,code)
            assert sum(v)<=before+1.e-9 and v[owner]>=min(held,before)-1.e-9
        self.log[-1]['after']=sum(v)
        self.track[-1]['order']=sum(v)
        note[i]=[amount,rate,repair,power,before,sum(v),0.,0.,buffer[ix],ex.cushion(c)[ix],sum(old)]
        return v
    def adjust(self,i,prior0,deploy,eq,cap,reserve,passive):
        before=release(self,i,prior0,deploy,eq,cap,reserve,passive)
        ix=cut+max(0,i-lag);code=rules.RULES.get(seq[ix],'')
        free=rules.uncommitted(before,note[i,0],code)
        assert 0.<=free+1.e-10<=before+1.e-9 and reserve+free>=max(prior0,min(cap,deploy/eq))-1.e-9
        if before!=free:self.track[-1].update(reserve=reserve+free,back=self.track[-1]['back']+(before-free))
        note[i,6:8]=before,free
        return free
    with patch.object(cls,'decide',decide),patch.object(cls,'adjust',adjust),patch.object(ex,'cushion',lambda cc:buffer):
        x,m=engine.replay(c,w,scale,sc,minute,any(key!=B for key in seq))
    note[:,9]=ex.cushion(c)[cut+np.maximum(0,np.arange(1300)-lag)]
    x['changes']=note
    assert np.max(abs(note[:,10]-x['prior']))<1.e-8
    assert np.max(abs(x['goal'])-abs(x['rights'][:,7:14]))<1.e-8
    if minute:assert sum(m['minutes'])==2723100
    return x,m

def evaluate(c,k,x,m,l=cut,r=train):
    primary=a.metric(x,x,l,r)
    risk=j.checks.stress(x,m)
    sl=slice(l-cut,r-cut)
    return dict(cost=c,key=k,cagr=primary['cagr'],cm=primary['calmar'],dd=primary['dd'],sortino=primary['sortino'],vol=vol(x,l,r),pressure=max(risk[1][sl]),hits=int(sum(risk[1][sl]>=1.)),heavy=int(sum(risk[2][sl]>=1.)))
def work(task):
    c,k=task
    if k=='190P':
        ref,mm=sim(c,D)
        for name,old in [(n,t)for n,t in path(c,D).items()]:
            np.testing.assert_array_equal(ref[name],old,err_msg=name)
        for name,b in path(c,D,True).items():np.testing.assert_array_equal(mm[name],b)
    x,m=sim(c,k)
    j.checks.invariant(x)
    storex(folder(k),c,k,x,m)
    q=evaluate(c,k,x,m);full=evaluate(c,k,x,m,cut,N)
    print(c,k,round(q['cm'],5),round(full['cm'],5),round(full['pressure'],5),flush=True)
    return dict(**q,**{'after_'+f:v for f,v in full.items()if f not in ('key','cost')})
def run():
    assert sealed(plan)
    with ProcessPoolExecutor(int(os.environ.get('MTU_N','4')))as pool:
        for n,(p,group)in enumerate(zip(stages,groups)):
            if sealed(p):continue
            freeze(p,[plan,*stages[:n]],dict(retry='不调拨时保留母版原记录精度，不重算未发生的调拨。首轮误差仅在back列1.39e-17，保持逐位核验。',failure=digest(home/'01-water/failed_run.json'),group=list(group),parent=ids[D],control=ids[J],scope='仅替换执行段申请与额度。每轮按开发段原倍率先列，统一配平后正式锁定。前109期共用D06。'))
            try:
                rows=list(pool.map(work,[(c,k)for k in group for c in costs]))
                csvout(p,'screen',rows)
                end(p,selected=None,group=list(group))
            except Exception:fail(p);raise
if __name__=='__main__':run()