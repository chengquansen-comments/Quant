"""Account for every log wealth difference using realized simulated contributions."""
from layers import *
COLUMNS=['BTC','ETH','SOL','HYPE','V7_net','funding','fees']
def edges():
    return list(zip(ORDER,ORDER[1:]))+[('O0',k) for k in ['E','I7','RP','HRP','FAC']]+[('E',j) for j in ['I7','RP','HRP','FAC']]+[(k,a) for k,a in LINK.items()]+[('O0',a) for a in LINK.values()]
def shapley(keys,logs):
    result=[]
    for b in [1,2,4]:
        deltas=[]
        for perm in permutations([1,2,4]):
            i=sum(perm[:perm.index(b)])
            deltas.append(logs[keys[i+b]]-logs[keys[i]])
        d=np.array(deltas)
        result.append(dict(mean=d.mean(0),by_order=d,wealth=d.sum(1),min=d.sum(1).min(),max=d.sum(1).max(),total=d.sum(1).mean()))
    np.testing.assert_allclose(sum(u['mean'] for u in result),logs[keys[7]]-logs[keys[0]],atol=1e-9)
    return result
def explain(c):
    clock=unpack(PANEL,'clock');ds=clock['dates'];cut=ds.index(HYPE)
    px=np.array(clock['ratio'])[:,:4]-1
    target=unpack(PATH,c+'-targets')
    signal=np.array(unpack(PANEL,c)['signal'])
    prior=unpack(STUDY,c+'-plans')
    results={k:unpack(PATH,c+'-'+k) for k in RESEARCH}
    results.update({a:unpack(PATH,c+'-historical-'+a) for a in LINK.values()})
    blocks=read_json(PATH/'protocol.json')['parameters']['events']
    acct={};daily={};logs={}
    for k,q in results.items():
        w=np.array(target['details'][k]['targets'] if k in RESEARCH else prior[k][0])[:-1]
        a=np.array(q['actual']);L=np.array(q['log_parts'])
        y=np.array(q['path']['nav']);np.testing.assert_allclose(L.sum(1),np.diff(np.log(y)),atol=1e-10)
        logs[k]=L.sum(0)
        attrib=dict(execution=q['execution'],metrics=q['metrics'],log_parts=logs[k],
            pre=L[:cut].sum(0),post=L[cut:].sum(0),requested=abs(w).mean(0),held=abs(a).mean(0),
            requested_gross=abs(w).sum(1).mean(),gross_held=np.mean(abs(a).sum(1)),budget_split={})
        if k in RESEARCH:
            item=target['details'][k];coef=np.array(item['coef'])[:-1]
            attrib.update(mean_coef=coef.mean(0),guard_cut_days=int((np.array(item['scale'])[:-1,:4].min(1)<1-1e-9).sum()),
                semi_turn=sum(item['turn'][:-1]),rebalances=len(target['trades'].get(k,[])),
                prefix_coefs=coef[:cut].mean(0),suffix_coefs=coef[cut:].mean(0))
            for name,ids in [('pre',slice(None,cut)),('post',slice(cut,None))]:
                funds=coef[ids,:4]/coef[ids,:4].sum(1)[:,None]
                inactive=signal[ids] if name=='pre' else signal[cut:-1]
                attrib['budget_split'][name]=dict(crypto=funds.mean(0),untriggered=np.mean((funds*(inactive==0)).sum(1)),
                    instrument_exposure=w[ids].mean(0),active=(inactive>0).sum(0),actual=abs(a[ids]).mean(0))
            if 'extra_fee' in q:attrib.update(extra=q['extra_fee']['metrics'],native=q['native']['metrics'],late=q['delay']['metrics'])
        acct[k]=attrib;daily[k]=L
    diff={}
    for k,j in edges():
        v=daily[j]-daily[k];y=v.sum(1)
        lines={ds[u]:dict(end=ds[t],total=y[u:t].sum(),parts=v[u:t].sum(0)) for u,t in blocks}
        lows=np.argsort([p['total'] for p in lines.values()])
        diff[k+'_'+j]=dict(total=y.sum(),parts=v.sum(0),pre=v[:cut].sum(0),post=v[cut:].sum(0),
          change_cagr=acct[j]['metrics']['cagr']-acct[k]['metrics']['cagr'],events=lines,
          omit_worst=y.sum()-list(lines.values())[lows[0]]['total'],
          worst=sorted(lines,key=lambda a:lines[a]['total'])[:3],
          negative_periods=sum(int(u['total']<0) for u in lines.values()),
          by_year={str(t):v[np.array([int(d[:4])==t for d in ds[1:]])].sum(0) for t in range(2021,2027)})
    oldbook=read_json(f.RUN/'ledger.json')['paths'][c]
    hist={k:stats(ds,oldbook[k]) for k in [f.case(0,1,1,-1),f.case(0,1,1,20),f.case(1,1,1,-1),FULL]}
    return dict(columns=COLUMNS,accounts=acct,changes=diff,outer=shapley(OUTER,logs),inner=shapley(INNER,logs),historical=hist)
if __name__=='__main__':
    jm.write_frozen(PATH/'explain.json',clean({c:explain(c) for c in COST}))

