"""Coin-anonymous state, competition and BTC routing kernel. No external state, dates are ordered completed sessions."""
from math import fsum
import numpy as np
from .z8_jmq_auction import clear
from .z8_jmn_kernel import route

def breadth(alarm):
    a=sum(bool(v[0])for v in alarm)
    b=sum(bool(v[1])for v in alarm)
    return bool(a and b and sum(any(v)for v in alarm)>=2)

def run(days,market,btc,series,opens,opt):
    """The axis has no special slots. A price history and an eligibility date travel together."""
    n=len(series)
    old=np.zeros(n);heat=[False]*n;soft=[False]*n;pause=[0]*n;unlock=[0.]*n;div0=[False]*n
    ready=[False]*n;reverse=[False]*n;gate=np.zeros(n);rise=[0]*n
    stop=repair=0;prev=False;last=False;retained=1.;idle=0
    steps=opt['pace'];cap=opt['cap'];btcf=0.;history=[];book={}
    for i,t in enumerate(days):
        r=market[t];zone=r['state'];normal=zone=='normal';bottom=zone in ('floor','spot_only')
        limit={'normal':3.,'floor':1.5,'spot_only':1.5,'bear':.5}[zone]
        eligible=[k for k in range(n) if opens[k]<=t and t in series[k] and series[k][t]['ready']]
        bid=np.zeros(n);vol=np.zeros(n);strength=np.zeros(n);tail=[];below=0;restored=0
        riskflags=[btc[t]['alarm']];severe=0;weak=0
        for j in eligible:
            x=series[j][t]
            riskflags.append(x['alarm']);tail.append(x['sigma']);below+=int(x['below']);restored+=int(x['recovered'])
            hit=(x['p_z']>=.95 and x['z']>0 and x['expand'])
            heat[j]=normal and (hit or (heat[j] and x['z']>0))
            flag=heat[j] and x['newHigh'] and x['peakRank']>=.75 and x['p_rsi']<x['peakRank']
            if not heat[j]:pause[j]=0
            elif i<pause[j] and x['price']>unlock[j]:pause[j]=0
            elif i>=pause[j] and flag and not div0[j]:
                pause[j]=i+5;unlock[j]=x['price']*(1+x['vol'])
            div0[j]=flag
            warning=normal and ((x['p_weak']<=.20 and x['weak']<0) or (x['cross'] and x['p_volume']>=.75))
            weak+=int(warning)
            if normal:
                bid[j]=0. if i<pause[j] else .25 if warning or soft[j] else (1.5 if heat[j] else .7)
            elif bottom:
                bid[j]=.25+.5*x['p_rel']
            elif r['probe']:bid[j]=.25
            soft[j]=bool(warning and i>=pause[j])
            if bottom:
                if ready[j] and x['inside'] and x['fall'] and x['p_adx']<.5:reverse[j]=True
                if not x['inside']:reverse[j]=False
                ready[j]=bool(x['hit'] and x['p_rsi']>.75 and x['p_adx']<.50 and not reverse[j])
            else:ready[j]=reverse[j]=False
            if reverse[j]:severe+=1
            # First confirmation is a small trim; persistent failure reduces further.
            if not bottom:
                gate[j]=0.;rise[j]=0
            elif reverse[j]:
                if gate[j]==0:gate[j]=steps
                elif x['fall']:gate[j]=min(1.,gate[j]+steps)
                rise[j]=0
            else:
                rise[j]=rise[j]+1 if x['rising'] else 0
                if rise[j]>=2:gate[j]=max(0.,gate[j]-steps)
            bid[j]*=1.-gate[j]
            vol[j]=1./max(x['vol'],1.e-6)
            strength[j]=min(2*x['p_own']-1,2*x['p_rel']-1)
        trigger=breadth(riskflags)
        if zone not in ('normal','spot_only') or not any(bid):
            stop=repair=0
        elif stop:
            repair=repair+1 if restored==len(eligible) else 0
            if i>=stop or repair>=2:stop=repair=0
        elif trigger and not prev:stop=i+20
        prev=trigger
        if stop or r['blocked']:bid[:]=0.
        if opt['pool']=='top':amount=fsum(sorted(bid)[-2:])
        elif opt['pool']=='avg':amount=2*fsum(bid)/max(2,len(eligible))
        else:amount=limit
        amount=min(limit,amount)
        slots=np.minimum(bid,limit*cap)
        v=vol if opt['vol'] else (vol>0).astype(float)
        initial=clear(amount,bid*v,slots)
        if opt['redirect']:
            # Weak positions release part of permission. Only a positive same-rule score may compete.
            cut=.35*np.maximum(0.,-strength)
            after=initial*(1-cut)
            room=np.maximum(0.,np.minimum(slots,initial*1.35)-after)
            after+=clear(max(0.,fsum(initial)-fsum(after)),np.maximum(strength,0.)*bid*v,room)
        else:after=initial
        # All assets share the same size limit and permitted daily change. Veto, zero or tighter permissions dominate.
        step=limit*cap*steps
        nxt=old+np.clip(after-old,-step,step)
        nxt=np.minimum(nxt,slots)
        if fsum(nxt)>amount:nxt*=amount/fsum(nxt)
        nxt=np.maximum(0.,nxt)
        # An all-member rotation signal, with no fixed donor and no fixed BTC peer.
        rot=False;rotScore=0.;gross=fsum(nxt)
        if normal and gross>0:
            edge=fsum(nxt[j]*series[j][t]['ret10'] for j in eligible)/gross
            rotScore=fsum(nxt[j]*series[j][t]['p_excess'] for j in eligible)/gross
            if opt['rotate']=='rank':rot=rotScore>=.90 and edge>0.
            if opt['rotate']=='original':
                from collections import deque
                queue=deque(history);_,rot=route(queue,t,edge,0.,('noAbsolute',));history=list(queue)
        btcf=(max(0.,min(1.,btcf+(steps if rot else -steps))) if normal and gross else 0.)
        btcW=.85*gross*btcf
        preRotation=nxt.copy()
        nxt*=1.-btcf
        if r['reserve']:btcW=min(.75,1.5-fsum(nxt))
        gross=fsum(nxt)+btcW
        left=bool(btc[t]['warn'] and below*2>=len(eligible) and gross>=.75)
        early=.90 if gross and (left or last) else 1.;last=left
        shock=max(btc[t]['pressure'],sorted(tail)[-2] if len(tail)>=2 else 0.)
        risk=max(0.,min(1.,(shock-1.25)/1.75))
        retained=min(1.-risk,retained+.5) if zone=='floor'and gross>0 else 1.
        factor=min(early,retained)
        nxt*=factor;btcW*=factor
        idle=idle+1 if r['bounce'] and gross==0 and not r['blocked'] else 0
        if idle>=2:btcW=.5
        assert min(nxt)>=0 and max(nxt)<=limit*cap+1.e-10
        assert fsum(nxt)+btcW<=(limit if zone!='bear'else 1.5)+1.e-10
        if r['blocked'] or stop:assert btcW+fsum(nxt)==0
        # Keep pre-rotation state separate from the BTC switch, so continued rotation can unwind gradually.
        old=preRotation*factor
        book[t]=(np.r_[btcW,nxt],(amount,weak,severe,float(stop>0),risk,rotScore,float(rot),btcf,early,retained))
    return book

