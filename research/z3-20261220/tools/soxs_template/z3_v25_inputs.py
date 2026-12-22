"""Verify the first binding layer on exits preceding a portfolio restart."""
from .z3_two_coin_inputs import *
from . import z3_v18_replay as hist
import inspect
INPUTS=ROOT/'z3-v25-causes_20261223'
def run():
    INPUTS.mkdir(exist_ok=True)
    ds,plans=feed.paths()
    days=x.r.days_between(x.r.FIRST,src.LAST)
    snap0=read_json(x.b.RUN/'ledger.json')
    clocks=x.PH.F.schedule(min(snap0['clocks']),src.LAST)
    anchor=read_json(x.b.D.RESEARCH.P.RUN/'anchor_marks.json')['anchors']
    raw0=read_json(x.pressure.GOAL.RUN/'ledger.json')['targets']
    signal=read_json(qa.src.align.SIGNAL)
    rows=read_json(hist.SNAPSHOT)['rows']
    dates,args=d.prepare();panel=read_json(d.inp.PANEL)
    prices=read_json(feed.DUAL/'prices.json')
    basket,checks,levels=src.setup_week(prices,days)
    btc=prices['BTCUSDT']
    assert max(x.b.official.replay.m.RESERVE)<1
    ext=src.crypto_inputs(jm.source_tool(),read_json(src.RUN/'hype_extension.json'))
    env=ext[1];bars=ext[6]
    simple={s0:{d:q0[0] for d,q0 in m.items() if d<=src.LAST} for s0,m in prices.items() if s0!='HYPEUSDT'}
    early=x.PH.pre.indicators(simple)
    broad=x.PH.ema_flags(env,bars,early)
    moves=x.PH.C.RAMP.quorum.three_day_changes(env,bars)
    pressure=x.PH.C.RAMP.pressure(moves,x.PH.C.RAMP.causal_vol(moves),'vol-late')
    pressure.update({d:v['pressure'] for d,v in early.items() if d<=x.SEAM})
    inherited=x.pressure.probe.peak.study.ANCHOR
    records={}
    for c,(w,y) in plans.items():
        before,after=raw0[c][x.pressure.BASE]
        native=before|{day:{k:2*z for k,z in v.items()} for day,v in ext[5][c].items() if day>x.SEAM}
        flag={day:{'both':early[day]['peak'] and broad[day]} for day in native if day>=x.PH.pre.START}
        projected=x.pressure.GOAL.plan_for(native,flag,pressure,env['states'],{},x.pressure.GOAL.CASES[inherited])
        for day,v in raw0[c][inherited][1].items():
            if day>x.SEAM:np.testing.assert_allclose(sum(v.values()),sum(projected[day].values()),atol=1e-10,err_msg=day)
        goals=read_json(g.p.INPUT/(c+'.json'))
        raw=anchor[c]|dict(crypto_hour=read_json(feed.DUAL/(c+'.json'))['hourly'])
        v7=read_json(src.RUN/'v7_extension.json')['books'][c]
        pair=bind(x.r.fixed_pair,LAST=src.LAST)(c,raw,sorted(clocks),clocks,v7,prices,raw['v7_existing'])
        weekly=x.b.official.weekly_schedule(days,basket,checks,levels,pair['daily'])
        week={};val=1.
        for day in days:
            val=weekly.get(x.r.closes(day),val);week[day]=val
            assert val>0.
        offplan=f.plan(args[c],c,signal[c],panel,(1,1,0,20),None)[0]
        onplan=f.plan(args[c],c,signal[c],panel,(1,1,1,20),None)[0]
        np.testing.assert_allclose(onplan,w[:len(dates)],atol=1e-10)
        subtotal=w[:,:4].sum(1)
        episodes=records[c]=[]
        for i in range(1,len(ds)-1):
            if subtotal[i-1]>1e-12 or subtotal[i]<=1e-12:continue
            first=i-1
            while first and subtotal[first-1]<=1e-12:first-=1
            exit0=rows[first]['cut'];resume=rows[i]['cut']
            assert resume<=src.LAST and first>0
            daylist=x.r.days_between(exit0,resume)
            assert daylist[0]==exit0 and daylist[-1]==resume
            logp=np.log([btc[t][0] for t in daylist])
            rise=logp[-1]-min(logp);rv=np.linalg.norm(np.diff(logp))
            strength=float(np.tanh(rise/max(rv,1e-12)))
            dry=[]
            for t0 in daylist[:-1]:
                initial=sum(native[t0].values());protected=sum(goals[t0].values())
                outer0=sum(signal[c][t0]['signal'])
                if initial<=1e-12:reason='native'
                elif protected<=1e-12:
                    reason='pressure'
                    assert ext[1]['states'][t0] in x.PH.CORE.BOTTOM and sum(projected[t0].values())<1e-10,t0
                elif outer0<=1e-12:reason='outer'
                else:reason='active'
                dry.append(reason)
            cause=dry[0]
            if cause=='active':
                assert offplan[first,:4].sum()>1e-8 and onplan[first,:4].sum()<1e-12
                cause='margin'
            assert cause!='outer'
            tag=dict(exit_index=first,resume_index=i,exit=exit0,resume=resume,cause=cause,
                raw=sum(native[exit0].values()),protected=sum(goals[exit0].values()),uninsured=float(offplan[first,:4].sum()),
                pressure_during='pressure' in dry,weekly_exit=week[exit0],weekly_min=min(week[t0] for t0 in daylist),
                repair=strength,btc_rise=float(np.expm1(rise)),btc_net=float(np.expm1(logp[-1]-logp[0])))
            episodes.append(tag)
        print(c,len(episodes),flush=True)
        for lab in ('pre','post'):
            vs=[r for r in episodes if (r['resume']>=HYPE)==(lab=='post')]
            print(lab,hist.Counter(r['cause'] for r in vs),'pressure_any',sum(r['pressure_during'] for r in vs),'week',sum(r['weekly_min']<1 for r in vs),np.round(np.percentile([r['repair'] for r in vs],[0,25,50,75,100]),2))
    files=[Path(__file__),hist.SNAPSHOT,feed.DUAL/'prices.json',qa.src.align.SIGNAL,src.RUN/'hype_extension.json',x.pressure.GOAL.RUN/'ledger.json',src.RUN/'v7_extension.json',x.b.D.RESEARCH.P.RUN/'anchor_marks.json',Path(src.__file__),Path(f.__file__),Path(x.b.official.__file__),Path(x.b.official.replay.__file__)]
    for c in plans:files.extend([feed.DUAL/(c+'.json'),g.p.INPUT/(c+'.json')])
    jm.write_frozen(INPUTS/'episodes.json',dict(episodes=records,inputs={f.relative_to(x.Z1.REPO).as_posix():digest(f) for f in files}))
if __name__=='__main__':run()
