"""Trace each incremental target in units at today's mark. No trade I/O."""
from .z8_jlk_core import *
from functools import lru_cache
fields=['fresh','backlog','cash','boost','other','profit','loss','flat','gap','kept','asked','denied','held','pnl','after','permission']
names5=['BTC','ETH','SOL','HYPE','SOXS','SOXL','SPY','third']
labels5='先按同向实仓扣减，前期已批准的未达数量按今日价格重估，独立列为遗留；其余从零新建单列。对续仓，按当前目标与上期三仓预留比例、增强倍率做先现金后增强的逆向拆分，剩余超过前一基础目标重估数量的部分按本腿浮盈、浮亏与持平拆分。其他为价格和仓龄恢复等余项。分解在本轮新增许可及最终压力审批前，代表目标缺口，不是成交或净收益。'
@lru_cache(None)
def sector5(c,k):
    return d.locally(industry.__wrapped__,V=D)(c,k)
def prepare5():
    t='        target=keep+share*(goal-keep);last=sum(abs(target))'
    sub='        target=gate.extra5(i,old,keep+share*(goal-keep),profits,symbols,cl,cap);last=sum(abs(target))'
    src=only(inspect.getsource(prep34),'    def native_bind():',f'    edit[{t!r}]={sub!r}\n    def native_bind():')
    ns=dict(prep34.__globals__);exec(compile(src,'<adding>','exec'),ns)
    return ns['prep34']
prep5x=prepare5()
def policy5(cr='two',se='guarded',age=True,vote=True,rule='none',rate=.50,mask='CV',h=12):
    return dict(cr=cr,se=se,age=age,vote=vote,rule=rule,rate=rate,mask=mask,h=h)
def cfg5(a):return change(netset[parent],vote=a['vote'],v=a['se'],age=a['h'],cr=a['cr'])
def classify(held,wanted,mark,pl,under,share,boost,prev):
    keep=np.where(held*wanted>0.,np.minimum(abs(held),abs(wanted)),0.)
    gap=abs(wanted)-keep
    if prev is None:prev=(mark,held,under,share,boost)
    px,old,prior,s0,b0=prev
    ratio=np.divide(mark,px,out=np.ones_like(mark),where=px>1e-12)
    backlog=np.minimum(gap,np.maximum(0.,np.where(wanted*old>0.,abs(old)*ratio,0.)-keep))
    rest=gap-backlog
    fresh=np.where(keep<1.e-10,rest,0.);rest=rest-fresh
    cash=np.minimum(rest,np.maximum(0.,abs(wanted)-abs(under)*s0*boost));rest=rest-cash
    still=np.maximum(0.,abs(wanted)-cash)
    amp=np.minimum(rest,np.maximum(0.,still-abs(under)*share*b0));rest=rest-amp
    commanded=np.maximum(0.,abs(under)-np.where(prior*under>0.,abs(prior)*ratio,0.))*share*boost
    active=np.minimum(rest,commanded);other=rest-active
    return np.array([fresh,backlog,cash,amp,other,active*(pl>1.e-12),active*(pl< -1.e-12),active*(abs(pl)<=1.e-12),gap,keep,wanted,gap*0,held,pl,wanted,gap*0+1.])
def permit(z,rule,rate):
    gap,keep=z[8:10];pl=z[13]
    add=np.maximum(0.,gap-z[0]-z[1])
    passive=z[2]+z[3]+z[4];bad=(pl<=1e-12)
    if rule=='none':blocked=gap*0
    elif rule=='loss':blocked=add*bad
    elif rule=='winner':blocked=add*(~bad)
    elif rule=='passive':blocked=passive
    elif rule=='transfer':blocked=z[2]+z[3]
    elif rule=='onlybad':blocked=z[6]+z[7]
    elif rule=='both':blocked=np.where(bad,add,passive)
    elif rule=='lean':blocked=passive*bad
    else:raise ValueError(rule)
    return np.minimum(gap,np.maximum(0.,blocked))*rate
def run5(c,a,s='normal',scale=None,off=()):
    p=cfg5(a);notes=[];records=[];getter=inspect.getsource
    active=lambda i:not any(l<=i<h for l,h in off)
    class Net(emergency()):
        prior5=None;prior3=None
        def extra5(self,i,old,target,profits,symbols,cl,cap):
            price=np.array([cl[j]for j in symbols]);pl=np.asarray(profits)
            fact=max(float(cap),1.e-12)
            z=classify(np.array(old),target,price,pl,target/fact,fact,np.ones_like(price),self.prior3)
            cut=permit(z,a['rule'],a['rate']) if active(i)and 'T'in a['mask'] else np.zeros_like(target)
            nxt=target-cut;z[11]=cut;z[14]=nxt
            self.prior3=(price,nxt,target/fact,fact,np.ones_like(price))
            self.row3=z.sum(1);self.row3[-1]=1.-sum(cut)/max(1.e-12,self.row3[8])
            return nxt
        def apply(self,i,raw,share,r,common,fv):
            proxy=self.carry5.copy()
            if i and not self.native:self.carry5[4:]=self.net
            request=common.copy()*share
            ratios=np.repeat([r['cratio'],r['vratio']],[4,3])
            mark=self.snap[1];pl=self.recent[4]/size
            underlying=raw/np.maximum(share*ratios,1e-12)
            z=classify(self.pos,request,mark,pl,underlying,share,ratios,self.prior5)
            cut=permit(z,a['rule'],a['rate']) if active(i)else np.zeros(7)
            if 'C'not in a['mask']:cut[:4]=0.
            if 'V'not in a['mask']:cut[4:]=0.
            common[:4]-=np.sign(common[:4])*cut[:4]/share
            if cut[4:].sum()>1.e-12:
                v=abs(request[4:])
                floor=max(np.divide(z[9,4:],v,out=np.zeros(3),where=v>1.e-10))
                q=min(1.,max(floor,1.-cut[4:].sum()/sum(v)))
                common[4:]*=q;fv*=q
            z[11]=np.maximum(0.,abs(request)-abs(common)*share)
            z[15]=1.-z[11]/np.maximum(z[8],1e-12)
            assert np.all(z[11]<=z[8]+1.e-9)
            result=super().apply(i,raw,share,r,common,fv)
            self.net=raw[4:]-(request[4:]-self.rec[-1][13:16])
            z[14]=common*share
            self.prior5=(mark.copy(),z[14].copy(),underlying,share,ratios)
            records.append(np.c_[z,self.row3])
            original=np.maximum(guard.stack(proxy[4:],self.prevgoal[4:]),guard.stack(self.pos[4:],self.prevgoal[4:]))
            notes.append(np.r_[proxy[4:],guard.stress(np.r_[self.rec[-1][6:10],original],self.owed),self.net])
            return result
        def remember(self,i,carry,row,common,eq):
            shadow=carry.copy()
            if not self.native:shadow[4:]=self.carry5[4:]*eq
            return super().remember(i,shadow,row,common,eq)
    def observe(fn):
        txt=getter(fn)
        if fn is ages:
            txt=only(txt,'        shadow=carry.copy()',"""        gate.snap=inv.data[i]
        gate.recent=inv.data[max(0,i-int(late))]
        shadow=carry.copy()""")
            if not a['age']:txt=only(txt,'cut=level*.125;','cut=np.zeros(2);')
        return txt
    sk=choices|{'JYP06':choices['JYP06']|dict(line=p[6])}
    with patch.object(inspect,'getsource',observe):
        y=d.locally(route3,industry=sector5,layer=d.locally(layer,prep34=prep5x,choices=sk),emergency=lambda:Net)(c,p,s,scale)
    y['conservative']=np.array(notes);q=y['requests']=np.array(records)
    np.testing.assert_allclose(q[:,:8].sum(1),q[:,8],atol=1.e-9)
    assert np.isfinite(q).all()
    if s!='native':
        np.testing.assert_allclose(y['decision'][1:,19:22],y['conservative'][:-1,4:7],atol=1e-9)
        np.testing.assert_allclose(y['goal'],q[:,14,:7],atol=1e-9)
        assert np.all(abs(y['conservative'][:,4:])+1.e-9>=abs(y['goal'][:,4:]))
        assert np.all(y['book'][:,4]/size+1e-9>=y['prior'])
    return y
def reconcile():
    lock(B5,'diagnose',{'JLS57-R':policy5()},dict(method=labels5,fields=fields,assets=names5,goal='先核对JLR96完整路径，按未成交、调拨和当期增量分类，统计事件分布。仅归因，不从损益选阈值。'),[D,D5,lab4.auditdir,T2])
    boot();rows=[]
    for c in cost:
        x=run5(c,policy5());y=ledger(c,parent)
        for n in ['book','cal','nav','decision','goal','limits','conservative']:np.testing.assert_allclose(x[n],y[n],atol=1.e-7,rtol=1.e-10)
        store(B5/f'{c}.npz',**x)
        for ph,l,h in spans:
            for sleeve,sl in [('C',slice(0,4)),('V',slice(4,7)),('T',slice(7,8))]:
                for j,f in enumerate(fields[:9]):
                    v=x['requests'][l:h,j,sl].sum(1)
                    rows.append(dict(cost=c,phase=ph,sleeve=sleeve,reason=f,notional=v.sum()*size,**count(v>1.e-9)))
    rowsave(B5,'support.csv',rows);finish(B5,dict(orders=False,forward=0));print(verified(B5))
if __name__=='__main__':
    try:reconcile()
    except Exception as e:record_failure(B5,e);raise

