"""Continuous crypto tape plus frozen daily V7 returns. No simulated V7 fills."""
import numpy as np
from . import z3_exit_history_inputs as feed,z3_exit_quotes as q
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
    for item in q.read_json(feed.ROOT/'receipts.json'):
        f=feed.ROOT/item['url'].split('/')[-1]
        if f.name[-11:-4]<dates[0][:7] or f.name[-11:-4]>dates[-1][:7]:continue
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
        a[idx[ok],j]=mat[ok,1:]
        valid[idx[ok],j]=True
    assert valid[:,:3].all()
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


if __name__=='__main__':
    for first,last in [('2021-10-06','2021-12-31'),('2024-02-06','2025-09-30')]:
        dates=[d for d in q.read_json(q.inp.PANEL)['dates'] if first<=d<=last]
        print(dates[0],dates[-1],len(dates),history(dates)[0].shape,flush=True)

