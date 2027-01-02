"""Independent daily equivalence checks on sealed outputs. No account or network access."""
from pathlib import Path
from datetime import date
import numpy as np
import csv,json,hashlib
ROOT=Path('data/local/soxs_template')
H=ROOT/'research/z8-ms275e-native_20270102'
CAT=ROOT/'backtest_catalog'/H.name
D=H/'05-diff'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def loadcsv(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
def dd(n):return 1-n/np.maximum.accumulate(n)
def rates(n):return n[1:]/n[:-1]-1
def maximum(v):return float(np.max(abs(np.asarray(v)),initial=0))
def check(p):
    r=read(p/'results.json')
    assert sha(p/'protocol.json')==r['protocol_sha256']
    for file,h in r['artifacts_sha256'].items():assert sha(p/file)==h
    assert read(CAT/p.name/'backtest_record.json')['artifacts_sha256']==dict(protocol=sha(p/'protocol.json'),results=sha(p/'results.json'))
    return sha(p/'results.json')
def compare(c,stage='04'):
    a,b=[H/(stage+'-'+name+'-'+c)for name in ('native','reference')]
    x,y=[dict(np.load(q/'portfolio.npz'))for q in (a,b)]
    labels=loadcsv(a/'account.csv');dates=[r['day']for r in labels]
    t0=date.fromisoformat(dates[0]);ms=np.array([(date.fromisoformat(d)-t0).days for d in dates])
    np.testing.assert_array_equal(ms,np.arange(2048))
    assert dates[0]=='2021-05-03' and dates[-1]=='2026-12-10'
    terms=read(a/'protocol.json')['windows']
    # Each minute interval terminates at its actual NY common close. For proxy dates
    # the window is recovered from the original paired close calendar.
    common=dates0()
    ix=np.array([dates.index(d)for d in common])
    assert len(ix)==1410 and ix[109]==156 and common[1091]=='2025-09-05'
    g=np.array([float(row['Nav'])for row in labels]);ref=y['cal'];n=g[ix];r=y['nav']
    np.testing.assert_allclose(ref[ix],r,atol=1.e-10,rtol=1.e-10)
    gdd=dd(g);pdd=dd(ref);commondd=dd(n);refdd=dd(r)
    gn=np.r_[0,rates(g)];pn=np.r_[0,rates(ref)]
    cr=np.r_[0,rates(n)];pr=np.r_[0,rates(r)]
    pos=np.array([[float(row[k])for k in ('btc','eth','sol','hype')]for row in labels[157:]])
    assert x['inventory'].shape==y['inventory'].shape==pos.shape==(1891,4)
    assert np.array_equal(x['ends'],y['ends']) and int(x['ends'][-1])==2723100
    assert np.isfinite(g).all()and min(g)>0
    checks=[]
    def test(field,delta,tol,unit,axis):
        values=np.abs(np.asarray(delta))
        assert np.isfinite(values).all()
        series=values.reshape(len(values),-1).max(axis=1)
        checks.append(dict(cost=c,field=field,unit=unit,rows=len(values),tolerance=tol,max_abs=float(series.max()),nonzero=int(sum(series>0)),failed=int(sum(series>tol)),first=axis[int(np.argmax(series>tol))]if np.any(series>tol)else ''))
    test('calendar_return',gn-pn,1e-10,'ratio',dates)
    test('calendar_drawdown',gdd-pdd,1e-10,'ratio',dates)
    test('nav_relative',g/ref-1,1e-9,'ratio',dates)
    test('common_return',cr-pr,1e-10,'ratio',common)
    test('common_drawdown',commondd-refdd,1e-10,'ratio',common)
    test('crypto_quantity',pos-y['inventory'],1e-9,'quantity',dates[157:])
    for k in ('early','earlyrows','goal','core','mix','sales','transfer','fee','prior','third','decision','order','flow','turn','rows','rights','conditional','ticket','book','limits'):
        diff=x[k]-y[k]
        unit='cash' if k in ('fee','book','order','flow','limits') else 'ratio'
        axis=common[1:110] if k.startswith('early') else (common[110:] if len(diff)==1300 else common[1:])
        test(k,diff,1e-5 if unit=='cash' else 1e-9,unit,axis)
    fills=x['fills'];other=y['fills']
    assert fills.shape==other.shape and np.array_equal(fills[:,:2],other[:,:2])
    fillday=np.searchsorted(y['ends'],fills[:,0],side='right')
    daysF=[dates[157+i]for i in fillday]
    test('minute_fill_qty',fills[:,2]-other[:,2],1e-9,'quantity',daysF)
    test('minute_fill_price',fills[:,3]-other[:,3],1e-9,'price',daysF)
    test('minute_fill_usd',fills[:,2]*fills[:,3]-other[:,2]*other[:,3],1e-5,'cash',daysF)
    orders=read(a/'orders.json');original=read(b/'orders.json')
    assert orders==original
    legs=['BTC','ETH','SOL','HYPE','SOXS','SOXL','SPY']
    crypto=[dict(cost=c,day=d,minute=int(z[0]),leg=legs[int(z[1])],native_qty=z[2],python_qty=o[2],native_price=z[3],python_price=o[3],native_amount=abs(z[2]*z[3]),python_amount=abs(o[2]*o[3]))for d,z,o in zip(daysF,fills,other)]
    na,py=[loadcsv(v/'third_orders.csv')for v in (a,b)]
    assert [(v['day'],v['symbol']) for v in na]==[(v['day'],v['symbol']) for v in py]
    third=[]
    for u,v in zip(na,py):
        if any(abs(float(u[k]))>1.e-10 or abs(float(v[k]))>1.e-10 for k in ('old','goal','position','fill','leaves')):
            third.append(dict(cost=c,day=u['day'],symbol=u['symbol'],**{'native_'+k:u[k]for k in list(u)[2:]},**{'python_'+k:v[k]for k in list(v)[2:]}))
    for name in ('old','goal','position','fill','price','notional','leaves'):
        test('third_'+name,[float(i[name])-float(j[name])for i,j in zip(na,py)],1e-5 if name=='notional' else 1e-9,'cash' if name=='notional' else 'price' if name=='price' else 'quantity',[z['day']for z in na])
    cal=[];mapping={j:t for t,j in enumerate(ix)}
    for i,d in enumerate(dates):
        q=dict(cost=c,date=d,phase='opening'if i==0 else 'proxy'if i<=156 else 'execution',
                 common=int(i in mapping),native_nav=g[i],python_nav=ref[i],nav_delta=g[i]-ref[i],relative=g[i]/ref[i]-1,
                 native_return=gn[i],python_return=pn[i],return_delta=gn[i]-pn[i],native_dd=gdd[i],python_dd=pdd[i],dd_delta=gdd[i]-pdd[i])
        if i in mapping:
            h=mapping[i]
            q.update(native_common=cr[h],python_common=pr[h],common_delta=cr[h]-pr[h],native_common_dd=commondd[h],python_common_dd=refdd[h])
        if i>=157:
            a0=i-157
            for j,sym in enumerate(legs[:4]):
                q.update({sym+'_native_qty':pos[a0,j],sym+'_python_qty':y['inventory'][a0,j],sym+'_delta':pos[a0,j]-y['inventory'][a0,j]})
            q['fills']=int(sum(fillday==a0))
            q['notional']=sum(abs(fills[fillday==a0,2]*fills[fillday==a0,3]))
        cal.append(q)
    daily=[];pnl=np.array([[float(z[k])for k in ['Crypto','Semi','Third']]for z in labels])
    cash=[]
    for i,d in enumerate(common[:-1]):
        left,right=ix[i]+1,ix[i+1]
        row=dict(cost=c,decision=d,settlement=common[i+1],phase='proxy' if i<109 else 'execution')
        if i<109:
            unit=pnl[right];target=x['early'][i,24:31];other=y['early'][i,24:31]
            row.update(proxy_turn_go=x['turn'][i],proxy_turn_py=y['turn'][i])
        else:
            j=i-109
            unit=pnl[left:right+1].sum(0)
            target=x['goal'][j];other=y['goal'][j]
            for col,sym in enumerate(legs):
                row.update({sym+'_go_close':x['core'][j,col],sym+'_py_close':y['core'][j,col],sym+'_close_delta':x['core'][j,col]-y['core'][j,col]})
            row.update(third_target_go=x['third'][j],third_target_py=y['third'][j],reserve_go=x['book'][j,4]/75000,reserve_py=y['book'][j,4]/75000,
                        transfer_go=float(labels[right]['Transfer']),transfer_py=y['book'][j,16])
        diff=unit-y['rows'][i,:3]*75000
        cash.append(diff)
        for j,sym in enumerate(legs):
            row.update({sym+'_go_target':target[j],sym+'_py_target':other[j],sym+'_target_delta':target[j]-other[j]})
        for j,sym in enumerate(['crypto','semi','third']):
            row.update({sym+'_go_cash':unit[j],sym+'_py_cash':y['rows'][i,j]*75000,sym+'_cash_delta':diff[j]})
        daily.append(row)
    test('sleeve_net_cash',cash,1e-5,'cash',common[1:])
    windows=[]
    for ph in ('full','actual','dual','post','native94'):
        start,end,count=terms[ph]
        l,h=common.index(start),common.index(end);assert h-l==count
        def metric(nav,curve):
            annual=(nav[h]/nav[l])**(365.25/(ix[h]-ix[l]))-1
            a=dd(curve[ix[l]:ix[h]+1]);b0=dd(nav[l:h+1])
            zeros=np.flatnonzero(a<1e-12)
            return dict(annual=annual,terminal=nav[h]/nav[l],calendar=max(a),common=max(b0),calmar=annual/max(b0),n20=int(sum(np.maximum.reduceat(a,zeros)>=.2)),d20=int(sum(a>=.2)))
        m0=metric(n,g);m1=metric(r,ref)
        windows.append(dict(cost=c,phase=ph,first=start,end=end,n=count,**{'go_'+k:v for k,v in m0.items()},**{'python_'+k:v for k,v in m1.items()},**{k+'_delta':m0[k]-m1[k] for k in m0}))
    return dict(calendar=cal,positions=daily,crypto_fills=crypto,third=third,checks=checks,windows=windows,
        overview=[dict(cost=c,orders=len(orders),fills=len(fills),notional=sum(abs(fills[:,2]*fills[:,3])),qtyDelta=maximum(pos-y['inventory']),thirdTrades=sum(abs(float(v['fill']))>1e-10 for v in na),worstGoal=maximum(x['goal']-y['goal']),navRel=maximum(g/ref-1),absNav=maximum(g-ref),worstDD=maximum(gdd-pdd),dailyReturn=maximum(gn-pn),cash=maximum(cash),failed=sum(t['failed'] for t in checks))])

def dates0():
    if (D/'calendar.json').exists():return read(D/'calendar.json')
    p=ROOT/'research/z2-baseline-transfer-audit_20261219/ledger.json'
    assert sha(p)=='3dc56096174bd7ea100336348c909eda6a5f0371287793adf8201a441f19be07'
    return read(p)['main']['sessions'][-1410:]
def summarize():
    from .z8_ms275e_native_replay import freeze0,finish0,csvout,save,failed
    out={}
    if (D/'results.json').exists():return check(D)
    freeze0(D)
    try:
        parents={}
        for c in ('main','stress'):
            for side in ('native','reference'):
                p=H/('04-'+side+'-'+c)
                parents[p.name]=check(p)
            for k,rows in compare(c).items():out.setdefault(k,[]).extend(rows)
        save(D,'calendar.json',dates0())
        for k,rows in out.items():csvout(D,k,rows)
        passed=not any(r['failed']for r in out['overview'])
        finish0(D,parents=parents,matched=passed)
        print(out['overview'])
        assert passed
    except Exception:failed(D);raise
if __name__=='__main__':summarize()
