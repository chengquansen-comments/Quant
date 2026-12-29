"""R10. Public daily inputs; no execution, no optimization."""
from .z8_r10_source import *
import numpy as np, math, csv
from datetime import date,timedelta,timezone,datetime
from .z6_k84_r3 import verify,freeze,finish,store,digest,read_json
from tools.market.jm8_v11 import write_frozen
from . import z8_jms_logic as jm
from tools.market import jm5,jm6,jm7,jm5_integrated as ig
from . import z8_jlv_coin as tech
from .z8_jms_logic import B,E,S,H
import duckdb as db
V=HOME/'z8-r10-semi_20261229'
OUT=HOME/'z8-r10-panel_20261229'
J=HOME/'z8-jms01-04_20261228/01-data'
C=ROOT/'data/local/data_center'
F=HOME/'z8-jx00_20261227'
DAY='2016-12-09'
END0='2021-10-06'
def stamp(d):return int(datetime.fromisoformat(d).replace(tzinfo=timezone.utc).timestamp())
def day(t):return datetime.fromtimestamp(t,timezone.utc).date().isoformat()
def read(p):return json.loads(p.read_bytes())
def save(name,o):
    write_frozen(OUT/name,o)
def rawfiles(path):
    return [f for f in sorted(path.glob('*.json')) if f.stem<'2021-11-01']
def bars(path,d0):
    ix={}
    for p in rawfiles(path):
        for r in read(p):
            t,lo,hi,op,cl,v=r
            assert t%3600==0 and 0<lo<=min(op,cl)<=max(op,cl)<=hi and v>=0
            if t in ix:assert r==ix[t]
            ix[t]=r
    table={}
    for t in range(stamp(d0)+72000,stamp('2021-10-07'),86400):
        a=[ix[j]for j in range(t-86400,t,3600)if j in ix]
        assert a and a[-1][0]==t-3600,(day(t),len(a))
        table[day(t)]=[a[0][3],a[-1][4],max(x[2]for x in a),min(x[1]for x in a),sum(x[5]for x in a),sum(x[5]*x[4]for x in a),len(a)]
    return table,ix
def one(b,e,m):
    tape=[[t,o,p,l,v,q] for t,(o,p,h,l,v,q,_)in b.items()if t<'2021']
    piv=ig.anchors.levels([(date.fromisoformat(t),*w)for t,*w in tape])[ig.sizing.QUANTILE]
    levels={str(t):v for t,v in piv.items()if v is not None and np.isfinite(v)}
    states,probe,_,_=jm.cycle(tape,levels)
    btc={t:p for t,_,p,*_ in tape}
    own={t:p for t,(_,p,*_)in e.items()if t<'2021'}
    et=[[t,p,h,l,v]for t,(_,p,h,l,v,*_)in e.items()if t<'2021']
    strength={t:own[t]/btc[t]for t in own}
    params={k:ig.three.shared.Leg(**v[E])for k,v in m['params'].items()}
    gears={p.days:jm.z.zscores(strength,p.days)for p in params.values()}
    sched={t:params.get(states[t])for t in own if t in states}
    caps,_=ig.three.reversal_dates(sched,jm5.left.reversal.features(et))
    z=jm5.bollinger.features(et,20)
    div=jm5.episodes.rsi_readings(et,jm5.left.THRESHOLDS[E].divergence)
    breaks=jm7.study.break_features(et)
    tr=jm5.decline.price_features(own,jm5.decline.EMA[E])
    lag=jm5.decline.RELATIVE[E][0]
    top=jm6.core.study
    feats={s:top.features({t:(o,p,v)for t,(o,p,h,l,v,*_)in a.items()if t<'2021'},210)for s,a in [(B,b),(E,e)]}
    feats[S]={}
    flag,_=top.warnings(list(btc),{210:feats},jm6.PARAMETERS)
    rows={};base={}
    for i,t in enumerate(own):
        if i<60 or t not in states:continue
        earlier=lambda j:day(stamp(t)-j*86400)
        v=earlier(lag)
        weak=t in tr and tr[t][0] and own[t]/own[v]/(btc[t]/btc[v])-1<=-jm5.RELATIVE[E]
        hot=z[t];near,ratio,cross,_=breaks[t]
        leg=dict(z=hot[0],price=own[t],expand=hot[2],div=t in div and div[t][1]['rsi'],weak=weak)
        leg['break']=near>=jm7.CUTS[E].near and ratio>=1.15 and cross
        state=states[t]
        if state in params:
            g=params[state]
            base[t]=min(jm.gear(gears[g.days].get(t,0.),g.days,g.slope),caps.get(t,1.))
        else:base[t]=.25 if probe[t]else 0.
        row=dict(state=state,spot=state=='spot_only'and base[t]>0,legs=[leg],warning=flag[t],
                 recovered=all(feats[s].get(t,[None,None,None,{20:False}])[3][20]for s in (B,E)),
                 logs=[[math.log(own[k])]for k in [t,earlier(10)]],btc10=math.log(btc[t]/btc[earlier(10)]))
        rows[t]=row
    result=tech.unified(rows,'same')
    values={}
    for t,r in result.items():
        state=states[t]
        w=r['parent'][0]if state=='normal'else 0. if state=='spot_only'and r['block']else base[t]
        values[t]=[state,float(w),int(r['block']),float(rows[t]['legs'][0]['z'])]
    return values

def opened():
    fs=[str(C/p) for p in read(C/'normalized/manifest.json')['files']['bars']]
    db.execute('SET threads=3')
    q=db.execute("""select symbol,open_time,open from read_parquet($fs) where source='binance'
    and market='spot' and interval='1d' and quality='PASS'and symbol in ('BTCUSDT','ETHUSDT','SOLUSDT')
    and open_time between 1609459200000 and 1633478400000 order by symbol,open_time""",{'fs':fs}).fetchall()
    a={(day(t//1000),s):float(o)for s,t,o in q}
    assert len(a)==len(q)
    return a
def panel():
    b,bx=bars(BTC,'2015-07-23');e,ex=bars(RAW/'ETH','2016-05-27')
    m=read(J/'raw.json')
    values=one(b,e,m)
    # Preserve all 2021 raw basket states and allow the same idle BTC recovery.
    risk=read(J/'risk.json');second={}
    for c in ('main','stress'):
        ref=m['ref'][c]
        src={d:ref[d]|{H:0.}for d in ref if '2021'<=d<=END0}
        states,_,_,bounce=jm.cycle(m['tape'],read(J/'floor.json'))
        assert all(states[t]==m['states'][t]for t in src)
        out,_=jm.defense(src,states,bounce,risk,{},None,None,dict(noMemory=True,noRelease=True,proRata=True))
        second[c]=out
    days=np.load(V/'main-cool.npz')['dates'].tolist()
    funds=[]
    for name in ['LLY','GLD','SLV','BNO']:
        z=read(RAW/(name+'.json'))['chart']['result'][0]
        v=z['indicators']['quote'][0];adjust=z['indicators']['adjclose'][0]['adjclose']
        funds.append({day(t):(float(adjust[i]),float(v['open'][i])*adjust[i]/v['close'][i])for i,t in enumerate(z['timestamp'])})
    market=sorted(funds[0])
    assert all(sorted(t)==market for t in funds)
    ds=[d for d in market if DAY<=d<=END0]
    assert [t for t in ds if t>='2017']==[t for t in days if t<=END0]
    px=np.array([[a[d][0]for a in funds]for d in market if d<=END0])
    op=np.array([[a[d][1]for a in funds]for d in ds])
    r=np.diff(np.log(px),axis=0)
    w=np.lib.stride_tricks.sliding_window_view(r,126,axis=0)[-len(ds):]
    score=(np.log(px[-len(ds):])-np.log(px[-len(ds)-126:-126]))/np.sqrt((w*w).sum(2)).clip(1e-12)
    start=ds.index('2017-01-03')
    prices=np.array([[0.,e[t][1],0.] if t<'2021'else [b[t][1],e[t][1],0.]for t in ds])
    # Same-venue SOL/ETH/BTC marks from the frozen BTC and ETH/SOL tapes at 20 UTC in 2021.
    px21={s:{t:p for t,p,*_ in m['daily'][s]} for s in (E,S)}
    px21[B]={t:p for t,_,p,*_ in m['tape']}
    spot=opened()
    times=[day(i)for i in range(stamp(DAY),stamp(END0)+1,86400)]
    quotes=[];targets={'main':[],'stress':[]}
    for i,t in enumerate(times):
        following=day(stamp(t)+86400)
        if t<'2021':
            close=[1.,e[t][1],1.]
            price=[1.,ex[stamp(following)][3],1.]
            for c in targets:targets[c].append([0.,values[t][1],0.,0.])
        else:
            close=[px21[s][t]for s in (B,E,S)]
            price=[spot[following,s] for s in (B,E,S)]if t<END0 else close
            for c in targets:targets[c].append([second[c][t][s]for s in (B,E,S,H)])
        quotes.append([*close,*price])
    quotes=np.array(quotes);j=times.index('2021-01-01')
    # Same asset only, no exchange-price jump at cutover. Zero holdings for new assets.
    link=e['2021-01-01'][1]/quotes[j,1]
    quotes[j:,[1,4]]*=link
    assert (quotes>0).all() and np.isfinite(quotes).all()
    save('signals.json',values)
    store(OUT/'market.npz',ds=ds,start=start,op=op,cl=px[-len(ds):],score=score,times=times,quotes=quotes,**targets)
    print(len(ds),start,ds[0],ds[-1],len(times))
    return dict(start=ds[0],end=ds[-1],common=len(ds),observations=len(times),ETHswitch=link,
               ETHshortHours=sum(t[6]<24 for d,t in e.items()if DAY<=d<'2021'),ETHminHours=min(t[6]for d,t in e.items()if DAY<=d<'2021'),
               BTCshortHours=sum(t[6]<24 for d,t in b.items()if DAY<=d<'2021'),cutMissing=0)
def main():
    OUT.mkdir(exist_ok=True)
    for n,_,h in read(RAW/'ETH.json'):assert digest(RAW/'ETH'/n)==h
    for t in read(RAW/'funds.json'):assert digest(RAW/(t['symbol']+'.json'))==t['sha']
    meta={p.name:verify(p)for p in [V,J,F]}
    freeze(OUT,dict(strategy_id='Z8.R10-data',strategy_version='0.1.0',variants=['Z8.R10-ETH@0.1.0'],baseline='Z8.JLC60-R@0.1.0',
        costs=['main','stress'],capital=75000,windows=[DAY,END0],parameters=dict(warmup='2016-05-27 ETH; 2015-07-23 BTC',mode='same',annual=252),
        data_visibility=dict(parents=meta,ETH=digest(RAW/'ETH.json'),funds=digest(RAW/'funds.json'),BTC={p.name:digest(p)for p in rawfiles(BTC)},data_catalog=digest(C/'normalized/manifest.json'),script=digest(Path(__file__))),
        execution='仅构造日级信号。纽约共同收盘与 UTC20 两者完成。下个北京时间08开盘为现货成交代理，第三仓用次美股开盘。行情仅聚合日线和结算。',
        scoring='2021前 ETH 原腿不平分缺席资产额度，BTC 只作市场状态，空闲 BTC 和轮换不入仓。2021起恢复原始币篮子，早期按原保护比例分配。无实盘。'))
    stats=panel()
    finish(OUT,stats);print(verify(OUT))
if __name__=='__main__':main()
