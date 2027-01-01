"""Post hoc attribution only. Never use the next state as a decision input."""
from .z8_mun_analysis import *
at=home/'05-transition'
def run():
    if sealed(at):return
    assert sealed(checkC)
    freeze(at,[analysisC,checkC],dict(intent='看到主窗空间与28段修复的汇总后进行的事后诊断。按随后是否直接进入扩张分组，记录等长的首期、至少三期的前三期、整段、退出窗口以外，核对成分与收益集中。未来状态和持续时间严禁触发交易。按可见日期另分第一期与延续期。'))
    try:
        events=[];summary=[]
        for b in anchors:
          for c in costs:
           for mode in modes:
            p=rawC if mode=='raw'else matchC
            x=load(file(p,c,b,'base'))
            for key in ('262M1','262M2'):
                y=load(file(p,c,b,key))
                extra=np.diff(np.log(y['nav'][cut:]/x['nav'][cut:]))
                for col,fast in enumerate((5,21,42)):
                    state=clock()[:,col];a=state==0
                    starts=np.flatnonzero(a&np.r_[True,~a[:-1]]);ends=np.flatnonzero(a&np.r_[~a[1:],True])+1
                    tag=dict(ref=b,cost=c,mode=mode,key=key,band=fast)
                    rows=[]
                    for i,j0 in zip(starts,ends):
                        kind='open'if j0==len(a)or i==0 else 'expand'if state[j0]==1 else'other'
                        r=extra[i:j0]
                        rows.append(dict(**tag,entry=dates[cut+i],end=dates[cut+j0],length=len(r),before=int(i<982),result=kind,nextState=int(state[j0])if j0<len(a)else -1,netLog=r.sum(),first=r[0],rest=r[1:].sum(),three=r[:3].sum()if len(r)>=3 else None))
                    assert abs(sum(t['netLog']for t in rows)-extra[a].sum())<1.e-9
                    events+=rows
                    for kind in ('expand','other','all'):
                        chosen=[r for r in rows if kind=='all' or r['result']==kind]
                        values=np.array([r['netLog'] for r in chosen]);mass=sum(r['length'] for r in chosen)
                        eligible=[r for r in chosen if r['three']is not None]
                        summary.append(dict(**tag,result=kind,n=len(values),periods=mass,pre=sum(v['before']for v in chosen),positive=sum(values>1.e-10),netLog=sum(values),perPeriod=sum(values)/mass if mass else None,first=sum(r['first']for r in chosen),meanFirst=np.mean([r['first']for r in chosen])if chosen else None,rest=sum(r['rest']for r in chosen),threeN=len(eligible),meanThree=np.mean([r['three']for r in eligible])if eligible else None,noBest=sum(values)-max(values,default=0.),noThree=sum(values)-sum(sorted(np.maximum(values,0.))[-3:]),outside=extra[~a].sum() if kind=='all' else None))
        csvout(at,'history',events);csvout(at,'summary',summary);end(at,postHoc=True,rows=len(events))
    except Exception:fail(at);raise
if __name__=='__main__':run()
