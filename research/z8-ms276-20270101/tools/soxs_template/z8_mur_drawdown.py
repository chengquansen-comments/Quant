"""Calendar episodes crossing 15 or 20 percent on the same common-close evaluation windows."""
from .z8_mur_fit import *
from datetime import date,timedelta
out=home/'16-drawdowns'
def run():
    if sealed(out):return
    assert sealed(metricsC)
    freeze(out,[metricsC],dict(role='事后定位：在主窗20%次数分化后，分列达到15%和20%的日历峰谷、恢复、深坑时间。不得据此反推信号或重选。'))
    try:
        rows=[];metrics=table(metricsC,'metrics')
        for k in subjects:
            for c in costs:
                for md in modes:
                    x=book(c,k,md)
                    for ph in ['actual','dual','post','late']:
                        l,h=phases[ph];cal=x['cal'][days[l]:days[h]+1]
                        dd=1.-cal/np.maximum.accumulate(cal);high=np.flatnonzero(dd<1.e-12)
                        stamp=lambda i:str(date.fromisoformat(dates[l])+timedelta(days=int(i))) if i<len(cal)else ''
                        n20=0;days20=0
                        for i,j0 in zip(high,np.r_[high[1:],len(dd)]):
                            w=dd[i:j0];peak=max(w)
                            if peak<.15:continue
                            count=int(sum(w>=.2))
                            n20+=int(count>0);days20+=count
                            rows.append(dict(key=k,cost=c,mode=md,phase=ph,peakDate=stamp(i),low=stamp(i+np.argmax(w)),recovered=stamp(j0),depth=peak,underwater=j0-i-1,d15=sum(w>=.15),d20=count))
                        m0=one(metrics,phase=ph,mode=md,ref=B,key=k,cost=c)
                        assert n20==int(m0['n20'])and days20==int(m0['d20'])
        csvout(out,'events',rows);end(out,count=len(rows))
    except Exception:fail(out);raise
if __name__=='__main__':run()
