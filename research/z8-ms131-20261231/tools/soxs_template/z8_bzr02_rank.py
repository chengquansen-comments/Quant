"""BZ-R02. Prices, total-return index and rival selection at common closes."""
from .z8_bzr01_feed import *
rank=rt/'rank'
feature=R/'z8-jx00_20261227/features.npz'
assets=['LLY','GLD','SLV','BNO']
def stamp(d,opening=False):
 hour=9 if opening else 13 if d in ('2026-11-27','2026-12-24') else 16
 return int(datetime.datetime.fromisoformat(d+('T%02d:%02d'%(hour,30 if opening else 0))).replace(tzinfo=zoneinfo.ZoneInfo('America/New_York')).timestamp()*1000)
def make():
 rank.mkdir(parents=True,exist_ok=True)
 if (rank/'results.json').exists():verify(rank);return
 freeze(rank,dict(strategy_id='Z8.BZR02',strategy_version='0.1.0',variants=['BNO','BZraw','BZtotal'],baseline='Z8.MS109b@0.1.0',protocol='Monthly positive max of 105 completed NY common returns. Mark at first close anchors BNO. Raw price or daily reinvested long with signed funding cash in (last, now]. Extra post-cut closes for signal only, no backfill.',source=verify(feed),features=digest(feature),code=digest(Path(__file__))))
 z=np.load(feature);assert list(z['assets'][:4])==assets
 days=z['dates'].tolist();prices=z['px'][:,:4];assert len(days)==1301
 xx=read_json(feed/'stocks.json')
 extra=sorted(d for d in xx['BNO']if d>days[-1] and d<='2026-12-29')
 delta=np.array([[xx[a][d]/p-1 for a,p in zip(assets,r)] for d,r in zip(days,prices) if d>='2026-04-01'])
 days+=extra;prices=np.r_[prices,[[xx[a][d]for a in assets] for d in extra]]
 start=days.index('2026-04-01');ds=days[start:];assert set(ds)=={d for d in xx['BNO']if '2026-04-01'<=d<='2026-12-29'}
 ticks=np.load(feed/'ticks.npz');f=ticks['fund'];t=np.rint(f[:,0]/1000)*1000
 assert min(np.diff(t))>0
 mark=dict(ticks['marks']);m=np.array([mark[stamp(d)] for d in ds])
 funded=np.r_[0.,np.cumsum(-f[:,1]*f[:,2])][np.searchsorted(t,list(map(stamp,ds)),side='right')]
 cash=np.diff(funded);gross=m[1:]/m[:-1];net=gross+cash/m[:-1]
 indices=[];summary=[];month=[];daily=[];ranks=[]
 for k,ratio in zip(['BNO','BZraw','BZtotal'],[prices[start+1:,3]/prices[start:-1,3],gross,net]):
  px=prices.copy()
  if k!='BNO':px[start+1:,3]=px[start,3]*ratio.cumprod()
  indices.append(px[:,3])
  wins=[];last=2
  for i,d in enumerate(ds,start):
   h=i-start;y=px[i]/px[i-105]-1;win=int(y.argmax()) if y.max()>0 else -1
   pos=1+sum(y[:3]>y[3])
   obs=dict(date=d,base=days[i-105],key=k,complete=int(h>=105),book=int(i<=1300),oil105=y[3],oil_rank=pos,LLY=y[0],GLD=y[1],SLV=y[2],winner=assets[win] if win>=0 else 'CASH',gap=y[3]-max(y[:3]),mark=m[h],fundCash=funded[h]-funded[max(0,h-105)],fixed105=(m[h]+funded[h]-funded[h-105])/m[h-105]-1 if h>=105 else '')
   if d[:7]!=days[i-1][:7]:
    month.append(dict(obs,switch=int(last!=win)));last=win;wins.append(win)
   daily.append(obs);ranks.append(win)
  print(k,wins,obs)
  summary.append(dict(key=k,ret=float(ratio.prod()-1),switches=sum(v['switch']for v in month if v['key']==k)))
 write(rank,'monthly',month);write(rank,'daily',daily)
 store(rank/'signal.npz',dates=days,prices=prices,series=indices,start=start,mark=m,cash=cash)
 seal(rank,days=len(ds),summary=summary,recheck=np.max(abs(delta),axis=0).tolist(),common=1300-start,first_native=ds[105],correlation=float(np.corrcoef(gross,prices[start+1:,3]/prices[start:-1,3])[0,1]))
if __name__=='__main__':make()

