"""Locked no-independent-BTC-short qualification. Never changes registration."""
from pathlib import Path
from datetime import datetime,timezone
import numpy as np
from . import z3_b60_qualification as qa,z3_short_exits as exits
from .z3_b60_qualification import last,p,g,d,x,z,s,gate,tape,engine,SEED,ROOT,REG,BASE,OLD,TR,HIGH,MID,read_json,catalog_lock,digest
from .z3_btc_short_lots import OFF

RUN=ROOT/'z3-no-short-gate_20261220'
LEFT='Z3.51-no-short-b50@0.1.0'
RIGHT='Z3.51-no-short-b70@0.1.0'
LOCAL=(LEFT,OFF,RIGHT)
CONTROLS=(BASE,OLD,HIGH,TR,MID)
KEYS=(*CONTROLS,*LOCAL)
FAMILY=(*LOCAL,HIGH,MID,qa.LEFT,qa.RIGHT,TR,last.FREE,*last.CASES,*exits.CASES)
SCENARIOS=('normal','small','middle','delay','half','lock5','stuck')
assert len(FAMILY)==len(set(FAMILY))==27


def protocol():
    proto=qa.setup()
    proto.update(strategy_id='z3-no-short-gate',baseline=BASE,controls=CONTROLS,variants=dict(zip(LOCAL,(.50,.60,.70))),
        scenarios=SCENARIOS,execution='固定原Z3.51-no-short，仅撤销独立BTC空头，V7及原BTC多头不变。252预热，纽约共同收盘日级授权，08被动挂单。Z3.62.2整步。10万、1万、7万，额外延迟一轮、半退、五轮禁退、同时换仓禁退。七合约原生单列。',
        scoring='不选冠军。双成本相对Z2、20分别按年化多20点且逐日回撤最多增1点、或回撤少5点年化不降、或年化/逐日回撤升20%同一目标。对含空头b60报告取舍。126预热，双端126/252，等名义、共同Calmar比较、上下10点扰动、危机段交叉撤销。504训练每126重选，双成本较低共同Calmar。27组联合6/8块PBO与DSR，三档另列。历史未覆盖全部搜索，独立前瞻未完成。')
    proto['parameters'].update(candidate=OFF,shared_family=FAMILY,support='原BTC多头目标48天，14次入场，预算高于1共848/846日，各19次向上穿越1。无重新定阈。')
    proto['data_visibility']['evidence']={f.name:z.pool.shared.old.verified(f) for f in (qa.RUN,last.RUN,exits.RUN,last.h.INPUT)}
    proto['data_visibility']['pinned'][Path(__file__).relative_to(x.Z1.REPO).as_posix()]=digest(Path(__file__))
    return proto


def targets(args,signal,depth):
    inputs,_=args
    b,ctx,scores,ratio=inputs
    adjusted=scores.copy()
    adjusted[:,0,0]*=depth/.6
    ref,_,now=d.cap.replay((b,ctx,adjusted,ratio),d.alias(HIGH))
    w=ref[1].copy()
    w[:,:4]=qa.src.align.inputs(args,signal)*1.05*now[:,0:1]*(1+ctx[1][1][:,:4])*ref[3][:,:4]
    assert w[:,:4].min()>=0
    semi=np.array(b['returns'])[:,1]*np.asarray(b['shares'])[:-1,1]*1.05
    return w,semi


def run():
    proto=protocol()
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',proto)
        dates,args=d.prepare()
        source=read_json(qa.src.TARGETS/'ledger.json')
        sig=read_json(qa.src.align.SIGNAL)
        raw=read_json(last.RUN/'ledger.json')['paths']
        controls=read_json(qa.RUN/'results.json')['results']
        archive=read_json(qa.RUN/'ledger.json')['paths']
        previous=read_json(exits.RUN/'ledger.json')['paths']
        plans={}
        for cost,t in source['paths'].items():
            plan=plans[cost]={k:(np.array(t[k]['target']),np.array(t[k]['semi'])) for k in CONTROLS}
            for k,depth in zip(LOCAL,(.5,.6,.7)):
                w,v=targets(args[cost],sig[cost],depth)
                np.testing.assert_array_equal(v,plan[HIGH][1])
                if k==OFF:
                    np.testing.assert_allclose(w[:,0],raw[cost][OFF]['btc_target'],rtol=0,atol=1e-12)
                    np.testing.assert_allclose(w[:,1:],plan[HIGH][0][:,1:],rtol=0,atol=1e-12)
                    w=plan[HIGH][0].copy()
                    w[:,0]=raw[cost][OFF]['btc_target']
                    assert w[:,0].min()>=0 and (w[:,0]>1e-10).sum()==48
                plan[k]=w,v
            print(cost,'target verified',flush=True)
        _,ds,data=tape.load(dates)
        assert dates==ds
        sl,nd,minutes=engine.calendar('native',source)
        results={};ledger={};matrix={}
        def simulate(cost,k,tag='normal',off=None,switch=None,detail=False):
            w,v=plans[cost][k]
            if switch:
                w=w.copy()
                for i,t in switch.items():w[i+1:i+127]=plans[cost][t][0][i+1:i+127]
            if off:
                i,j,ctrl=off
                w=w.copy();v=v.copy()
                w[i:j]=plans[cost][ctrl][0][i:j];v[i:j]=plans[cost][ctrl][1][i:j]
            native=tag=='native'
            size={'small':10000.,'middle':70000.}.get(tag,SEED)
            return engine.replay(minutes if native else data,nd if native else dates,w[sl] if native else w,None if native else v,x.Z1.FEES[cost],k,
               tag=tag if tag in ('delay','half','lock5','stuck') else 'normal',seed=size,risk=detail,full=detail)
        for cost in plans:
            t=results[cost]={k:controls[cost][k] for k in CONTROLS}
            l=ledger[cost]={k:archive[cost][k] for k in CONTROLS}
            for k in (BASE,OLD,HIGH,*LOCAL):
                if k in LOCAL:t[k]={};l[k]={}
                for tag in ((*SCENARIOS,'native') if k==OFF else (('normal','delay','small') if k in LOCAL else ('middle','stuck'))):
                    detailed=k==OFF and tag in ('normal','native','delay')
                    v,b=simulate(cost,k,tag,detail=detailed)
                    if k==OFF and tag in ('normal','small','delay','half','lock5'):
                        np.testing.assert_allclose(b['nav'],raw[cost][OFF]['nav' if tag=='normal' else tag],rtol=1e-10)
                    if tag=='normal' and k in LOCAL:
                        l[k].update({n:b[n] for n in ('nav','gross','calendar')})
                        v['capture']=z.stats(dates,np.array(b['nav']),np.array(l[BASE]['nav']))['capture']
                    else:l[k][tag]=b['nav']
                    if detailed:
                        assert min(row[5][0] for row in b['ledger'])>=0
                        net=0.
                        for oid,asset,stamp,price,qty in b['fills']:
                            if asset==0:
                                net=round(net+qty,3)
                                assert net>=0
                        v['fees']=float(-sum(row[10] for row in b['ledger']))
                        v['funding']=float(sum(row[9] for row in b['ledger']))
                        v['turn']=float(sum(row[11]/row[2] for row in b['ledger']))
                        if tag!='delay':
                            w=plans[cost][OFF][0]
                            v['check']=qa.certify_orders(minutes,b,w[sl],nd,False,x.Z1.FEES[cost]) if tag=='native' else qa.certify_orders(data,b,w,dates,True,x.Z1.FEES[cost])
                            v['check']['negative_btc_fills']=0
                    t[k][tag]=v
                print(cost,k,round(t[k]['normal']['calendar_dd'],5),flush=True)
            merged=raw[cost]|previous[cost]|archive[cost]|l
            matrix[cost]=np.column_stack([np.diff(merged[k]['nav'])/merged[k]['nav'][:-1] for k in FAMILY])[126:]
        picks={}
        for i in range(630,len(dates)-1,126):
            def score(k):return min(p.engine.nav_stats(l[k]['nav'][126:i+1],dates[126:i+1])['calmar'] for l in ledger.values())
            picks[i]=max(LOCAL,key=score)
        walk={}
        for cost,l in ledger.items():
            chosen=simulate(cost,OFF,switch=picks)[1]['nav']
            walk[cost]={k:p.engine.nav_stats(v[631:],dates[631:]) for k,v in [('selected',chosen),*((k,l[k]['nav']) for k in KEYS)]}
        pbo={str(n):gate.audit.pbo(matrix,n,list(FAMILY)) for n in (6,8)}
        pbo['local']=gate.audit.pbo({c:m[:,:3] for c,m in matrix.items()},8,list(LOCAL))
        dsr={c:gate.dsr(m,FAMILY.index(OFF),len(FAMILY)) for c,m in matrix.items()}
        audits={}
        for ctrl in (BASE,OLD,HIGH):
            comps={};best=set()
            for cost,l in ledger.items():
                a=comps[cost]=d.compare(l,OFF,ctrl,dates,x.Z1.FEES[cost])
                nav=np.array(l[OFF]['nav']);base=np.array(l[ctrl]['nav'])
                a['windows']={f'{n}-{side}':gate.windows(dates[126:],nav[126:],base[126:],n,side=='tail') for n in (126,252) for side in ('head','tail')}
                delta=np.diff(np.log(nav/base))
                a['events']={dates[i]:float(delta[i:j].sum()) for i,j in proto['parameters']['events']}
                a['concentration']=gate.concentration(a['events'])
                best.add(a['concentration']['best'])
                a['screen']=last.economic(results[cost][OFF]['normal'],results[cost][ctrl]['normal'])
            for cost in ledger:
                comps[cost]['omit']={dates[i]:simulate(cost,OFF,off=(i,j,ctrl))[0] for i,j in proto['parameters']['events'] if dates[i] in best}
            def improves(k,tag='normal'):return all(t[k][tag]['calmar']>t[ctrl][tag]['calmar'] for t in results.values())
            large=any(all(a['screen'][j] for a in comps.values()) for j in range(3))
            decision=gate.decide({c:a['windows'] for c,a in comps.items()},dsr,pbo['8']['pbo'],[improves(k) for k in (LEFT,RIGHT)],
                all(t[OFF]['normal']['calmar']>comps[c]['matched']['calmar'] for c,t in results.items()),improves(OFF,'delay'),improves(OFF),
                independent_events={c:v['events'] for c,v in comps.items()},
                omissions={c:{day:o['calmar']>results[c][ctrl]['normal']['calmar'] for day,o in v['omit'].items()} for c,v in comps.items()},
                walk_forward=all(t['selected']['calmar']>t[ctrl]['calmar'] for t in walk.values()),original_limits=large)
            audits[ctrl]=dict(comparisons=comps,decision=decision,large=large)
        lines=['# Z3.51-no-short@0.1.0 正式化资格复核','','|版本|成本|情景|年化|逐日回撤|共同 Calmar|夏普|累计收益|','|---|---|---|---:|---:|---:|---:|---:|']
        for tag in (*SCENARIOS,'native'):
            for k in KEYS:
                for cost,t in results.items():
                    if tag not in t[k]:continue
                    v=t[k][tag]
                    lines.append(f"|{k}|{cost}|{tag}|{v['cagr']:.2%}|{v['calendar_dd']:.2%}|{v['calmar']:.3f}|{v['sharpe']:.3f}|{v['total']:.2%}|")
        d.save(RUN,proto,dict(results=results,audits=audits,pbo=pbo,dsr=dsr,picks=picks,walk=walk),
               dict(dates=dates,paths=ledger,targets={c:t[OFF][0].tolist() for c,t in plans.items()}),lines)


if __name__=='__main__':run()

