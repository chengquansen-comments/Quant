"""L1.3 point-in-time candidate panel. Public market data only."""
import csv,io,json
from datetime import datetime,timezone,timedelta
from zipfile import ZipFile
import numpy as np
from . import lead_zh_l13_inputs as inp
from .lead_zh_l13_inputs import POOL,BASKET,START,END,M,local
from .lead_zh_study import sha,paid,clock,START as PRIOR_START
from .lead_zh_fetch import show

B=M//5
DAY=288
FIRST=60*DAY
SECTIONS=[FIRST,120*DAY,180*DAY,B]


def lines(key):
    with ZipFile(local(key)) as z:
        with z.open(z.namelist()[0]) as f:
            for row in csv.reader(io.TextIOWrapper(f)):
                if row[0].isdigit():
                    yield row


def read_bars(sym,step):
    n=M//step
    out=np.full((n,6),np.nan)
    for file in inp.bars(sym):
        for row in lines(file):
            t=int(row[0])
            if not START<=t<END:
                continue
            i=(t-START)//(step*60000)
            assert t==START+i*step*60000 and t+step*60000-1==int(row[6]) and np.isnan(out[i,0])
            out[i]=[row[k] for k in (1,2,3,4,7,10)]
    assert np.isfinite(out).all() and np.all(out[:,2]>0) and (out[:,1]>=out[:,2]).all()
    assert (out[:,4]>=out[:,5]-1e-6).all()
    return out


def leaders():
    obj=np.stack([read_bars(s,5) for s in POOL],axis=1)
    p=np.vstack((obj[0,:,0],obj[:,:,3]))
    return obj,p


def followers():
    obj=np.stack([read_bars(s,1) for s in BASKET],axis=1)
    p=np.vstack((obj[0,:,0],obj[:,:,3]))
    return obj,p


def fees():
    # Prefer historical funding and aligned settlement-minute mark for the early months.
    out=np.zeros((M,3))
    for j,s in enumerate(BASKET):
        count=0
        it=iter(inp.rates(s))
        for file in it:
            marks={int(v[0]):float(v[1]) for v in lines(next(it))}
            if file.endswith('2026-06.zip'):
                for row in lines(inp.june(s)):
                    marks.setdefault(int(row[0]),float(row[1]))
            for v in lines(file):
                t=int(v[0])
                if START<=t<PRIOR_START:
                    i=(t-START)//60000
                    assert i==count*480
                    out[i,j]=marks[START+i*60000]*float(v[2])
                    count+=1
        assert count*480==(PRIOR_START-START)//60000
    i=(PRIOR_START-START)//60000
    out[i:]=np.diff(paid()[:M-i+1],axis=0)
    return np.vstack((np.zeros(3),np.cumsum(out,axis=0)))


def stamp(i):
    return show(START+int(i)*300000)[:16].replace('T',' ')


def basic(lp,fp):
    change=np.zeros_like(lp)
    change[1:]=lp[1:]/lp[:-1]-1
    basket=np.zeros(len(lp))
    basket[1:]=(fp[5::5]/fp[:-5:5]-1).mean(1)
    accept=(change>=.005)&(change>basket[:,None])
    return change,basket,accept


def get_oi_days(lp):
    # A superset of possible confirmations. Selection here affects download volume only.
    gain=lp[1:]/lp[:-1]-1
    mask=(gain>=.005)
    eligible=(mask.sum(1)>=2)&(gain.max(1)>=.01)
    keys=set()
    for ix in np.flatnonzero(eligible)+1:
        if not FIRST<=ix<B-18:
            continue
        for j in np.flatnonzero(mask[ix-1]):
            for offset in (-1,7):
                keys.add(inp.metrics(POOL[j],START+int(ix+offset)*300000))
    return keys


def holdings(keys):
    values=np.full((B+1,len(POOL)),np.nan)
    for key in sorted(keys):
        with ZipFile(local(key)) as z:
            with z.open(z.namelist()[0]) as f:
                for v in csv.reader(io.TextIOWrapper(f)):
                    if v[0]=='create_time':
                        continue
                    t=int(datetime.fromisoformat(v[0]).replace(tzinfo=timezone.utc).timestamp()*1000)
                    if START<=t<END:
                        i=(t-START)//300000
                        j=POOL.index(v[1][:-4])
                        assert np.isnan(values[i,j]) and (t-START)%300000==0
                        values[i,j]=float(v[2])
    return values


if __name__=='__main__':
    obj,lp=leaders()
    inp.collect(get_oi_days(lp))
