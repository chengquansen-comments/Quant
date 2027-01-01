"""Same-day stress reconstruction of the raw and development-volatility matched books."""
from .z8_mua_fit import *
riskReview=home/'13-survival'
def run():
    if sealed(riskReview):return
    assert sealed(matched)
    freeze(riskReview,[matched,*stages],dict(scope='补充事后诊断。每项常规执行的原倍率与配平，逐日看持有、在途、新仓先成和同分钟余量。比较相同日期，不按事件重选。'))
    try:
        tab=defaultdict(list)
        for c in costs:
            for mode in ('raw','risk'):
                all0={}
                for key in [B,D,*active]:
                    x=book(c,key,mode);m=book(c,key,mode,True)
                    _,q,h=j.checks.stress(x,m);all0[key]=(x,m,q,h)
                alarm=np.unique(np.concatenate([np.flatnonzero(t[2]>=1.)for t in all0.values()]))
                for k,(x,m,q,h)in all0.items():
                    ix=np.unique(np.r_[alarm,520,q.argmax(),all0[B][2].argmax()])
                    for i in ix:
                        v=x['goal'][i]
                        e=x['core'][i]
                        tab['at_peak'].append(dict(key=k,cost=c,mode=mode,day=dates[cut+i],peak=q[i],held=m['peak_equity'][i],pending=m['peak_pending'][i],first=m['peak_buy_first'][i],tie=m['peak_tie_first'][i],cryptoGoal=sum(abs(v[:4])),semiGoal=sum(abs(v[4:])),cryptoHold=sum(abs(e[:4])),third=x['prior'][i],btc=v[0],eth=v[1],sol=v[2],hype=v[3]))
                    for ph in ('actual','dual','post','late'):
                        l,r=phases[ph];t=slice(l-cut,r-cut)
                        when=np.flatnonzero(q[t]>=1.)+l-cut
                        added=when[all0[B][2][when]<1.]
                        tab['extreme'].append(dict(key=k,cost=c,mode=mode,phase=ph,peak=q[t].max(),count=len(when),dates='|'.join(dates[i+cut]for i in when),extra=len(added),heavy=sum(h[t]>=1.),heavyAdded=sum((h[t]>=1.)&(all0[B][3][t]<1.)),heavyRemoved=sum((h[t]<1.)&(all0[B][3][t]>=1.))))
        for f,items in tab.items():csvout(riskReview,f,items)
        end(riskReview,diagnostic=True)
    except Exception:fail(riskReview);raise
if __name__=='__main__':run()
