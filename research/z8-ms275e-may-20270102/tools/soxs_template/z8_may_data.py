"""Audit monthly and daily Binance archives without synthesizing missing observations."""
from .z8_may_fetch import *
from . import z8_may_fetch as source
from datetime import datetime, timezone
import numpy as np,csv
from tools.soxs_template.z8_jms108_design import csvout
from tools.soxs_template.z8_muq_base import z,verify
from unittest.mock import patch
def stamp(day):
    return int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp()*1000)
START=stamp('2021-05-03T20:00')
END=stamp('2021-10-06T20:00')
FIRST=START-3*86400000
MONTH=stamp('2021-04-01')
LAST=stamp('2021-11-01')
change=stamp('2021-05-11T03:30')
def finish(p,**kw):
    z.finish(p,dict(orders_enabled=False,promoted=False,**kw))
    a=CAT/p.name;a.mkdir(exist_ok=True,parents=True)
    record=dict(strategy_id=read(p/'protocol.json')['strategy_id'],artifacts_sha256=dict(protocol=digest(p/'protocol.json'),results=verify(p)))
    if not (a/'backtest_record.json').exists():write_frozen(a/'backtest_record.json',record)
    assert read(a/'backtest_record.json')==record
def array(f,cols):
    with zipfile.ZipFile(f)as pack:
        with pack.open(pack.namelist()[0])as stream:
            h=stream.readline();stream.seek(0)
            return np.loadtxt(stream,delimiter=',',usecols=cols,skiprows=int(not h[:1].isdigit()))
def month(k,s,cols):
    return np.concatenate([array(CACHE/path(k,s,m),cols)for m in range(4,11)])
def daily(q):
    s,d=q;dt='2021-07-%02d'%d
    item=f'markPriceKlines/{s}/1m/{s}-1m-{dt}.zip'
    return source.fetch(item)
def api(s):
    p=CACHE/'rates-api'/(s+'.json')
    url0='https://fapi.binance.com/fapi/v1/fundingRate?symbol='+s+f'&startTime={MONTH}&endTime={LAST-1}&limit=1000'
    if not p.exists():
        with u.urlopen(url0,timeout=20)as r:atomic_write(p,r.read())
    return p,read(p)
def main():
    if (A/'results.json').exists():return verify(A)
    assert len(read(A/'archives.json'))==63
    for it in read(A/'archives.json'):assert it['sha256']==digest(CACHE/it['rel'])
    extra={}
    with patch.object(source,'BASE',BASE.replace('monthly','daily')),patch.object(source,'CACHE',CACHE/'daily'), ThreadPoolExecutor(2)as pool:
        extra=list(pool.map(daily,[(s,i)for s in COINS[::2]for i in (1,24,25,26,27)]))
    print('daily',len(extra),flush=True)
    assert not any('error'in r for r in extra)
    if not(A/'days.json').exists():write_frozen(A/'days.json',extra)
    assert read(A/'days.json')==extra
    summary=[];funds=[];grids=[]
    lo,hi=[(v-MONTH)//60000 for v in (FIRST,END)]
    timestamps=np.arange(MONTH,LAST,60000)
    bars=np.zeros((hi-lo,3,6))
    basis=np.zeros((hi-lo,3))
    old=read(H.parent/'z3-calendar-inputs_20261219'/'funds.json')
    for j,s in enumerate(COINS):
        a=month('klines',s,(0,1,2,3,4,5,9))
        np.testing.assert_array_equal(a[:,0],timestamps)
        assert np.isfinite(a).all()and np.min(a[:,1:5])>0 and np.min(a[:,5]-a[:,6])>=-1.e-9
        bars[:,j]=a[lo:hi,1:]
        ps=month('markPriceKlines',s,(0,1))
        for part in extra:
            if s in part['rel']:ps=np.vstack((ps,array(CACHE/'daily'/part['rel'],(0,1))))
        ps=ps[ps[:,0].argsort()]
        np.testing.assert_array_equal(ps[:,0],timestamps)
        assert np.min(ps[:,1])>0 and np.isfinite(ps).all()
        fees=month('fundingRate',s,(0,1,2))
        assert (fees[:,1]==8).all()
        times=fees[:,0].astype('int64')//60000*60000
        np.testing.assert_array_equal(times,np.arange(MONTH,LAST,8*3600000))
        urlpath,public=api(s)
        assert len(public)==len(times)
        np.testing.assert_array_equal(np.array([v['fundingTime']//60000*60000 for v in public]),times)
        np.testing.assert_allclose([float(v['fundingRate']) for v in public],fees[:,2],rtol=0,atol=1.e-12)
        ref={int(t):(rate,mark)for t,k,rate,mark in old if k==j and t<LAST}
        matched=0
        for t,rate in zip(times,fees[:,2]):
            mark=ps[(t-MONTH)//60000,1]
            if t in ref:
                assert ref[t]==(rate,mark),(t,ref[t],rate,mark)
                matched+=1
            if FIRST<=t<END:basis[(t-FIRST)//60000,j]=rate*mark
            if START<=t<END:funds.append(dict(asset=s,time=int(t),rate=rate,mark=mark,perUnit=rate*mark))
        assert matched==93
        for i in range(0,len(a),1440):
            block=np.rint(a[i:i+1440,1:]*1e6).astype('int64')
            grids.append(dict(asset=s,day=str(np.datetime64(int(timestamps[i]),'ms'))[:10],price=float(np.gcd.reduce(block[:,:4].ravel())/1e6),lot=float(np.gcd.reduce(block[:,4:].ravel())/1e6)))
        summary.append(dict(asset=s,minutes=(END-START)//60000,funding=sum((times>=START)&(times<END)),october=matched,api=digest(urlpath)))
        print(s,summary[-1],flush=True)
    csvout(A,'funding',funds);csvout(A,'grids',grids);csvout(A,'coverage',summary)
    z.store(A/'market.npz',bars=bars,funds=basis,origin=np.array(FIRST))
    finish(A,archive=63,daily=10,minutes=(END-START)//60000,funding=len(funds),overlap=279)
if __name__=='__main__':
    with reserve(maximum=1,startup_mib=780,per_process_mib=450):main()
