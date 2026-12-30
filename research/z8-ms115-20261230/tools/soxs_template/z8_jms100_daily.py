"""Read-only JMS101/103 research API. Daily bars and the BTC floor series are inputs.
No calendar-dependent switching; all instruments share a single routine.
"""
from datetime import date
from statistics import fmean,stdev
from math import sqrt,log,floor
from tools.market import jm5,jm7
from tools.market.jm3_floor_zscore import zscores
from .z8_jmt_features import bitcoin,alarm,ema,pressure,ranks
from .z8_jms100_rules import cycle,decision

VERSIONS={'relative':'Z8.JMS101-relative@1.0.0','relClip':'Z8.JMS103-relClip@1.0.0','joint':'Z8.JMS103-joint@1.0.0'}

def indications(bars,benchmark):
    if len(bars)<28:return {}
    ds=[r[0]for r in bars]
    if any((date.fromisoformat(b)-date.fromisoformat(a)).days!=1 for a,b in zip(ds,ds[1:])):
        raise ValueError('成分日线必须连续')
    p=[r[1]for r in bars]
    rel=[px/benchmark[d] for d,px in zip(ds,p)]
    def transform(prices):
        level=list(map(log,prices))
        ret=[b-a for a,b in zip(level,level[1:])]
        return level,[max(1.e-6,stdev(ret[max(0,i-61):i-1]))for i in range(27,len(p))]
    _,sigma=transform(p)
    lr,vol=transform(rel)
    def relative(n):
        return [(lr[i]-lr[i-n])/(sqrt(n)*vol[i-27])for i in range(27,len(p))]
    short=relative(5)
    # A single 20-day relative percentile serves both permission and the weakness discount.
    q5,q10,q20=(ranks(z,252)for z in (short,relative(10),relative(20)))
    z=zscores(dict(zip(ds,rel)),40)
    band=jm5.bollinger.features(bars,20)
    turn=jm5.left.reversal.features(bars)
    br=jm7.study.break_features(bars)
    shocks=pressure(p);alerts=alarm(p,[r[4]for r in bars]);ma=ema(p,20)
    rs=ranks([turn[d].rsi for d in ds[27:]],252)
    zz=ranks([band[d][0] for d in ds[27:]],252)
    vv=ranks([br[d][1]for d in ds[27:]],252)
    features={}
    for j,d in enumerate(ds[27:]):
        i=j+27;price=p[i];row=turn[d]
        peak=max(range(max(0,i-30),i-4),key=p.__getitem__)
        peakRank=rs[peak-27] if peak>=27 else 0.
        above=band[d][0]>0
        features[d]=dict(ready=i>=61,price=price,vol=sigma[j],sigma=shocks[i],alarm=alerts[i],below=price<ma[i],
            recovered=price>p[i-20] and price>fmean(p[i-19:i+1]),above=above,breakout=above and zz[j]>=.95 and band[d][2],
            divergence=price>p[peak]and price>p[i-1] and peakRank>=.75 and rs[j]<peakRank,
            weak=q5[j]<=.2 and short[j]<0,broken=br[d][2] and vv[j]>=.75,inside=row.middle<price<row.upper,
            direction=int(price>p[i-1])-int(price<p[i-1]),absolute=(row.high>=row.upper and row.rsi>55,row.adx<30),
            rel=q20[j],strength=2*q20[j]-1,edge=log(rel[i]/rel[i-10]),rank10=q10[j],
            gear=.125*floor(4*min(1.5,max(.5,1+.3*z.get(d,0.)))+.5))
    return features

def targets(tape,floors,dates,bars,admission,version):
    if version not in VERSIONS:raise ValueError('未知候选')
    options=dict(sma=True,clip=version!='relative',trend='confirm' if version=='joint' else 'original')
    reference={r[0]:r[2]for r in tape}
    members=[indications(group,reference) for group in bars]
    return decision(dates,cycle(tape,floors,options),bitcoin(tape),members,admission,options)
