"""CW08. Causal remaining inventory, unit cost, retained profit peaks and dual risk."""
from .z8_cw05_space import *
from . import z8_cw05_risk as src5,z8_cw05_space as src6,z8_cw05_run as prior7,z8_cw05_controls as old7
from functools import lru_cache
home=R/'z8-cw08-10_20261227'
I=home/'01-stock';B0=home/'02-space';P=home/'03-replay';U=home/'05-water'
failed=I;I=home/'01-stock-r2'
tokens=['BTC','ETH','SOL','HYPE','SOXS','SOXL','SPY']
shock=np.array([.15]*6+[.05])
@lru_cache(None)
def inject8(amt,fixed):
    eng=d.simulator30
    src=inspect.getsource(eng.simulator);needle='    env=dict(vars(du.settled)'
    assert src.count(needle)==1
    taps="""    change('    cash=SEED-qty@price','''    cash=SEED-qty@price
    watcher.initial(qty,price)''')
    change('                journal.append([oid,j,stamp,float(fill),float(amount)])','''                journal.append([oid,j,stamp,float(fill),float(amount)])
                watcher.change(j,qty[j],fill)''')
    change('        mark=a[e-1,:,3]', '''        mark=a[e-1,:,3]
        watcher.close(qty,mark,np.maximum(0.,outstanding[:4])*mark[:4] if submit+1440>e else np.zeros(4))''')
    change('        part=np.array([sum(pieces[:4]),sum(pieces[4:])+credit,credit3])','''        part=np.array([sum(pieces[:4]),sum(pieces[4:])+credit,credit3])
        watcher.pnls.append(part[:2]/total)''')
"""
    ctx=dict(vars(eng));exec(src.replace(needle,taps+needle),ctx);return ctx['simulator'](amt,fixed)
class Inventory:
    def __init__(self,raw,start,hybrid):
        self.raw=raw;self.start=start;self.hybrid=hybrid
        self.q=np.zeros(7);self.basis=np.zeros(7);self.born=np.zeros(7);self.high=np.zeros(7);self.last=np.zeros(7)
        self.data=[];self.pnls=[]
    def initial(self,qty,price):
        self.q[:]=qty;self.basis[:]=np.where(qty!=0,price,0.)
        self.close(qty,price,np.zeros(4))
    def change(self,j,new,px):
        old=self.q[j]
        assert old*new>=-1e-10
        t=len(self.data)-1
        if abs(new)<1e-12:
            self.basis[j]=self.born[j]=self.high[j]=0.;self.last[j]=t
        elif abs(new)>abs(old):
            ratio=abs(old/new)
            self.born[j]=ratio*self.born[j]+(1.-ratio)*t
            self.basis[j]=ratio*self.basis[j]+(1.-ratio)*px
            if old==0:self.last[j]=t
        else:self.high[j]*=abs(new/old)
        self.q[j]=new
    def close(self,qty,mark,pending):
        i=len(self.data)
        px=mark.copy()
        if self.hybrid:px[4:]=self.raw[self.start+i,:3]
        pnl=self.q*(px-self.basis)
        new=pnl>self.high+1e-10
        self.last[new]=i;self.high=np.maximum(self.high,pnl)
        age=np.where(self.q!=0,i-self.born,0.)
        self.data.append(np.stack([self.q.copy(),px,self.basis.copy(),age,pnl,self.high.copy(),np.where(self.high>0,i-self.last,0.),np.r_[pending,[0.,0.,0.]]]))
    def rebalance(self,i,after,total):
        if self.hybrid:
            for j in range(4,7):
                p=self.raw[self.start+i,j-4];self.change(j,after[j]*total/p,p)
def state8(s,total):
    held=np.abs(s[0]*s[1])/total
    press=held*shock
    def two(a):return np.array([a[:4].sum(),a[4:].sum()])
    loss=two(press);age=two(press*s[3])/np.maximum(1.e-10,loss)
    hi=two(s[5])/total;give=two(s[5]-s[4])/total
    # Keep losses of never-profitable legs separate from loss of former unrealized gains.
    drop=two(np.where(s[5]>0,s[5]-np.maximum(s[4],0.),0.))/total
    return np.stack([loss,age,hi,drop,drop/np.maximum(hi,1.e-12),give,two(s[4])/total,two(press*s[6])/np.maximum(loss,1e-12)])
def down(pnl,h=5):
    if len(pnl)<21+h:return np.zeros((4,2))
    y=np.asarray(pnl[-(21+h):]);r=y[-h:]
    short=np.sqrt((np.minimum(r,0)**2).mean(0))
    long=np.sqrt((np.minimum(y[:-h],0)**2).mean(0))
    return np.stack([r.sum(0),short,long,(r.sum(0)<0)&(short>long)])
@lru_cache(None)
def tape8(c):return risk0(c)
def replay_base(c,policy,case='normal',scale=1.,amount=size,native=None,fixV=1.,retain=False):
    x=tape8(c);start=0 if native is None else funds.core.ds.index(native[1][0])
    watch=Inventory(x['raw'],start,native is None);trace=[];records=[]
    def sim(amt,fixed):return d.locally(inject8(amt,fixed),watcher=watch)
    model=SimpleNamespace(**(vars(d.simulator30)|dict(simulator=sim)))
    def adjust(i,t,at,total,carry,reserve,common,mult):
        assert len(watch.data)==i+1 and len(watch.pnls)==i
        share=1-reserve/total;target=common.copy()*share;target[4:]*=mult
        snap=watch.data[i];qty=snap[0];held=qty*snap[1]/total
        oldRisk=risk(held);request=risk(target)
        eligible=np.minimum(abs(held),abs(target))
        retained=np.array([eligible[:4]@shock[:4],eligible[4:]@shock[4:]])
        cut,info=policy(i,t,at,target,held,eligible,watch,total)
        assert np.all((cut>=-1.e-12)&(cut<=1.+1.e-12))
        delta=eligible[:4]*cut[0];fv=1.-cut[1]*retained[1]/max(1e-12,request[1])
        if cut[0]>0:common[:4]-=delta/share
        common[:4]*=scale
        after=np.r_[common[:4]*share,target[4:]*fv*fixV]
        actual=risk(after)
        if scale==1. and fixV==1.:
            assert np.max(abs(request-actual-cut*retained))<1e-9
        pre=np.maximum(abs(held)+snap[7]/total,abs(after))
        peak=pre@shock+.05*(1-share)
        trace.append(np.r_[t,request-actual,retained,request,oldRisk,actual,peak,delta,after[4:],cut,held[4:],info])
        if retain:records.append(target)
        watch.rebalance(i,after,total)
        return mult*fv*fixV
    def binder():
        code=d.prior44.bind_engine();token='            r=mult[at];fv='
        assert code.count(token)==1
        return code.replace(token,'            r=budget_stock(i,src,at,total,carry,reserve,common,mult[at]);fv=')
    env=SimpleNamespace(**(vars(d.guard24)|dict(budget_stock=adjust)))
    fn=d.locally(d.engine,prior44=SimpleNamespace(bind_engine=binder),guard24=env,simulator30=model)
    y=fn(c,j1,case,native=native,amount=amount)
    if native is not None:return y
    a=d.locally(observe,size=amount)(y,c);sales,peak,buys=quote.flowdetail(y)
    a.update(sales=sales,peak=peak,coin=y.source['coinp'],shift=np.stack(trace))
    np.testing.assert_allclose(watch.pnls,a['book'][:,1:3]/amount,atol=1.e-9)
    np.testing.assert_allclose(abs(a['shift'][:,16:19]).sum(1),a['book'][:,7]/amount,atol=1e-8)
    if retain:a.update(inventory=np.stack(watch.data),target=np.stack(records))
    return a
def run():
    if not (failed/'failed_run.json').exists():freeze.__globals__['writer'].write_frozen(failed/'failed_run.json',dict(strategy_id='Z8.CW08',protocol_sha256=digest(failed/'protocol.json'),error='核验未将金额除以执行规模。首日V7参照以目标占位，R2只从次日核对V7并单验初始零库存。'))
    seal(I,'CW08-R2',[src5.I,src6.B0,old7.P,space.W,H],'用每一笔已结算数量重建存量仓位。仓龄、浮盈和回吐看仍未出售部分；新增与已释放风险都不重复计入。分析前冻结观察窗口。',dict(versions=['Z8.CW08-age@1.0.0','Z8.CW09-floating@1.0.0','Z8.CW10-synchrony@1.0.0'],clock='共同收盘已成交状态，初始库存左截断按0计，下一收盘见到的新成交仓龄1期。V7长窗按实际三工具目标在收盘以拆股一致价建仓，下一期收盘盯市，原生用合约模拟成交。',age='同工具加仓按数量加权持有期，净减量按比例移除，工具换仓重新起算。按当前压力名义加权到核心。浮盈按持有单位成本盯市，空SOXS反号。减仓同比缩小浮盈峰值，未曾盈利部分不记为利润回吐。',trigger='压力为加密15%，SOXS/SOXL各15%，SPY5%。近3/5/10期累计净贡献负且下行均方根高于此前不重叠21期；两仓同是为同步恶化。年龄观察3/5/10/21/42期，浮盈峰值门槛0.10/0.25/0.50倍当前压力，回吐比例1/3、1/2、2/3。',code=digest(Path(d.simulator30.__file__))),__file__)
    d.boot(d.state());rows=[];counts=[]
    for c in cost:
        x=replay_base(c,lambda *a:(np.zeros(2),[0.]),retain=True)
        b=old7.read(c,'J');t=tape8(c);a=x['inventory'];n=1300
        for name in ['nav','cal','book','flow','order','held','inv']:np.testing.assert_allclose(x[name],b[name],atol=1.e-7,rtol=1.e-10)
        np.testing.assert_allclose(x['target'],t['target'],atol=1e-9)
        np.testing.assert_allclose(a[1:-1,0]*a[1:-1,1]/size,t['old0'][1:],atol=1e-10)
        assert not a[0,0,4:].any()
        np.testing.assert_allclose(a[0,0,:4]*a[0,1,:4]/size,t['old0'][0,:4],atol=1e-10)
        ref=base(c)['snap'];np.testing.assert_allclose(a[:,0,:4],ref[:,0],atol=1.e-7)
        np.testing.assert_allclose(a[:,2,:4],ref[:,2],atol=1.e-7)
        metrics=np.stack([state8(v,size)for v in a[:-1]])
        keep=x['shift'][:,3:5]
        modes={};pnls=x['book'][:,1:3]/size
        for h in [3,5,10]:modes['d'+str(h)]=np.stack([down(pnls[:i],h)for i in range(n)])
        for i in range(n):
            for j,k in enumerate(['C','V']):
                f=metrics[i,:,j];q=modes['d5'][i,:,j]
                rows.append(dict(cost=c,day=t['dates'][i],i=i,leg=k,heldRisk=f[0],keep=keep[i,j],age=f[1],peak=f[2],give=f[3],fraction=f[4],float=f[6],peakAge=f[7],ret5=q[0],down5=q[1],prev21=q[2],weak=q[3]))
        for j,k in enumerate(['C','V']):
            m=metrics[:,:,j];ok=keep[:,j]>1.e-9
            def count(name,y):
                for side in [True,False]:
                    mask=ok&(y==side)
                    counts.append(dict(cost=c,core=k,key=name,yes=int(side),n=sum(mask),episodes=sum(mask&~np.r_[False,mask[:-1]]),blocks=sum(mask[l:h].any()for l,h in old.blocks),years=len(set(t['dates'][:-1][mask].astype('datetime64[Y]')))))
            for h in [3,5,10,21,42]:count('age'+str(h),m[:,1]>=h)
            for u in [.1,.25,.5]:
                for g in [1/3,.5,2/3]:count('give'+str(u)+'-'+str(round(g,3)),(m[:,2]>=m[:,0]*u)&(m[:,4]>=g))
            for h in [3,5,10]:count('sync'+str(h),modes['d'+str(h)][:,3].all(1)&(keep>1e-9).all(1))
        store(I/f'{c}.npz',inventory=a,features=metrics,keep=keep,**modes)
    rowsave(I,'daily.csv',rows);rowsave(I,'counts.csv',counts)
    finish(I,dict(orders=False,forward=0));print(verify(I))
if __name__=='__main__':run()
