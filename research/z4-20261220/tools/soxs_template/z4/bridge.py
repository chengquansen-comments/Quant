"""Unranked structural control: change only the split, keep four-unit convention and guard."""
from review import *
BRIDGE=ROOT/'z4-bridge_20261220'
def run():
    clock=unpack(PANEL,'clock');ds=clock['dates'];cut=ds.index(HYPE)
    proto=read_json(STUDY/'protocol.json')
    proto.update(strategy_id='Z4-B',baseline='Z4-A1@0.1.0',scoring='观察A1结果后追加的机制核验，不选参。固定同一单位、保护、V7分量调仓费和执行。仅将七/八腿等额替换为原大类比例再类内等分。比较双成本Calmar、自然日回撤、资金占比和原生表现。附把B计入搜索族的敏感性。')
    proto['data_visibility'].update(code=digest(Path(__file__)),a1={c:digest(STUDY/(c+'-A1.json.gz')) for c in COST})
    freeze(BRIDGE,proto)
    _,_,data=tape.load(ds);sl,nd,native=engine.calendar('native',dict(dates=ds))
    report={};navs={}
    for c in COST:
        row=unpack(PANEL,c);signed=np.array(row['signed'])[:,4:,4:]
        shares=np.array(read_json(s.RUN/'ledger.json')[c]['shares'])
        assert np.max(abs(shares.sum(1)-1))<1e-7
        raw=np.array(row['signal'])
        legs=np.repeat(shares,4,axis=1);legs[:cut,:3]*=4/3;legs[:cut,3]=0
        coef=legs*1.05
        w=np.column_stack([raw*coef[:,:4],np.einsum('ij,ijk->ik',coef[:,4:],signed)])
        scale=np.minimum(1,.85/np.maximum(g.stress(w,g.SEVERE,SEED,engine.TABLE),1e-6))
        w*=scale[:,None];coef*=scale[:,None]
        def semi(q):
            inc=np.sum(abs(np.diff(q,axis=0,prepend=q[:1]))*abs(signed).sum(2),1)
            return (q[:-1]*np.array(row['unit'])[:,4:]).sum(1)-COST[c]*inc[:-1]
        v=semi(coef[:,4:]);late=semi(np.vstack([coef[0],coef[:-1]])[:,4:])
        st,l=execute(data,ds,(w,v,late),c,risk=True)
        t,a=execute(native,nd,(w[sl],None,None),c,native=True,risk=True)
        ref=unpack(STUDY,c+'-A1')['path']
        navs[c]=rates(l['nav'])[126:]
        pack(BRIDGE,c,dict(shares=shares,coef=coef,w=w,v=v,path=l,execution=st,native=a,native_execution=t))
        report[c]=dict(metrics=stats(ds,l,np.array(ref['nav'])),native=stats(nd,a),shares=shares.mean(0),a1=stats(ds,ref),
          windows={f'{u}-{q}':audit.windows(ds[126:],np.array(ref['nav'][126:]),np.array(l['nav'][126:]),u,q) for u in [126,252] for q in [True,False]})
    family=read_json(STUDY/'family.json')['cumulative']['keys']
    matrices={c:np.column_stack([u,navs[c]]) for c,u in unpack(STUDY,'returns-cumulative').items()}
    report['sensitivity']={str(i):audit.audit.pbo(matrices,i,family+['Z4-B@0.1.0']) for i in [6,8]}
    report['dsr']={j:{c:audit.dsr(m,family.index(j),len(family)+1) for c,m in matrices.items()} for j in CENTERS}
    finish(BRIDGE,report,['# Z4-B@0.1.0 与 Z4-A1@0.1.0','仅作结构归因。']+[f"{c} 原大类比例 Calmar {report[c]['metrics']['calmar']:.3f}，统一等额 {report[c]['a1']['calmar']:.3f}。" for c in COST])
if __name__=='__main__':run()
