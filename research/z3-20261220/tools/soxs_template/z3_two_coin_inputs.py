"""Extend the frozen Z3.79-three-20 input series, retaining the original BTC rotation."""
from . import z3_budget79 as original,z3_quality as q
from .z3_budget79 import *
from . import z3_downrisk_inputs as feed
STOP='2026-12-22'
SNAP=src.inputs.SNAP.with_name('20261222T211800_000000Z_weights')
FOLDER=ROOT/'z3-two-coin-inputs_20261223'
RUN2=ROOT/'z3-two-coin_20261223'
TWO=idof(False,20)
def extended():
    extra=read_json(feed.DUAL/'v7.json')
    v7=read_json(s.TAIL)
    for c,item in v7['scenario'].items():
        v=extra[c]
        item['market'].update(v['market'])
        item['book']=v['book']
        item['orders'].extend(v['orders'])
    def read(k):
        if k==s.TAIL:return v7
        if k==src.RUN/'v7_extension.json':return dict(books={c:dict(book=dict(ledger=row['book'])) for c,row in extra.items()})
        return read_json(k)
    return read
def rebuild():
    FOLDER.mkdir(exist_ok=True)
    read=extended()
    config=ns(src,inputs=ns(src.inputs,SNAP=SNAP,END=x.r.closes(STOP)+src.HOUR,LAST=STOP),LAST=STOP,setup_week=bind(src.setup_week,LAST=STOP))
    groups,env,market,prices=bind(inp.inputs,src=config)()
    print('daily inputs',max(prices[s.CRYPTO[0]]),flush=True)
    for _,c,slip,_ in groups:
        goals=bind(inp.signals,src=config)(c,slip,env,market,prices)
        ref=read_json(RUN/(c+'.json'))
        assert all(goals[t]==v for t,v in ref['goals'].items())
        print(c,'goals OK',flush=True)
        raw=bind(inp.hourly,src=config)(env,market,goals,c,slip)
        book,scale=bind(inp.outer,src=config,read_json=read)(c,prices,raw)
        assert book['dates'][-1]==STOP
        np.testing.assert_allclose(book['marks'][:len(ref['book']['marks'])],ref['book']['marks'],rtol=1e-10)
        print(c,'marks OK',flush=True)
        bind(build.produce,RUN=FOLDER,read_json=read)(c,slip,env,market,goals,book,scale)
        row=read_json(FOLDER/(c+'.json'))
        for k in ['shares','signed','parts','returns']:
            np.testing.assert_allclose(row['panel'][k][:len(ref['panel'][k])],ref['panel'][k],atol=1e-10,rtol=1e-9)
        print(c,'panel OK',flush=True)

def plans():
    read=extended()
    ds,actual=feed.paths()
    refs=read_json(OUT/'plans.json')
    assert refs['dates']==ds[:len(refs['dates'])]
    ans={}
    for c,(w0,y0) in actual.items():
        row=read_json(FOLDER/(c+'.json'))
        assert row['book']['dates']==ds
        panel=read_json(d.inp.PANEL)
        args,sig=bind(original.make3,read_json=read)(c,row,panel)
        # The 67/5 rule uses only sleeve history. The older auxiliary panel is not used for scaling.
        w,y=f.plan(args,c,sig,panel,(1,1,1,20),None)
        for arr,b in zip([w,y],refs['plans'][c][TWO]):
            np.testing.assert_allclose(arr[:len(b)],b,atol=1e-10,rtol=1e-9)
            arr[:len(b)]=b
        i=ds.index(HYPE)
        assert not np.any(w[:,3])
        np.testing.assert_allclose(w[:i],w0[:i],atol=1e-10)
        np.testing.assert_allclose(y[:i],y0[:i],atol=1e-10)
        w[:i]=w0[:i];y[:i]=y0[:i]
        ans[c]={TWO:[w.tolist(),y.tolist()],FULL:[w0.tolist(),y0.tolist()]}
    return ds,ans
if __name__=='__main__':
    rebuild()
    print(plans()[0][-1])
