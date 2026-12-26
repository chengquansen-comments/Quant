"""WX21G. Offline append-only research observations. No account or exchange connections."""
from .z8_wx21_drivers import *
import argparse,hashlib,time
from tools.market.jm8_v11 import write_frozen as write21
WATCH=R.parent/'private'/'wx21-obs-v1'
def conf21():
    p=read_json(drivers21/'protocol.json')
    p.update(strategy_id='Z8.WX21G-observation',strategy_version='1.0.0',variants={'Z8.WX21G-observe@1.0.0':'加密四币主时钟'},
        data_visibility=dict(parent=verified(drivers21),clock=verified(tape21),race=verified(risk21),engine=digest(Path(__file__).with_name('z8_wx21_race.py')),builder=digest(Path(__file__).with_name('z8_wx21_clock.py')),script=digest(Path(__file__))))
    p['parameters'].update(observe='冻结时已见日线至2026-12-24。首个新共同日2026-12-28。仅本地手动输入连续UTC20四币收盘。新共同日须晚于本协议且已到当日纽约常规收盘与UTC20的较晚时点。迟到、缺账本、未满22期与新鲜观测分别记录，禁止追认历史为独立前瞻。可附只读J01名义占比、按锚价未平占比、累计加密净对数贡献、累计组合净对数净值及留存。人工来源即便及时仍需独立核验。模拟及补录均无自动晋级资格。')
    return p
def extended21(b,items):
    tick=[r for q in items for r in q['bars']]
    days=np.r_[b['nativeday'],np.array([r[0]for r in tick],dtype='U10')]
    x=b['native']if not tick else np.vstack([b['native'],np.array([r[1:]for r in tick],float)])
    y=np.r_[0.,np.cumsum(np.nanmean(np.diff(np.log(x),axis=0),axis=1))]
    start=str(days[0]);end=str(days[-1]);last=str(date.fromisoformat(end)+timedelta(days=55))
    sched=clocks.du.u.official.x.PH.F.schedule(start,last)
    all0=sorted(sched)[1:];assert all0[252]==b['dates'][0]
    common=all0[252:];known=np.searchsorted(common,end,side='right')
    assert common[known-1]==end
    def obs(d):return d if d>='2026-12-24'or sched[d][1]>=clocks.du.u.official.x.r.closes(d) else str(date.fromisoformat(d)-timedelta(days=1))
    cut=np.array([obs(d)for d in common]);dates=np.array(common[:known])
    a=dict(dates=dates,calendar=np.array(common),cut=cut)
    for tf in 'DWM':
        if tf=='D':
            loc=np.searchsorted(days,[obs(d)for d in all0[:known+252]])
            series=y[loc];ix=np.arange(252,known+252)
        else:
            sel=np.array([j for j,d in enumerate(days)if turns.periodkey(d,tf)!=turns.periodkey(str(date.fromisoformat(str(d))+timedelta(days=1)),tf)],int)
            series=y[sel];ix=np.searchsorted(days[sel],cut[:known],side='right')-1
        key='crypto'+tf+'2.0';a[key]=convert21(series,ix,turns.length[tf],2.)
        np.testing.assert_allclose(a[key][:len(b['dates'])],b[key],atol=1.e-10)
    return a,sched
def observation21(a):
    t=len(a['dates'])-1;S=side21(a,'crypto',2.)
    notices=notices21(S)
    due=[]
    for i in notices[notices>=t-22]:
        k=t-int(i)
        if k in [0,1,5]and np.all(S[i:t+1]==[-1,1,1]):
            risk=predict21(a,'crypto',2.,t,22-k)
            due.append(dict(start=str(a['dates'][i]),lag=k,**{n:float(v)if v is not None else None for n,v in risk.items()}))
    matured=[]
    if t-22 in notices:
        key,_,_=outcome21(S,t-22)
        y=a['cryptoD2.0'][t-21:t+1,3]
        matured.append(dict(start=str(a['dates'][t-22]),first=key,ret=float(np.expm1(y[-1]-y[0])),low=float(np.expm1(y.min()-y[0]))))
    return dict(direction=''.join('U'if x>0 else 'D'for x in S[t]),alerts=due,matured=matured)
def validate21(v,previous,nextday):
    assert set(v)=={'day','bars','account','source_sha256'} and v['day']==nextday
    assert len(v['source_sha256'])==64 and set(v['source_sha256'])<=set('0123456789abcdef')
    n=(date.fromisoformat(nextday)-date.fromisoformat(previous)).days
    assert len(v['bars'])==n
    for j,row in enumerate(v['bars']):
        assert len(row)==5 and row[0]==str(date.fromisoformat(previous)+timedelta(days=j+1))
        assert all(type(x)in (int,float)and np.isfinite(x) and x>0 for x in row[1:])
    if v['account']is not None:
        ac=v['account'];assert set(ac)=={'gross','pending','crypto_log','portfolio_log','retained'}
        assert all(type(x)in (int,float)and np.isfinite(x)for x in ac.values()) and min(ac['gross'],ac['pending'])>=0
def summary21():
    from collections import Counter
    assert __debug__ and read_json(end21/'protocol.json')==json.loads(json.dumps(conf21()))
    b=dict(np.load(tape21/'clock.npz'));rows=[];previous=str(b['dates'][-1]);parent=digest(end21/'results.json')
    lastms=0;cnt=Counter()
    for f in sorted(WATCH.glob('*.json')):
        r=read_json(f);assert r['parent']==parent and f.stem==r['input']['day']
        pre,_=extended21(b,rows);validate21(r['input'],previous,str(pre['calendar'][len(pre['dates'])]))
        rows.append(r['input']);a,sched=extended21(b,rows)
        assert r['signal']==observation21(a)
        ms=r['recorded_ms'];assert ms>=lastms and ms>=decision21(sched,f.stem)
        assert r['late']==(ms>=decision21(sched,str(a['calendar'][len(a['dates'])])))
        cnt['late']+=int(r['late']);cnt['missing']+=int(r['input']['account']is None)
        cnt['notices']+=sum(t['lag']==0 for t in r['signal']['alerts']);cnt['matured']+=len(r['signal']['matured'])
        parent=digest(f);previous=f.stem;lastms=ms
    a,sched=extended21(b,rows)
    return dict(latest=previous,next=str(a['calendar'][len(a['dates'])]),seen=len(rows),notices=cnt['notices'],late=cnt['late'],missing=cnt['missing'],matured=cnt['matured'],independent_verified=0,orders=False),parent,rows,b
def decision21(sched,d):
    return max(int(sched[d][1]),int(clocks.du.u.official.x.r.closes(d)))
def append21(path):
    info,parent,rows,b=summary21()
    v=read_json(path);validate21(v,info['latest'],info['next'])
    a,sched=extended21(b,rows+[v]);day=v['day'];stamp=int(time.time()*1000)
    assert stamp>=decision21(sched,day),'共同日尚未结束'
    late=stamp>=decision21(sched,str(a['calendar'][len(a['dates'])]))
    row=dict(input=v,recorded_ms=stamp,parent=parent,signal=observation21(a),late=late)
    WATCH.mkdir(exist_ok=True,parents=True)
    write21(WATCH/(day+'.json'),row)
    return summary21()[0]
def init21():
    end21.mkdir(exist_ok=True);freeze(end21,conf21());b=dict(np.load(tape21/'clock.npz'))
    a,sch=extended21(b,[]);seen=[];n=len(a['dates'])
    for t in range(1301,n):
        now={k:(v if k in ('calendar','cut')else v[:t+1])for k,v in a.items()}
        obs=observation21(now);seen.append(dict(day=now['dates'][-1],cut=now['cut'][t],direction=obs['direction'],alerts=len(obs['alerts']),independent=0))
    assert str(a['calendar'][n])=='2026-12-28'
    # Temporary in-memory dates test the boundary, never written as observations.
    q=dict(day='2026-12-28',bars=[[str(date(2026,12,25)+timedelta(days=j)),*b['native'][-1].tolist()]for j in range(4)],account=None,source_sha256='0'*64)
    validate21(q,'2026-12-24',q['day']);z,s=extended21(b,[q])
    assert len(z['dates'])==n+1
    for i in range(3):
        bad=q.copy()
        if i==0:bad['bars']=bad['bars'][1:]
        if i==1:bad['day']='2026-12-29'
        if i==2:bad['account']={'gross':1}
        try:validate21(bad,'2026-12-24',q['day'])
        except AssertionError:pass
        else:raise ValueError('invalid record accepted')
    rowsave(end21,'bridge.csv',seen)
    finish(end21,dict(bridge=len(seen),asof='2026-12-24',next='2026-12-28',independent=0,orders=False,forward=0))
    print(summary21()[0])
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['init','status','observe']);parser.add_argument('request',type=Path,nargs='?')
    args=parser.parse_args()
    if args.mode=='init':init21()
    elif args.mode=='status':print(summary21()[0])
    else:print(append21(args.request))
