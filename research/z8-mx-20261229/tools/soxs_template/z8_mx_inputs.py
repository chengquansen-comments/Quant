"""Validate inherited daily requests, reconstruct early monthly winners, and verify causal membership."""
from .z8_mx_design import *

def build():
    checkcodes(D)
    seal(U,'inputs','保留获准池历史。按日线重新算103、126/154邻域，检验双币三币置换、空篮、单币、迟准入、短历史、时点截断。原RT03取价起点前后移动一交易日。')
    raw=read_json(j.v.M/'raw.json')
    panel=raw['daily']|{j.a.H:raw['hype']}
    bars=[[r for r in panel[q] if r[0]<=dates[-1]]for q in j.t.assets]
    tape,lines,btc,feat=j.v.information()
    px=j.v.old.prev.p.signals.price_map()
    zs=[j.rule.zscores({d:x/btc[d]['price'] for d,x in px[k].items()if d in btc},40) for k in j.t.assets]
    expanded=dict(np.load(j.I/'dual.npz'))
    base=api.cycle(tape,lines,{'sma':True})
    n=len(bars);evidence=[]
    for long in (False,True):
        ds,opens=j.v.dates_for(base,long)
        z={d:(x,) for d,x in api.targets(tape,lines,ds,bars,opens,'relClip')}
        vals=np.stack([v[0]for v in z.values()])
        for c in COST:
            x=j.t.make(c,z,0 if long else 982)
            np.testing.assert_array_equal(x,expanded['relClip'+c] if long else j.bank(c)['relClip'])
        if long:
            d0=np.load(ten.RUN/'R-main.npz')['dates'][:-1]
            np.testing.assert_array_equal(np.array([z[d][0]for d in d0[1022:]]),expanded['relClip'][1022:])
        features=[api.indications(group,{r[0]:r[2]for r in tape})for group in bars]
        def calc(f,o,dates0=ds):
            return np.stack([w for _,w in api.decision(dates0,base,api.bitcoin(tape),f,o,dict(clip=True))])
        for p in permutations(range(n)):
            y=calc([features[i]for i in p],[opens[i]for i in p])
            err=float(abs(y[:,np.r_[0,1+np.argsort(p)]]-vals).max())
            assert err<1.e-10
            evidence.append(dict(dual=long,perm=list(p),error=err))
        ghost=calc(features+[features[1]],opens+['9999-12-31'])
        np.testing.assert_allclose(ghost[:,:-1],vals,atol=1.e-10);assert not ghost[:,-1].any()
        assert not calc(features,['9999-12-31']*n)[:,1:].any()
        one=calc(features[:1],opens[:1]);assert np.isfinite(one).all()
        few=api.indications(bars[0][:17],{});assert not few
        short=calc(features+[few],opens+[opens[0]])
        np.testing.assert_allclose(short[:,:-1],vals,atol=1.e-10)
        assert not short[:,-1].any()
        before=ds.index('2025-09-05')
        no=calc(features[:2],opens[:2])
        np.testing.assert_allclose(no[:before],vals[:before,:3],atol=1.e-10)
        assert not vals[:before,3].any()
        sub='2026-05-17';ix=ds.index(sub)+1
        test=np.array([v for _,v in api.targets([r for r in tape if r[0]<=sub],lines,ds[:ix],[[r for r in q if r[0]<=sub] for q in bars],opens,'relClip')])
        np.testing.assert_allclose(test,vals[:ix],atol=1.e-11)
        if long:
            elig=[]
            for i,asset in enumerate(j.t.assets):
                elig.append(dict(asset=asset,observed=bars[i][0][0],ready=next(d for d,f in features[i].items()if f['ready']),
                      replayOpen=opens[i],firstRaw=next((d for d in ds if z[d][0][i+1]>1.e-10),None),
                      venue_admission='历史篮子，首次交易所可交易与流动性准入未独立核实'))
    writer.write_frozen(U/'eligibility.json',dict(checks=evidence,roster=elig,empty=True,short=True,add=True,drop=True,one=True,prefix=True))
    ds,opens=j.v.dates_for(base)
    targets={c:{'clip':j.bank(c)['relClip'],'sma':j.bank(c)['sma'],'reset':np.load(RC/f'{c}.npz')['m2'],
               'wide':expanded['relClip'+c],'base':rt.motor.weights8(c,'same')}for c in COST}
    for n in [126,154]:
        opt=j.supp['relClip'+str(n)]
        raw0={d:(w,) for d,w in j.rule.all_days(tape,lines,ds,btc,feat,opens,zs,opt)}
        for c in COST:targets[c][str(n)]=j.t.make(c,raw0,982)
    for c in COST:
        ref=targets[c]
        for k,w in ref.items():
            assert w.shape==(1301,4) and not w[:982,3].any()
            if k!='wide':np.testing.assert_array_equal(w[:982],ref['base'][:982])
        q=np.load(j.t.D/f'{c}.npz')['cut'];cols=[]
        for coin in j.t.assets[:2]:
            d=sorted(px[coin]);loc={v:i for i,v in enumerate(d)}
            r=np.diff(np.log([px[coin][v]for v in d]))
            cols.append([np.sqrt(np.mean(np.maximum(0.,r[loc[v]-10:loc[v]])**2))for v in q[:982]])
        v=np.load(SV/'same47'/f'{c}-normal.npz')
        e=np.load(m.sm/f'{c}-cool.npz')
        for field,original in [('exp','e'),('x','x')]:
            np.testing.assert_array_equal(v[field][-1301:],e[original])
        store(U/f'{c}.npz',up=np.array(cols).T,early=expanded['relClip'],**ref)
    sealend(U,proof=len(evidence),equivalent='SV47=R,RT01=face')
if __name__=='__main__':
    try:build()
    except Exception as e:fail(U,e);raise
