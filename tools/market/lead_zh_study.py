"""ZHlead 0.1.0, independent intraday event study. No exchange actions."""
from tools.market.lead_zh_fetch import cache,ms,show,syms,recent,jobs
from tools.data_center.storage import atomic_write
from tools.market.jm8_v11 import write_frozen as freeze
from datetime import datetime,timezone
from pathlib import Path
from collections import Counter
import hashlib,json,math,csv,io
from statistics import mean
import numpy as np

ROOT=Path('data/local/lead_zh_20261223')
RUN=ROOT/'study'
VERSION='0.1.0'
SIGNALS=['dual75','dual100','dual125','zecSolo','hypeSolo','quiet','exact','stagger','reverse']
N=60*1440
START=ms('2026-10-24')
H=(5,15,30,35,60)
def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def blocks(js,manifest):
    out=[]
    for j in js:
        s,m,t,n=j
        f=cache/f'{s}_{m}m_{t}_{n}.json'
        manifest[f.name]=sha(f)
        a=np.asarray(json.loads(f.read_bytes()),float)
        assert a.shape==(n,12) and np.isfinite(a).all()
        assert np.all(a[:,0]==np.arange(n)*60000*m+t) and np.all(a[:,6]==a[:,0]+60000*m-1)
        assert (a[:,3]>0).all() and (a[:,3]<=a[:,[1,4]].min(1)).all() and (a[:,2]>=a[:,[1,4]].max(1)).all()
        out.append(a)
    return np.concatenate([np.stack(out[i:i+5],axis=1) for i in range(0,len(out),5)][::-1])


def data():
    meta={}
    job=list(jobs())
    x=blocks(list(recent()),meta)
    assert np.array_equal(x[:,0,0],START+np.arange(N,dtype=np.int64)*60000)
    today=blocks(job[5:10],meta)
    assert np.array_equal(today[-180:],blocks(job[:5],meta))
    check=blocks(job[10:],meta)
    assert np.array_equal(check[:,:,4],x[-len(check)*5+4::5,:,4])
    assert np.array_equal(check[:,:,1],x[-len(check)*5::5,:,1])
    for f in cache.glob('*.zip'):
        meta[f.name]=sha(f)
    for f in cache.glob('fundingRate*'):
        meta[f.name]=sha(f)
    return np.concatenate([x,today]),meta


def clock(i):
    return show(START+int(i)*60000)[:16].replace('T',' ')


def values(x):
    p=np.vstack((x[0,:,1],x[:,:,4]))
    r=np.log(p[1:]/p[:-1])
    block=np.arange(60,N-65,5)
    m=p[block]/p[block-5]-1
    b=m[:,2:].mean(1)
    z,h=m[:,0],m[:,1]
    def flags(k):
        return (z>=k*.01)&(h>=k*.005)&(z>b)&(h>b)
    dual=flags(1)
    singlez=(z>=.01)&(z>b)
    singleh=(h>=.005)&(h>b)
    higher=(p[block-5,:2]/p[block-10,:2]-1)
    masks=dict(dual75=flags(.75),dual100=dual,dual125=flags(1.25),
        zecSolo=singlez&~singleh,hypeSolo=singleh&~singlez,
        quiet=dual&(abs(b)<.003),exact=(z>=.05)&(h>=.01)&dual,
        stagger=((higher[:,0]>=.01)&(h>=.005)&(h>b))|((higher[:,1]>=.005)&(z>=.01)&(z>b)),
        reverse=(b>=.005)&(b>z)&(b>h))
    basket=r[:,2:].mean(1)
    vol=np.sqrt(np.mean(np.lib.stride_tricks.sliding_window_view(basket,60)[block-60]**2,axis=1))
    f=np.stack([b,(p[block]/p[block-30]-1)[:,2:].mean(1),np.log(np.maximum(vol,1e-8))],axis=1)
    return p,r,block,m,b,masks,f


def thin(mask,minutes=65):
    kept=[]
    for i in np.flatnonzero(mask):
        if not kept or (i-kept[-1])*5>=minutes:
            kept.append(int(i))
    return kept


def protocol(x,meta):
    p,r,t,m,b,masks,f=values(x)
    supporting={}
    for name,mask in masks.items():
        u=thin(mask)
        supporting[name]=dict(above=len(u),below=len(thin(~mask)),days=dict(Counter(clock(t[i])[:10] for i in u)))
    return dict(strategy_id='ZHlead',strategy_version=VERSION,variants=[k+'@'+VERSION for k in SIGNALS],
        baseline='同段市场状态匹配及反向事件，均仅作诊断',source_sha256=meta,code_sha256=sha(Path(__file__)),
        frozen=datetime.now(timezone.utc).isoformat(),timezone='Asia/Shanghai',windows=['2026-10-24','2026-12-22'],
        today='2026-12-23 00:00–06:00 仅为提出假设的案例，按完整分钟，不进入统计。',
        data_visibility='币安USDT永续成交价，1分钟聚合成对齐5分钟，开盘标签。32天独立5分钟开收和当日重复180行精确核对。前60分钟热身，末65分钟不选，不看未来入场。',
        parameters='ZEC五分钟≥1%、HYPE≥0.5%且分别跑赢等权BTC ETH SOL，同组首次触发后65分钟才允许新事件。邻档等比0.75、1.25；单币对照；安静组三币绝对均值小于0.3%；极端5%与1%；相邻两根分次触发；反向三币涨≥0.5%且领先双币。120分钟去重敏感性。',
        execution='独立事件研究，无借贷，不改日线Z3。信号完成后多等1分钟，以随后分钟开盘和35分钟后的开盘价测算。主统计为三币等名义，多等5分钟、各标的及5、15、30、60分钟单列。开盘价不保证成交。',
        costs='每侧10及30基点，对开平实际名义分别扣减。三币按期间资金费时刻与标记价计费，反向双币仅作毛收益对照，另报不跨整点子集。无实盘报价或订单。',
        scoring='主假设dual100，观察35分钟。按事件等权。匹配同一北京时间6小时段，三币5分钟收益差≤0.20个百分点，按5分钟、30分钟收益及1小时波动匹配三条未触发记录，排除前后65分钟。仅作历史归因。按日期整块10000次重采样，固定种子。首末30天、删最大、删最佳日、贡献集中度及反向检验。另列1分钟、5分钟同步、双向滞后相关，比较首尾样本及单币响应。独立前瞻未完成，严禁自动交易。',
        support=supporting)


def summary(v,days):
    x=np.asarray(v,float)
    if not len(x):
        return dict(n=0)
    pos=x[x>0]
    neg=-x[x<0]
    daily=sorted(set(days))
    sums=np.array([x[np.asarray(days)==day].sum() for day in daily])
    counts=np.array([days.count(day) for day in daily])
    rng=np.random.default_rng(20261223)
    idx=rng.integers(len(daily),size=(10000,len(daily)))
    means=sums[idx].sum(1)/counts[idx].sum(1)
    return dict(n=len(x),days=len(daily),mean=float(x.mean()),median=float(np.median(x)),win=float(np.mean(x>0)),
        ci=np.percentile(means,[2.5,97.5]).tolist() if len(daily)>1 else None,
        payoff=float(pos.mean()/neg.mean()) if len(pos) and len(neg) else None,
        top=float(max(pos)/pos.sum()) if len(pos) else None,negative=float(-neg.sum()),
        drop_best=float((x.sum()-max(x))/(len(x)-1)) if len(x)>1 else None,
        drop_day=float((x.sum()-max(sums))/(len(x)-counts[sums.argmax()])) if len(daily)>1 else None)


def study(x):
    p,r,t,m,b,masks,f=values(x)
    op=x[:,:,1]
    funding=paid()
    outcomes={}
    rows=[]
    for name,mask in list(masks.items())+[('gap120',masks['dual100'])]:
        inds=thin(mask,120 if name=='gap120' else 65)
        book=[]
        for ix in inds:
            at=int(t[ix])
            target=slice(0,2) if name=='reverse' else slice(2,5)
            def ret(n,lag=1):
                return op[at+lag+n,target]/op[at+lag,target]-1
            fut=ret(35)
            row=dict(signal=name,date=clock(at)[:10],time=clock(at),i=at,
                     pre=m[ix].tolist(),basket=float(b[ix]),future=fut.tolist(),late=float(ret(35,5).mean()),
                     **{f'h{n}':float(ret(n).mean()) for n in H})
            row['entire_hour_free']=(at+1)//60==(at+36)//60 and (at+1)%60!=0
            row['funding']=0. if name=='reverse' else float(np.mean((funding[at+36]-funding[at+1])/op[at+1,2:]))
            row['net10']=row['h35']-row['funding']-.001*(2+row['h35'])
            row['net30']=row['h35']-row['funding']-.003*(2+row['h35'])
            row['hit1']=bool(row['h35']>=.01)
            row['hit2']=bool(row['h35']>=.02)
            if name=='dual100':
                candidates=np.flatnonzero((~masks['dual100'])&(abs(t-at)>65)&((t%1440)//360==(at%1440)//360)&(abs(b-b[ix])<=.002))
                dist=np.sum(((f[candidates]-f[ix])/[.001,.003,.4])**2,axis=1)
                chosen=[]
                for unit in candidates[np.argsort(dist)]:
                    other=int(t[unit])
                    if all(abs(other-prev)>=65 for prev in chosen):
                        chosen.append(other)
                    if len(chosen)==3:
                        break
                if len(chosen)==3:
                    ctrl=[float((op[u+36,2:]/op[u+1,2:]-1).mean()) for u in chosen]
                    row.update(controls=[clock(u) for u in chosen],control=mean(ctrl),
                               diff=row['h35']-mean(ctrl),matched_pre=mean([b[(u-60)//5] for u in chosen]))
            rows.append(row)
            book.append(row)
        def report(k,where=lambda r:True):
            take=[row for row in book if k in row and where(row)]
            return summary([row[k] for row in take],[row['date'] for row in take])
        q=outcomes[name]={k:report(k) for k in (['h'+str(n) for n in H]+['net10','net30','late','hit1','hit2'])}
        q.update(first=report('h35',lambda u:u['i']<N//2),last=report('h35',lambda u:u['i']>=N//2),
                 nohour=report('net10',lambda u:u['entire_hour_free']))
        if name=='dual100':
            q.update(control=report('control'),lift=report('diff'),matched=report('h35',lambda u:'diff' in u),
                     pre=report('basket',lambda u:'diff' in u),control_pre=report('matched_pre'))
        q['assets']={s:summary([row['future'][j] for row in book],[row['date'] for row in book])
                     for j,s in enumerate(syms[:2] if name=='reverse' else syms[2:])}
    return outcomes,rows

def paid():
    x=np.zeros((N+360,3))
    for j,s in enumerate(syms[2:]):
        d=json.loads((cache/f'fundingRate_{s}_{START}.json').read_bytes())
        assert len(d)==181
        for n,item in enumerate(d):
            i=(item['fundingTime']-START)//60000
            assert i==n*480 and item['symbol']==s+'USDT'
            x[i,j]=float(item['fundingRate'])*float(item['markPrice'])
    return np.vstack([np.zeros(3),np.cumsum(x,axis=0)])


def correlation(p):
    output={}
    for span in (1,5):
        returns=np.diff(np.log(p[:N+1:span]),axis=0)
        for label,source in [('ZEC',returns[:,0]),('HYPE',returns[:,1]),('both',returns[:,:2].mean(1))]:
            x=source
            y=returns[:,2:].mean(1)
            table={}
            for lag in (-35,-30,-15,-10,-5,-1,0,1,5,10,15,30,35):
                if lag%span:
                    continue
                j=lag//span
                a,b=(x,y) if not j else ((x[:-j],y[j:]) if j>0 else (x[-j:],y[:j]))
                table[str(lag)]=float(np.corrcoef(a,b)[0,1])
            output[f'{span}m-{label}']=table
    return output


def run():
    x,meta=data()
    proto=protocol(x,meta)
    RUN.mkdir()
    freeze(RUN/'protocol.json',proto)
    print('frozen',flush=True)
    try:
        p,r,t,m,b,masks,f=values(x)
        out,rows=study(x)
        day=p[N:]
        now={str(i):{'time':clock(N+i),'close':day[i].tolist(),'change':(day[i]/day[i-1]-1).tolist()}
             for i in range(180,361)}
        freeze(RUN/'events.json',rows)
        freeze(RUN/'case.json',now)
        result=dict(strategy_id='ZHlead',strategy_version=VERSION,protocol_sha256=sha(RUN/'protocol.json'),
                    artifacts_sha256={n:sha(RUN/n) for n in ('case.json','events.json')},
                    correlations=correlation(p),events=out,
                    example={str(k):float((x[N+236+k,2:,1]/x[N+236,2:,1]-1).mean()) for k in H})
        freeze(RUN/'results.json',result)
        print('done',out['dual100']['h35'],result['example'])
    except Exception as exc:
        freeze(RUN/'failed_run.json',dict(error=repr(exc)))
        raise


if __name__=='__main__':
    run()
