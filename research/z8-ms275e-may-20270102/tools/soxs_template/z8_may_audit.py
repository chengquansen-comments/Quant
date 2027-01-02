"""Calculate overlap, execution, data quality and continuity checks without reselecting a strategy."""
from .z8_may_full import *
import csv
from collections import defaultdict
from .z8_ms275e_native_diff import check as prior_check
D=H/'05-review'
OLD=H.parent/'z8-ms275e-native_20270102'
labels=dict(proxy='Z8.MS275E@0.1.0',**SPECS)
windows={'full':(0,n),'early':(0,cut),'later':(cut,n),'dual':(0,join),'post':(join,n),'late':(922,n),'native94':(1315,n)}
def seal(path):
    key=verify(path)
    binding=CAT/path.name/'backtest_record.json'
    assert read(binding)['artifacts_sha256']==dict(protocol=digest(path/'protocol.json'),results=key)
    cfg=read(path/'protocol.json')['data_visibility']
    for f,v in cfg['code'].items():assert digest(Path(__file__).with_name(f))==v,f
    return key
def ledger(c,case):
    p=OLD/('04-native-'+c) if case=='proxy' else H/('03a-'+case+'-'+c)
    a=b.load(p/'portfolio.npz')
    daily=b.table(p,'account')
    a['cal']=np.array([float(v['Nav'])for v in daily]);a['nav']=a['cal'][b.days]
    return p,a,daily
def check_cost(c,reports):
    oldp,old,op=ledger(c,'proxy')
    p,x,daily=ledger(c,'carry')
    assert len(daily)==len(op)==2048
    assert read(p/'metrics.json')['Decisions']==n
    assert np.all(x['goal'][:join,3]==0)
    assert read(p/'days.json')==ds
    metrics=[]
    for case in labels:
        folder,z0,act=ledger(c,case)
        compare=old if case in ('carry','proxy') else x
        assert len(z0['nav'])==n+1 and z0['nav'][0]==1.
        for window,(l,h)in windows.items():
            if case=='proxy' and window=='early':assert len(z0['early'])==cut
            stat=b.a.metric(z0,compare,l,h)
            stat.update(key=case,strategy=labels[case],cost=c,window=window,first=ds[l],last=ds[h],n=h-l,against='proxy'if case in ('proxy','carry')else'carry')
            assert np.isfinite(stat['cagr'])
            metrics.append(stat)
    reports['metrics']+=metrics
    for i,t in enumerate(daily):
        reports['daily'].append(dict(cost=c,day=t['day'],phase='new'if i<=b.days[cut]else'overlap',
            new=t['Nav'],old=op[i]['Nav'],newDD=t['Drawdown'],oldDD=op[i]['Drawdown'],newR=t['Return'],oldR=op[i]['Return'],
            fees=t['Fees'],funding=t['Funding'],crypto=t['Crypto'],semi=t['Semi'],third=t['Third'],**{q:t[q]for q in ('btc','eth','sol','hype')}))
    for i,dt in enumerate(ds[:-1]):
        row=dict(cost=c,signal=dt,settle=ds[i+1],phase='new' if i<cut else 'overlap')
        for j,s in enumerate(('BTC','ETH','SOL','HYPE','SOXS','SOXL','SPY')):
            row[s+'_goal']=x['goal'][i,j];row[s+'_end']=x['core'][i,j]
            row[s+'_old']=old['goal'][i-cut,j] if i>=cut else old['early'][i,24+j]
        for l,k in enumerate(('crypto','semi','third')):
            row[k+'_net']=x['rows'][i,l]*75000
            row[k+'_old_cash']=old['rows'][i,l]*75000
        row.update(third=x['third'][i],prior=x['prior'][i],reserved=x['book'][i,4]/75000,pending=x['decision'][i,22])
        reports['positions'].append(row)
    r=x['nav'][cut]/old['nav'][cut]
    assert abs(r*(x['nav'][-1]/x['nav'][cut])/(old['nav'][-1]/old['nav'][cut])-x['nav'][-1]/old['nav'][-1])<1e-10
    for key in ('goal','core','third','fee','rights','sales','order','transfer','rows'):
        v=x[key][cut:];w=old[key][-1300:]
        delta=abs(v-w).reshape(1300,-1).max(1)
        hits=np.flatnonzero(delta>1e-9)
        reports['seam'].append(dict(cost=c,field=key,count=len(hits),first=ds[cut+hits[0]] if len(hits) else '',last=ds[cut+hits[-1]] if len(hits) else '',maximum=max(delta),postHype=max(delta[982:])))
    q=np.array(read(p/'opening.json')['seed'])[:4]
    open0=b.load(A/'market.npz')['bars'][4320,:,0]
    lot=np.array([.001,.001,1.])
    initial=np.trunc(q[:3]*75000/open0/lot)*lot
    all_fills=x['fills']
    stop=(END-START)//60000
    fills=all_fills[all_fills[:,0]<stop]
    assert np.all(np.diff(fills[:,0])>=0) and max(fills[:,1])<=2
    tprice=b.load(A/'market.npz')['bars']
    orders=[w for w in read(p/'orders.json')if w[0]<ds[cut]]
    for day,kind,j,red,amount,reference,filled,value,left,quotes in orders:
        assert abs(abs(amount)-filled-left)<1.e-8
        reports['orders'].append(dict(cost=c,day=day,kind=kind,asset=COINS[j],reduce=red,qty=amount,filled=filled,notional=value,unfilled=left,quotes=json.dumps(quotes)))
    cash=defaultdict(float)
    for minute,j,amount,price in fills:
        j=int(j);t=START+int(minute)*60000;bar=tprice[int(minute)+4320-1,j]
        assert bar[1]<price if amount>0 else bar[2]>price
        assert abs(amount/lot[j]-round(amount/lot[j]))<1e-7
        assert abs(amount)<=((bar[4]-bar[5]) if amount>0 else bar[5])*(.01 if c=='main'else .005)+1e-8
        cash[j]+=abs(amount*price)
        reports['fills'].append(dict(cost=c,utc=str(np.datetime64(t,'ms')),asset=COINS[j],qty=amount,price=price,value=abs(amount*price)))
    fees=b.table(A,'funding');charge=defaultdict(float)
    for row in fees:
        j=COINS.index(row['asset']);minute=(int(row['time'])-START)//60000
        current=initial[j]+fills[(fills[:,0]<=minute)&(fills[:,1]==j),2].sum()
        pnl=current*float(row['perUnit']);charge[j]+=pnl
        reports['funding'].append(dict(cost=c,qty=current,actualCharge=pnl,**row))
    np.testing.assert_allclose(sum(charge.values()),sum(float(r['Funding'])for r in daily[1:157]),atol=1e-6,rtol=0)
    np.testing.assert_allclose(sum(cash.values())*(.001 if c=='main' else .003),sum(float(r['Fees']) for r in daily[1:157]),atol=1e-6,rtol=0)
    np.testing.assert_allclose([initial[j]+fills[fills[:,1]==j,2].sum()for j in range(3)],x['inventory'][155,:3],atol=1.e-8)
    for j,s in enumerate(COINS):
        reports['coins'].append(dict(cost=c,asset=s,opening=initial[j],ending=x['inventory'][155,j],ordered=sum(v[2]==j for v in orders),fills=sum(fills[:,1]==j),notional=cash[j],funding=charge[j]))
    mm=b.load(p/'pressure.npz')
    assert sum(mm['minutes'][:cut])==224640 and sum(mm['minutes'])==2947740
    assert max(mm['submit_error'])<1.e-5 and max(mm['close_error'])<1.e-5
    for win,(l,h)in windows.items():
        fields=['peak_equity','peak_pending','peak_buy_first','peak_tie_first']
        q0=np.stack([mm[f][l:h]for f in fields])
        peak=q0.max(0);i=int(np.argmax(peak))
        reports['risk'].append(dict(cost=c,window=win,maxPeak=max(peak),at=ds[l+i],warnings=int(sum(peak>=1)),above200=int(sum(peak>2)),**{k:float(np.max(q0[j]))for j,k in enumerate(fields)}))
    assert ds[0]=='2021-05-03' and ds[cut]=='2021-10-06'
    reports['parity']+=b.table(H/('04a-python-'+c),'comparison')
    assert not any(int(r['failed'])for r in reports['parity'])
def run():
    if (D/'results.json').exists():return seal(D)
    parents=[C]+[H/('03a-'+k+'-'+c)for c in b.costs for k in SPECS]+[H/('04a-python-'+c)for c in b.costs]
    checks={p.name:seal(p)for p in parents}
    prior={c:prior_check(OLD/('04-native-'+c))for c in b.costs}
    freeze(D,dict(versions=labels,parent=prior,scope='双成本逐日和逐笔核验，原三仓代理路径、历史规格、冻结规格、空仓和标准初始化。原生Step与原Python控制器独立复核。历史网格与开账敏感性不用于选优。'),parents)
    try:
        out=defaultdict(list)
        for c in b.costs:check_cost(c,out)
        for k,rows in out.items():csvout(D,k,rows)
        finish(D,checks=checks,records={k:len(v)for k,v in out.items()})
        print('review',list(out),flush=True)
    except Exception:failed(D);raise
if __name__=='__main__':
    with reserve(maximum=1,startup_mib=550,per_process_mib=500):run()
