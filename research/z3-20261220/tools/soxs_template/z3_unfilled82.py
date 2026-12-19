"""Z3.82 support and frozen reference orders. Reads only verified research artefacts."""
from . import z3_size80 as base
from .z3_size80 import (engine,ROOT,RUN as SOURCE,BASE,COST,read_json,digest,x,z,f,np,
    gate,g,off,jm,canonical,atomic_write,catalog_lock,Path,json)
import os,pickle,hashlib
from collections import Counter
R=ROOT/'z3-unfilled-82_20261220'
OFFICIAL='Z3.73-20@0.1.0'
LABEL='Z3.82-075-fixed@0.1.0'
SIZE=75000
SYMS=('BTC','ETH','SOL','HYPE')
BUCKETS=tuple(s+'-'+side for s in SYMS for side in ('add','cut'))
def bucket(j,cut):return BUCKETS[2*j+int(cut)]
def cachedir():
    locations=[base.CACHE,Path.home()/'AppData/Local/Temp'/base.CACHE.name]
    if 'Z380_CACHE' in os.environ:locations.insert(0,Path(os.environ['Z380_CACHE']))
    return next(p for p in locations if (p/'fund.npy').is_file())
def sha(path):
    with open(path,'rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def verify():
    r=read_json(off.ACTIVE)
    assert r['strategy']==OFFICIAL and digest(off.REG/r['record'])==r['sha256'] and not r['orders_enabled']
    src=read_json(SOURCE/'protocol.json')
    assert digest(Path(base.__file__))==src['data_visibility']['code']
    for path,h in src['data_visibility']['inputs'].items():assert sha(x.Z1.REPO/path)==h,path
    for k,h in src['data_visibility']['cache'].items():assert sha(cachedir()/k)==h,k
    return z.pool.shared.old.verified(SOURCE)
def setup():
    cache=cachedir()
    raw=read_json(SOURCE/'plans.json')
    dates=raw['dates']
    plans={c:tuple(map(np.asarray,t['20'])) for c,t in raw['plans'].items()}
    a,rates=(np.load(cache/file,mmap_mode='r') for file in ('price.npy','fund.npy'))
    assert sha(cache/'params.pkl')==read_json(SOURCE/'sources.json')['cache']['params.pkl']
    with open(cache/'params.pkl','rb') as fp:data=(a,rates,*pickle.load(fp))
    assert len(dates)==len(data[2])+1
    return dates,plans,data
def support():
    R.mkdir(exist_ok=True)
    ref=verify()
    dates,plans,market=setup()
    proto=dict(strategy_id='z3-unfilled-82',strategy_version='0.1.0',variants=[LABEL],baseline=OFFICIAL,
        capital=SIZE,costs=x.Z1.FEES,windows=[dates[0],base.HYPE,dates[-1]],parameters=dict(budget=.2,buckets=BUCKETS,events=read_json(SOURCE/'protocol.json')['parameters']['events']),
        execution='复用Z3.81，日级目标，北京08首挂、纽约开盘余量按原信号偏离0.5%被动重挂；周末不续，每笔最迟次日08或样本终点。分钟仅模拟成交。保持库存，纽约共同收盘后仅重置现金至7.5万净值。',
        scoring='按币种及加减方向拆分到期余量。机会成本为假设未成交部分在首挂时按首分钟开盘价取得，相对到期分钟收盘价的有符号盈亏，计交易费用及期间资金费，最后截尾单独标记。纯事后归因，非可成交收益。保留正负贡献、非零事件与跨年分布。',
        data_visibility=dict(parent=ref,source_code=digest(Path(__file__)),active=digest(off.ACTIVE)))
    with catalog_lock(R):
        if not (R/'protocol.json').exists():jm.write_frozen(R/'protocol.json',proto)
        assert read_json(R/'protocol.json')==json.loads(json.dumps(proto))
        prior=read_json(SOURCE/'ledger.json')['paths'][base.name('fixed',SIZE,20)]
        idx={day:i for i,day in enumerate(dates)}
        a,funds,terms,ticks,lot,*_=market
        result={};rows={}
        for c in COST:
            st,t=base.compile_engine()(market,dates,*plans[c],x.Z1.FEES[c],OFFICIAL,seed=SIZE,fixed=True,full=True)
            for n in ['nav','gross','calendar']:np.testing.assert_array_equal(t[n],prior[c][n])
            out=rows[c]=[]
            for oid,r in enumerate(t['orders']):
                day,kind,j,cut,q,anchor,filled,actual,left,quotes=r
                i=idx[day];start=terms[i][1];stop=min(len(a),start+1440)
                assert kind=='common' and j<4 and cut==(q<0) and quotes[0][0]==start
                if left<1e-7*lot[j]:left=0.
                assert abs(abs(q)-filled-left)<1e-7
                entry=a[start,j,0];mark=a[stop-1,j,3]
                flow=funds[start:stop,j].sum()
                cost=left*(np.sign(q)*(mark-entry-flow)-entry*x.Z1.FEES[c])
                out.append(dict(id=oid,i=i,day=day,bucket=bucket(j,cut),qty=q,anchor=anchor,filled=filled,actual=actual,left=left,quotes=quotes,
                    minutes=stop-start,entry=float(entry),mark=float(mark),fund=float(flow),cost=float(cost)))
            tab=result[c]={}
            for b in BUCKETS:
                sample=[q for q in out if q['bucket']==b]
                miss=[q for q in sample if q['left']>0]
                events=[q['i'] for q in miss]
                groups=[dates[i] for j,i in enumerate(events) if j==0 or i-events[j-1]>5]
                tab[b]=dict(requests=len(sample),full=len(sample)-len(miss),missed=len(miss),partial=sum(q['filled']>0 for q in miss),episodes=groups,
                    years=dict(Counter(q['day'][:4] for q in miss)),opposite=dict(Counter(q['day'][:4] for q in sample if q['left']==0)))
                print(c,b,len(sample),len(miss),len(groups),tab[b]['years'],flush=True)
        atomic_write(R/'requests.json',canonical(rows))
        atomic_write(R/'support.json',canonical(result))
if __name__=='__main__':support()
