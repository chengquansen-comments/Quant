"""Recover unused instrument permissions from prior official state, never from future holdings."""
from .z8_jlr_core import *
from . import z3_official as z3
F=outp('permission-r2')
def run():
    freeze0(F,'permission-r2',{'JLR-quota':'old states, prior gross order capacity'},dict(note='仅补原净名义为零的工具。先复核Z3全部正式日目标。按申请前状态在当期只把缺失工具换成同方向单位探针，当前期比例由之前的许可与前一期余量决定，调用同一advance做反事实，当日结果不进入后续正式状态。有前一期留存时另对实际申请按原重合公式校正。已有系数保持原样。分列是否使用过补算。'),[V])
    cfg=read_json(z3.RECORD)
    for path,h in cfg['evidence'].items():assert digest(z3.quotes.REPO/path)==h
    r=read_json
    old0=r(z3.s.OLD);ext=r(z3.s.TAIL)['scenario'];raw=r(z3.s.shared.SOURCE/'ledger.json')
    marks=r(z3.d.inp.PANEL);sig=r(z3.src.align.SIGNAL);cal=z3.x.PH.F.schedule(d34[0],d34[-1])
    table=z3.g.tiers();rows=[]
    for c,b in r(z3.s.RUN/'ledger.json').items():
        assert b['dates']==d34
        st,frames=z3.build_frames(c,b,raw[c],z3.g.p.intentions(b,c,old0[c],ext[c]),marks,sig[c],cal)
        with np.load(linked/'paths.npz')as z:
            w=z[c+'raw'];share=z[c+'share'];g=z[c+'ratio']
        np.testing.assert_allclose(share,np.array(b['shares'])[:,1],atol=1e-9)
        expected=np.array(r(z3.f.RUN/'ledger.json')['targets'][c][z3.f.FULL]);np.testing.assert_allclose(expected[:,4:],w[:,4:],atol=1e-10,rtol=0.)
        prior=[];allow=[];pace=[];keep=g.copy();errors=0.;extra=0
        for i,t in enumerate(frames):
            prior.append(st['prior'][4:]);allow.append(st['allow'][4:]);pace.append(st['limiter']);before=st.copy();q=z3.advance(st,t,table,z3.x.Z1.FEES[c])
            errors=max(errors,max(abs(np.array(q['target'])-expected[i])))
            a=np.array(t['position']);v=a[4:,4:].sum(0);mask=abs(v)<1.e-11
            if not mask.any():continue
            assert np.max(abs(w[i,4:][mask]))<1.e-9
            a[4:,4:][:,mask]=0.
            a[4,4:][mask]=np.array([-.25,.25,.25])[mask]
            result=z3.advance(before,t|dict(position=a.tolist()),table,z3.x.Z1.FEES[c])
            keep[i,mask]=np.array(result['permitted'])[4:][mask]
            extra+=int(mask.sum())
        print(errors,keep.min(),keep.max(),flush=True)
        assert errors<1.e-9 and np.all(keep>=-1.e-9)and np.all(keep<=1+1.e-9)
        with np.load(SV/'inside/paths.npz')as z:
            ix=next(t['i']for t in read_json(SV/'inside/index.json')if t['key']=='Z8.SV31-v7@0.1.0'and t['case']=='normal'and t['cost']==c)
            ref=z[str(ix)+'_exp'][-1301:]
            assert np.max(abs(w[:,4:][abs(ref)<1e-11]))<1e-9
        for k in set(u['key']for u in data(V,'index')):
            ex=np.load(V/f'{c}-{k}.npz')['e']
            need=(abs(ref)<1.e-11)&(abs(ex)>1.e-10)
            rows.append(dict(cost=c,key=k,extra=int(need.sum()),actualDiscount=int(sum(keep[need]<1-1e-9)),maxerror=errors))
        store(F/f'{c}.npz',permit=keep,old=g,reference=ref,prior=prior,allow=allow,pace=pace)
        print(c,errors,extra,rows[-1],flush=True)
    rowsave(F,'index.csv',rows);finish(F,dict(orders=False,forward=0));print(verified(F))
if __name__=='__main__':run()

