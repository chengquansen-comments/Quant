"""Shadow every MS270E call and independently run the equivalent reduced guard for the two normal scales."""
from .z8_mup_fit import *
from . import z8_mup_compat as fast,z8_muj_model as originalPermit
from contextlib import contextmanager
ident='Z8.MS271E@0.1.0'
compatC=home/'04-compatible'
@contextmanager
def compare():
    pt=originalPermit.permit;sig=floor.strength
    counts=[0,0]
    def strength(key,held,peak,pnl,sigma,eff,need,sold):
        v=sig(key,held,peak,pnl,sigma,eff,need,sold)
        y=fast.score(held,peak,pnl,np.diag(sigma),eff)
        assert key=='242F' and np.array_equal(y,v[:,-1])
        counts[0]+=1
        return v
    def permit(key,upper,held,guard,a,b,c,rise,prior):
        y,n,logs=pt(key,upper,held,guard,a,b,c,rise,prior)
        result,sale=fast.release(upper,held,guard,a,b,c,-prior)
        assert key=='246S' and np.array_equal(result,y)and np.array_equal(sale,-n)
        counts[1]+=1
        return y,n,logs
    with patch.object(originalPermit,'permit',permit),patch.object(floor,'strength',strength):
        yield counts
def replay(c,lev,sc='normal'):
    # Independent compact controller, with the original rate of incremental permission.
    ctx=SimpleNamespace();ledger=funds.stock.Inventory;close=ledger.close
    def capture(self,*args,**kwargs):
        result=close(self,*args,**kwargs)
        if len(self.data)==1:ctx.sale=None
        return result
    def permitted(want,held,protected,a,b,p,amp):
        assert amp==1.
        if ctx.sale is None:ctx.sale=np.zeros_like(want)
        final,ctx.sale=fast.release(want,held,protected,a,b,p,ctx.sale)
        return final,ctx.sale
    with patch.object(ledger,'close',capture),patch.object(slim,'sell',permitted):
        return sim(c,L2,lev,sc)
def worker(job):
    c,md=job
    x,m=replay(c,scale(c,G,md));b=book(c,G,md);mm=book(c,G,md,True)
    fields=['nav','cal','goal','book','core','order','turn','rows','rights','preProtect','third','prior','transfer','priority','releaseRisk']
    rows=[]
    for name in fields+list(mm):
        one0,two0=(x[name],b[name])if name in fields else (m[name],mm[name])
        rows.append(dict(cost=c,mode=md,field=name,max=np.max(abs(one0-two0)),n=one0.size,changed=np.count_nonzero(one0!=two0)))
        np.testing.assert_array_equal(one0,two0)
    j.checks.invariant(x)
    print('matched',c,md,flush=True)
    z.store(fp(compatC,c,'271E',md),**{name:x[name]for name in fields})
    return rows
def run():
    if sealed(compatC):return
    assert sealed(fitC)
    freeze(compatC,[parityC,fitC],dict(id=ident,kind='第二轮等价实现复核，未参与选优。合成测试显示连续卖出越过2.5点时271L与原规则可能不同。故另给出保留逐币上次卖出许可的精简实现。四条常规独立重放，其余在270E计算时逐次核对保护强度、目标和下一许可。只有逐值一致才可认定和母版同一经济策略，无新增参数。'))
    try:
        rng=np.random.default_rng(271);cnt=0
        for n in range(1,8):
            for _ in range(200):
                w=rng.uniform(0.,.3,n);held=rng.uniform(0.,.4,n);low=w*rng.random(n)
                a,b,p=rng.normal(size=(3,n));last=rng.choice([0.,.01,.025,.05],n)
                expected,oldstate,_=originalPermit.permit('246S',w,held,low,a,b,p,rng.random(n)>.5,-last)
                y,sold=fast.release(w,held,low,a,b,p,last)
                np.testing.assert_array_equal(y,expected);np.testing.assert_array_equal(sold,-oldstate);cnt+=1
        rows=sum(serial(worker,[(c,md)for c in costs for md in modes]),[])
        csvout(compatC,'proof',rows);end(compatC,synthetic=cnt,economicVersion=G)
    except Exception:fail(compatC);raise
if __name__=='__main__':run()
