"""Z3.59-61 independent crypto authorizations on the Z3.62 calendar."""
import sys
from datetime import date,timedelta
from pathlib import Path
import numpy as np
from . import z3_calendar as cal
from .z3_calendar import inp,p,d,s,x,g,z,src,q,BASE,OLD,HIGH,TR,REFS,SEED,read_json,catalog_lock
gate=d.gate
CASES={f'Z3.{m}-p{n}@0.1.0':(m,n/100) for m in (59,60,61) for n in (50,75,100)}
NAMES=(*REFS,*CASES)
TAGS=('normal','delay','half','lock5','stuck')
INPUT=inp.ROOT/'z3-holiday-inputs_20261219'


def folder(win):return inp.ROOT/f'z3-holiday-{win}_20261219'


def protocol(win):
    meta=d.protocol('expanded' if win=='inputs' else win)
    meta.update(strategy_id='z3-holiday-'+win,strategy_version='0.1.0',baseline=HIGH,controls=REFS,variants=CASES,
     windows=q.WINDOWS if win=='inputs' else q.WINDOWS[win],
     parameters=dict(support='扩展189个休市日，周末172、工作日17。目标变化大于10点19天、16周。早期6天、原生20天。不开硬分界。同族调整差额50/75/100%，正常减仓也分步，清零目标全退。100为完整授权。',base=HIGH,tags=TAGS,
      rules='共同日沿用51高档。59休市日滚动保护目标，按最新统一权益折算，沿用共同日系数。60另以实际休市账户日盈亏对上次已知252日组合波动归一，按日最多5点收放预算，预留V7。61冻结共同日名义及各币方向上限，允许减后恢复，不新开。独立BTC空头不在休市日加码。'),
     execution='共同日原时钟，休市日UTC20收盘，次日北京08被动挂单24小时。仅交易加密，原有V7委托仍可成交，未确认退出不释放额度。迟一日时休市用昨日信号及已延迟共同因子。分钟只结算。半退、每十个共同间隔前五个禁退、同时增减禁退。历史V7冻结收益只在下一共同收盘计入，原生七腿逐笔。',
     scoring='扩展为主，双成本正常收益严格胜51且自然日最大回撤严格更低，延迟终值不下降，110%不利触线不增加。全族按较低共同Calmar，6/8块。扩展126训练63重选，其余42训练21重选。等平均名义、126/252首尾、21个共同区间且跨10%回撤合段，交叉撤销最大贡献，独立前瞻缺。另拆周末、工作日休市和原目标重挂。',
     robustness=gate.ID)
    meta['data_visibility'].update(source=z.pool.shared.old.verified(cal.RUN),targets=z.pool.shared.old.verified(src.TARGETS),
      scripts4={f.name:x.Z1.digest(f) for f in (Path(cal.__file__),Path(__file__),src.align.SIGNAL)})
    return meta


def build():
    meta=protocol('inputs')
    INPUT.mkdir(exist_ok=True)
    with catalog_lock(INPUT):
        p.jm8_v11.write_frozen(INPUT/'protocol.json',meta)
        source=read_json(src.TARGETS/'ledger.json')
        signals=read_json(src.align.SIGNAL)
        dates,args=d.prepare()
        assert dates==source['dates']
        out={}
        for cost,(inputs,fund) in args.items():
            b,ctx,scores,ratio=inputs
            ref,_,now=d.cap.replay(inputs,d.alias(HIGH))
            coeff=np.array(b['shares'])[:,0:1]*1.05*now[:,0:1]*(1+ctx[1][1][:,:4])*ref[3][:,:4]
            parent=np.array(source['paths'][cost][HIGH]['target'])
            hedge=parent[:,:4]-coeff*src.align.inputs((inputs,fund),signals[cost])/np.array(b['shares'])[:,0:1]
            np.testing.assert_allclose(hedge[:,1:],0.,atol=1e-10)
            assert max(hedge[:,0])<1e-9
            raw=read_json(s.shared.SOURCE/'ledger.json')[cost]
            r=np.diff(np.log(np.array(raw['marks'])[:,:,0]),axis=0)
            start=len(raw['marks'])-len(dates)
            vol=[float(np.std(r[start+i-252:start+i]@share,ddof=1)) for i,share in enumerate(b['shares'])]
            out[cost]=dict(coeff=coeff.tolist(),hedge=hedge.tolist(),vol=vol)
        d.save(INPUT,meta,dict(controls=REFS),dict(dates=dates,paths=out),['# Z3.62 休市日授权输入 v0.1.0','',*NAMES])


def policy(mode,frac,coef,hedge,vol,signal,selector='both',omit=None,switch=None):
    last=-1
    budget=1.
    previous=0.
    def decide(i,day,kind,equity,initial,common,qty,anchor,lag):
        nonlocal last,budget,previous
        if omit and omit[0]<=i<omit[1]:return None
        if selector in ('holiday','weekend') and selector!=kind:return None
        m,f=(mode,frac) if not switch else switch.get(i,(mode,frac))
        if not m:return None
        if i!=last:last,budget,previous=i,1.,initial
        j=max(0,i-lag+1)
        cutoff=(date.fromisoformat(day)-timedelta(days=lag-1)).isoformat()
        pure=np.array(signal[cutoff]['signal'])*coef[j]
        if m==60:
            budget=np.clip(budget+.05*np.tanh(np.log(equity/previous)/max(vol[j],1e-9)),.8,1.2)
        previous=equity
        goal=pure*budget
        # A frozen hedge may offset a long but cannot create or increase a short.
        goal[0]+=max(hedge[j,0],min(0.,qty[0]*anchor[0]/equity))
        desired=goal*equity
        if m==61:
            initial_limit=common[:4]*initial
            desired=p.overlap(initial_limit,goal*initial)
        if selector=='repost':desired=common[:4]*initial
        actual=qty[:4]*anchor[:4]
        move=np.where(abs(desired)<1e-10,0.,actual+f*(desired-actual))
        target=qty.copy()
        target[:4]=move/anchor[:4]
        return target
    return decide


def run(win):
    root=folder(win)
    proto=protocol(win)
    proto['data_visibility']['inputs']=z.pool.shared.old.verified(INPUT)
    source=read_json(src.TARGETS/'ledger.json')
    info=read_json(INPUT/'ledger.json')
    signals=read_json(src.align.SIGNAL)
    controls=read_json(cal.RUN/'ledger.json')[win]
    dates=controls['dates'];n=len(dates)
    train,step=(126,63) if win=='expanded' else (42,21)
    deep=np.zeros(n,bool)
    for t in controls['paths'].values():
        for k in (HIGH,OLD):
            nav=np.array(t[k]['normal']['nav'])
            dd=1-nav/np.maximum.accumulate(nav)
            below=np.flatnonzero(dd>1e-9)
            for group in np.split(below,np.where(np.diff(below)>1)[0]+1):
                if len(group) and max(dd[group])>=.10:deep[group]=True
    cuts=[0]
    for i in range(1,n-1):
        if not deep[i] and i-cuts[-1]>=21 and n-i>10:cuts.append(i)
    spans=list(zip(cuts,cuts[1:]+[n-1]))
    proto['parameters'].update(events=spans,train=train,step=step)
    root.mkdir(exist_ok=True)
    with catalog_lock(root):
        p.jm8_v11.write_frozen(root/'protocol.json',proto)
        sl,ds,data=cal.calendar(win,source)
        assert ds==dates
        inputs={}
        for cost,t in source['paths'].items():
            a=info['paths'][cost]
            pars=tuple(np.asarray(a[n])[sl] for n in ('coeff','hedge','vol'))
            inputs[cost]=({k:(np.array(t[k]['target'])[sl],np.array(t[k]['semi'])[sl][:-1] if win!='native' else None) for k in REFS},pars)
        def simulate(cost,k,tag='normal',selector='both',omit=None,switch=None,risk=False,full=False):
            t,pars=inputs[cost]
            target,semi=t.get(k,t[HIGH])
            rule=policy(*CASES.get(k,(0,0)),*pars,signals[cost],selector,omit,switch) if k in CASES or switch else None
            return cal.replay(data,dates,target,semi,x.Z1.FEES[cost],k,rule,tag,risk,full)
        results,ledger,matrix={},{},{}
        for cost in inputs:
            t=results[cost]={};l=ledger[cost]={};panel=[]
            for k in NAMES:
                a=t[k]={};b=l[k]={}
                for tag in TAGS:
                    v,book=simulate(cost,k,tag,risk=tag in ('normal','delay','lock5','stuck'),full=tag=='normal')
                    if k in REFS and tag in ('normal','delay'):
                        np.testing.assert_allclose(book['nav'],controls['paths'][cost][k][tag]['nav'],rtol=1e-10)
                    a[tag]=v
                    if tag=='normal':b.update(book)
                    else:b[tag]=book['nav']
                if k in CASES:
                    nav=np.array(b['nav'])
                    panel.append(np.diff(nav)/nav[:-1])
                    for ref in (HIGH,OLD):
                        comp=a[ref]=d.compare(l,k,ref,dates,x.Z1.FEES[cost])
                        delta=np.diff(np.log(nav/l[ref]['nav']))
                        ev={dates[i]:float(delta[i:j].sum()) for i,j in spans}
                        comp.update(events=ev,concentration=gate.concentration(ev))
                    if CASES[k][1]==1.:
                        a['ablation']={mode:simulate(cost,k,selector=mode)[0] for mode in ('weekend','holiday','repost')}
                print(win,cost,k,round(a['normal']['total'],4),round(a['normal']['calendar_dd'],4),flush=True)
            matrix[cost]=np.column_stack(panel)
        picks={}
        for i in range(train,n-1,step):
            def score(k):return min(p.engine.nav_stats(t[k]['nav'][:i+1],dates[:i+1])['calmar'] for t in ledger.values())
            picks[i]=max(CASES,key=score)
        switches={}
        for i,k in picks.items():switches.update({j:CASES[k] for j in range(i,min(i+step,n))})
        walk={}
        for cost,t in ledger.items():
            selected=simulate(cost,HIGH,switch=switches)[1]['nav']
            walk[cost]={k:p.engine.nav_stats(v[train:],dates[train:]) for k,v in [('selected',selected),*((k,t[k]['nav']) for k in REFS)]}
        pbo={str(n):gate.audit.pbo(matrix,n,list(CASES)) for n in (6,8)}
        audit={}
        for idx,(k,(m,f)) in enumerate(CASES.items()):
            near=[o for o,(mode,v) in CASES.items() if m==mode and abs(v-f)==.25]
            dsr={cost:gate.dsr(v,idx,len(CASES)) for cost,v in matrix.items()}
            best={t[k][ctrl]['concentration']['best'] for ctrl in (HIGH,OLD) for t in results.values()}-{None}
            for cost,t in results.items():
                t[k]['omitted']={dates[i]:simulate(cost,k,omit=(i,j))[0] for i,j in spans if dates[i] in best}
            def screen(t):
                a,b=t[k],t[HIGH]
                return a['normal']['total']>b['normal']['total'] and a['normal']['calendar_dd']<b['normal']['calendar_dd'] and a['delay']['total']>=b['delay']['total'] and all(a[q]['risk']['days']<=b[q]['risk']['days'] for q in ('normal','delay','lock5','stuck'))
            passed=all(screen(t) for t in results.values())
            audit[k]=dict(dsr=dsr,near=near,passed=passed)
            for ctrl in (HIGH,OLD):
                def improves(o,tag='normal'):return all(t[o][tag]['calmar']>t[ctrl][tag]['calmar'] for t in results.values())
                audit[k][ctrl]=gate.decide({cost:t[k][ctrl]['windows'] for cost,t in results.items()},dsr,pbo['8']['pbo'],[improves(o) for o in near],
                    all(t[k]['normal']['calmar']>t[k][ctrl]['matched']['calmar'] for t in results.values()),improves(k,'delay'),improves(k),
                    independent_events={cost:t[k][ctrl]['events'] for cost,t in results.items()},
                    omissions={cost:{d:v['calmar']>t[ctrl]['normal']['calmar'] for d,v in t[k]['omitted'].items()} for cost,t in results.items()},
                    walk_forward=all(t['selected']['calmar']>t[ctrl]['calmar'] for t in walk.values()),original_limits=passed)
        lines=['# Z3.59 至 Z3.61 休市授权 '+win+' v0.1.0','','|版本|成本|情景|累计收益|共同回撤|逐日回撤|共同Calmar|周末订单|工作日休市订单|不利110%触线区间|','|---|---|---|---:|---:|---:|---:|---:|---:|---:|']
        for tag in TAGS:
            for k in NAMES:
                for cost,t in results.items():
                    v=t[k][tag]
                    lines.append(f"|{k}|{cost}|{tag}|{v['total']:.2%}|{v['drawdown']:.2%}|{v['calendar_dd']:.2%}|{v['calmar']:.3f}|{v['weekend']['orders']}|{v['holiday']['orders']}|{v.get('risk',{}).get('days','—')}|")
        d.save(root,proto,dict(results=results,audit=audit,walk=walk,picks=picks,pbo=pbo),dict(dates=dates,origin=data[-1],symbols=g.SYMS,paths=ledger),lines)


if __name__=='__main__':
    if sys.argv[1]=='inputs':build()
    else:run(sys.argv[1])

