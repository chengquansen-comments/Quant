"""Z8.297-299 Inverse-volatility signal. Frozen Z2 pre-allocation paired sleeve NAVs."""
from .z8_relay_run import *
from . import z8_relay_run as relay
raw=root.with_name('z2-baseline-transfer-audit_20261219')
sleeves=root.with_name('z3-sleeves-verified_20261219')
out=root.with_name('z8-inverse297-support_20261225')
def vol(design,prices,start):
    # Marks[k] is observed through close k. The first ledger mark is an
    # exception: reproduce the pre-entry target from the previous close.
    r=prices[1:]/prices[:-1]-1.
    cut=np.arange(start,len(prices));cut[0]-=1
    windows=np.lib.stride_tricks.sliding_window_view(r,design,axis=0)
    assert min(cut)>=design and np.all(np.isfinite(r))
    return np.maximum(windows[cut-design].std(2,ddof=1),1.e-6)
def factors(c):
    orig=read_json(raw/'ledger.json')[c];base0=read_json(sleeves/'ledger.json')[c]
    sessions=orig['sessions'];dates=orig['dates'];s=sessions.index(dates[0])
    assert s>=253 and dates==sessions[s:]==base0['dates']
    px=np.asarray(orig['marks'])[:,:,0];r=px[1:]/px[:-1]-1.
    assert min(px.ravel())>0
    np.testing.assert_array_equal(r[s:],np.asarray(base0['returns']))
    sig=vol(252,px,s)
    np.testing.assert_array_equal(sig[:-200],vol(252,px[:-200],s))
    # Independent direct sample and pre-entry target.
    for j in range(len(sig)):
        i=s+j-int(j==0)
        np.testing.assert_allclose(sig[j],np.maximum(1.e-6,np.std(r[i-252:i],axis=0,ddof=1)),rtol=1.e-12)
    w=sig[:,1]/sig.sum(1)
    np.testing.assert_allclose(np.clip(w[0],.35,.65),base0['shares'][0][0],atol=1.e-12)
    return dates,sig,w,sessions[s-253],sessions[s-1]
def run():
    out.mkdir(exist_ok=True)
    with u.r.catalog_lock(out):
        p=read_json(relay.root/'protocol.json')
        p.update(strategy_id='Z8.297-S',strategy_version='0.1.0',baseline=v18,variants=['Z8.297-S@0.1.0'],parameters=dict(lookback=252,ddof=1,floor=1e-6,clip=[.35,.65]),execution='纽约共同日收盘，截至当时的252对未分配前子仓简单净值收益样本标准差。首日按前一收盘预热，其余只用截至当前收盘的完整收益。',scoring='投入研究前覆盖检查，不模拟成交。用195和288的原始可增强时点分列。报告全样本方向切换、单侧、共振、空目标和覆盖年份。',data_visibility=dict(parent={q.name:verify(q)for q in [raw,sleeves,pre.root,excl.root,relay.root,inputs.out]},script=digest(Path(__file__))))
        freeze(out,p);rs=[];trace=[]
        for c in cost:
            ds,v,w,a,b=factors(c)
            with np.load(inputs.out/(c+'.npz'))as z:
                ws=abs(z['w'][:-1]);live=np.stack((ws[:,:4].sum(1)>1.e-10,ws[:,4:].sum(1)>1.e-10),1)
            ctrl={}
            for k,lib in [(v18,pre),(clear,excl)]:
                t=[q for q in read(lib.root/f'funded_{c}_ledger.csv')if q['key']==k]
                assert [q['signal']for q in t]==ds[:-1]
                ctrl[k]=np.array([float(q['reserve'])<=1.e-10 for q in t])
            for k,flag in list(ctrl.items())+[('full',np.ones(len(w)-1,bool))]:
                for label,mask in [('crypto',w[:-1]>.5),('v7',w[:-1]<.5),('equal',w[:-1]==.5),('clip35',w[:-1]<.35),('clip65',w[:-1]>.65),('crypto_empty',(w[:-1]>.5)&~live[:,0]),('v7_empty',(w[:-1]<.5)&~live[:,1])]:
                    rs.append(dict(key=k,cost=c,case=label,**source.spans(ds,mask&flag)))
            for i,t in enumerate(ds):
                trace.append(dict(day=t,cost=c,asof=b if not i else t,Cvol=v[i,0],Vvol=v[i,1],Craw=w[i],Cweight=np.clip(w[i],.35,.65),lower='C'if w[i]>.5 else 'V'if w[i]<.5 else 'tie',exposure_day=i<len(ds)-1))
            store(out/(c+'.npz'),dates=ds,vol=v,weight=w)
        save(out,'signal.csv',trace);save(out,'coverage.csv',rs)
        finish(out,dict(first=a,last=b,first_decision=ds[0],last_mark=ds[-1],forward=0))
        print(verify(out))
if __name__=='__main__':run()
