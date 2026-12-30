"""JMS41. Daily observations in a common schema. Pure, as-of calculation."""
from math import log,sqrt
from statistics import fmean,stdev
from tools.market import jm5,jm7
from datetime import date
from bisect import bisect_left,bisect_right,insort

def ranks(series,n):
    buf=[];result=[]
    for i,x in enumerate(series):
        if i>n:buf.pop(bisect_left(buf,series[i-n-1]))
        q=(bisect_left(buf,x)+bisect_right(buf,x))/(2*len(buf)) if len(buf)>=30 else .5
        result.append(q)
        insort(buf,x)
    return result

def changes(x):
    return [0. if i<3 else v/x[i-3]-1 for i,v in enumerate(x)]

def pressure(x):
    a=changes(x)
    return [-v/max(1.e-6,stdev(a[i-63:i-3])) if i>=66 else 0. for i,v in enumerate(a)]
def ema(px,n):
    z=px[0];out=[]
    for p in px:
        z+=2/(n+1)*(p-z);out.append(z)
    return out

def alarm(prices,volume):
    # Same prior-close vs current-close definition for all four markets.
    high=-1000;used=False;flags=[]
    for i,p in enumerate(prices):
        if i>=210 and p>max(prices[i-210:i]):high=i;used=False
        hit=i-high<=15 and not used and p/prices[high]<=.92
        if hit:used=True
        sell=(i>=252 and p<prices[i-1] and p>=.95*max(prices[i-252:i]) and volume[i]>=1.5*fmean(volume[i-60:i]))
        flags.append((hit,sell))
    return [(any(a for a,b in flags[max(0,i-6):i+1]),any(b for a,b in flags[max(0,i-6):i+1]))for i in range(len(prices))]

def bitcoin(tape):
    days=[v[0]for v in tape];px=[v[2]for v in tape];hit=alarm(px,[v[4]for v in tape])
    fast,slow=ema(px,10),ema(px,30);shock=pressure(px)
    result={}
    for i,t in enumerate(days):
        if i<70:continue
        close=px[i];prior=max(px[i-60:i])
        near=any(px[j]>=.98*max(px[j-60:j])for j in range(i-10,i))
        flag=near and close<=.97*prior and close<fmean(px[i-9:i+1]) and close<fast[i] and fast[i]/slow[i]<fast[i-5]/slow[i-5]
        result[t]=dict(warn=flag,alarm=hit[i],pressure=shock[i],price=close)
    return result

def indicators(bars,btc,n):
    z=jm5.bollinger.features(bars,20)
    read=jm5.left.reversal.features(bars);br=jm7.study.break_features(bars)
    dates=[r[0]for r in bars];px=[r[1]for r in bars]
    assert all((date.fromisoformat(d)-date.fromisoformat(a)).days==1 for a,d in zip(dates,dates[1:]))
    rel=[p/btc[t] for p,t in zip(px,dates)]
    def transform(s):
        a=[log(v)for v in s]
        ret=[v-u for u,v in zip(a,a[1:])]
        # For a move ending today, the daily scale excludes today's return.
        vol=[max(1.e-6,stdev(ret[max(0,i-61):i-1])) if i>=21 else 1. for i in range(len(s))]
        return vol,{k:[(v-a[i-k])/(sqrt(k)*vol[i])if i>=max(k,21)else 0. for i,v in enumerate(a)]for k in (5,10,20)}
    vol,mom=transform(px);rv,diff=transform(rel)
    shock=pressure(px);warn=alarm(px,[v[4]for v in bars]);ma=ema(px,20)
    result={};start=27
    assert all(t in read and t in br and t in z for t in dates[start:])
    fields={'rsi':[read[t].rsi for t in dates[start:]],'adx':[read[t].adx for t in dates[start:]],'z':[z[t][0]for t in dates[start:]],'volume':[br[t][1]for t in dates[start:]],'own':mom[20][start:],'rel':diff[20][start:],'weak':diff[5][start:],'excess':diff[10][start:]}
    pct={k:ranks(v,n)for k,v in fields.items()}
    for i in range(start,len(px)):
        t=dates[i];row=read[t];p=px[i];peak=max(range(max(0,i-30),i-4),key=px.__getitem__)
        result[t]=dict(price=p,vol=vol[i],rv=rv[i],sigma=shock[i],alarm=warn[i],ready=i>=61,obs=min(i-start,n),
            below=p<ma[i],recovered=p>px[i-20] and p>fmean(px[i-19:i+1]),expand=bool(z[t][2]),cross=bool(br[t][2]),
            rising=p>px[i-1],fall=p<px[i-1],newHigh=p>px[peak]and p>px[i-1],peakRank=pct['rsi'][peak-start] if peak>=start else 0.,
            hit=row.high>=row.upper,inside=row.middle<p<row.upper,ret10=log(rel[i]/rel[i-10]),ret15=log(p/px[i-15])/(vol[i]*sqrt(15)),
            **{k:v[i-start]for k,v in fields.items()},**{'p_'+k:v[i-start]for k,v in pct.items()})
    return result

