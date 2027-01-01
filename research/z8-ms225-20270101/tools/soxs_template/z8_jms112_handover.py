"""Separate research revision. If BNO remains held, keep its own marks and costs until fully flat."""
from . import z8_jms112_search as original
from .z8_jms112_search import *
from contextlib import contextmanager
initialP=P
P=root/'02b-complete'
G=root/'02a-handoff'
CARRY=[]
v='proxy-flat@1.0.1'
original_seal=seal
def seal(p,stage,parents,note,script):
    a.a.m.d.locally(original_seal,ids={k:n.replace('@1.0.0','@1.0.1')for k,n in ids.items()})(p,stage,parents,dict(note,engine=v,source0=digest(Path(__file__))),script)
writestage=a.a.m.d.locally(writestage,seal=seal)
@contextmanager
def ledger(cost0,code,sc,alpha):
    layer=a.z.engine9.Layer
    price0,act=layer.panel,layer.execute
    def price(self,d):
        self.prior_prices=(np.asarray(d.cl['BNO']).copy(),np.asarray(d.op['BNO']).copy())
        return price0(self,d)
    def execute(self,i,eq,d,q,units,cl,op,sold,buys):
        result=act(self,i,eq,d,q,units,cl,op,sold,buys)
        if i+1==self.start and self.method!='ETF' and abs(units['BNO'])>1.e-10:
            # The ETF is carried on the original ledger. No new BZ instrument or released collateral.
            closing,opening=self.prior_prices
            px=closing[i+1];assert np.isfinite(px) and px>0
            d.cl['BNO'][i+1]=px
            if i+2<len(opening):
                assert np.isfinite(opening[i+2])and opening[i+2]>0.
                d.op['BNO'][i+2]=opening[i+2]
            CARRY.append(dict(cost=cost0,key=code,scene=sc,scale=alpha,decision=self.dates[i],settle=self.dates[i+1],old=q.get('BNO',0.),units=units['BNO'],close=px))
            self.start+=1
        return result
    with patch.object(layer,'panel',price),patch.object(layer,'execute',execute):
        yield
def replay(c,w,scale=1.075,sc='normal',minute=False):
    with ledger(c,'input',sc,scale):return original.replay(c,w,scale,sc,minute)
caches=a.a.m.d.locally(original.caches,replay=replay)
fresh=a.a.m.d.locally(original.measure,replay=replay,caches=caches)
def measure(job):
    p,c,k=job
    ref=initialP/f'{c}-{k}.json'
    dest=p/ref.name
    CARRY.clear()
    # A completed initial path cannot carry an ETF past the activation because its explicit assertion passed.
    if dest.exists():return original.measure(job)
    if p==P and ref.exists():
        rec=read(ref)
        for f,h in rec['files'].items():
            assert digest(initialP/f)==h
            atomic_write(p/f,(initialP/f).read_bytes())
        save(p,ref.name,dict(rec,source='sealed-parent',source_hash=digest(ref),handover=[]))
        return rec['stats']
    out=fresh(job)
    save(p,ref.name,dict(read(dest),source='reconstructed',handover=list(CARRY)))
    return out
def seal0():
    if (G/'results.json').exists():return check(G)
    check(I)
    seal(G,'bridge',[I,M],dict(
        old=digest(initialP/'protocol.json'),cause='首次搜索Q006等在校准倍率下，BNO切换日旧仓非零，触发原程序检查，不能减掉该批或以零库存替代。保留旧过程，先核对未触发路径完全一致。',
        action='只对仍有旧BNO库存的时点继续沿原ETF开收盘价格、融资与审批，母版按原规则退出，清零后才用下一共同窗口的BZ撮合和资金费。准入和月选不因库存改变，不按资产名称更改其他许可，无日历择优。无旧仓路径保持原按位等价，直接复用。后续报告分列重放路径，不能按不同来源混算为独立事件。',
        code=digest(Path(original.__file__)),source=digest(Path(a.z.engine9.__file__))),__file__)
    records=[]
    for c in costs:
        CARRY.clear()
        k='Q001';x,_=replay(c,bank(c)[k])
        ref=load(pf(initialP,c,k))
        for tag in ref:np.testing.assert_array_equal(x[tag],ref[tag],err_msg=tag)
        assert not CARRY
        records.append(dict(cost=c,key=k,fields=len(ref),maximum=0.))
    csvout(G,'proof',records);done(G,id=v)
def init():
    seal0()
    writestage(P,'complete',[D,I,G,M],dict(previous=digest(initialP/'protocol.json'),frozen='复用逐列核验的已完成路径，仅补断点，排名、时钟、倍率和全部试验方案保持。原算法在交易场所交接时必须空仓，此次剥离旧仓到零，再接新场所。'),__file__)
def execute():
    if (P/'results.json').exists():return check(P)
    init()
    assert (initialP/'failed_run.json').exists()
    save(P,'inherited.json',dict(failed=digest(initialP/'failed_run.json'),sig=digest(initialP/'protocol.json')))
    same=read(I/'aliases.json')
    todo=[(P,c,k)for k in fixed for c in costs]
    results={};rounds=[];sequence=[];inputs=[];events=[]
    with ProcessPoolExecutor(int(os.environ.get('JMS112_WORKERS',4)))as pool:
        for row in pool.map(measure,todo):
            k=row['key'];c=row['cost']
            rec=read(P/f'{c}-{k}.json')
            results[c,k]=dict(row,alias=k);inputs.append(dict(key=k,cost=c,source=rec['source'],amount=len(rec['handover'])))
            events.extend([dict(q,key=k)for q in rec['handover']])
            if c==costs[-1]:
                sequence.append(k)
                w=max(sequence,key=lambda name:rank(results,name))
                rounds.append(dict(loop=len(sequence),label=k,alias=k,leader=w,eqLow=rank(results,k)[1],leaderLow=rank(results,w)[1],both=rank(results,k)[2],raw=rank(results,k)[3]))
    assert len(results)==200 and len(rounds)==100
    for n,data0 in [('loops',rounds),('fit',list(results.values())),('paths',inputs),('handover',events)]:csvout(P,n,data0)
    done(P,winner=w,rank=rank(results,w),paths=200,loops=100)
def repair():
    init()
    for k in ['Q006','Q008']:
        for c in costs:
            r=measure((P,c,k))
            print(c,k,'bridges',len(read(P/f'{c}-{k}.json')['handover']),r['cm'],flush=True)
if __name__=='__main__':
    if 'prepare' in sys.argv:repair()
    else:
        try:execute()
        except Exception:fail(P);raise
