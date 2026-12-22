"""L1 five-minute historical shadow analysis. Read-only, no order interface."""
from . import lead_zh_study as src, lead_zh_follow as pre, lead_zh_l1_inputs as inp
from .lead_zh_study import np, json, Path, N, START, sha, freeze, clock
from collections import Counter
from datetime import datetime, timezone
import csv, io
from zipfile import ZipFile
from statistics import mean, median

RUN=src.ROOT/'l1'
VERSION='0.1.0'
def load(path):
    return json.loads(path.read_bytes())


def align(early=False):
    """Map OI observations by actual UTC timestamp; label candles at completion."""
    start=START-N*60000 if early else START
    end=N if early else N+360
    hashes={}
    arrays=[]
    for symbol in inp.LEAD+inp.OTHERS:
        oi=symbol in inp.LEAD
        z=np.full(end//5+1,np.nan)
        def accept(t,value):
            at=t-start
            assert at%300000==0
            i=at//300000
            if 0<=i<len(z):
                assert np.isnan(z[i]) and value>0,(symbol,i,value)
                z[i]=value
        pattern='USDT-metrics-*.zip' if oi else 'USDT-5m-*.zip'
        for fname in sorted(inp.CACHE.glob(symbol+pattern)):
            hashes[fname.name]=sha(fname)
            with ZipFile(fname) as archive:
                for row in csv.reader(io.TextIOWrapper(archive.open(archive.namelist()[0]))):
                    if row[0] in ('create_time','open_time'):
                        continue
                    if oi:
                        assert row[1]==symbol+'USDT'
                        ts=datetime.fromisoformat(row[0]).replace(tzinfo=timezone.utc)
                        accept(int(ts.timestamp()*1000),float(row[2]))
                    else:
                        accept(int(row[0])+300000,float(row[4]))
        tail=inp.CACHE/(symbol+'-tail.json')
        if early or (not tail.exists() and symbol in ('LTC','TRX')):
            arrays.append(z)
            continue
        hashes[tail.name]=sha(tail)
        for tick in load(tail):
            if oi:
                assert tick['symbol']==symbol+'USDT'
                accept(int(tick['timestamp']),float(tick['sumOpenInterest']))
            else:
                accept(int(tick[0])+300000,float(tick[4]))
        arrays.append(z)
    data=np.stack(arrays,axis=1)
    assert np.isfinite(data[:-1,:2]).all() and np.isfinite(data[:None if early else (inp.CUT-START)//300000+1,2:]).all()
    return data,hashes


def inputs():
    x,meta=src.data()
    assert meta==load(src.RUN/'protocol.json')['source_sha256']
    assert sha(src.RUN/'events.json')==load(src.RUN/'results.json')['artifacts_sha256']['events.json']
    assert sha(src.RUN/'follow_events.json')==load(src.RUN/'follow_results.json')['events_sha256']
    aux,hashes=align()
    prices=src.values(x)[0]
    starts=pre.events(x,prices,[5,.01,.005,5])
    orig=load(src.RUN/'follow_events.json')['wait40']
    assert [clock(i) for i in starts]==[v['signal'] for v in orig]
    return x,prices,starts,aux,hashes


def features(x,p,aux,t,i,offset=0):
    assert i>=t+5 and t%5==i%5==0
    # Use only fully closed intervals. OI requires a full extra interval.
    b=i//5
    oi=aux[b-1,:2]/aux[b-2,:2]-1
    change=aux[b,2:]/aux[b-1,2:]-1
    active=x[t-5:t,:2,10].sum(0)/x[t-5:t,:2,7].sum(0)
    buyer=x[i-5:i,2:,10].sum(0)/x[i-5:i,2:,7].sum(0)
    vol=x[t-60:t,:2,7].reshape(12,5,2).sum(1)
    ratio=vol[-1]/np.median(vol[:-1],axis=0)
    # Compare pre-alert 15m RMS against the prior 40m, excluding the signal bar.
    ret=np.diff(np.log(p[t-60:t-4,2]))
    squeeze=float(np.sqrt(np.mean(ret[-15:]**2)/np.mean(ret[:-15]**2)))
    held=p[i,:2]/p[t-5,:2]-1
    lag=p[i,:2]/p[t,:2]-1
    above=np.sum(p[t+5:i+1:5,:2]>p[t-5,:2],axis=0)
    strength=p[i,2:]/x[t-5:t,2:,2].max(0)-1
    return dict(signal=clock(t+offset),decision=clock(i+offset),minutes=i-t,oi_at=clock(i-5+offset),oi=oi.tolist(),
        oi_signal=(aux[t//5,:2]/aux[t//5-1,:2]-1).tolist(),
        beat=int(sum(change>mean(p[i,2:]/p[i-5,2:]-1))),
        breadth=int(sum(change>0)),coverage=int(np.isfinite(change).sum()),
        other=[float(y) if np.isfinite(y) else None for y in change],buy=active.tolist(),follow_buy=buyer.tolist(),
        volume=ratio.tolist(),compression=squeeze,held=held.tolist(),since=lag.tolist(),
        persistence=int(above.min())/((i-t)//5),breakout=strength.tolist(),
        lead_change=(p[t,:2]/p[t-5,:2]-1).tolist())


def csvrows(path):
    with ZipFile(path) as z:
        with z.open(z.namelist()[0]) as stream:
            for v in csv.reader(io.TextIOWrapper(stream)):
                if v[0].isdigit():
                    yield v


def early_inputs():
    aux,hashes=align(True)
    start=START-N*60000
    x=np.full((N,5,12),np.nan)
    funds=np.zeros((N,3))
    for j,sym in enumerate(src.syms):
        count=0
        for m in ('08','09','10'):
            def source(file):
                path=inp.CACHE/(sym+'USDT-'+file+'.zip')
                hashes[path.name]=sha(path)
                return csvrows(path)
            for row in source('1m-2026-'+m):
                t=int(row[0])
                if start<=t<START:
                    i=(t-start)//60000
                    assert np.isnan(x[i,j,0]) and int(row[6])==t+59999
                    x[i,j]=row
            if j>=2:
                marks={int(v[0]):float(v[1]) for v in source('1m-'+m+'-mark')}
                for row in source('fundingRate-2026-'+m):
                    t=int(row[0])
                    if start<=t<START:
                        i=(t-start)//60000
                        assert i==480*count
                        funds[i,j-2]=float(row[2])*marks[start+60000*i]
                        count+=1
        if j>=2:
            assert count==180
    assert np.isfinite(x).all() and np.all(x[:,:,0]==(start+np.arange(N,dtype=np.int64)*60000)[:,None])
    assert np.all(x[:,:,3]>0) and np.all(x[:,:,3]<=np.minimum(x[:,:,1],x[:,:,4])) and np.all(x[:,:,2]>=np.maximum(x[:,:,1],x[:,:,4]))
    prices=src.values(x)[0]
    return x,prices,pre.events(x,prices,[5,.01,.005,5]),aux,np.vstack((np.zeros(3),np.cumsum(funds,axis=0))),hashes


def tests(v):
    bits=dict(buy=min(v['buy'])>=.55,oi=mean(v['oi'])>0,
              breadth=v['beat']>=4,hold=min(v['since'])>=0,compress=v['compression']<1)
    return bits


def vote(v):
    bits=tests(v)
    minimum=sum(bits.values())
    maximum=minimum+int(not bits['breadth'] and v['beat']+8-v['coverage']>=4)
    return minimum,maximum


def rules(v):
    flags=tests(v)
    n,_=vote(v)
    return dict(base=True,**flags,volume=min(v['volume'])>=2,
        flow=median(v['follow_buy'])>=.55,rawbreadth=v['breadth']>=6,
        startOI=mean(v['oi_signal'])>0,bothOI=min(v['oi'])>0,
        score2=n>=2,score3=n>=3,score4=n>=4,score5=n>=5,
        buyOI=flags['buy'] and flags['oi'],strength=flags['buy'] and flags['hold'],
        score3strong=n>=3,score3exit=n>=3)


def candidates(x,p,starts,aux,offset):
    out=[]
    for t in starts:
        i=pre.confirm(x,p,t,40)
        if i is not None:
            v=features(x,p,aux,t,i,offset)
            assert v['coverage']==8
            v.update(t=int(t),i=int(i),score=vote(v)[0],flags=tests(v),rules=rules(v))
            out.append(v)
    return out


def freeze_plan(rows,hashes):
    support={}
    for k in rows[0]['rules']:
        support[k]=dict(Counter(v['signal'][:10]+'-'+str(int(v['rules'][k])) for v in rows))
    for label,fn,levels in [
        ('active',lambda v:min(v['buy']),[.5,.55,.6]),
        ('oi',lambda v:mean(v['oi']),[-.001,0,.001]),
        ('breadth',lambda v:v['beat'],[3,4,5]),
        ('hold',lambda v:min(v['since']),[-.001,0,.001]),
        ('compression',lambda v:v['compression'],[.75,1,1.25])]:
        for h in levels:
            support[label+str(h)]=dict(Counter(v['signal'][:10]+'-'+str(int(fn(v)>=h)) for v in rows))
    manifest={f.name:sha(f) for f in inp.CACHE.iterdir() if f.suffix in ('.zip','.json')}
    assert all(manifest[k]==h for k,h in hashes.items())
    proto=dict(strategy_id='L1',strategy_version=VERSION,baseline='L1-base@0.1.0',center='L1-score3@0.1.0',
       variants=['L1-'+k+'@'+VERSION for k in rows[0]['rules']],support=support,
       frozen=datetime.now(timezone.utc).isoformat(),source_sha256=manifest,
       code_sha256={f.name:sha(f) for f in [Path(__file__),Path(inp.__file__),Path(src.__file__),Path(pre.__file__)]},
       parent=sha(src.RUN/'follow_results.json'),windows=dict(recent=['2026-10-24','2026-12-22'],
       earlier=['2026-08-25','2026-10-23'],case='2026-12-23 03:55 +08:00'),
       entry='独立历史影子事件。ZHfollow 90分钟去重，40分钟内首个两币突破信号5分钟最高且至少一领先币不低于原信号收盘。确认失败不追。首个确认按当时五票计分，不等后续分数。',
       votes='信号ZEC与HYPE主动买额占比均≥55%；确认时滞后一根的两币5分钟持仓量相对变化平均为正；确认5分钟至少4个外部币跑赢三币均值；两个领先币均保持信号收盘；信号前15分钟BTC分钟对数收益均方根低于更早40分钟。主方案至少3票，邻档2、4票。另列单因子及预设组合。',
       additional='volume为领涨双币各自信号成交额≥此前11根中位数2倍；flow为确认三币主动买占比中位数≥55%；rawbreadth为上涨≥6；startOI为信号OI均增；bothOI为确认滞后OI双增；buyOI、strength分别为主动买配OI、配守价。strong为只取相对信号高点突破最强一币。exit为10分钟后至少两币收回信号高点以下则退一半、15分钟仍弱全退。否则35分钟。仅作对照。',
       costs='成交参考为确认后等1分钟或压力等5分钟的分钟开盘价。三币等名义，按实际模拟进出名义每侧10及30基点及资金费。早段资金费标记取结算分钟首个标记价。无滑点和成交承诺。单笔收益不滚动加总。无订单。',
       scoring='主目标为35分钟扣费收益及胜率。两段及两成本均正、按日聚类95%下界正、删最佳日仍正、延迟后仍正才值得进一步前瞻。披露不交易记零的改善和逐日区间，所有失败保留，历史复验非独立前瞻。',
       universe=inp.OTHERS,visibility='OI使用确认前5分钟时点；历史缺失不补。今天单列广度上下界。')
    freeze(RUN/'protocol.json',proto)


def trade(x,p,fund,v,lag=1,kind='basket'):
    t,i=v['t'],v['i']
    entry=i+lag
    legs=[int(np.argmax(v['breakout']))+2] if kind=='strong' else [2,3,4]
    pattern=[(35,1.)]
    if kind=='exit':
        boundary=x[t-5:t,2:,2].max(0)
        if sum(p[i+10,2:]<boundary)>=2:
            pattern=[(10,.5),(15 if sum(p[i+15,2:]<boundary)>=2 else 35,.5)]
    cost=carry=gross=duration=0.
    for j in legs:
        a=x[entry,j,1]
        for n,weight in pattern:
            end=i+n+lag
            b=x[end,j,1]
            u=weight/len(legs)
            gross+=u*(b/a-1)
            cost+=u*(1+b/a)
            carry+=u*(fund[end,j-2]-fund[entry,j-2])/a
            duration+=u*n
    return dict(gross=float(gross),funding=float(carry),duration=duration,
        net10=float(gross-cost*.001-carry),net30=float(gross-cost*.003-carry),
        legs=[src.syms[j] for j in legs],exit=pattern)


def process(x,p,rows,fund,starts,label):
    for v in rows:
        v['outcomes']={kind+str(lag):trade(x,p,fund,v,lag,kind) for kind in ('basket','strong','exit') for lag in (1,5)}
    stats={}
    for rule in rows[0]['rules']:
        kind={'score3strong':'strong','score3exit':'exit'}.get(rule,'basket')
        sub=[v for v in rows if v['rules'][rule]]
        dates=[v['signal'][:10] for v in sub]
        q=stats[rule]=dict(n=len(sub),days=len(set(dates)))
        for k in ('net10','net30','gross'):
            gains=[v['outcomes'][kind+'1'][k] for v in sub]
            q[k]=src.summary(gains,dates)
            q['delay_'+k]=src.summary([v['outcomes'][kind+'5'][k] for v in sub],dates)
            q['per_alert_'+k]=sum(gains)/len(starts)
            q['lift_'+k]=src.summary([(v['outcomes'][kind+'1'][k] if v['rules'][rule] else 0.)-v['outcomes']['basket1'][k] for v in rows],[v['signal'][:10] for v in rows])
    return dict(period=label,alerts=len(starts),confirmed=len(rows),stats=stats)


def run():
    x,p,starts,aux,hashes=inputs()
    events=candidates(x,p,starts,aux,0)
    freeze_plan(events,hashes)
    print('frozen',len(events),flush=True)
    fund=src.paid()
    recent=process(x,p,events,fund,starts,'recent')
    expected=[v for v in load(src.RUN/'follow_events.json')['wait40'] if v['confirmed']]
    assert len(events)==len(expected)
    for v,z in zip(events,expected):
        assert v['signal']==z['signal'] and v['decision']==z['confirmed']
        for h in ('net10','net30'):
            assert abs(v['outcomes']['basket1'][h]-z['35'+h])<1e-10
    case=features(x,p,aux,N+235,pre.confirm(x,p,N+235,40))
    case.update(score_range=vote(case),flags=tests(case),t=N+235,i=N+270)
    assert pre.confirm(x,p,N+235,40)==case['i']
    case['reference']=trade(x,p,fund,case)
    case['timeline']=[dict(time=clock(t),oi_change=(aux[t//5,:2]/aux[t//5-1,:2]-1).tolist(),
        active=(x[t-5:t,:,10].sum(0)/x[t-5:t,:,7].sum(0)).tolist(),
        up=int(sum(aux[t//5,2:]>aux[t//5-1,2:])),coverage=int(np.isfinite(aux[t//5,2:]).sum())) for t in range(N+230,N+271,5)]
    x,p,starts,aux,fund,additional=early_inputs()
    manifest=load(RUN/'protocol.json')['source_sha256']
    assert all(manifest[k]==h for k,h in additional.items())
    early=candidates(x,p,starts,aux,-N)
    earlier=process(x,p,early,fund,starts,'earlier')
    freeze(RUN/'ledger.json',dict(recent=events,earlier=early,case=case))
    freeze(RUN/'results.json',dict(strategy_id='L1',strategy_version=VERSION,
        protocol_sha256=sha(RUN/'protocol.json'),artifacts_sha256={'ledger.json':sha(RUN/'ledger.json')},
        recent=recent,earlier=earlier))
    print('done',len(early),case['score_range'])


if __name__=='__main__':
    RUN.mkdir()
    try:
        run()
    except Exception as exc:
        freeze(RUN/'failed_run.json',dict(error=repr(exc)))
        raise
