from layers import *
def simulation(data,ds,plan,c,ref,risk,tag='normal',native=False):
    w,v,late=plan
    st,l=engine.replay(data,ds,w,None if native else late if tag=='delay' else v,COST[c],FULL,tag=tag,full=True,risk=risk)
    rows=l.pop('ledger');l.pop('orders');l.pop('events');l.pop('fills')
    st.update(turn=sum(u[11]/u[2] for u in rows),fee=-sum(u[10] for u in rows),funding=sum(u[9] for u in rows))
    result=dict(path=l,metrics=stats(ds,l,ref),execution=st)
    if not native and tag=='normal':
        parts=np.array([u[7][:4]+[u[8],u[9],u[10]] for u in rows])
        ix=np.cumsum([(date.fromisoformat(v)-date.fromisoformat(u)).days for u,v in zip(ds,ds[1:])])
        pnl=np.add.reduceat(parts,np.r_[0,ix[:-1]],axis=0)/np.array(l['nav'][:-1])[:,None]
        r=rates(l['nav'])
        np.testing.assert_allclose(pnl.sum(1),r,rtol=0,atol=5e-11)
        result.update(log_parts=pnl*np.divide(np.log1p(r),r,out=np.ones_like(r),where=r!=0)[:,None],
          actual=np.array([np.multiply(u[5][:4],u[6][:4])/u[4] for u in rows])[ix-1])
    return result
def run():
    seed()
    ds,args=d.prepare();_,dates,data=tape.load(ds);assert dates==ds
    sl,nd,native=engine.calendar('native',dict(dates=ds))
    for c in COST:
        table,info=plans(c,args[c],ds)
        ref=np.array(unpack(STUDY,c+'-A0')['path']['nav'])
        for k in KEYS:
            target=c+'-'+k
            if (PATH/(target+'.json.gz')).exists():continue
            w,v,late=table[k];deep=k in ['O0']+NODES
            q=simulation(data,ds,table[k],c,ref,deep)
            if k=='O0':np.testing.assert_allclose(q['path']['nav'],ref,rtol=1e-11)
            if deep:
                st,l=execute(data,ds,table[k],c,'delay')
                q['delay']=dict(metrics=stats(ds,l),path=l,execution=st)
                st,l=execute(native,nd,(w[sl],None,None),c,native=True,risk=True)
                q['native']=dict(metrics=stats(nd,l),path=l,execution=st)
                st,l=execute(data,ds,(w,v-COST[c]*info[k]['turn'][:-1],late),c)
                q['extra_fee']=dict(metrics=stats(ds,l),path=l)
            pack(PATH,target,q)
            print(c,k,round(q['metrics']['cagr'],4),round(q['metrics']['calmar'],3),flush=True)
        archived=unpack(STUDY,c+'-plans')
        for key in LINK.values():
            q=simulation(data,ds,tuple(map(np.array,archived[key])),c,ref,False)
            np.testing.assert_allclose(q['path']['nav'],unpack(STUDY,c+'-'+key)['path']['nav'],rtol=1e-11)
            pack(PATH,c+'-historical-'+key,q)
if __name__=='__main__':run()
