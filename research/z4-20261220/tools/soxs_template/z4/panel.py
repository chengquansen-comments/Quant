"""Offline Z4. Reconcile held quantities, official net P&L and protected signals."""
from tools.soxs_template.z3_budget79 import *
from tools.soxs_template import z2_robustness as audit
from datetime import datetime,timezone
import gzip,sys,time,traceback
from collections import Counter
HERE=Path(__file__).parent
PANEL=ROOT/'z4-panel_20261220'
STUDY=ROOT/'z4-pool_20261220'
COST=x.Z1.FEES
SOXX=x.Z1.REPO/'data/local/ai_all_weather/market/raw/SOXX.json.gz'
HIST=(last.RUN,exits.RUN,qa.RUN,n.RUN,old.RUN,prior.RUN,marg.RUN,f.RUN,OUT)
def clean(v):
    return json.loads(json.dumps(v,default=lambda t:t.tolist(),allow_nan=False))
def freeze(folder,proto):
    folder.mkdir(exist_ok=True)
    jm.write_frozen(folder/'protocol.json',clean(proto))
def finish(folder,metrics,lines):
    jm.write_frozen(folder/'summary.json',clean(metrics))
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode())
    jm.write_frozen(folder/'results.json',dict(strategy_id=read_json(folder/'protocol.json')['strategy_id'],strategy_version='0.1.0',
        protocol_sha256=digest(folder/'protocol.json'),artifacts_sha256={u.name:digest(u) for u in folder.iterdir() if u.suffix in ['.json','.md','.gz'] and u.name not in ['protocol.json','results.json']},results=clean(metrics)))
def pack(folder,key,data):
    path=folder/(key+'.json.gz')
    payload=gzip.compress(canonical(clean(data)),compresslevel=4,mtime=0)
    if path.exists():assert path.read_bytes()==payload
    else:atomic_write(path,payload)
def unpack(folder,key):return json.loads(gzip.decompress((folder/(key+'.json.gz')).read_bytes()))
def factor(dates):
    r=json.loads(gzip.decompress(SOXX.read_bytes()))['chart']['result'][0]
    prices={datetime.fromtimestamp(t,timezone.utc).date().isoformat():v for t,v in zip(r['timestamp'],r['indicators']['quote'][0]['close']) if v}
    return [prices.get(d) for d in dates]
def costs(data,b,fee):
    a,funds,terms,tick,lot,minimum,idx,groups,origin=data
    pos=np.array(b['ledger'][0][5])*0
    for row in b['fills']: 
        if row[2]<b['ledger'][0][1]:pos[row[1]]+=row[4]
    pos=np.array(b['ledger'][0][5])-pos
    j=t=0;out=[]
    for row in b['ledger']:
        pay=np.zeros(7);charges=pay.copy();turn=pay.copy()
        while j<len(b['fills']) and b['fills'][j][2]<row[1]:
            oid,k,h,px,q=b['fills'][j]
            pay+=pos*funds[t:h].sum(0);t=h
            pos[k]+=q;turn[k]+=abs(px*q);charges[k]+=abs(px*q)*fee;j+=1
        pay+=pos*funds[t:row[1]].sum(0);t=row[1]
        assert np.max(abs(pos-row[5]))<1e-7 and abs(pay.sum()+row[9])<1e-6 and abs(charges.sum()+row[10])<1e-6
        out.append([pay,charges,turn])
    return np.array(out)
def v7(c,dates,book):
    a=read_json(s.OLD)[c];b=read_json(s.TAIL)['scenario'][c]
    rows={v['date']:v for v in a['book']['ledger']+b['book']}
    market=a['market']|b['market']
    # Allocate only the common overlay residual by opening sleeve capital.
    share=np.array([market[day]['sleeve_nav'] for day in dates])
    share/=share.sum(1)[:,None]
    oldparts=np.asarray(book['parts'])[:,4:]
    rem=np.asarray(book['remainder'])[:,1]
    net=oldparts+rem[:,None]*share[:-1]
    np.testing.assert_allclose(net.sum(1),np.array(book['returns'])[:,1],atol=1e-12)
    raw=[{k:rows[t].get(k) for k in ('target','units','nav','overlay_fee','borrow_cost','debt')}|
         {k:market[t][k] for k in ('closed','units','reserves','sleeve_nav')}|dict(overlay_units=rows[t]['units']) for t in dates]
    orders=[{k:o.get(k) for k in ('date','signal_date','leg','gauge','asset','quantity','filled_quantity','price','fee','reason')} for o in a['orders']+b['orders'] if dates[0]<=o['date']<=dates[-1]]
    return net,dict(raw=raw,orders=orders,parts=oldparts,residual=rem,capital=share)
def support(r,dates):
    def down(q):return np.sqrt(np.mean(np.minimum(q,0)**2,0))
    levels=np.array([down(r[i-21:i])/np.maximum(down(r[max(0,i-252):i]),1e-9) for i in range(63,len(r)+1)])
    def events(v):
        t=np.flatnonzero(v)+63
        return dict(days=len(t),separated21=Counter(dates[i][:4] for i in t[np.diff(t,prepend=-100)>21]))
    return {str(k):[[events((v>k)&(v>0)),events((v<=k)&(v>0)),int(sum(v==0))] for v in levels.T] for k in [.9,1,1.1]}
def run():
    sources={u.name:z.pool.shared.old.verified(u) for u in (*HIST,s.RUN,ROOT/'z3-factorial-77-audit_20261220',ROOT/'z3-budget-79-audit_20261220')}
    dates=read_json(OUT/'plans.json')['dates'];cut=dates.index(HYPE)
    files=[HERE/'panel.py',s.OLD,s.TAIL,SOXX,d.inp.PANEL,qa.src.align.SIGNAL,g.TIERS,OUT/'plans.json',Path(engine.__file__),Path(f.__file__),Path(audit.__file__),*[RUN/(c+'.json') for c in COST]]
    freeze(PANEL,dict(strategy_id='Z4-P',strategy_version='0.1.0',baseline=FULL,capital=SEED,costs=COST,windows=[dates[0],HYPE,dates[-1]],
      parameters=dict(legs=s.LEGS,tools=s.ASSETS,variants=['Z4-P-'+j+'@0.1.0' for j in s.LEGS],common='V7共享残差按期初资本分摊，独立加密以保护后原分量单独执行，成交按分钟归集。'),
      execution='纽约共同收盘、北京08被动；复用Z3.62.2，历史V7日代理，原生合约另列。',scoring='目标及原净值逐日复现，仓位数量及费用复算，先验支持度。',data_visibility=dict(sources=sources,files={u.name+str(i):digest(u) for i,u in enumerate(files)})))
    print('frozen',flush=True)
    ds,args=d.prepare();assert dates==ds
    plans=read_json(OUT/'plans.json');ref=read_json(f.RUN/'ledger.json')
    _,ds,data=tape.load(dates);assert ds==dates
    print('tape loaded',flush=True)
    panel=read_json(d.inp.PANEL);assert panel['dates']==ds
    summary={};clk=x.PH.F.schedule(ds[0],ds[-1])
    pack(PANEL,'clock',dict(dates=ds,observed=[clk[t][1] for t in ds],submit=[data[-1]+u[1]*60000 for u in data[2]],soxx=factor(ds),prices=panel['prices'],ratio=panel['ratio']))
    for c,fee in COST.items():
        b=args[c][0][0];sig=read_json(qa.src.align.SIGNAL)[c]
        goal=qa.src.align.inputs(args[c],sig)/np.array(b['shares'])[:,0:1]
        w,v=f.plan(args[c],c,sig,panel,(1,1,1,20),None)
        oldw,oldv=map(np.array,plans['plans'][c][FULL])
        np.testing.assert_allclose(w,oldw,atol=1e-10,rtol=0)
        net,detail=v7(c,ds,b)
        vv=net*np.array(b['shares'])[:-1,1:]*1.05
        np.testing.assert_allclose(vv.sum(1),oldv,atol=1e-12)
        stats,l=engine.replay(data,ds,oldw,oldv,fee,FULL,full=True)
        cost=costs(data,l,fee)
        for key in ('nav','gross','calendar'):np.testing.assert_allclose(l[key],ref['paths'][c][FULL][key],rtol=1e-10)
        pos=np.array([u[5] for u in l['ledger']]);mark=np.array([u[6] for u in l['ledger']])
        cash=np.array([u[3] for u in l['ledger']])
        np.testing.assert_allclose(cash+(pos*mark).sum(1),l['calendar'][1:],atol=1e-6,rtol=0)
        pnl=np.array([u[7] for u in l['ledger']])-cost[:,:2].sum(1)
        ix=np.cumsum([(date.fromisoformat(v)-date.fromisoformat(u)).days for u,v in zip(ds,ds[1:])])-1
        pnl8=np.column_stack([np.add.reduceat(pnl[:,:4],np.r_[0,ix[:-1]+1],axis=0)/np.array(l['nav'][:-1])[:,None],vv])
        error=max(abs(np.diff(l['nav'])-pnl8.sum(1)*l['nav'][:-1]))
        assert error<1e-6
        standalone=[];units=[]
        for j in range(4):
            u=np.zeros_like(oldw);u[:,j]=goal[:,j]
            st,book=engine.replay(data,ds,u,np.zeros(len(ds)-1),fee,'Z4-P',full=True)
            standalone.append(np.diff(book['nav'])/book['nav'][:-1])
            units.append(dict(nav=book['nav'],fees=[-a[10] for a in book['ledger']],funding_paid=[-a[9] for a in book['ledger']],qty=[a[5][j] for a in book['ledger']]))
        unit=np.column_stack([np.array(standalone).T,net])
        summary[c]=dict(max_dollar_error=error,target_max_delta=np.max(abs(w-oldw)),end=l['nav'][-1],cagr=stats['cagr'],calendar_dd=stats['calendar_dd'],residual_max=max(abs(detail['residual'])),support=support(unit,ds))
        print(c,error,stats['cagr'],flush=True)
        pack(PANEL,c,dict(signal=goal,raw_signal=sig,signed=b['signed'],unit=unit,isolated=units,semi=detail,official=oldw,semi_credit=vv,contributions=pnl8,fee_funding_order='funding paid, fees, turnover',cost=cost,execution=l))
    finish(PANEL,summary,['# Z4-P@0.1.0 · '+FULL,'','|成本|最大逐期差 USDT|终值|','|---|---:|---:|']+[f"|{c}|{v['max_dollar_error']:.3g}|{v['end']:.2f}|" for c,v in summary.items()])
if __name__=='__main__':run()

