"""Independent order, equity and closed-session scope checks."""
import json
from pathlib import Path
from datetime import date,timedelta,datetime,timezone
from math import isclose
import numpy as np
ROOT=Path('data/local/soxs_template/research')


def validate(window):
    folder=ROOT/f'z3-holiday-{window}_20261219'
    data=json.loads((folder/'ledger.json').read_bytes())
    dates=data['dates']
    origin=data['origin']
    results=json.loads((folder/'results.json').read_bytes())['results']
    first=date.fromisoformat(dates[0])
    expected=(date.fromisoformat(dates[-1])-first).days
    count=[0,0,0]
    maxerr=0.
    for cost,t in data['paths'].items():
        for k,b in t.items():
            count[0]+=len(b['ledger'])
            count[1]+=len(b['orders'])
            count[2]+=len(b['fills'])
            assert len(b['ledger'])==expected
            assert len(b['calendar'])==expected+1
            nav=dict(zip(dates,b['nav']))
            for i,row in enumerate(b['ledger']):
                day,at,start,cash,close,qty,marks,pnl,credit,funding,fees,turn=row
                assert day==(first+timedelta(days=i+1)).isoformat()
                assert start==b['calendar'][i] and close==b['calendar'][i+1]
                if day in nav:assert close==nav[day]
                else:assert credit==0
                maxerr=max(maxerr,abs(start+sum(pnl)+credit+funding+fees-close),abs(close-cash-np.dot(qty,marks)))
            totals=np.zeros((len(b['orders']),2))
            for oid,j,stamp,px,qty in b['fills']:
                row=b['orders'][oid]
                assert row[2]==j and row[4]*qty>0
                assert any(start<stamp<end and price==px for start,end,price in row[9])
                totals[oid]+=[abs(qty),abs(qty*px)]
            for oid,row in enumerate(b['orders']):
                day,kind,j,reducing,amount,anchor,filled,value,left,quotes=row
                assert isclose(abs(amount),filled+left,abs_tol=1e-7)
                assert isclose(totals[oid,0],filled,abs_tol=1e-7)
                assert isclose(totals[oid,1],value,abs_tol=1e-6)
                if kind!='common':
                    assert day not in nav and j<4
                    assert (kind=='weekend')==(date.fromisoformat(day).weekday()>=5)
                    if len(quotes)>1:assert (date.fromisoformat(day)+timedelta(days=1)).isoformat() in nav
                assert (origin+quotes[0][0]*60000)%86400000==0
            assert isclose(float(totals[:,1].sum()),results[cost][k]['normal']['all']['filled'],rel_tol=1e-10)
            assert isclose(sum(r[11] for r in b['ledger']),float(totals[:,1].sum()),rel_tol=1e-10)
    assert maxerr<1e-6
    print(window,expected,count,maxerr)


if __name__=='__main__':
    import sys
    for name in sys.argv[1:]:validate(name)

