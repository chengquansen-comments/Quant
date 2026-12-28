"""JLC62: causal reversals one whole historical block at a time."""
from .z8_jla_panel import *
def single9(k):return path9('events-'+k.lower())
def run(k):
    assert k in trio
    f=single9(k);prior_run=rcase(k,parent)
    a=all8[k];cr,se,vote=a
    try:
        lock9(f,'events-'+k,{k:family9[k]},dict(hypothesis='若优势分布于多个阶段，每次恢复正式版单段后两档终值和Calmar应保持改善。未清库存延续，不能只扣当期损益。用所有13个原事件段，无新回撤阈值。',baseline=parent,fromDay=d34[0],parameters=a),[support,sm,cy,D5,follow,prev.auditdir,prior_run])
        boot();fn,_=sem.engine8()
        source=asset7.shrink(jm.data0()[0]) if cr!='same'else None
        prev_omit=data(prior_run,'omit')
        out=[]
        for c in cost:
            base=ledger(c,parent);full=read9(c,k)
            baseline=perf(base,base,0,1300)
            for ix,(l,h)in enumerate(old.blocks):
                bands=[(l,h)]
                row=next((v for v in prev_omit if v['cost']==c and json.loads(v['events'])==[[l,h]]),None)
                if row:
                    x=dict(np.load(prior_run/row['file']))
                    file=(prior_run/row['file']).relative_to(R).as_posix()
                else:
                    switch={d34[t]:'exact'for t in range(l,h)}
                    z=fn((c,se,'normal',switch))
                    tag=f'V{ix}'
                    store(f/f'{c}-{tag}.npz',x=z['x'][-1301:],e=z['exp'][-1301:])
                    custom=d.locally(industry.__wrapped__,V=f)(c,tag)
                    weights=None
                    if source is not None:
                        spans=[(d34[l]if l else '0001-01-01',d34[h]if h<1300 else '9999-12-31')]
                        sig=cm.unified(source,cr,spans)
                        weights=asset7.targets(c,sig)
                    x=loan.allocate(c,a,off=bands,coin_override=weights,leg_override=custom)
                    name=f'{c}-event{ix}.npz'
                    store(f/name,**{q:x[q]for q in ['nav','cal','book','goal','limits','decision','core','prior']})
                    file=(f/name).relative_to(R).as_posix()
                np.testing.assert_allclose(x['nav'][:l+1],full['nav'][:l+1],rtol=1.e-10,atol=1e-6)
                m=perf(x,base,0,1300);delta=m['calmar']-baseline['calmar']
                out.append(dict(key=k,cost=c,ix=ix,first=d34[l],last=d34[h],l=l,h=h,
                                relative=m['relative'],calmar=m['calmar'],cmDelta=delta,cagr=m['cagr'],dd=m['dd'],
                                n20=m['n20'],deep=m['deep'],positive=int(m['relative']>0 and delta>0),
                                logDelta=np.log(full['nav'][-1]/x['nav'][-1]),netBlock=edge(full,base)[l:h].sum(),
                                replayed=int(row is None),file=file,sha256=digest(R/file)))
                print(k,c,ix,round(delta,4),flush=True)
        rowsave(f,'single.csv',out);finish(f,dict(orders=False,forward=0));print(verified(f))
    except Exception as e:record_failure(f,e);raise
if __name__=='__main__':run(sys.argv[1])

