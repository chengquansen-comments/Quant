"""MS48. Comparable execution states and a no-credit-for-exits fill-order replay."""
from .z8_msu_run_r2 import *
from . import z8_wx06_water as quote
from unittest.mock import patch
broken=E
E=H/'03-fill-r1'
@lru_cache(72)
def get(c,k):
    if k in refs:return prior.get(c,k)
    return eng.load(P/f'{c}-{k}.npz')
def lower(k,ph='full'):return min(z.metric(get(c,k),*spans[ph])['calmar']for c in COST)
def targets():return list(dict.fromkeys(['44','45',max(centers,key=lower)]))
def selected(s):
    if s=='normal':return ['D','29',*targets()]
    if s=='stuck':return ['D','29',*centers,'44a','44b']
    return targets()
def data(k,c,s):
    if k in refs:return raw(k,c,s)
    if s=='normal':return eng.load(P/f'late-{c}-{k}.npz')
    return eng.load(E/f'{s}-{c}-{k}.npz')
def proof(c,k,s):
    tape=[]
    fn=quote.flowdetail
    def tap(y):
        out=fn(y)
        source=y.source
        b=source['bounds'];details=source['requests']
        i0=np.array([r[0]for r in b])
        np.testing.assert_array_equal(i0,np.arange(1300))
        px=np.stack([r[9][:4] for r in b])
        req=np.stack([r[8][:4]for r in b])
        held=np.stack([r[10][:4]*r[4]/S for r in b])
        plus=np.zeros_like(req);minus=np.zeros_like(req)
        first=np.full(len(b),np.inf);exit0=first.copy()
        lastExit=np.full(len(b),-np.inf);addend=np.zeros_like(req)
        e=[t[3]for t in quote.du.market[2]]
        for oid,j0,stamp,price,qty in source['fills']:
            if j0>=4:continue
            i=details[oid][0]
            if qty>0:
                plus[i,j0]+=qty
                if stamp<e[i]:addend[i,j0]+=qty
                first[i]=min(first[i],stamp)
            else:
                minus[i,j0]-=qty
                exit0[i]=min(exit0[i],stamp)
                lastExit[i]=max(lastExit[i],stamp)
        assert np.all(plus<=np.maximum(0.,req)+1.e-6)
        assert np.all(minus<=np.maximum(0.,-req)+1.e-6)
        bought=plus*px/S;sold=minus*px/S
        sell=np.maximum(0.,-req)*px/S
        old=(sell-sold).sum(1)
        swap=(sell.sum(1)>1.e-9)&(bought.sum(1)>1.e-9)
        firstBuy=swap&(first<exit0)
        real=swap&((old>1.e-9)|(first<lastExit))
        tie=swap&(first==lastExit)
        tape.append((held,bought,sold,sell,firstBuy,real,tie,addend*px/S,np.maximum(req,0)*px/S))
        return out
    with patch.object(quote,'flowdetail',tap):
        x,f,b=late(c,k if k in spec else '41',scene=s,route=[Policy(water=True)]*1300 if k=='29' else None)
    if k in refs or s=='normal':
        ref=data(k,c,s)
        assert set(ref)-set(x)<=set(['actual','reference'])
        for col in x:np.testing.assert_array_equal(ref[col],x[col],err_msg=col)
    extra={}
    if s!='native':
        assert len(tape)==2
        held,buy,sold,req,first,real,tie,near,approved=tape[-1]
        assert b.shape==(1300,16)
        np.testing.assert_allclose(held,b[:,8:12],atol=1.e-9)
        mark=b[:,8:15]
        def pressure(inc):
            v=mark.copy();v[:,:4]+=inc
            return calc(v,b[:,15])
        full0=pressure(approved);all0=pressure(buy)
        assert np.all(all0<=full0+1.e-8) and np.all(full0<=b[:,4]+1.e-8)
        extra['arrival']=np.c_[first,real,tie,buy.sum(1),req.sum(1),sold.sum(1),full0,all0,pressure(near),pressure(buy-sold)]
    h.store(E/f'{s}-{c}-{k}.npz',**x,shared=f,sent=b,**extra)
def worker48(c):
    for s in ['stuck','normal','single','half','half3','exOil','native']:
        for k in selected(s):
            proof(c,k,s);print(c,s,k,time.strftime('%H:%M:%S'),flush=True)
def run48():
    valid(P)
    lock(E,'48-execution',[P,prior.P,prior.E],dict(repair='旧MS29压力包有额外的回收观察数组。仅分开列出这两项附表，账本所有原字段仍逐一核对。',failure=digest(broken/'failed_run.json'),picks=targets(),runs={s:selected(s)for s in scenes},
      note='各账本各自保持原成交与库存，阻塞时同笔切换允许新买，旧减单停滞。另逐笔对同一申报的真实模拟成交按先买后卖重排，仅计压力，按申报标记、固定规模、各腿旧新与第三仓逐腿未平义务；实际先买、同分钟无法排序分列。原生重开只比较收益与回撤。D与29逐数组核验。R与JLR96沿用已冻审批上界。邻档44a/b只看阻塞敏感性。'),names)
    with ProcessPoolExecutor(2)as pool:list(pool.map(worker48,COST))
    done(E,full=targets())
if __name__=='__main__':
    try:run48()
    except Exception as e:fail(E,e);raise
