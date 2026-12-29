"""New research only. Check MX sources, market regimes and any causal support before intervention."""
from . import z8_mx_stable as z, z8_mx_audit as a,z8_mx_engine as eng,z8_mx_report as prev,z8_jms93_core as kernel
from .z8_mx_design import (sys, Path, time, csv, json, np, math, inspect, digest, freeze, finish, store, verify, read_json, writer, atomic_write,
    rb,m,j,rt,api,NS,reg,old,blocks,COST,N,CUT,LAUNCH,S,dates,days,spans,ROOT,combinations,permutations,lru_cache,fail,rec)
from .z8_mx_audit import tab,pressure28
from concurrent.futures import ProcessPoolExecutor
H=ROOT/'z8-mh01_20261229'
A=H/'01-facts'
I=H/'02-frozen'
P=H/'03-trials'
T=H/'04-audit'
C=ROOT.parent/'backtest_catalog'/H.name
BIND='0bac076f0a4f7a4f61ff15aa3bd52be7eb738e05902f780460dd5f1f555b7ced'
assert dates[LAUNCH]=='2025-09-05' and dates[CUT]=='2021-10-06'
AUG=(dates.index('2026-07-31'),dates.index('2026-08-31'))
MAY=(dates.index('2026-04-30'),dates.index('2026-05-29'))
def lock(folder,name,rules,parents=(),versions=None):
    folder.mkdir(parents=True,exist_ok=True)
    meta={p.relative_to(ROOT).as_posix():verify(p)for p in parents}
    codes={p.name:digest(p)for p in Path(__file__).parent.glob('z8_mh_*.py')}
    src=read_json(a.Q/'protocol.json')
    src.update(strategy_id='Z8.MH-'+name,strategy_version='0.1.0',baseline=old.ID,controls=[reg.ID,old.ID,z.ids['07'],z.ids['10'],'Z8.MX06@0.1.0'],
      variants=versions or {'Z8.MH00-facts@0.1.0':'事实核对'},parameters=rules,
      data_visibility=dict(code=codes,prior=BIND,parents=meta,timing='日级信号，UTC20及纽约共同收盘，保留短市原截止。分时仅结算，日线之后才可执行。'),
      scoring='先看HYPE入篮后两成本较低共同收盘Calmar，同时看相对R、JLR96、MX07及MX10两档终值和日历回撤。全窗及双币段分别复核。已见历史，禁止按月份或币名开关。执行z2-robustness@1.0.0，前瞻为零。')
    freeze(folder,src)
def seal(folder,**extra):
    finish(folder,dict(orders=False,qualified=False,forward=0,**extra))
    print(folder.name,verify(folder),flush=True)
def check(folder):
    for x,h in read_json(folder/'protocol.json')['data_visibility']['code'].items():assert digest(Path(__file__).with_name(x))==h
    return verify(folder)
def runs(x):
    return int(sum(np.diff(np.r_[False,x].astype(int))>0))
@lru_cache(1)
def source():
    raw=read_json(j.v.M/'raw.json')
    tape=[r for r in raw['tape'] if r[0]<=dates[-1]]
    price={r[0]:r[2]for r in tape}
    floor=read_json(j.v.M/'floor.json')
    bars=raw['daily']|{j.a.H:raw['hype']}
    features=[]
    for code in j.t.assets:
        b=[r for r in bars[code]if r[0]<=dates[-1]]
        feat=api.indications(b,price)
        logret=np.diff(np.log([r[1]for r in b]))
        for i,(d,*_) in enumerate(b):
            if d not in feat or i<21:continue
            for n in [5,10,20]:
                r=logret[i-n:i]
                up,down=[np.mean(np.maximum(r*sign,0.)**2)**.5 for sign in [1.,-1.]]
                feat[d]['up'+str(n)]=float(up)
                feat[d]['skew'+str(n)]=float((up-down)/max(1.e-10,up+down))
        features.append(feat)
    return api.cycle(tape,floor,{'sma':True}),api.bitcoin(tape),features

def clocks(early):
    return j.v.dates_for(source()[0],early)
def market(c):
    return eng.load(z.SV/'inside2'/f'{c}-SV44-live.npz')
def run():
    assert digest(prev.CAT/'MX.binding.json')==BIND
    for f,h in read_json(prev.CAT/'MX.binding.json')['seals'].items():assert a.checkcodes(z.HOME/f)==h
    reg.identity();old.identity()
    lock(A,'facts',dict(plan='先核双币、三币原规则、两成本逐期贡献与日级恢复覆盖，考察历史全部符合条件的轮次。不得据单月设置阈值。'),[a.Q,z.P,z.U,j.v.M,j.I,z.SV/'inside2',z.RC])
    rows=[];facts=[];signals=[]
    cycle,btc,feat=source();ds,opens=clocks(False)
    for c in COST:
        b=z.joint(c,'R')
        for key in ['07','10']:
            x=z.joint(c,key)
            for month in sorted(set(d[:7]for d in dates[LAUNCH+1:])):
                idx=np.array([i for i,d in enumerate(dates[1:]) if d[:7]==month and i>=LAUNCH])
                amt=(x['rows'][idx,:3]-b['rows'][idx,:3]).sum(0)*S
                rows.append(dict(cost=c,key=key,month=month,n=len(idx),crypto=amt[0],v7=amt[1],third=amt[2],
                      relative=np.expm1(np.diff(np.log(x['nav']/b['nav']))[idx].sum())))
        x=market(c)['x'][:,0];q=np.diff(np.log(x))
        for l,h in [(0,982),(982,1300)]:
            rr=np.array([[q[max(i-20,0):i].sum(),q[max(0,i-5):i].sum(),q[i-1] if i else 0.]for i in range(l,h)])
            for nm,v in [('rise20',rr[:,0]>0),('fall5',rr[:,1]<0),('fade', (rr[:,0]>0)&(rr[:,1]<0)),('lossAfterRise',(rr[:,0]>0)&(rr[:,2]<0))]:
                facts.append(dict(cost=c,period='pre'if not l else 'post',rule=nm,on=sum(v),off=sum(~v),runs=runs(v),other=runs(~v)))
    # Count recovery opportunities in the unmodified bottom clock.
    for i,f in enumerate(feat):
        bottom=kernel.Bottom();prevUnits=0
        for t in ds:
            if t<opens[i] or t not in f or not f[t]['ready']:continue
            q=f[t];mode=cycle[t]['mode']
            if mode=='defend':keep=bottom.update(q,{})
            else:bottom=kernel.Bottom();keep=1.
            signals.append(dict(asset=j.t.assets[i],day=t,mode=mode,phase=bottom.phase,units=bottom.units,keep=keep,
                          recovery=int(prevUnits>0 and mode=='defend'and q['direction']>0 and bottom.phase!=2),
                          confirmed=int(q['recovered']),relative=q['rel'],gear=q['gear'],sigma=q['sigma'],up10=q['up10'],skew10=q['skew10']))
            prevUnits=bottom.units
    for name,table in [('months',rows),('v7',facts),('daily',signals)]:tab(A/(name+'.csv'),table)
    seal(A,coverage=len(signals))
if __name__=='__main__':
    try:run()
    except Exception as e:fail(A,e);raise
