"""Isolated new ledger, absolute ceilings before orders and no pending proceeds."""
from .z8_jls_model import *
def prep_pool():
    src=inspect.getsource(prep34)
    cap='        cap=min(B*ceiling[i],ceiling_room)'
    src=only(src,'    def native_bind():',f'    edit[{cap!r}]={cap!r}+"*gate.fraction(i)"\n    def native_bind():')
    env=dict(prep34.__globals__);exec(compile(src,'<JLS pool>','exec'),env)
    return env['prep34']
adapt=prep_pool()
def replay(c,a,s='normal',scale=None,off=()):
    p=cfg(a);regime=np.load(stage0/'regime.npz')['state']
    state=[];records=[];history=[];shift=int(s=='single')
    class Net(emergency()):
        def fraction(self,i):
            return 1. if any(l<=i<h for l,h in off) else a['pool']
        def prepare_now(self,i,inv):
            if not i:
                self.index0=self.top=1.;self.lastsign=np.zeros(2);self.trim=np.zeros(2)
            else:
                assert len(inv.pnls)==i
                self.index0*=1+sum(inv.pnls[-1])+self.previous
                self.top=max(self.top,self.index0)
            history.append(1.-self.index0/self.top)
            j0=max(0,i-shift)
            target=a['brake']*np.clip((history[j0]-a['start'])/a['width'],0.,1.)
            locked=regime[(1206 if self.native else 0)+j0]=='DEEP'and a['shield']
            request=np.array([target*('C'in a['side']),target*('V'in a['side']and not locked)])
            sign=np.sign(request-self.trim)
            pace=np.where(sign==self.lastsign,.125,.0625)
            self.trim+=np.clip(request-self.trim,-pace,pace)
            self.lastsign=sign
            if any(l<=i<h for l,h in off):self.trim[:]=0.
            records.append(np.r_[self.index0,history[-1],target,int(locked),self.trim,self.fraction(i)])
        def apply(self,i,raw,share,r,common,fv):
            proxy=self.carry5.copy()
            if i and not self.native:self.carry5[4:]=self.net
            if self.trim[0]>0:
                common[:4]=np.sign(common[:4])*np.minimum(abs(common[:4]),abs(raw[:4])*(1-self.trim[0])/share)
            if self.trim[1]>1-fv:
                new=1-self.trim[1];common[4:]*=new/fv;fv=new
            permitted=super().apply(i,raw,share,r,common,fv)
            self.net=raw[4:]-(self.rec[-1][10:13]-self.rec[-1][13:16])
            original=np.maximum(guard.stack(proxy[4:],self.prevgoal[4:]),guard.stack(self.pos[4:],self.prevgoal[4:]))
            state.append(np.r_[proxy[4:],guard.stress(np.r_[self.rec[-1][6:10],original],self.owed),self.net])
            return permitted
        def remember(self,i,carry,row,common,eq):
            shadow=carry.copy()
            if not self.native:shadow[4:]=self.carry5[4:]*eq
            return super().remember(i,shadow,row,common,eq)
    getter=inspect.getsource
    def observe(fn):
        txt=getter(fn)
        if fn is ages:
            txt=only(txt,'        shadow=carry.copy()','        gate.prepare_now(i,inv)\n        shadow=carry.copy()')
            txt=only(txt,'        return reserve,pnl,held3','        gate.previous=pnl/total\n        return reserve,pnl,held3')
        return txt
    sk=choices|{'JYP06':choices['JYP06']|dict(line=p[6])}
    with patch.object(inspect,'getsource',observe):
        y=d.locally(route3,layer=d.locally(layer,prep34=adapt,choices=sk),emergency=lambda:Net)(c,p,s,scale)
    y['conservative']=np.array(state);y['brake']=np.array(records)
    np.testing.assert_allclose(y['nav'][:-1]/size,y['brake'][:,0],atol=1.e-9,rtol=1.e-9)
    if s!='native':
        np.testing.assert_allclose(y['decision'][1:,19:22],y['conservative'][:-1,4:7],atol=1e-9)
        assert np.all(abs(y['conservative'][:,4:])+1.e-9>=abs(y['goal'][:,4:]))
        np.testing.assert_allclose(y['book'][:,1:4].sum(1)/size,np.diff(y['nav'])/y['nav'][:-1],atol=1.e-9)
    return y
def saveone(f,k,c,s,z):
    name=f'{s}-{c}-{k}.npz'
    store(f/name,**z)
    if s!='native':
        a=perf(z,ledger(c,parent),0,1300)
        print(k,c,s,*[round(float(a[m])*100,3)for m in ['cagr','dd','thirdUsed','reserve']],a['n20'],flush=True)
    else:print(k,c,s,z['nav'][-1],flush=True)
    return dict(key=k,cost=c,case=s,file=name)
def batch(i,t=''):
    f=place('sim'+str(i)+t)
    try:
        batch0=dict(list(items.items())[i::2])
        seal(f,f'batch-{i}'+t,items,dict(run=list(batch0),neighbors=neigh),[stage0,D5,AU])
        boot();rows=[]
        for k,v in batch0.items():
            for c in cost:
                z=replay(c,v)
                if k=='JLS00':
                    origin=ledger(c,parent)
                    for field in ['book','cal','nav','decision','goal','limits','conservative']:
                        np.testing.assert_allclose(z[field],origin[field],atol=1.e-7,rtol=1.e-10)
                rows.append(saveone(f,k,c,'normal',z))
        rowsave(f,'index.csv',rows);finish(f,dict(orders=False,forward=0));print(verified(f))
    except Exception as exc:fail(f,exc);raise
if __name__=='__main__':batch(int(sys.argv[1]))

