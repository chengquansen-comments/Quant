"""MS53+ research. Reconstruct both short books and the direction book. No live inputs."""
from . import z8_msu_neighbor_r1 as old
from .z8_msu_plan import (guard,np,Path,sys,json,inspect,hashlib,math,lru_cache,time,NS,eng,rt,proxy,ms,a,z,h,m,j,rb,days,dates,blocks,COST,N,CUT,LAUNCH,ROOT,spans,S,tab,rec,writer,freeze,read_json,digest,verify,atomic_write,finish,fail,ProcessPoolExecutor,pressure28,scenes,check0,done,valid,asdict,dataclass,base,Rule,run0)
from . import z8_msu_run_r2 as original
from .z8_msf_switch import compare
from unittest.mock import patch
H=ROOT/'z8-ms53-62_20261230'
CAT=ROOT.parent/'backtest_catalog'/H.name
B=H/'00-ledger-r1'
refs=['D','29','44','51','46b','R','JLR96']
ver={k:old.versions[k]for k in refs}
srcdir=Path(__file__).resolve().parents[2]/'research'/'z8-sv43-r-20261229'
def lock(p,label,parents,notes,ids=None):
    p.mkdir(exist_ok=True,parents=True)
    src={q.name:digest(q)for q in sorted(Path(__file__).parent.glob('z8_msv_*.py'))}
    src.update({Path(t.__file__).name:digest(Path(t.__file__))for t in [original,base,run0,rt.motor,rt.motor.base7,guard,rb,proxy,eng,old]})
    freeze(p,dict(strategy_id='Z8.'+label,strategy_version='1.0.0',baseline=ver['D'],controls=ver,variants=ids or ver,capital=S,costs=dict(main=.001,stress=.003),
        windows={q:[dates[l],dates[r],r-l]for q,(l,r)in spans.items()},
        parameters=notes,data_visibility=dict(code=src,parent={q.relative_to(ROOT).as_posix():verify(q) for q in parents},clock='z8-window@1.0.0 纽约日线与UTC20按原短市截止。只用已完成收盘和实持、未平义务。下一时段收益只用于结算。'),
        execution='固定75000 U，复合收益指数。109期代理，2021-10-06按库存差成本衔接原1300期。加密345、V7按冻结的内层成交和独立外部缩放、第三仓次开。独立原生94期按合约订单成交。',scoring='双成本较低共同收盘Calmar排序，日历回撤与深度时间分列，z2-robustness@1.0.0。全部已见历史，不晋升。'))
def source():
    sys.path.insert(0,str(srcdir))
    import run43b as r
    return r
def separate(r,c,early):
    samples=[]
    take=r.sv.old.extract
    def capture(sample,layout):
        samples.append((sample,layout));return take(sample,layout)
    with patch.object(r.sv.old,'extract',capture):
        result=r.runone(c,'SV44-live','early' if early else 'normal')
    (book,union,market,orders,levels,short,long),layout=samples[-1]
    assert layout==(('short','SOXX'),('short','SMH'),('long','SMH'))
    leg=[*short['short_series'],long['new_long']['SMH']['ledger']]
    source0=eng.SV/('check'if early else 'inside2')/(c+'-SV44-live'+('_early'if early else '')+'.npz')
    with np.load(source0)as f:
        for k in ['x','e','turn','dates']:np.testing.assert_array_equal(result[k],f[k])
    x=result['x'];ds=result['dates'].tolist()
    begin=ds.index(dates[0]) if early else 0
    end=ds.index(dates[CUT])if early else len(ds)-1
    resultDays=ds[begin:end+1]
    assert resultDays==(dates[:CUT+1]if early else dates[CUT:])
    split=[];records=[];routes=[];bydate={o['date']:o['asset'] for o in orders if o['leg']=='long'}
    for i in range(begin,end):
        t,d=ds[i:i+2];row=market[d];u=x[i+1];v=x[i]
        pre=np.array([v[7]*row['prior_units'][b]*(item[d]['before_open']-item[t]['nav'])for b,item in enumerate(leg)])
        post=np.array([u[7]*row['units'][b]*(item[d]['nav']-item[d]['before_open'])for b,item in enumerate(leg)])
        shared=u[7]*(row['after_group']-row['before_open'])-u[5]
        split.append(np.r_[pre,-u[6],post,shared])
        assets={q for q in [leg[2][t]['asset'],leg[2][d]['open_asset'],leg[2][d]['asset'],bydate.get(d)]if q}
        assert len(assets)<=1,assets
        routes.append(['SOXS','SOXL','SPY',None].index(next(iter(assets),None)))
    for o in orders:
        if not resultDays[0]<o['date']<=resultDays[-1]:continue
        records.append(dict(signal=o['signal_date'],day=o['date'],account=o['leg']+'-'+o['gauge'],asset=o['asset'],qty=o.get('signed_quantity',''),filled=sum(v['signed_quantity'] for v in o['fills']),rest=o.get('remaining',''),fee=sum(v['fee'] for v in o['fills']),reason=o.get('reason',''),fills=len(o['fills']),execution=json.dumps(o['fills'],ensure_ascii=False,default=float)))
    parts=np.asarray(split);x=x[begin:end+1]
    np.testing.assert_allclose(parts[:,:4].sum(1),x[1:,1]-x[:-1,0],atol=2.e-10)
    np.testing.assert_allclose(parts[:,4:].sum(1),x[1:,0]-x[1:,1],atol=2.e-10)
    tab(B/(c+('-early'if early else '-late')+'-orders.csv'),records)
    h.store(B/(c+('-early'if early else '-late')+'-map.npz'),route=np.array(routes),held=result['e'][begin:end],dates=np.array(resultDays[:-1]),raw=parts)
    if early:return np.c_[parts/x[:-1,:1],np.zeros(CUT)]
    with np.load(m.linked/'paths.npz')as z0:share=z0[c+'share']
    table={(q['day'],q['clock']=='open'):float(q['target'])for q in m.data(m.linked,'clock')if q['cost']==c}
    gap=np.r_[0,x[1:,3]*x[:-1,7]/x[1:,7]*(1-x[1:,5]/x[1:,1])]
    qty=1.;cash=0.;output=[]
    for i,d in enumerate(ds):
        before=qty;charge=0.
        for op in (True,False):
            if (d,op)in table:
                px=x[i,int(op)];amt,cash,turn,fee=m.fund(qty*px,cash,table[d,op],gap[i]if op else x[i,2],m.d.du.u.COST[c])
                qty=amt/px;charge+=fee
            if op:after=qty
        nav=qty*x[i,0]+cash
        if i:output.append(np.r_[parts[i-1,:4]*before,parts[i-1,4:]*after,-charge]*(share[i-1]*1.05/last))
        last=nav
    net=np.stack(output)
    np.testing.assert_allclose(net.sum(1),eng.leg(c,'live')[1],atol=2.e-11)
    return net
def build():
    r=source()
    for f,tag in read_json(old.CAT/'MSU.binding.json')['seals'].items():assert valid(old.H/f)==tag
    lock(B,'MS53-ledger',[old.P,old.A,eng.SV/'inside2',eng.SV/'check'],dict(failure=digest(H/'00-ledger'/'failed_run.json'),repair='各内层订单字段不同。按模拟逐笔有符号成交和费用核对，缺申请量留空，增加方向模块实际损益工具标记，仅在结算时使用。',sources={f.name:digest(f)for f in [Path(r.__file__),Path(r.sv.__file__),Path(r.sv.old.__file__)]},method='仅复核原MS02的三本V7。SOXX与SMH各30%的做空反向工具模块，40%方向模块。隔夜和日内分开重算，按实际单位和原调拨时点结算，公共融资、组合覆盖费及内部调拨差单列。成交与收益必须复现。'))
    r.setup();out=[]
    for c in COST:
        y=separate(r,c,True);w=separate(r,c,False)
        x=old.resolve('D',c,'normal')
        credit=w.sum(1)*1.075*(1.-x['trace'][:,0])*x['trace'][:,10]*S
        np.testing.assert_allclose(credit,x['book'][:,2],atol=1.e-7,rtol=1.e-10)
        h.store(B/f'{c}.npz',early=y,late=w)
        out.append(dict(cost=c,errorU=max(abs(credit-x['book'][:,2])),periods=len(w),proxy=len(y)))
        print(c,out[-1],flush=True)
    tab(B/'reconciliation.csv',out);done(B,count=len(out))
if __name__=='__main__':
    try:build()
    except Exception as e:fail(B,e);raise
