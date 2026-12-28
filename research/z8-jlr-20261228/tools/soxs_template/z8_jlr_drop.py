"""JLR96. Switch authorised decisions at episode boundaries, keep inventory and settlement continuous."""
from .z8_jlr_extend import *
from . import z8_jpl_withdraw as prior_drop
def balance(c,ref,mask):
    class Toggle(Valve):
        def third(self,old,tgt,q,cap):
            if not mask[self.i]:return super().third(old,tgt,q,cap)
            a=np.asarray(old);x=np.asarray(tgt);booked=abs(a).sum()
            peak=guard.stack(self.pos,self.common*(1-booked))+self.pending
            free=max(0.,(.80-stress34(peak))/coeff34-booked)
            carry=np.minimum(a,x);extra=x-carry
            return carry+extra*min(1.,free/max(sum(extra),1.e-12))
        def apply(self,i,raw,share,r,common,fv):
            active=mask[i]
            self.spec=choices['JYP06']|dict(line=.95 if active else .90)
            if active and i:self.carry5[4:]=self.net
            self.on=not active
            v=(hard.apply if active else Valve.apply)(self,i,raw,share,r,common,fv)
            self.on=True
            self.net=raw[4:]-(self.rec[-1][10:13]-self.rec[-1][13:16])
            return v
        def remember(self,i,carry,row,common,eq):
            a=carry.copy();a[4:]=self.carry5[4:]*eq
            return super().remember(i,a,row,common,eq)
    hard=emergency()
    s=inspect.getsource(prior_drop.balance)
    s=s[:s.index('    spec=plans')]+'    h=12;kind="parkBoost";entry=False\n'+s[s.index('    def leg(c,mode):'):]
    s=s.replace("sector(c,'trim');t,r=sector(c,'full')","newv(c,'guarded');t,r=sector(c,refv)")
    s=s.replace("w=np.where(mask[:,None],w,t);w[mask,:4]=coins(c,cc)[mask]","w=np.where(mask[:,None],w,t);w[:,:4]=np.where(mask[:,None],resized(c,'two'),coins(c,refc))")
    s=s.replace("a=raw.copy();a[mask,:4]=coins(c,cc)[mask]","a=raw.copy();a[:,:4]=np.where(mask[:,None],resized(c,'two'),coins(c,refc))")
    s=s.replace("tag0 in ('spark','cash')","tag0 in ('parkBoost',)").replace("q.update(returning=1,refund=cap)","q.update(returning=0,refund=0.)")
    s=s.replace('        return src','        return src.replace("if coin and (remove","if coin and not active[i] and (remove")')
    ns=dict(globals(),Valve=Toggle,refv='trim'if ref==anchor else'full',refc='simpleM'if ref==anchor else'J')
    exec(compile(s,'<same inventory switch>','exec'),ns)
    return ns['balance'](c,'JLR96',mask)
def run_drop(ref):
    f=outp('withdraw-'+ref.lower());key='JLR96'
    freeze0(f,'drop-'+ref,{key:netset[key]},dict(ref=ref,why='两基线各自重算。先验证整段开与关相等，再分别将主压最佳及前三段合并集切回，而非事后扣除贡献。上游两种日级路径各自预热，按整日切换。账户持仓、审批与成交持续过账，保持原调资和费用。'),[D5])
    boot();index=[]
    order={}
    for c in cost:
        t=edge(fetch(key,c),fetch(ref,c))
        order[c]=sorted(old.blocks,key=lambda q:-t[q[0]:q[1]].sum())
    masks={'all':[],'base':[(0,1300)]}
    for c in cost:
        for n in [1,3]:
            group=order[c][:n]
            if not any(sorted(group)==sorted(x)for x in masks.values()):masks[f'{n}-{c}']=group
    for c in cost:
        b=fetch(ref,c);y=fetch(key,c)
        for code,group in masks.items():
            mask=np.ones(1301,bool)
            for l,h in group:mask[l:h]=False
            if code=='base':mask[:]=False
            x=balance(c,ref,mask)
            if code in ['all','base']:
                for fld in ['nav','book','goal']:np.testing.assert_allclose(x[fld],(y if code=='all'else b)[fld],rtol=1e-9,atol=1e-7,err_msg=fld)
            else:
                i=min(l for l,h in group)
                np.testing.assert_allclose(y['nav'][:i+1],x['nav'][:i+1],rtol=1e-10)
            a=funds.core.stats(x,b,0,1300);r=funds.core.stats(b,b,0,1300)
            file=f'{code}-{c}.npz';store(f/file,nav=x['nav'],cal=x['cal'],book=x['book'])
            index.append(dict(key=key,cost=c,ref=ref,mask=code,groups=json.dumps(group),file=file,relative=a['relative'],cm=a['calmar']-r['calmar'],dd=a['dd']-r['dd']))
            print(code,c,a['relative'],flush=True)
    rowsave(f,'omit.csv',index);finish(f,dict(orders=False));print(verified(f))
if __name__=='__main__':run_drop(sys.argv[1])

