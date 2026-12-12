"""ROOM tuning: fixed plans; causal monthly decisions; incremental DBC under both delays."""
from dataclasses import replace
import json
from pathlib import Path
import numpy as np
import pandas as pd
from tools.market import all_weather_leg_protection as protection
from tools.market.all_weather_awrr_skip_support import dr,verified,full,load_inputs
from tools.market.all_weather_rr2c import save
from tools.market.all_weather_stage1r import js,sha,years
from tools.market.all_weather_v21 import pipe_a,metrics,engine

O=dr.ROOT/'reports/research/all-weather-return-risk-allocation/codex-loops/room-tuning'
D=O.parent
V=pd.read_csv(O/'versions.csv').set_index('id')
AB=V.query("role=='ablation'").path.tolist()
GRID=V.query("role=='grid'").path.tolist()
WF='RT-WF'
R='ROOM'
REF=[R,'B','A0','SPY']
SY=list(dr.ASSETS)
W=['w_'+s for s in SY]
G=np.array([0,1,1,2,3])
REG=[(10,'regular'),(20,'regular')]
LAG=[(10,d) for d in dr.MODES[1:]]
def check_inputs():
    d=json.loads((O/'inputs.json').read_text())
    assert d['pin']=='2ca42dbf51c187a4e18cbdb77511c138d81ad127' and d['versions']==sha(O/'versions.csv')
    for p,digest in d['files'].items():assert sha(dr.ROOT/p)==digest,p
    assert len(GRID)==27 and len(AB)==16 and len(set(V.path))==46
def features(m,marks):
    shadow=dr.x1.sleeve_market(m,dr.x1.inner_mix(m)[0])
    obs=dr.x1.s.rv.observations(shadow,126)
    history=np.c_[m.returns,m.cash_returns]
    guard=protection.indicator_states(m.log_index)['MA'][:,4]
    result={}
    for t in marks:
        C=pipe_a.estimate(shadow.returns,t)
        strat=[dr.cap(dr.erc(C,np.r_[b,(1-b)*np.array([3,2,5,5])/15]),G) for b in (.4,.6)]
        result[t]=(strat,np.sign(shadow.log_index[t-21]-shadow.log_index[t-210]),
            dr.x1.s.rv.candidates(obs[t],'relative_high_vol'),pipe_a.estimate(history,t)*252.)
    return result,guard
def init():
    global m,guard,orig,cov,limit,ts,feat,dates,rf,scale
    check_inputs()
    m,guard,orig,cov,limit=load_inputs()
    ts=[t for t in orig if t+1<len(m.dates)]
    dates=pd.Series(m.dates[m.start:]);rf=m.cash_returns[m.start:]
    feat,ch=features(m,ts)
    assert np.array_equal(ch,guard) and len(ts)==222 and len(dates)==4654
    scale={t:round(orig[t].sum(),2) for t in ts}
    assert sum(v==.95 for v in scale.values())==188
    for t in ts:np.testing.assert_array_equal(feat[t][-1],cov[t])
def make(t,idx,mask,M,RV,source):
    strat,mom,rv,_=source[t]
    w=dr.cap(strat[idx]*(1+M*mom),G)
    shift=min(.05,w[1],max(0.,.30-w[3])) if mask&4 else 0.
    w[1]-=shift;w[3]+=shift
    ok=rv.copy()
    if mask&1 and guard[t]:ok[4]=False
    fund=w[~ok].sum()
    move=np.zeros(5)
    if RV and ok.any() and fund>0:
        move=ok*min(RV,fund)/ok.sum()
        for i in np.unique(G[ok]):
            use=G==i
            move[use]*=min(1.,max(0.,dr.ROUTE_CAPS[i]-w[use].sum())/move[use].sum())
        w[~ok]*=1-move.sum()/fund
        w+=move
    return dr.x1.expand(w,([.5,.5],[0.,1.])[idx])*scale[t],shift,move.sum()
def test(t,w,D):
    y=w.copy()
    if D and guard[t]:y[4]*=.5
    y=full(y)
    prod=y*(cov[t]@y)
    e=prod[dr.EQ].sum()/prod[:-1].sum()
    cap=(np.bincount(dr.GROUPS,weights=w)<=dr.ROUTE_CAPS+1e-10).all()
    assert w.min()>=0 and y.min()>-1e-10 and cap
    return e<=limit[t]+2e-9,e,y,np.sqrt(prod.sum())
def build(key,marks=None,src=None):
    if marks is None:marks=ts
    if src is None:src=feat
    row=V.loc[key]
    D=bool(row['mask']&1)
    last=False
    out={}
    for t in marks:
        kw=t,0,row['mask'],row.M/1e4,row.R/100,src
        p,gp,rp=make(*kw)
        a,ga,ra=make(t,1,*kw[2:])
        mid=p+(a-p)*.25
        half=p+(a-p)*.5
        passed,rcp,*_=test(t,p,D)
        attack,rca,*_=test(t,a,D)
        q,rcq,*_=test(t,mid,D)
        h,rch,*_=test(t,half,D)
        if attack:w,state=a,'A'
        elif not passed:w,state=orig[t],'B'
        elif row.F==50 and q and last and h:w,state=half,'F50'
        elif row.F>=25 and q:w,state=mid,'F25'
        else:w,state=p,'P'
        use=D or state=='B'
        ok,rc,y,sigma=test(t,w,use)
        assert ok and abs(w.sum()-scale[t])<1e-10
        out[t]=(w,use,dict(key=key,signal=m.dates[t],execution=m.dates[t+1],state=state,
            attack=attack,defense=passed,quarter=q,prev_quarter=last,half=h,rc_A=rca,rc_P=rcp,rc_25=rcq,rc_50=rch,
            limit=limit[t],rc=rc,sigma=sigma,guard_on=use and guard[t],D_enabled=use,source_DBC=w[4],
            shift_A=ga,shift_P=gp,RV_A=ra,RV_P=rp,reason=('attack_ok' if attack else 'both_fail' if not passed else
            'F00' if not row.F else 'quarter_fail' if not q else 'quarter_ok' if row.F==25 else 'confirmation_missing'
            if not last else 'half_fail' if not h else 'half_ok'),**dict(zip(SY,y))))
        last=q
    return out
def support(book):
    rows=[]
    df=pd.DataFrame([v[2] for v in book.values()])
    y=df.execution.str[:4].astype(int)
    def record(k,f):
        runs=int((f&~f.shift(fill_value=False)).sum())
        row=[int(f.sum()),runs,int((f&(y<=2015)).sum()),int((f&y.between(2016,2020)).sum()),int((f&(y>=2021)).sum())]
        rows.append([k,*row])
        return row
    a=df.attack
    assert record('attack',a)==[64,20,36,12,16]
    assert record('defense',~a)==[158,20,55,48,55]
    assert record('25',~a&df.quarter)==[72,30,21,23,28]
    assert record('25_fail',~a&~df.quarter)==[86,23,34,25,27]
    assert record('50_confirm',~a&df.quarter&df.prev_quarter&df.half)==[42,24,14,12,16],rows
    for ratio,N in [(.125,79),(.375,67),(.5,48)]:
        z=[]
        for t in ts:
            p=make(t,0,15,.4375,.10,feat)[0]
            v=make(t,1,15,.4375,.10,feat)[0]
            z.append(test(t,p+ratio*(v-p),True)[0])
        assert record(str(ratio),~a&pd.Series(z))[0]==N
    save(O/'feasibility.csv',pd.DataFrame(rows,columns=['label','months','runs','early','middle','late']))
def prefix():
    results=[]
    for day in ['2009-03-12','2013-12-31','2015-08-25','2020-03-23','2022-10-20','2025-04-09']:
        n=m.dates.index(day)+1
        fields={k:getattr(m,k)[:n] for k in ('dates','opens','closes','log_index','returns','cash_returns','bill_open','bill_close')}
        marks=[t for t in ts if t<n-1]
        sub=replace(m,month_ends=tuple(marks),**fields)
        part,g=features(sub,marks)
        assert np.array_equal(g,guard[:n])
        for t in marks:
            for s,u in zip(part[t],feat[t]):np.testing.assert_allclose(s,u,rtol=0,atol=1e-12)
        # All downstream functions take only this row, prior flags and the fixed S95 input.
        results.append(dict(cutoff=day,months=len(marks),feature_guard_ok=True))
    save(O/'prefix.csv',pd.DataFrame(results))
def anchors():
    room=build(R)
    support(room)
    prefix()
    ab=pd.read_csv(verified('paths/A0-targets.csv'),float_precision='round_trip').set_index('date')
    b={};a0={}
    for t in ts:
        v=ab.loc[m.dates[t]]
        a0[t]=(np.array([v.Equity,v.TLT,v.IEF,v.GLD,v.DBC*(2 if guard[t] else 1),0]),True,{})
        b[t]=(orig[t],True,{})
        p=make(t,0,15,.4375,.10,feat)[0]
        np.testing.assert_allclose(p,orig[t],atol=1e-10,rtol=0)
        np.testing.assert_allclose(limit[t],max(.55,test(t,p/scale[t],True)[1]),atol=1e-10,rtol=0)
    return {R:room,'B':b,'A0':a0,'SPY':{ts[0]:(np.eye(6)[0],False,{})}}


def replay(key,book,bps,mode='regular',regular=None):
    lag=1 if mode=='regular' else 2
    rate=bps/1e4
    shares=np.zeros(6)
    nav=cash=1e5
    packets={};rows=[];fills=[];opens=[]
    held=shares.copy()
    on=False;dbc=0.;residual=0.
    for t in range(m.start-1,len(m.dates)):
        if t>=m.start:
            old=nav
            o,c=m.opens[t],m.closes[t]
            reserve=cash*(m.bill_open[t]/m.bill_close[t-1]-1.)
            cash+=reserve
            pnl=shares*(o-m.closes[t-1])
            fee=notional=0.
            tick=t-lag
            if t-1 in ts:opens.append(cash+shares@o)
            if tick in packets:
                w,forecast,scheduled=packets[tick]
                if scheduled and key=='SPY' and lag==1:forecast=w*cash/o
                if scheduled and mode==dr.MODES[1]:forecast=regular[tick][1].copy()
                if mode==dr.MODES[2]:forecast=old*w/m.closes[t-1]
                if not scheduled:
                    v=shares.copy()
                    v[4]=forecast[4]
                    forecast=v
                packets[tick]=(w,forecast,scheduled)
                new,cash,notional,fee=engine.fill(shares,cash,forecast,o,rate,rate,False)
                delta=new-shares
                if not scheduled:assert (np.delete(delta,4)==0).all()
                assert abs((abs(delta*o).sum()+abs(delta@o))*rate-fee)<1e-7
                fills.append([m.dates[tick],m.dates[t],scheduled,fee,notional,*delta])
                shares=new
            income=cash*(m.bill_close[t]/m.bill_open[t]-1.)
            reserve+=income;cash+=income
            pnl+=shares*(c-o)
            nav=cash+shares@c
            residual=max(residual,abs(nav-old-pnl.sum()-reserve+fee))
            assert residual<1e-7 and cash>=0 and shares.min()>=0 and nav>0
            held=shares*c/nav
            rows.append([m.dates[t],nav,fee,notional/old,cash,reserve,*held,cash/nav])
        if t+lag>=len(m.dates):continue
        if t in book:
            goal,on,_=book[t]
            w=goal.copy()
            dbc=w[4]
            if on and guard[t]:w[4]*=.5
        elif on and dbc>0 and guard[t]!=guard[t-1]:
            w=held.copy()
            if guard[t]:w[4]=min(w[4],dbc*.5)
            else:w[4]+=max(0.,min(dbc-w[4],.30-w[4],1.-w.sum()))
        else:continue
        assert w.min()>=0 and w.sum()<=1.+1e-9
        packets[t]=(w,nav*w/m.closes[t],t in book)
    f=pd.DataFrame(rows,columns=['date','nav','fee','turnover','cash','reserve_pnl',*W])
    o=pd.DataFrame(fills,columns=['signal','execution','monthly','fee','notional',*['delta_'+k for k in SY[:-1]]])
    assert o.execution.is_unique and len(o)==len(packets)
    assert o.execution.tolist()==[m.dates[t+lag] for t in packets]
    assert abs(o.notional.sum()*rate-f.fee.sum())<1e-7
    assert abs(f[W].sum(axis=1)-1).max()<3e-12
    opens[0]=1e5
    monthly=np.diff(np.log(np.r_[opens,nav]))
    assert abs(monthly.sum()-np.log(nav/1e5))<1e-10
    return f,o,packets,monthly,residual

def reference(key,bps,f):
    if key==R:
        if bps==10:
            old=pd.read_csv(D/'equity-switch/daily/ROOM.csv.gz',float_precision='round_trip').query('key=="ROOM"')
        else:
            prev=pd.read_csv(D/'equity-budget-grid/book/targets60.csv.gz',float_precision='round_trip').query("route=='safe-R60-Q100'").set_index('signal')
            bk={}
            for t in ts:
                row=prev.loc[m.dates[t]]
                v=row[SY[:-1]].values.astype(float)
                if guard[t]:v[4]*=2
                bk[t]=v
            old=dr.x1.replay(m,key,bk,guard,bps)[0]
        path=D/'equity-budget-grid/book/'
        with np.load(path/'nav60.npz') as z:np.testing.assert_allclose(f.nav,z[f'safe-R60-Q100_{bps}_regular'],rtol=0,atol=1e-5)
        if bps==10:
            with np.load(path/'weights60.npz') as z:np.testing.assert_allclose(f[W],z['safe-R60-Q100'],rtol=0,atol=1e-8)
    else:
        old=pd.read_csv(D/f'history-2008/daily/{key}.csv.gz',float_precision='round_trip').query('bps==@bps and mode=="regular"')
    assert f.date.tolist()==old.date.tolist()
    dn=abs(f.nav.values-old.nav.values).max()
    dw=abs(f[W].values-old[W].values).max()
    assert dn<=1e-5 and dw<=1e-8,(key,bps,dn,dw)
    return dict(key=key,bps=bps,nav_error=dn,weight_error=dw,weights_rebuilt=key==R and bps==20)

def execute(key,book,acct,monthly,checks,ref):
    paths=[];orders=[]
    for bps,mode in REG+(LAG if key in (WF,R,'B','A0') else []):
        f,o,p,ret,residual=replay(key,book,bps,mode,pack if mode!='regular' else None)
        if mode=='regular' and bps==10:pack=p
        if key in REF and mode=='regular':ref.append(reference(key,bps,f))
        acct[key,bps,mode]=metrics.returns(f)
        monthly[key,bps,mode]=ret
        if mode=='regular' and bps==10 and key in (R,'B'):
            stats=metrics.risk_metrics(acct[key,bps,mode],rf,years(dates))
            if key==R:np.testing.assert_allclose([stats[n] for n in ('cagr','max_drawdown','daily_es95')],[.087532,.152443,.012337],rtol=0,atol=5.1e-7)
            else:assert abs(stats['cagr']-.083525)<5.1e-7
        paths.append(f.assign(bps=bps,mode=mode))
        orders.append(o.assign(bps=bps,mode=mode))
        checks.append(dict(key=key,bps=bps,mode=mode,error=residual,fee_error=abs(o.notional.sum()*bps/1e4-f.fee.sum()),
             monthly_orders=o.monthly.sum(),intramonth=(~o.monthly).sum(),off_leg_max=abs(o.loc[~o.monthly,['delta_'+s for s in SY[:-1] if s!='DBC']]).max().max() if (~o.monthly).any() else 0,
             first=o.execution.iloc[0],min_cash=f.cash.min()))
    save(O/f'daily/{key}.csv.gz',pd.concat(paths,ignore_index=True))
    save(O/f'orders/{key}.csv.gz',pd.concat(orders,ignore_index=True))

def gate():
    init()
    books=anchors()
    acct={};monthly={};checks=[];ref=[]
    for k in REF:execute(k,books[k],acct,monthly,checks,ref)
    print(pd.DataFrame(ref).to_string(index=False),flush=True)
    save(O/'reproduction.csv',pd.DataFrame(ref))
    return books,acct,monthly,checks,ref


def selection(acct):
    years_index=dates.str[:4].astype(int).values
    decisions=[];training=[]
    for year in range(2008,2027):
        chosen=R;reason='initial';positive=0;eligible=0;baseline_ok=True;best=0.
        if year>=2014:
            mask=(years_index>=year-5)&(years_index<year)
            last=next(t for t in ts if m.dates[t+1].startswith(str(year)))
            assert dates[mask].iloc[-1]==m.dates[last]
            span=years(dates[mask])
            def calc(key,b):
                return metrics.risk_metrics(acct[key,b,'regular'][:last+1-m.start][mask[:last+1-m.start]],rf[mask],span)
            limits={b:1.05*calc('A0',b)['daily_es95'] for b in (10,20)}
            bench={b:calc(R,b)['cagr'] for b in (10,20)}
            pool=[]
            for k in GRID:
                step=V.loc[k]
                row=dict(year=year,key=k,start=dates[mask].iloc[0],end=m.dates[last])
                valid=True
                for b in (10,20):
                    v=calc(k,b)
                    row.update({f'cagr{b}':v['cagr'],f'dd{b}':v['max_drawdown'],f'es{b}':v['daily_es95'],f'limit{b}':limits[b]})
                    valid=valid and v['max_drawdown']<=.157748 and v['daily_es95']<=limits[b]
                score=min(row['cagr10']-bench[10],row['cagr20']-bench[20])
                if k==R:baseline_ok=valid
                dist=abs(step.M-4375)//1250+abs(step.R-10)//5+step.F//25
                if valid:
                    eligible+=1
                    if score>0:pool.append((-score,dist,step.F,step.R,step.M,k))
                training.append(dict(**row,eligible=valid,score=score,distance=dist))
            positive=len(pool)
            if pool:
                best,*_,chosen=min(pool)
                best=-best;reason='positive'
            else:reason='no_positive'
        decisions.append(dict(year=year,key=chosen,reason=reason,eligible=eligible,positive=positive,score=best,
                       room_training_ok=baseline_ok if year>=2014 else None,unqualified_room_used=not baseline_ok and chosen==R))
    save(O/'training.csv',pd.DataFrame(training))
    save(O/'selection.csv',pd.DataFrame(decisions))
    return {str(v['year']):v['key'] for v in decisions}

def run():
    books,acct,monthly,checks,ref=gate()
    for k in AB+GRID:
        if k in books:continue
        books[k]=build(k)
        if k=='RT-M4375-R10-F25':assert sum(b[2]['state']=='F25' for b in books[k].values())==72
        if k=='RT-M4375-R10-F50':assert sum(b[2]['state']=='F50' for b in books[k].values())==42
        execute(k,books[k],acct,monthly,checks,ref)
    chosen=selection(acct)
    books[WF]={}
    for t in ts:
        pick=chosen[m.dates[t+1][:4]]
        w,d,rec=books[pick][t]
        books[WF][t]=(w,d,dict(rec,key=WF,chosen=pick))
    execute(WF,books[WF],acct,monthly,checks,ref)
    targets=[];samples=[]
    for k,book in books.items():
        if k in ('B','SPY','A0'):continue
        frame=pd.DataFrame([v[2] for v in book.values()])
        targets.append(frame)
        yr=frame.execution.str[:4].astype(int)
        for name,flag in [('attack',frame.attack),('attack_failed',~frame.attack),('P_failed',~frame.defense),
            ('25_possible',~frame.attack&frame.defense&frame.quarter),('25_failed',~frame.attack&~frame.quarter),
            ('50_confirm',~frame.attack&frame.defense&frame.quarter&frame.prev_quarter&frame.half),
            *[(k,frame.state==k) for k in ['A','P','F25','F50','B']]]:
            samples.append(dict(key=k,condition=name,months=flag.sum(),runs=(flag&~flag.shift(fill_value=False)).sum(),
                  early=(flag&(yr<=2015)).sum(),middle=(flag&yr.between(2016,2020)).sum(),late=(flag&(yr>=2021)).sum()))
    assert len(books)==46 and len(checks)==100
    save(O/'support.csv',pd.DataFrame(samples))
    save(O/'targets.csv.gz',pd.concat(targets,ignore_index=True))
    save(O/'ledger_checks.csv',pd.DataFrame(checks))
    save(O/'month_returns.csv.gz',pd.concat([pd.DataFrame(dict(key=k,bps=b,mode=z,execution=[m.dates[t+1] for t in ts],net_log=u))
                  for (k,b,z),u in monthly.items()],ignore_index=True))
    print('Verified',len(books),'routes',len(checks),'replays',chosen,flush=True)
if __name__=='__main__':run()
