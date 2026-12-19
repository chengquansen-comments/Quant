"""Continuous crypto tape plus frozen daily V7 returns. No simulated V7 fills."""
import numpy as np
from . import z3_calendar_inputs as feed,z3_exit_quotes as q
from zipfile import ZipFile
from datetime import datetime,timezone


def history(dates):
    clocks=q.x.PH.F.schedule(dates[0],dates[-1])
    begin=clocks[dates[0]][1]
    end=clocks[dates[-1]][1]
    start=begin-3*86400000
    n=(end-start)//60000
    a=np.zeros((n,7,6))
    a[:,:,:4]=1.
    valid=np.zeros((n,4),bool)
    for item in q.read_json(feed.ROOT/'receipts.json')+q.read_json(feed.ROOT/'supplement.json'):
        f=feed.ROOT/item['url'].split('/')[-1]
        if not f.exists():f=feed.old.ROOT/f.name
        if f.name.split('-1m-')[1][:7]<dates[0][:7] or f.name.split('-1m-')[1][:7]>dates[-1][:7]:continue
        assert q.x.Z1.digest(f)==item['sha256']
        j=q.g.SYMS.index(f.name.split('-')[0])
        with ZipFile(f) as z,z.open(z.namelist()[0]) as stream:
            first=stream.readline()
            skip=int(first.startswith(b'open_time'))
            stream.seek(0)
            mat=np.loadtxt(stream,delimiter=',',skiprows=skip,usecols=(0,1,2,3,4,5,9))
        assert np.all(np.diff(mat[:,0])==60000)
        idx=(mat[:,0].astype(np.int64)-start)//60000
        ok=(idx>=0)&(idx<n)
        assert not valid[idx[ok],j].any()
        a[idx[ok],j]=mat[ok,1:]
        valid[idx[ok],j]=True
    meta=q.read_json(q.prev.MAN)
    assert q.x.Z1.digest(q.prev.TAPE)==meta['minute_tape_sha256']
    ix=(q.long.feed.START-start)//60000
    with np.load(q.prev.TAPE) as native:
        for j,symbol in enumerate(q.g.SYMS[:4]):
            x0=native[symbol]
            assert ix+len(x0)==n
            np.testing.assert_allclose(a[ix:ix+1440,j,:4],x0[:1440,:4],atol=1e-8)
            a[ix:,j]=x0
            valid[ix:,j]=True
    assert valid[:,:3].all() and valid[(1756684800000-start)//60000:,3].all()
    assert np.isfinite(a).all() and a[:,:4,:4].min()>0
    assert np.all(a[:,:4,4]+1e-7>=a[:,:4,5])
    if end>1757030400000:assert valid[-32*1440:,3].all()
    funds=np.zeros((n,7))
    for t,j,rate,mark in q.read_json(feed.ROOT/'funds.json'):
        if start<=t<end:funds[(t-start)//60000,j]=rate*mark
    filters=[q.read_json(q.prev.MAN)['filters'][s] for s in q.g.SYMS]
    tick=np.array([float(v['PRICE_FILTER']['tickSize']) for v in filters])
    lot=np.array([float(v['LOT_SIZE']['stepSize']) for v in filters])
    minimum=np.array([float(v['MIN_NOTIONAL']['notional']) for v in filters])
    terms=[]
    for d,nextday in zip(dates,dates[1:]):
        t=clocks[d][1]
        m=(t//86400000+1)*86400000
        op,e=clocks[nextday]
        i=(t-start)//60000
        block=a[i-4320:i].reshape(3,1440,7,6)
        vol=np.sqrt(np.mean(np.log(block[:,:,:,1].max(axis=1)/block[:,:,:,2].min(axis=1))**2,axis=0)/(4*np.log(2)))
        terms.append((*[(v-begin)//60000 for v in (t,m,op,e)],np.clip(.18*vol,.001,.006)))
    return a[4320:],funds[4320:],terms,tick,lot,minimum



def market(win,dates):
    data=history(dates)
    return slice(0,len(dates)),dates,(*data,np.flatnonzero(np.any(data[1]!=0,axis=1)))


def load(dates):
    from types import SimpleNamespace,FunctionType
    from . import z3_calendar as core
    clock=FunctionType(core.calendar.__code__,dict(vars(core),u=SimpleNamespace(market=market)))
    return clock('continuous',dict(dates=dates))

