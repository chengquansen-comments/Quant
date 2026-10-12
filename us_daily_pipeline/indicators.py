#!/usr/bin/env python3
"""Parameter-explicit indicator primitives. No trading rules or implicit thresholds."""
import math
import statistics

def _period(n):
    if not isinstance(n,int) or n<=0:
        raise ValueError("period must be a positive integer")

def sma(values,n):
    """Trailing arithmetic mean including the point at index i."""
    _period(n)
    result=[None]*len(values)
    total=0.0
    for i,v in enumerate(values):
        total+=float(v)
        if i>=n:
            total-=float(values[i-n])
        if i>=n-1:
            result[i]=total/n
    return result

def ema(values,n):
    """EMA, alpha=2/(n+1), seeded by SMA over first n values."""
    _period(n)
    output=[None]*len(values)
    if len(values)<n:
        return output
    value=sum(float(v) for v in values[:n])/n
    output[n-1]=value
    alpha=2/(n+1)
    for i in range(n,len(values)):
        value=alpha*float(values[i])+(1-alpha)*value
        output[i]=value
    return output

def previous_high(high,n):
    """Highest high over n PREVIOUS bars, excluding current bar."""
    _period(n)
    return [None if i<n else max(float(v) for v in high[i-n:i])
            for i in range(len(high))]

def previous_low(low,n):
    """Lowest low over n PREVIOUS bars, excluding current bar."""
    _period(n)
    return [None if i<n else min(float(v) for v in low[i-n:i])
            for i in range(len(low))]

def bollinger(close,n,deviations):
    """SMA +/- deviations * population std; no signal decision."""
    _period(n)
    if deviations<=0:
        raise ValueError("deviations must be positive")
    mean=sma(close,n)
    result=[]
    for i,value in enumerate(mean):
        if value is None:
            result.append((None,None,None))
        else:
            std=statistics.pstdev(float(x) for x in close[i-n+1:i+1])
            result.append((value-deviations*std,value,value+deviations*std))
    return result

def fibonacci_retracement(swing_low,swing_high,ratios):
    """Numeric retracement reference levels; swing selection must come from MD."""
    if not swing_high>swing_low:
        raise ValueError("swing_high must exceed swing_low")
    result={}
    for ratio in ratios:
        if not 0<=ratio<=1:
            raise ValueError("invalid fibonacci retracement ratio")
        result[ratio]=float(swing_high)-(float(swing_high)-float(swing_low))*ratio
    return result

def rsi_wilder(close,n):
    """Wilder RSI with n initial price changes; n must be specified."""
    _period(n)
    output=[None]*len(close)
    if len(close)<=n:
        return output
    changes=[float(close[i])-float(close[i-1]) for i in range(1,len(close))]
    gain=sum(max(x,0) for x in changes[:n])/n
    loss=sum(max(-x,0) for x in changes[:n])/n
    def score(g,l):
        return 100*g/(g+l) if g+l else 50.0
    output[n]=score(gain,loss)
    for i in range(n+1,len(close)):
        diff=changes[i-1]
        gain=(gain*(n-1)+max(diff,0))/n
        loss=(loss*(n-1)+max(-diff,0))/n
        output[i]=score(gain,loss)
    return output

def macd(close,fast,slow,signal):
    """MACD: differences of SMA-seeded EMAs, signal also SMA-seeded."""
    if fast>=slow:
        raise ValueError("fast must be less than slow")
    fast_ema=ema(close,fast)
    slow_ema=ema(close,slow)
    line=[None if a is None or b is None else a-b
          for a,b in zip(fast_ema,slow_ema)]
    populated=[x for x in line if x is not None]
    signal_ema=ema(populated,signal)
    padding=len(line)-len(populated)
    signal_line=[None]*padding+signal_ema
    histogram=[None if a is None or b is None else a-b
               for a,b in zip(line,signal_line)]
    return line,signal_line,histogram
