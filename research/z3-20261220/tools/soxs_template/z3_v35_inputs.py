"""Z3 V35: completed daily quote inputs at 20:00 UTC. Public local price archives only."""
from .z3_two_coin_inputs import *
from . import z3_v29_replay as v
OUT35=ROOT/'z3-v35-inputs_20261223'
INPUT=OUT35/'marks.json'
def run():
    OUT35.mkdir(exist_ok=True)
    ds,paths=feed.paths();tape0=v.tape();a,_,terms=tape0[:3];origin=tape0[-1]
    ext=src.crypto_inputs(jm.source_tool(),read_json(src.RUN/'hype_extension.json'))
    series=ext[1]['hourly']
    tables={sym:{r[0]+src.HOUR:float(r[5]) for r in raw} for sym,raw in series.items()}
    for source in [ext[2],read_json(feed.DUAL/'main.json')['market']]:
        for sym,bar in source.items():
            t=tables.setdefault(sym,{})
            for row in bar:
                k=row[0]+src.HOUR
                if k in t:assert abs(float(row[5])/t[k]-1)<1e-7,(sym,k)
                t[k]=float(row[5])
    daily=read_json(feed.DUAL/'prices.json')
    results=[]
    for i,(t,m,o,e,dep) in enumerate(terms):
        close=x.r.closes(ds[i]);idx=(close-origin)//60000
        assert m-idx==240 and close==origin+idx*60000
        marks=[tables[sym].get(close) for sym in v.SYMS]
        for j,sym in enumerate(v.SYMS):
            if j==3 and ds[i]<HYPE:continue
            assert marks[j] and marks[j]>0,(ds[i],sym)
            if j>0:assert abs(marks[j]/daily[sym][ds[i]][0]-1)<1e-8,(ds[i],sym)
        sig=None
        if idx>=4320:
            block=a[idx-4320:idx,:4].reshape(3,1440,4,6)
            r=np.log(block[:,:,:,1].max(axis=1)/block[:,:,:,2].min(axis=1))
            sig=np.sqrt(np.mean(r*r,axis=0)/(4*np.log(2))).tolist()
        results.append(dict(day=ds[i],idx=idx,ready=max(idx,t),mark=marks,sigma=sig))
    paths=[Path(__file__),src.inputs.SNAP/'state.json',src.inputs.SNAP/'replay_diagnostic.py',src.RUN/'hype_extension.json',feed.DUAL/'prices.json',feed.DUAL/'main.json',feed.RUN/'receipts.json']
    print(len(results),'verified',results[-1],flush=True)
    jm.write_frozen(INPUT,dict(inputs={p0.relative_to(x.Z1.REPO).as_posix():digest(p0) for p0 in paths},rows=results))
if __name__=='__main__':run()
