"""MS15. Fixed-pair statistics, paired blocks, cycle diagnostics and exact historical interventions."""
from .z8_msf_design import *
from . import z8_msf_switch as trade

def resample(edge,k,l,seed):
    # Circular paired moving blocks on paired log wealth changes. Preserve serial correlation within each block.
    n=len(edge);ref=np.r_[edge,edge]
    s=np.r_[0.,ref.cumsum()]
    rng=np.random.default_rng(seed)
    ns,last=divmod(n,l)
    starts=rng.integers(n,size=(k,ns+1))
    a0=starts[:,:-1];b0=starts[:,-1]
    cumulative=(s[a0+l]-s[a0]).sum(1)+s[b0+last]-s[b0]
    intervals=np.expm1(np.quantile(cumulative,[.025,.5,.975]))
    return dict(low=intervals[0],central=intervals[1],high=intervals[2],positive=(cumulative>0).mean(),blocks=n/l)
def measure_cycle(emit,c,period,phase,l,r,values,edge):
    labels=values[l-CUT:r-CUT];subset=edge[l:r];check0=0.
    for n,key in enumerate(['wood','fire','weaken','contract','mixed']):
        i=-1 if n==4 else n
        mask=labels==i;v=subset[mask]
        if not len(v):continue
        runs=int(sum(np.diff(np.r_[0,mask].astype(int))==1))
        emit('cycle',cost=c,period=period,phase=phase,state=key,n=int(mask.sum()),episodes=runs,
              netBP=1.e4*v.sum(),meanBP=1.e4*v.mean(),changed=int((abs(v)>1.e-10).sum()))
        check0+=sum(v)
    np.testing.assert_allclose(check0,sum(subset),atol=1.e-10)
def outlook(emit,c,period,labels,edge):
    for kind in ['expanding','rolling']:
        for ix in range(504,len(edge),126):
            low=0 if kind=='expanding'else max(0,ix-505)
            until=ix-1;end=min(ix+126,len(edge))
            scores=[]
            for code in range(4):
                mask=labels[low:until]==code
                assert mask.any()
                scores.append(edge[low:until][mask].mean())
            unconditional=edge[low:until].mean()
            for state in range(4):
                y=edge[ix:end][labels[ix:end]==state]
                if not len(y):continue
                score=scores[state]
                emit('transfer',cost=c,period=period,method=kind,state=state,
                     trainingStart=dates[low+CUT],trainingEnd=dates[until+CUT],
                     first=dates[ix+CUT],last=dates[end+CUT],n=len(y),prediction=score,reference=unconditional,
                     observed=y.mean(),hit=int(score*y.mean()>0),baseHit=int(unconditional*y.mean()>0),
                     sqExcess=sum((y-score)**2-(y-unconditional)**2))
def run():
    check(P)
    lock(Q,'15',[D,P,ms.Q,ms.U,ms.WX,h.K,h.J],dict(pairs=pairs,events=read_json(D/'protocol.json')['parameters']['events'],
        diagnostic='复用旧协议的木火分类和配平水指标。三个时钟分别评价，2/3与全部一致另报。按首504期训练、隔1期、锁126期，用各状态平均净对数增量预测下一窗和无条件均值比较，不执行信号。固定配对时序外推和首尾非重叠窗口，依据历史归档重算。联合自举三窗口，不能代替独立前瞻。'))
    out={}
    def emit(table,**r):out.setdefault(table,[]).append(r)
    wx=np.load(ms.WX/'clock.npz');labels=np.stack([wx['mix'+str(t)][:-1]for t in (5,21,42)])
    assert list(wx['dates'])==dates[CUT:]
    counts=np.stack([np.sum(labels==i,axis=0)for i in range(4)])
    state={'5/21':labels[0],'21/63':labels[1],'42/126':labels[2]}
    state.update({str(i)+'/3':np.where(counts.max(0)>=i,np.argmax(counts,axis=0),-1)for i in (2,3)})
    prespec=read_json(D/'protocol.json')['parameters']['bootstrap']
    cases=read_json(P/'selection.json')
    for c in COST:
        data={k:get(c,k)for k in id0}
        x=data['D'];y=data['A']
        edge=series(x)-series(y)
        baselegs=raw(c,'D');reflegs=raw(c,'A')
        for ph,(l,r)in spans.items():
            for k in data:
                v=data[k]
                stats=a.stat(v,y,l,r)
                emit('metrics',cost=c,key=k,id=id0[k],phase=ph,start=dates[l],end=dates[r],n=r-l,**stats)
            # Attribute log wealth and fixed-notional net cash independently.
            def decomp(vals):
                A,B,C,D=[vals[k]for k in 'ABCD']
                t=.5*((C-A)+(D-B));g=.5*((B-A)+(D-C))
                np.testing.assert_allclose(t+g,D-A,atol=1.e-10)
                return dict(rank=t,tilt=g,interaction=(D-C)-(B-A),total=D-A,
                       rank_without=C-A,rank_with=D-B,tilt14=B-A,tilt105=D-C)
            emit('decomposition',cost=c,phase=ph,measure='log',**decomp({k:sum(series(v)[l:r])for k,v in data.items()}))
            for i,k0 in enumerate(['crypto','v7','third']):
                emit('decomposition',cost=c,phase=ph,measure=k0,**decomp({k:sum(v['rows'][l:r,i])*S for k,v in data.items()}))
            if ph in ['full','pre','post']:
                for k in ('A','R','JLR96'):
                    ref=data[k]
                    for length in [126,252]:
                        for tail in [False,True]:
                            s=rb.windows(dates[l:r+1],x['nav'][l:r+1],ref['nav'][l:r+1],length,tail)
                            emit('windows',cost=c,phase=ph,ref=k,length=length,tail=int(tail),n=s['count'],wins=s['wins'],
                                joint=sum(q['joint']for q in s['rows']),result=s['status'])
                            for row in s['rows']:emit('periods',cost=c,phase=ph,ref=k,length=length,tail=int(tail),**row)
                emit('splitMatch',cost=c,phase=ph,**a.matched(x,y,l,r))
                for length in prespec['blocks']:
                    emit('bootstrap',cost=c,phase=ph,width=length,**resample(edge[l:r],prespec['draws'],length,prespec['seed']+length+l))
            if ph in ['original','dual','post']:
                emit('five',cost=c,phase=ph,**ms.five(x,y,baselegs,reflegs,l,r))
                for period,phaseids in state.items():measure_cycle(emit,c,period,ph,l,r,phaseids,edge)
        for period,q in list(state.items())[:3]:outlook(emit,c,period,q,edge[CUT:])
        for i in range(N):
            emit('daily',cost=c,day=dates[i],end=dates[i+1],
                 **{k:data[k]['nav'][i+1]for k in id0},crypto=(x['rows'][i,0]-y['rows'][i,0])*S,
                 v7=(x['rows'][i,1]-y['rows'][i,1])*S,third=(x['rows'][i,2]-y['rows'][i,2])*S)
        dt=dates[1:]
        for name,labels0 in [('year',[t[:4]for t in dt]),('quarter',[t[:4]+'Q'+str((int(t[5:7])-1)//3+1)for t in dt])]:
            vals={}
            for t in sorted(set(labels0)):
                idx=np.array(labels0)==t
                v=edge[idx].sum();vals[t]=float(v)
                cash=(x['rows'][idx,:3]-y['rows'][idx,:3]).sum(0)*S
                emit('calendar',cost=c,by=name,period=t,n=int(idx.sum()),gain=v,relative=np.expm1(v),
                   without=np.expm1(edge[~idx].sum()),crypto=cash[0],semi=cash[1],third=cash[2])
            emit('concentration',cost=c,unit=name,**rb.concentration(vals))
        for k in ('01','02'):
            for s in book.scenes[1:]:
                chk=book.original(c,k,s)
                if k=='01':continue
                for label in ['01','R','JLR96']:
                    ref=book.original(c,'01',s)if label=='01'else eng.anchored(c,'R'if label=='R'else 'B',s)
                    emit('stress',cost=c,scene=s,ref=label,**a.stressrow(chk,ref,s))
        for k1,k0 in [('A','B'),('C','D')]:
            l0=raw(c,k0);l1=raw(c,k1)
            emit('drift',cost=c,base=k1,withTilt=k0,
                maxGoalDiff=max(abs(l0['goal'][:,:4].sum(1)-l1['goal'][:,:4].sum(1))),
                maxHeldDiff=max(abs(l0['core'][:,:4].sum(1)-l1['core'][:,:4].sum(1))),
                thirdDays=int(sum(abs(l0['third']-l1['third'])>1.e-10)))
        events=rec(P/f'{c}-events.csv')
        owned={v['tag']:float(v['effect'])for v in events}
        emit('concentration',cost=c,unit='switch',**rb.concentration(owned))
        v=10000.*(sum(owned.values())-sum(series(x)-series(data['B'])))
        emit('nonadditive',cost=c,sumMinusActualBP=v)
        for k in ('A','R','JLR96'):
            compare=data[k]
            for measure,l in [('full',0),('pre',0),('post',LAUNCH)]:
                high=LAUNCH if measure=='pre'else N
                row=trade.compare(x,compare,measure)
                emit('relative',cost=c,ref=k,**row)
    for f0,rows in out.items():ms.tab(Q/(f0+'.csv'),rows)
    close(Q,roles=bindings,qualifies=False)
if __name__=='__main__':
    try:run()
    except Exception as e:fail(Q,e);raise
