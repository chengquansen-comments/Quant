"""WX43. Purged non-overlap tests, first crossings, and transmission beyond early returns."""
from .z8_wx42_forecast import *
def spec43():
    p=read_json(P42/'protocol.json')
    p.update(strategy_id='Z8.WX43-transfer',data_visibility=dict(parent=verified(P42),script=digest(Path(__file__))))
    for k in ['base','transmit']:
        for l,h in [(5,21),(21,63)]:
            p['variants'][f'Z8.WX43-{k}-{l}-{h}@1.0.0']=[l,h,k]
    p['parameters'].update(extra='传导额外检验未来第6至21及22至63期，只用切点以前信息，扣除前5/21期的收益路径。目标分别从未来第5和21期收盘量起。单独校正六项。事件以每轮首次越线为单位，预警视窗取越线前2至5个共同收盘。原峰值需位于本段才量峰值预警。与本段所有可比日同样窗口覆盖比较，重叠日不做独立样本。')
    return p
def run():
    Q43.mkdir(exist_ok=True);freeze(Q43,spec43());print('sealed',flush=True)
    o=dict(np.load(A25/'state.npz'));z=dict(np.load(P42/'paths.npz'));ds=z['ds']
    metrics=[];pairs=[];tests=[];hist=[];signals=[];joined={}
    for c in cost:
        v=read(c,0)['nav'];x=np.log(v/v[0]);f=features(o,c,x)
        for l,h in [(0,5),(0,21),(0,63),(5,21),(21,63)]:
            keys=models if not l else ['base','transmit']
            if l:
                w=np.lib.stride_tricks.sliding_window_view(x,h+1)[:,l:];w=w-w[:,0,None]
                y=np.c_[-w.min(1),w.max(1),w[:,-1]];pred={}
                for k in keys:
                    p=np.full((1300,9),np.nan)
                    for t in range(504,1300,126):
                        n=min(t+126,1300);p[t:n]=predict(f[k],y,t,h,n)
                    pred[k]=p
            else:
                y=z[c+str(h)];pred={k:z[c+str(h)+k]for k in keys}
            for ph,a,b in periods:
                for align in ['head','tail']:
                    i=np.arange(a if align=='head'else b-(b-a)//h*h,b-h+1,h)
                    for j,what in enumerate(targets):
                        actual=y[i,j];base=(actual-pred['base'][i,j])**2
                        naive=(actual-pred['base'][i,j+6])**2
                        for k in keys:
                            error=(actual-pred[k][i,j])**2
                            tag=dict(cost=c,phase=ph,offset=l,h=h,align=align,target=what,model=k)
                            metrics.append(dict(**tag,n=len(i),skill=1-error.sum()/base.sum(),vsMean=1-error.sum()/naive.sum(),wins=sum(error<base),mae=np.sqrt(error).mean(),baseline=np.sqrt(base).mean()))
                            if k=='base':continue
                            for t,r,loss,y0 in zip(i,base,error,actual):
                                pairs.append(dict(**tag,t=t,cut=ds[t],start=ds[t+l],end=ds[t+h],actual=y0,pred=pred[k][t,j],loss=loss,ref=r))
                            if align=='head':joined.setdefault((l,h,what,k),{}).setdefault(ph,[]).append(base-error)
        for key in models:
            level=z[c+'21'+key][:,3];flag=level>=.75
            events=drawdowns(x,ds)
            for ph,a,b in periods:
                elig=np.arange(a+5,b+1)
                cover=np.array([flag[t-5:t-1].any()for t in elig])
                for depth in [5,10,15,20]:
                    hits=[];peaks=[];early=[]
                    for e in events:
                        t=e['hits'].get(depth)
                        if t is None or not a<t<=b:continue
                        pk=e['peak'];ok=t>=a+5;loc=np.flatnonzero(flag[t-5:t-1])+t-5 if ok else np.array([])
                        if ok:hits.append(len(loc)>0);early.append(bool(len(loc)and loc[0]<=pk))
                        if pk>=a:peaks.append(flag[pk])
                        hist.append(dict(cost=c,phase=ph,model=key,threshold=depth,peak=ds[pk],hit=ds[t],trough=ds[e['trough']],maxdepth=e['depth'],eligible=int(ok),
                           forecast=int(len(loc)>0)if ok else '',alert=ds[loc[0]]if len(loc)else '',atPeak=float(level[pk])if pk>=a else '',early=int(len(loc)>0 and loc[0]<=pk)if ok else ''))
                    signals.append(dict(cost=c,phase=ph,model=key,threshold=depth,alerts=sum(flag[a:b]),days=b-a,allDays=cover.mean(),n=len(hits),hit=sum(hits),early=sum(early),peakN=len(peaks),atPeak=sum(peaks),excess=np.mean(hits)-cover.mean()if hits else ''))
    for (l,h,what,k),vals in joined.items():
        x=np.concatenate([np.mean(vals[p],axis=0)for p in ['pre','post']]);n=len(x);wins=sum(x>0)
        tests.append(dict(offset=l,h=h,target=what,model=k,wins=wins,n=n,p=signprob(n,int(wins)),drop3=np.sort(x)[:-3].sum()))
    for cond in [True,False]:holm([a for a in tests if (a['offset']==0)==cond])
    assert len(tests)==42
    for k,v in [('accuracy',metrics),('errors',pairs),('tests',tests),('events',hist),('warning',signals)]:rowsave(Q43,k+'.csv',v)
    finish(Q43,dict(forward=0,orders=False,comparisons=len(tests)));print(verified(Q43))
if __name__=='__main__':run()
