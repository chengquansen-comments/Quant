"""Offline J01 review tests. No requests to the broker and no live append."""
from . import z8_j01_official as app
from copy import deepcopy
from unittest.mock import patch
import numpy as np
import tempfile
from pathlib import Path
from .backtest_catalog import read_json
from tools.data_center.storage import canonical
def rejected(fn):
    try:fn()
    except (ValueError,AssertionError,KeyError):return
    raise AssertionError('unsafe input accepted')
def run():
    r=app.anchor()
    p=app.configuration()
    assert p['strategy']==app.ID and not p['validation']['qualified'] and not p['orders_enabled']
    rec=r['target'];assert abs(rec['core'][3]-.13291935407028693)<1.e-10
    acct=read_json(app.PRIV/'account-1798184753448.json')
    stale=deepcopy(acct);stale['data']['algo/openAlgoOrders:SOLUSDT']=[{}]
    rejected(lambda:app.inventory(stale))
    assert app.inventory(acct)['pending'][1]>0
    day=app.jf.START
    r2=deepcopy(r);r2.update(day=day);r2['market']['day']=day
    r2['account']['held'][7]=.01*r2['account']['equity']
    r2['account']['pending'][7]=.003*r2['account']['equity']
    with patch.object(app.jf,'votes',return_value=tuple(np.repeat(t,2,axis=0)for t in app.jf.votes('main',[app.START]))):
        a,b=app.derive([r,r2])
        assert a==rec and b['review_pending'] and b['reserve']>=.01
        r2['day']=app.jf.legacy.following(day)
        rejected(lambda:app.derive([r,r2]))
    with tempfile.TemporaryDirectory()as d:
        log=Path(d)
        with patch.object(app,'LOG',log),patch.object(app,'RECORD',log/'rec'):
            app.write_frozen(app.RECORD,p)
            row=app.seal(r,app.sha(app.RECORD))
            path=log/(app.START+'.json')
            app.write_frozen(path,row);app.journal()
            row['target']['reserve']+=.01;path.write_bytes(canonical(row))
            rejected(app.journal)
    data=dict(day=day,reconciled=True,account_ms=app.now(),orders=[dict(symbol='ETHUSDT',signal_date=day,side='BUY',quantity='1',position_quantity='1',reduce_only=False)])
    info=dict(recorded=day,previous=rec,current=dict(rec,core=[0,.4,0,0,0,0,0]))
    sh=app.clock.shadow
    raw=dict(symbol='ETHUSDT',bidPrice='101',askPrice='102',time=app.now())
    spec={'symbol':'ETHUSDT','status':'TRADING','filters':[{'filterType':'PRICE_FILTER','tickSize':'0.01'},{'filterType':'LOT_SIZE','minQty':'0.01','stepSize':'0.01'}]}
    def fake(route,**kw):
        if route=='exchangeInfo':return dict(symbols=[spec])
        return dict(raw,time=app.now())
    result=dict(planned_limit='99.00',status='预览',quantity='1',anchor='100',opening_plan={},sleeve='crypto')
    with patch.object(app.clock,'latest',return_value=day),patch.object(sh,'public',side_effect=fake),patch.object(sh,'clock_offset',return_value=0),patch.object(sh.q,'advise',return_value=result),patch.object(sh.q,'periods',return_value=([(0,0)],1,2)),patch.object(sh.q,'crypto_reprice_at',return_value=None),patch.object(sh,'append',side_effect=AssertionError('Z3 log polluted')):
        x=app.quote(data,info)['quotes'][0]
        assert float(x['v18'])==100 and float(x['j01'])==100.75
        assert not app.apply345(dict(x,book_valid=False),{})['j01']
        for kind in ['首次建仓','漂移补仓']:
            assert float(app.apply345(dict(x,category=kind),{})['j01'])==100.
        y=dict(x,side='SELL',symbol='SOLUSDT',category='单币归零',v18='103')
        assert float(app.apply345(y,dict(weights=info['current']['core']))['j01'])==102.25
    print('OK anchor, 13 legs, no look-ahead, inventory, gap, checksum, J01/V18 pairing and journal isolation')
if __name__=='__main__':run()
