"""MS90 review. Cross-scenario exposure, residual obligations and event independence."""
from .z8_msx_trail import *
from . import z8_msx_audit as stats
from .z8_msx_collateral import F
W=H/'08-review'
dailyKeys=['69L','69J','85','84','90']
def panel(c,k,s):
    return eng.load(V/f'{s}-{c}.npz') if k=='90'else points(c,k,s)
def minuteFile(c,k,s):
    return V/f'intra-{c}-{s}.npz'if k=='90'else M/f'{c}-{k}-{s}.npz'
def runW():
    for p in (P,E,U,A,V,M,F):valid(p)
    lock(W,'MS90-review',[P,E,U,A,V,M,F],dict(controls=dailyKeys,method='追加诊断严格沿用主档基线、分段、压力、365.25天及成本。跨情景风险按决策日取并集，不累加条件。补充相邻连续贡献合并及含事后路径的累计试验。分钟按相同分钟时点分解义务。'),registry)
    rows={}
    def emit(t,**r):rows.setdefault(t,[]).append(r)
    for c in COST:
        base0=get(c,'69L')
        for k in versions:
            x=nav(c,k)
            for i,r in enumerate(x['rows']):
                emit('daily',cost=c,key=k,day=dates[i],end=dates[i+1],nav=x['nav'][i+1],crypto=r[0],semi=r[1],third=r[2],gross=r[3],reserve=r[7])
            for ph,(l,r)in spans.items():
                t=a.stat(x,base0,l,r)
                emit('metrics',key=k,cost=c,phase=ph,start=dates[l],end=dates[r],id=registry[k],ref='69L',n=r-l,**t,**{b:t['multiple']/z.metric(get(c,b),l,r)['multiple']-1 for b in refs})
                if k=='90':emit('sleeves',key=k,cost=c,phase=ph,**a.matched(x,base0,l,r))
        for k in dailyKeys:
            x=nav(c,k)
            for refkey in ['69L','69J','R','JLR96']:
                if k==refkey:continue
                y=get(c,refkey)
                diff=np.diff(np.log(x['nav']/y['nav']))
                for w in (126,252):
                    for tail in (0,1):
                        r=rb.windows(dates,x['nav'],y['nav'],w,bool(tail))
                        emit('windows',key=k,ref=refkey,cost=c,width=w,tail=tail,wins=r['wins'],count=r['count'],both=sum(a0['joint'] for a0 in r['rows']))
                for tag,groups in [('block',list(blocks)),('merged',[(i,r)for i,r in blocks if i!=888 and r!=888]+[(767,1009)])]:
                    assert (767,888)in [tuple(t)for t in blocks]and (888,1009)in [tuple(t)for t in blocks]
                    v={dates[i]+'_'+dates[r]:sum(diff[i:r])for i,r in groups}
                    v={a0:float(t)if abs(t)>1.e-12 else 0. for a0,t in v.items()}
                    assert abs(sum(v.values())-sum(diff))<1.e-9
                    emit('events',cost=c,key=k,ref=refkey,group=tag,**rb.concentration(v))
            keep={}
            for s in scenes:
                x0=panel(c,k,s);b=original(c,'69L',s)
                emit('execution',cost=c,key=k,case=s,**a.stressrow(x0,b,s))
                if s=='native':continue
                for mult in (1.1,1.3,1.5):
                    ref1=sheet(b,mult)
                    for stage,v in sheet(x0,mult).items():
                        info=dict(cost=c,key=k,case=s,power=mult,stage=stage)
                        emit('stress',**info,**conditioned(v,ref1[stage]))
                        if stage=='upper':continue
                        keep.setdefault((mult,stage),[]).append(v)
                        for i in np.flatnonzero((v>=1)|(ref1[stage]>=1)):
                            emit('dates',**info,day=dates[CUT+i],end=dates[CUT+i+1],pressure=v[i],baseline=ref1[stage][i],added=int(v[i]>=1>ref1[stage][i]))
                f=minuteFile(c,k,s)
                if not f.exists():continue
                vv=eng.load(f)
                for tag in ('fixed','equity','pending','tie_first','buy_first'):
                    v=vv['peak_'+tag];i=int(v.argmax())
                    emit('minute',key=k,cost=c,case=s,stage=tag,peak=v[i],day=dates[i+CUT],end=dates[i+CUT+1],hits=sum(v>=1.),warn=sum(v>=.95),minutes=sum(vv['minutes']),riskMinutes=sum(vv['risky_minutes']),pendingMinutes=sum(vv['pending_minutes']),maxSubmittedError=max(vv['submit_error']),maxCloseError=max(vv['close_error']))
                warn=np.max(np.stack([vv['peak_'+q]for q in ['fixed','equity','pending','tie_first','buy_first']]),axis=0)
                for i in np.flatnonzero(warn>=.95):
                    emit('intraday',key=k,case=s,cost=c,day=dates[CUT+i],end=dates[CUT+i+1],**{a0:v[i]for a0,v in vv.items()})
            for (mult,stage),ar in keep.items():
                arr=np.stack(ar);q=np.max(arr,0)
                ix=np.flatnonzero(q>=1)
                emit('union',key=k,cost=c,power=mult,stage=stage,hits=sum(q>=1.),stageHits=(arr>=1).sum(),peak=max(q),date=dates[CUT+int(q.argmax())],clusters=int(len(ix)>0)+sum(np.diff(ix)>21),warnings=sum(q>=.95),outside=sum(dates[CUT+i][:7]not in ['2024-02','2024-11'] for i in ix))
    m.d.locally(stats.score_family,get=nav,ablate=[*stats.ablate,*versions])(emit,['69L','69J','85','90'])
    for n,data in rows.items():tab(W/f'{n}.csv',data)
    done(W,posthoc=True)
if __name__=='__main__':
    try:runW()
    except Exception as e:fail(W,e);raise
