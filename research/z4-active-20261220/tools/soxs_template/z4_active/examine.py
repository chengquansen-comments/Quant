"""Shared audit plus paired idle-budget comparisons."""
from active import *
import time
PAIRS=[('O0','N1'),('N1','N2'),('O0','N2'),('O0','N3'),('O0','N4'),('N3','N4'),
       ('N2','N5'),('N2','N6'),('N5','N6'),('N3','N5'),('N4','N6'),('N2','N7'),('N7','N8'),('N6','N8'),('O0','N8')]
def family(results):
    old=unpack(SUP,'matrix');prior=read_json(SUP/'effects.json')['keys']
    family={}
    for scope,keys in [('local',FAMILY_N[1:]),('cumulative',prior+FAMILY_N[1:])]:
        mats={}
        for c in COST:
            m=rates(np.column_stack([results[c][k]['path']['nav'] for k in FAMILY_N[1:]]))[126:]
            mats[c]=m if scope=='local' else np.column_stack([old[c],m])
            assert mats[c].shape==(1174,len(keys))
        pack(HOME,'matrix-'+scope,mats)
        pbo={}
        for blocks in (6,8):
            study=audit.audit.pbo(mats,blocks,keys);ties=0
            for v in study['splits']:
                ix=np.concatenate([np.array_split(np.arange(1174),blocks)[j] for j in v['in_blocks']])
                score=np.minimum(*[audit.audit.batch_calmar(m[ix]) for m in mats.values()])
                ties+=int(np.count_nonzero(np.isclose(score,score.max(),rtol=0,atol=1e-12))>1)
            pbo[str(blocks)]=study|dict(ties=ties)
        family[scope]=dict(keys=keys,pbo=pbo,dsr={k:{c:audit.dsr(m,keys.index(k),len(keys)) for c,m in mats.items()} for k in FAMILY_N[1:]})
    return family
def attribution(ds,c,book):
    state=unpack(HOME,c+'-state');cut=ds.index(HYPE)
    live=np.array(state['signal'])[:-1]
    events=read_json(HOME/'protocol.json')['parameters']['events']
    summary={};pairs={};plans={}
    cols=['BTC','ETH','SOL','HYPE','V7_net','funding','fees']
    for k,q in book.items():
        info=unpack(HOME,c+'-'+k+'-plan')
        plans[k]=tuple(np.array(info[j]) for j in ('targets','credit','late'))
        flow=np.array(info['flow'])[:-1]
        cap=np.array(info['cap'])[:-1]
        w=plans[k][0][:-1];pos=np.array(q['actual'])
        used=cap+flow.sum(1)-flow.sum(2)
        held=np.vstack([np.array(state['held'][0][:4]),abs(pos[:-1])>1e-12])
        assert not np.any((flow.sum(2)[:,:4]>1e-12)&held)
        idle=(cap*~live).sum(1)
        qty=flow.sum((1,2))
        assert np.allclose((used*~live).sum(1),idle-qty,atol=1e-10)
        gross=np.sum(abs(w),1)
        st=summary[k]=dict(intervals=int((qty>0).sum()),share=qty.mean(),max=qty.max(),capital_idle=idle.mean(),
             unused=(idle-qty).mean(),fraction=qty.sum()/idle.sum(),allocated=used.mean(0),
             capital=cap.mean(0),transfers=flow.mean(0),cross=(flow[:,:4,4:].sum()+flow[:,4:,:4].sum())/len(qty),
             days_held=(abs(pos)>1e-12).sum(0),held=abs(pos).mean(0),requested=abs(w).mean(0),
             rejected=info['rejected'],adjustments=len(info['reviews']),guarded=int((np.array(info['scale'])[:-1].min(1)<1-1e-10).sum()),
             v7_turn=sum(info['semi_turn'][:-1]),log_parts=np.sum(q['log_parts'],axis=0))
        st['segments']=[]
        for u,v in [(0,cut),(cut,len(qty))]:
            seg=used[u:v]
            st['segments'].append(dict(mean=qty[u:v].mean(),untriggered=(seg*~live[u:v]).sum(1).mean(),
                 crypto=seg[:,:4].sum(1).mean(),crypto_relative=np.mean(seg[:,:4]/np.maximum(seg[:,:4].sum(1)[:,None],1e-12),0),
                 capital=seg.mean(0),held=abs(pos[u:v]).mean(0)))
    for left,right in PAIRS:
        b=book[left];q=book[right]
        delta=np.array(q['log_parts'])-b['log_parts']
        blocks={ds[u]:float(delta[u:v].sum()) for u,v in events}
        totals=delta.sum(0)
        assert abs(np.log(q['path']['nav'][-1]/b['path']['nav'][-1])-totals.sum())<1e-8
        pairs[left+'_'+right]=dict(log=totals.sum(),parts=totals,relative=np.expm1(totals.sum()),
            pre=delta[:cut].sum(),post=delta[cut:].sum(),events=blocks,concentration=audit.concentration(blocks),
            without_best=totals.sum()-max(blocks.values()),without_worst=totals.sum()-min(blocks.values()),
            matched=normalize(q['path'],b['path'],ds,COST[c]),
            years={str(t):delta[np.array([int(day[:4])==t for day in ds[1:]])].sum(0) for t in range(2021,2027)})
    return dict(legs=s.LEGS,columns=cols,capital=summary,pairs=pairs),plans
def run():
    ds=unpack(PANEL,'clock')['dates'];_,days,data=tape.load(ds);assert days==ds
    for j in range(450):
        if (HOME/'stress-N8-120.json.gz').exists():break
        time.sleep(2)
    res={c:{k:unpack(HOME,c+'-'+k) for k in FAMILY_N} for c in COST}
    fam=family(res)
    jm.write_frozen(HOME/'family.json',clean(fam))
    summary={};details={};tables={}
    for c,t in res.items():
        summary[c]=account(ds,c,t|{'A0':t['O0']});summary[c].pop('A0')
        details[c],tables[c]=attribution(ds,c,t)
    jm.write_frozen(HOME/'attribution.json',clean(details))
    pack(HOME,'comparisons',summary)
    print('statistics ready',flush=True)
    # Same swapping, clock and walk-forward tests as the previous release.
    def bind_audit(fn):
        return FunctionType(fn.__code__,fn.__globals__|dict(PATH=HOME,NODES=CENTRE,NEAR=NEIGH,KEYS=FAMILY_N))
    replay=bind_audit(checks.checks)(ds,data,tables,res,summary)
    pack(HOME,'replays',replay)
    gates=bind_audit(checks.evaluate)(summary,fam,replay)
    jm.write_frozen(HOME/'gates.json',clean(gates))
if __name__=='__main__':run()

