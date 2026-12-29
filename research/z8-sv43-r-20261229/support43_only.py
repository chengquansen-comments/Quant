"""Timing and condition provenance on the frozen tape."""
from run43b import *
from lean43 import day as lean_day
def coverage(save):
    from collections import Counter,defaultdict
    fn,vc=semi.engine8()
    sig=sv.prev.compiled[0]
    tape=vc(lambda d:dict(mode='cool'))('SMH',sig,None)
    out=defaultdict(list)
    prev=age=0;month=None;weak=False
    for day,series in sig.items():
     x=series['SMH'];bull=x['bull'];above=x['above200'];dd=x['dd'];deep=dd>=(.20 if bull else .40)
     if bull and x['relative']<0:weak=True
     elif month!=day[:7]and x['relative']>=0:weak=False
     month=day[:7]
     a=0 if x['flip']else age
     state,asset,w,t=tape[day]
     d={'bull':bull,'above':above,'dd15':dd>=.15,'deep':deep,'top':x['top'],'locked':state=='TOP','weak':bull and weak,'bubble':x['bubble'],'fall':not x['rising20'],'rebound':not above and not deep and dd>=.15 and x['above20'],'fast':not above and not deep and dd>=.15 and x['rising20'],'coldOnly':not bull and not deep and a==1 and x['rising20'] and state.startswith('WAIT'),'add':state.startswith('ADD'),'clamp':state=='DEFENSE','alt':x['above20']!=x['rising20'],'weakOnly':bull and weak and x['relative']>=0,'cut':day in sv.prev.shared['overlays'][0]}
     if day in ds[:-1]:
      for k,x0 in d.items():out[k].append(bool(x0))
     age=0 if asset=='SOXL'else min(2,1+a)
    mem=(None,0,False,None);n=0
    for day,row in sig.items():
     mem,out0=lean_day(mem,day,row['SMH'])
     assert out0==tape[day]
     n+=1
    assert n==2499
    def count(f):
     a=np.array(f,dtype=int);ix=np.flatnonzero(a);g=[];last=-21
     for i in ix:
      if i-last>=21:g.append(ds[i]);last=i
     return int(a.sum()),int(sum(np.diff(np.r_[0,a])>0)),len(g),len(set(q[:4]for q in g)),int(a[982:].sum())
    
    rows=[]
    for k,a0 in out.items():
        for side,mask in [('on',a0),('off',np.logical_not(a0))]:
            n,r,g,y,p=count(mask)
            rows.append(dict(signal=k,side=side,n=n,starts=r,gap21=g,years=y,post=p,checked=2499))
    save('support',rows)

