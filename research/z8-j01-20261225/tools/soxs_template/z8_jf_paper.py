"""Research-only paired replay. On the last close only form targets, without the next open."""
from .z8_jf_data import *
from . import z3_calibration93 as tape_source
from . import z8_jf_data as source
SEED=100000.0
def marks(day):
    folder=daily_dir(day)
    if not folder.is_dir():raise ValueError('Missing Z3 daily public inputs: '+folder.name)
    cl,cut,decision=clock.times(day)
    official=read_json(clock.HOME/(day+'.json'))
    assert official['clock']==clock.CLOCK and official['inputs']['main']['decision_ms']==decision
    def quote(sym):
        start=cut-72*3600000
        p=JF/'public'/day/(sym+'-1h.json')
        url=f'https://fapi.binance.com/fapi/v1/klines?symbol={sym}&interval=1h&startTime={start}&endTime={cut-1}&limit=72'
        b=web(url,p);bars=json.loads(b)
        assert len(bars)==72 and all(v[0]==start+i*3600000 and v[6]+1==v[0]+3600000 for i,v in enumerate(bars))
        data=np.asarray(bars,float).reshape(3,24,-1)
        v=np.sqrt(np.mean(np.log(data[:,:,2].max(1)/data[:,:,3].min(1))**2)/(4*np.log(2)))
        if not p.exists():atomic_write(p,b)
        return float(v),digest(p)
    syms=extension.SYM
    with ThreadPoolExecutor(4)as pool:res=list(pool.map(quote,syms))
    pm=read_json(folder/'main.json')['market'];prices=read_json(folder/'prices.json')
    anchors=[float(next(v[5]for v in pm[s] if v[0]==cut-3600000))for s in syms]
    assert min(anchors)>0
    for sym,px in zip(syms[1:],anchors[1:]):np.testing.assert_allclose(px,prices[sym][day][0],rtol=1e-8)
    return dict(anchor=anchors,sigma=[v[0]for v in res],hour_hash=[v[1]for v in res],clock=[cl,cut,decision],receipt=digest(clock.HOME/(day+'.json')),daily=digest(folder/'prices.json'))
def votes(c,days):
    prices=np.asarray(read_json(du.signal.raw/'ledger.json')[c]['marks'])[:,:,0]
    arr=(prices[1:]/prices[:-1]-1).tolist()
    last=read_json(du.signal.raw/'ledger.json')[c]['sessions'][-1]
    daily={};hub=clock.model.HOME
    frames=[q['frame']for q in read_json(hub.parent/'z3-dual-inputs_20261220'/'complete.json')[c]]
    frames.extend(read_json(q)['inputs'][c]for q in sorted((hub/'closes').glob('*.json'))if q.stem<WARM)
    frames.extend(read_json(q)['inputs'][c]for q in sorted(clock.HOME.glob('????-??-??.json'))if q.stem<=days[-1])
    for f in frames:
        require(f['previous']==last,'non-contiguous volatility history')
        arr.append(f['sleeve_returns']);last=f['day']
        vals=np.stack([np.maximum(1e-6,np.std(arr[-n:],axis=0,ddof=1))for n in (63,126,252)])
        daily[last]=(vals,f['share'])
    v=np.stack([daily[WARM if i==0 and t>WARM else t][0]for i,t in enumerate(days)])
    return v[:,2],v[:,:,1]/v.sum(2),np.stack([daily[t][1]for t in days])
def pack_interval(first,day):
    p=JF/'public'/day/'minute.npz'
    if p.exists():return digest(p)
    start=clock.times(first)[0];stop=clock.times(day)[0]
    folder=daily_dir(day)
    feed=read_json(folder/'main.json')['market']
    assert feed==read_json(folder/'stress.json')['market']
    def pull(sym):
        bars=tape_source.klines(sym,start,stop)
        h=np.array([r for r in feed[sym]if start<=r[0]<stop])
        np.testing.assert_array_equal(h[:,0],np.arange(start,stop,3600000))
        np.testing.assert_allclose(bars[::60,0],h[:,1],rtol=1e-8)
        np.testing.assert_allclose(bars[:,4].reshape(-1,60).sum(1),h[:,2],rtol=1e-6,atol=.01)
        return bars,h[:,6]*h[:,7]
    with ThreadPoolExecutor(4)as pool:raw=list(pool.map(pull,extension.SYM))
    n=(stop-start)//60000
    a=np.zeros((n,7,6));a[:,:,:4]=1.
    fund=np.zeros((n,7))
    for j,(bar,f)in enumerate(raw):a[:,j]=bar;fund[::60,j]=f
    assert np.isfinite(a).all() and np.isfinite(fund).all()
    store(p,price=a,fund=fund)
    return digest(p)
def tape(rows):
    a=[];f=[];groups=[];terms=[]
    origin=rows[0]['close'];meta=read_json(du.inputs.raw/'clock.json')
    for x,y in zip(rows,rows[1:]):
        p=JF/'public'/y['day']/'minute.npz'
        require(digest(p)==y['bars'],'minute digest mismatch')
        with np.load(p)as z:a.append(z['price']);f.append(z['fund'])
        op,end=clock.model.x.PH.F.schedule(y['day'],y['day'])[y['day']]
        t,m,o,e=[(z-origin)//60000 for z in [x['close'],(stamp(x['day'])+86400)*1000,op,end]]
        assert t<m<o<e and len(a[-1])==e-t
        dep=np.clip(.18*np.r_[x['quotes']['sigma'],np.zeros(3)],.001,.006)
        terms.append((t,m,o,e,dep))
        segment=[(x['day'],t,m,dep,'common')]
        current=date.fromisoformat(x['day'])+timedelta(days=1)
        while str(current)<y['day']:
            at=((stamp(str(current))+20*3600)*1000-origin)//60000
            segment.append((str(current),at,at+240,dep,'holiday'))
            current+=timedelta(days=1)
        groups.append(segment)
    return (np.concatenate(a),np.concatenate(f),terms,*[np.array(meta[k])for k in ['tick','lot','minimum']],None,groups,origin)
def engine0(anchors,ref=False):
    # New paper accounts start flat. No free opening inventory. Use the sealed 20:00 mark.
    body=inspect.getsource(du.settled.replay)
    for a,b in [('pos=np.trunc(weights[0]*SEED/price/lot)*lot','pos=np.zeros(7)'),('qty=np.trunc(weights[0]*SEED/price/lot)*lot','qty=np.zeros(7)'),('if not i:carry=common*total','if not i:carry=np.zeros(7)'),('anchor=a[t-1,:,3] if t else price','anchor=anchors[i]'),('if t>=4320 else 0.','if True else 0.'),('stop=min(len(a),submit+1440)','stop=min(len(a)+1,submit+1440)')]:
        assert body.count(a)==1
        body=body.replace(a,b)
    ns=dict(vars(du.settled),anchors=anchors,pricing=SimpleNamespace(REF=quotes.REF,choose=quotes.choose if ref else jt.joint(jt.lead)))
    exec(compile(body,'<J paper>', 'exec'),ns);return ns['replay']
def paper(rows,warm):
    ds=[v['day']for v in rows];N=len(ds);seq=series(([] if ds[0]==WARM else [warm])+[v['six']for v in rows])[-N:]
    prices=np.array([v['six']['cl']for v in rows])
    op=np.array([v['six']['op']for v in rows])
    # The last callback computes current targets. Its artificial settlement is never retained.
    cl=dict(zip(du.assets,np.vstack([prices,prices[-1]]).T))
    opens=dict(zip(du.assets,np.vstack([op,prices[-1]]).T))
    tape0=tape(rows)if N>1 else None
    vol=np.zeros((N,2,7));vol[:,1,:4]=[r['quotes']['sigma']for r in rows]
    sim=engine0(np.c_[[r['quotes']['anchor']for r in rows],np.ones((N,3))])
    results={}
    for c in cost:
        inv,vs,sh=votes(c,ds)
        weights=np.array([v['weights'][c]for v in rows])
        core=np.array([v['official'][c]for v in rows])
        room=np.minimum(.9-abs(core).sum(1),.85-du.u.shock(abs(core))).clip(0)
        semi=np.array([v['semi'][c] for v in rows[1:]])
        if N>1:
            # The third sleeve must respect the unmodified core's pending exposure too.
            def neutral(*args):return 0.,0.,0.
            neutral.last=dict(quote=du.Q,vratio=1.)
            ref=engine0(np.c_[[r['quotes']['anchor']for r in rows],np.ones((N,3))],True)
            shadow=ref(tape0,ds,core,semi,du.u.COST[c],du.core,allocation=neutral,full=True,seed=SEED,vols=vol)
            room=legacy.bridge.budget(ds,(core,semi),shadow)
        ctx=SimpleNamespace(ds=ds+[legacy.following(ds[-1])],fee=du.u.COST[c],room=room,cl=cl,op=opens)
        results[c]={}
        for k in paths:
            book={k:(du.assets,seq,[1.]*N,'lgs',[(1.,)*6]*N,True,.5)}
            rb={k:dict(scale=np.ones((N,2)),life=5,dual=False,empty=False,cash=False,layer=False,rate=0.,fraction=1.,off=[],type='constant',quote=du.Q,days=ds+[legacy.following(ds[-1])],inv=inv,votes=vs,shares=sh,pace=jrun.cfg[k])}
            bind=jrun.factory().__globals__['du'].budget_bind
            cb,tr=bind(ctx,k,book,rb,None,'normal',trace=True)
            nav=previous=liquid=SEED;carry=np.zeros(7);parts=np.zeros(3)
            gross=0.;daily=[];turn=fees=funding=0.;quantities=np.zeros(6);fills=orders=0
            if N>1:
                a=sim(tape0,ds,weights,semi,ctx.fee,du.core,allocation=cb,full=True,seed=SEED,vols=vol)
                nav=a['nav'][-1];previous=a['nav'][-2];parts=a['legs'][-1]
                np.testing.assert_allclose(nav-previous,parts.sum(),atol=1e-5)
                gross=a['gross'][-1]
                span=(date.fromisoformat(ds[-1])-date.fromisoformat(ds[-2])).days
                daily=a['calendar'][-span:].tolist()
                turn=sum(t[-1]for t in a['ledger'][-span:])
                fees=-sum(t[-2]for t in a['ledger'][-span:])
                funding=sum(t[-3]for t in a['ledger'][-span:])
                quantities=np.array([tr.rows[-1][s+'_qty'] for s in du.assets])
                orders=sum(o[0]>=ds[-2] for o in a['orders'])
                fills=sum(f[2]>=tape0[2][-1][0] for f in a['fills'] if f[2]<len(tape0[0]))
                for i,q in enumerate(tr.rows):
                    prev=rows[i]['paper'][c][k]
                    np.testing.assert_allclose([q['cratio'],q['vratio']],prev['boost'],atol=1.e-10,rtol=0.)
                    prior_core=weights[i]*np.repeat(prev['boost'],[4,3])*(1.-q['reserve'])
                    np.testing.assert_allclose(prior_core,prev['core'],atol=1.e-10,rtol=0.)
                    if i>0:
                        np.testing.assert_allclose([tr.rows[i-1][s+'_qty'] for s in du.assets],prev['third_units'],atol=1.e-9)
                    np.testing.assert_allclose([a['nav'][i],q['reserve'],q['cratio'],q['vratio']],[prev['equity'],prev['reserve'],*prev['boost']],atol=1e-9)
                    np.testing.assert_allclose([q[s+'_target']for s in du.assets],prev['third'],atol=1e-10)
                _,_,_,bal,_,qty,marks0,_,_,credit,*_=a['ledger'][-1]
                carry=np.asarray(qty)*np.asarray(marks0)
                carry[4:]=weights[-2,4:]*a['flows'][-1,2]*tr.rows[-1]['vratio']
                liquid=nav-a["flows"][-1,1]-a["flows"][-1,3]
                np.testing.assert_allclose(nav,bal+sum(carry[:4]),atol=1.e-5)
            w=weights[-1].copy();cb(N-1,nav,carry,liquid,w);q=tr.rows[-1]
            results[c][k]=dict(equity=nav,room=room[-1],reference=shadow['nav'][-1] if N>1 else SEED,gross=gross,daily=daily,third_units=quantities.tolist(),crypto_fees=fees,crypto_funding=funding,crypto_turn_usd=turn,orders=orders,fills=fills,net=nav-previous,components=parts.tolist(),reserve=q['reserve'],prior=q['prior'],boost=[q['cratio'],q['vratio']],third=[q[s+'_target']for s in du.assets],core=(w*(1-q['reserve'])).tolist(),capacity=q['margin_fraction'],inventory=carry.tolist())
    return du.u.r.clean(results)
