"""Isolated horizon adapter. Only a disposable research process sees the extended arrays."""
from .z8_may_panel import *
from . import z8_ms275e_pipe as pipe,z8_ms275e_native_book as nb
from . import z8_jy_cyclefund as cy,z8_bzr03_book_r2 as oil,z8_jy_recombine_r3 as comb
from . import z8_msupr_intraday as intra,z8_mtf_run as tf,z8_mtd_run_r1 as td
import linecache,re,types,gc
from contextlib import redirect_stdout
from copy import copy

def clone(fn,replacements=(),**env):
    import textwrap
    body=textwrap.dedent(inspect.getsource(fn))
    for old,new in replacements:
        assert old in body,(fn.__name__,old)
        body=body.replace(old,new)
    body=body[body.index('def '):] if body.startswith('@') else body
    label='<may109-'+fn.__module__+'.'+fn.__name__+'>'
    linecache.cache[label]=(len(body),None,body.splitlines(True),label)
    g=dict(fn.__globals__,**env)
    exec(compile(body,label,'exec'),g)
    return g[fn.__name__]
def length(fn,**env):
    src=inspect.getsource(fn)
    return clone(fn,[(a,b0)for a,b0 in [('1300','1409'),('1301','1410'),('982','1091'),('[109:','[0:'),('i+109,','i,'),('109+i]','i]')]if a in src],**env)
def prefix(a0,part):
    assert len(part)==cut
    return np.concatenate((np.asarray(part),a0))
def prices(c):
    from .z3_calendar_tape import q
    from .z3_b60_quote_engine import calendar
    m=du.market
    bars,fees,terms,tick,lot,minimum,_,groups,ts=m
    assert ts==END
    dense=b.load(A/'market.npz')
    amt=(END-START)//60000
    block=np.ones((len(dense['bars']),7,6));block[:,:,4:]=0.;block[:,:3]=dense['bars']
    rate=np.zeros((amt,7));rate[:,:3]=dense['funds'][4320:]
    clocks=q.x.PH.F.schedule(ds[0],ds[cut])
    steps=[];batch=[]
    for i,d in enumerate(ds[:cut]):
        t=clocks[d][1];morn=t//86400000*86400000+86400000
        op,until=clocks[ds[i+1]]
        def off(v):return (v-START)//60000
        def spread(v):
            j=off(v)+4320
            z0=block[j-4320:j].reshape(3,1440,7,6)
            vol=np.sqrt((np.log(z0[:,:, :,1].max(1)/z0[:,:,:,2].min(1))**2).mean(0)/(4*np.log(2)))
            return np.clip(.18*vol,.001,.006)
        steps.append((*map(off,(t,morn,op,until)),spread(t)))
        row=[(d,off(t),off(morn),spread(t),'common')]
        for j in range(1,(date.fromisoformat(ds[i+1])-date.fromisoformat(d)).days):
            day=date.fromisoformat(d)+timedelta(days=j)
            at=q.x.r.closes(str(day));first=(at//86400000+1)*86400000
            row.append((str(day),off(at),off(first),spread(at),'weekend' if day.weekday()>=5 else 'holiday'))
        batch.append(row)
    steps.extend([tuple(v+amt for v in a[:4])+(a[4],)for a in terms])
    batch.extend([[(d,t+amt,m+amt,z,kind)for d,t,m,z,kind in row]for row in groups])
    a=np.concatenate((block[4320:],bars))
    f=np.concatenate((rate,fees))
    assert len(a)==2947740 and all(steps[i][3]==steps[i+1][0]for i in range(n-1))
    return (a,f,steps,tick.copy(),lot.copy(),minimum.copy(),None,batch,START)

class Session(pipe.Session):
    def restart_prefix(self,cost):
        assert self.count==join*5+1,self.count
        self.p.stdin.close();self.p.wait(timeout=15);self.p.stdout.close();self.p.stderr.close()
        pipe.Session.__init__(self,'backtest',dict(Cost=cost))

def install(c,grid=False):
    assert n==1409 and cut==109
    e.a.a.eng.boot()
    assert len(du.dates)==1301
    p=bank(c);f=b.load(C/(c+'.npz'));w=f['base'];inner=e.inner(c)
    duo=e.a.a.eng
    control0=du.control[c]['dyn25']
    frame0=duo.inp(c);fields=e.a.a.pack(c)
    pivot=ee.rt.panel();price0,offset=pivot
    assert len(price0)-offset==1301
    ratio=price0[offset-cut:offset,:4]/f['thirdClose']
    print('third price range',ratio.min(0),ratio.max(0),'seam',ratio[-1],flush=True)
    assert np.isfinite(ratio).all() and np.min(ratio)>0
    # Keep the original provenance of pre- and post-boundary corporate adjustments.
    close=price0.copy()
    ee.rt.ds=ds
    ee.rt.panel=lambda:(close,offset-cut)
    ee.roster.cache_clear()
    original=oil.inputs()
    oil.inputs=lambda:NS(**(vars(original)|dict(start=int(original.start)+cut,dates=np.array(ds),
        prices=close[offset-cut:],series=np.column_stack((np.tile(f['thirdClose'][:,3],(3,1)),original.series)))))
    oil.Layer.__init__=length(oil.Layer.__init__)
    oldpanel=oil.Layer.panel
    oil.Layer.panel=length(oldpanel)
    def splice(x,cost):
        book=x['book']
        assert len(book)==n and cost==c
        return dict(nav=x['nav']/b.S,cal=x['cal']/b.S,turn=book[:,10],rows=np.c_[oil.a.m.money(x),book[:,[8,6,7,5,4]]]/b.S)
    oil.splice=splice
    oil.run=types.FunctionType(length(oil.run).__code__,vars(oil),'run',oil.run.__defaults__)
    # Inputs at 10-06 and later remain frozen. Portfolio positions, eligibility, cash,
    # age, pressure, and pending orders are never loaded from a reference book.
    ext=dict(inner)
    ext.update(w=prefix(inner['w'],f['semi']),ret=prefix(inner['ret'],f['earlyRet']),
               parts=prefix(inner['parts'],f['earlyParts']),brake=prefix(inner['brake'],f['earlyBrake']))
    as0={k:prefix(v,f['earlyBrake'] if v.ndim==1 else w[:cut])for k,v in fields.items()}
    as0['no03B']=w
    data0=frame0|dict(base=w,up=prefix(frame0['up'],f['up']))
    duo.inp=lambda cost:data0
    e.a.a.pack=lambda cost:as0
    ev,counts=e.a.F.receipts(c)
    e.a.F.receipts=lambda cost:(prefix(ev,f['earlyProof']),np.r_[np.zeros(cut),counts])
    v0=e.a.votes(c);s0=e.a.signs(c)
    e.a.votes=lambda cost:prefix(v0,f['earlyVote'])
    e.a.signs=lambda cost:prefix(s0,f['earlyEnergy'])
    e.a.replayN=length(e.a.replayN,votes=e.a.votes,signs=e.a.signs)
    fn=e.a.F.simulate
    new=length(fn)
    e.a.F.simulate=types.FunctionType(new.__code__,dict(fn.__globals__,receipts=e.a.F.receipts),fn.__name__,new.__defaults__)
    def dynamic(*args,**kw):
        g=dict(fn.__globals__,receipts=e.a.F.receipts)
        return types.FunctionType(new.__code__,g,fn.__name__,new.__defaults__)(*args,**kw)
    dynamic.__module__=fn.__module__
    e.a.F.simulate=dynamic
    e.a.F.Combined.decide=length(e.a.F.Combined.decide)
    td.Ledger.category=length(td.Ledger.category)
    ee.engine=length(ee.engine,CUT=0)
    ee.late=length(ee.late)
    e.a.a.adapter0.late=length(e.a.a.adapter0.late)
    ad.base.late=length(ad.base.late)
    intra.finish=length(intra.finish)
    # Override the standard slice-and-attach operation, since no early proxy is used.
    def replay(cost,weights,level,sc,minute,guard,mask):
        assert cost==c and sc=='normal' and not guard and minute
        e.h.CARRY.clear()
        with e.h.ledger(c,'joint',sc,level):
            x,quotes,mm=e.a.replayN(c,e.B,e.a.spec(e.B),ext,scale=level,sc=sc,minute=minute)
        assert sum(mm['minutes'])==len(du.market[0])
        return x,mm
    e.replay=replay
    # The tilt, gate and settlement code are identical. Move their two-coin prefix end.
    duo.CUT=0
    duo.engine=length(duo.engine,CUT=0)
    u.features=lambda cost:f
    nb.cut=0
    du.market=prices(c)
    du.dates=ds;du.ds['funded']=ds
    du.volumes=qf.quotes.compute(du.market,ds)
    q=du.ctx[c,'funded']
    op0={};cl0={}
    for k in q.cl:
        if k in ee.rt.assets:
            j=ee.rt.assets.index(k);first=f['thirdClose'][:,j];opens=f['thirdOpen'][:,j]
        else:first=opens=np.ones(cut)
        cl0[k]=prefix(q.cl[k],first);op0[k]=prefix(q.op[k],opens)
    du.ctx[c,'funded']=NS(**(vars(q)|dict(ds=ds,room=prefix(q.room,np.full(cut,.75)),nav=prefix(q.nav,np.ones(cut)),
        calendar=np.r_[np.ones(b.days[cut]),q.calendar],ix=b.days,cl=cl0,op=op0)))
    du.turn7[c]=prefix(du.turn7[c],f['earlyTurn'])
    for key,ent in du.riskbook[c].items():
        du.riskbook[c][key]=dict(ent,days=ds,inv=prefix(ent['inv'],f['earlyVol']),votes=prefix(ent['votes'],f['earlyVote']),
            shares=prefix(ent['shares'],np.column_stack((f['shares'],1-f['shares']))),scale=prefix(ent['scale'],np.ones((cut,2))))
    for k,v in list(du.books[c].items()):
        du.books[c][k]=tuple([a[0]]*cut+a if isinstance(a,list) and len(a)==1301 else a for a in v)
    # Only the funded, single-ticket policy is invoked. The old lookup gives
    # the 1300-row prefix of throwaway flags; the true application comes from w.
    desc=cy.build.__globals__
    raw0=desc['wood'].input0(c)
    def info(cost):
        a,px,status=raw0
        return prefix(a,f['semi']),prefix(px,np.ones((cut,px.shape[1]))),prefix(status,np.zeros((cut,*status.shape[1:])))
    desc['wood'].input0=info
    originals=desc['originals']
    old=originals[c]
    originals[c]=(prefix(old[0],f['semi']),prefix(old[1],f['earlyRet']),prefix(old[2],f['earlyTurn']))
    raw_source=cy.wat.source
    cy.wat.source=lambda:raw_source().replace('1300','1409').replace('1301','1410')
    import tools.soxs_template.z8_axis_jx37_engine as axis
    inraw=getattr(axis,'_may_original',axis.inputs);axis._may_original=inraw
    signals=inraw();extra=np.full((cut,signals.px.shape[1]),np.nan)
    def expanded():
        return NS(**(vars(signals)|dict(dates=np.array(ds),px=prefix(signals.px,extra),op=prefix(signals.op,extra))))
    src53=cy.j.src53
    src53.family.engine.__globals__['inputs']=expanded
    old53=getattr(src53,'_may_original',src53.features53);src53._may_original=old53
    fmt=old53()
    earlier=du.market[0][np.maximum(0,np.array([t[0]for t in du.market[2][:cut]])-1),:4,3]
    fmt=dict(fmt,mark=prefix(fmt['mark'],earlier))
    src53.features53=lambda:fmt
    from . import z8_cw05_risk as riskinput
    live=nb.funds.stock
    originalprice=getattr(live,'_initial',live.tape8);live._initial=originalprice
    hist0=originalprice(c);a,_,_=riskinput.prices(ds)
    np.testing.assert_array_equal(a[cut:,:3],hist0['raw'][:,:3])
    live.tape8=lambda cc:dict(hist0,raw=a[:,:hist0['raw'].shape[1]])
    print('installed',len(a),len(du.market[2]),flush=True)
    return f
