"""Frozen target overlay probes. No production strategy, order or registry writes."""
from .z3_st_audit import f, BASE, inputs, protocol, replay, write, digest, read_json, catalog_lock, Path, datetime, timezone, np
from . import z2_robustness as robust
from . import z3_st_audit as audit

VER='0.1.0'
CASES={f'Z3-ST-{mode}-{n:03d}bp@{VER}':(mode,n/10000)
       for mode,ns in [('Entry',(500,1000,1500)),('Exit',(250,500,750))] for n in ns}
CENTERS=list(CASES)[1::3]
PANEL=f.d.inp.PANEL
COSTS=('main','stress')


def overlay(w, prices, mode, dose):
    out=w.copy()
    for j in (1,2):
        start=None
        for i,t in enumerate(w[:,j]):
            if t<=0 or i==0:
                start=None
                continue
            if not w[i-1,j]:
                start=i
                step=2 if mode=='Entry' else 0
                low=t
            if start is None:
                continue
            low=min(low,t)
            age=i-start
            a,b=prices[i,[j,3-j]]/prices[start,[j,3-j]]
            if mode=='Exit' and age==3 and a<1 and a<b:
                step=1
            elif mode=='Exit' and age==5 and step==1 and a<1 and a<b and prices[i,j]<min(prices[start:i,j]):
                step=2
            elif step==2 and a>1:
                step=1
            elif step==1 and a>1 and a>b:
                step=0
            out[i,j]=t-low*dose*step/2
    assert np.all(out[:,:4]>=0) and np.all(out<=w)
    return out


def setup(src,prices,folder):
    p=protocol()
    support={}
    for c in COSTS:
        w=np.array(src['targets'][c][BASE])
        rows=[]
        for j in (1,2):
            for i in np.flatnonzero((w[:-1,j]==0)&(w[1:,j]>0))+1:
                path=[]
                for n in range(1,6):
                    if i+n>=len(w) or w[i+n,j]<=0:
                        break
                    a,b=prices[i+n,[j,3-j]]/prices[i,[j,3-j]]
                    path.append([float(a-1),float(a/b-1)])
                rows.append([int(i),src['dates'][i],j,path])
        support[c]=rows
    p.update(strategy_id='Z3-ST-Pacing',variants=CASES,centers=CENTERS,
        frozen_at_utc=datetime.now(timezone.utc).isoformat(),support=support,
        parameters=dict(assets=['ETH','SOL'],age=[1,3,5],warmup_windows=126,groups='两币原目标持有重叠及5个收盘恢复期合并，按日期跨成本并集，另留残差。历史危机独立性待核'),
        execution='共同日收盘可见目标与截至该时点收盘标记，次日北京时间08时继承原限价与部分成交，另延迟整套目标一个共同决策。保持原V7和Z3预算轨迹，百分比按本次正目标连续期最低权重。非实盘。',
        data_visibility='已见历史。首次从零转正为锚。Entry先留两档，首次收盘高于锚恢复一档，后续高于锚且强于同伴恢复余量。Exit第3个后续收盘低于锚且弱于同伴撤一档，第5次仍双弱且低于锚起全部此前收盘撤第二档，修复同Entry。每天最多一档，归零注销。仅目标信号，未按成交价触发。',
        scoring='探索双成本低Calmar，中心分别与原版比较。126预热后首尾126/252；每腿恒定同比匹配平均目标，非成交敞口。双成本最佳段交叉撤销。锁定中心从第631个收益起126步外推诊断。不补认前瞻。局部6组6/8块PBO、DSR，条件不全不通过。原生七合约单列。')
    for v in (Path(__file__),Path(audit.__file__),Path(robust.__file__),PANEL,audit.RUN/'results.json'):
        p['hashes'][v.relative_to(f.x.Z1.REPO).as_posix()]=digest(v)
    write(folder/'protocol.json',p)


def spans(src):
    windows=set()
    for c in COSTS:
        w=np.array(src['targets'][c][BASE])
        for j in (1,2):
            for i in np.flatnonzero((w[:-1,j]==0)&(w[1:,j]>0))+1:
                end=next((z for z in range(i+1,len(w)) if not w[z,j]),len(w)-1)
                windows.add((int(i),min(len(w)-1,end+5)))
    groups=[]
    for i,e in sorted(windows):
        if groups and i<=groups[-1][1]:
            groups[-1][1]=max(e,groups[-1][1])
        else:
            groups.append([i,e])
    return groups


def run(folder):
    src,b=inputs()
    marks=read_json(PANEL)
    dates=src['dates']
    assert marks['dates']==dates
    prices=np.array(marks['prices'])
    setup(src,prices,folder)
    print('frozen',folder,flush=True)
    _,ds,data=f.tape.load(dates)
    assert ds==dates
    sl,nd,minute=f.engine.calendar('native',src)
    assert dates[sl]==nd
    windows=spans(src)
    ledger={}
    scores={}
    details={}
    for c in COSTS:
        base=np.array(src['targets'][c][BASE])
        fee=f.x.Z1.FEES[c]
        paths=ledger[c]={}
        stats=scores[c]={}
        for k in [BASE,*CASES]:
            w=base if k==BASE else overlay(base,prices,*CASES[k])
            if k!=BASE:
                for n in [250,505,762,1000,1250]:
                    np.testing.assert_array_equal(w[:n],overlay(base[:n],prices[:n],*CASES[k]))
            s,l=replay(src,b,data,c,None if k==BASE else w)
            s.update(fees=-sum(r[10] for r in l['ledger']),funding=sum(r[9] for r in l['ledger']),
                     turnover=sum(r[11]/r[2] for r in l['ledger']),changed=int(np.any(w!=base,axis=1).sum()),
                     capture=f.z.stats(dates,np.array(l['nav']),np.array(paths[BASE]['nav'] if k!=BASE else l['nav']))['capture'])
            paths[k]=dict(nav=l['nav'],calendar=l['calendar'],gross=l['gross'],
                          cuts=[[int(i),*map(float,(base-w)[i,1:3])] for i in np.flatnonzero(np.any(w!=base,axis=1))])
            stats[k]={'normal':s}
            print(c,k,s['calmar'],flush=True)
            if k in CENTERS or k==BASE:
                delay,db=replay(src,b,data,c,None if k==BASE else w,'delay',False)
                native,nbook=f.engine.replay(minute,nd,w[sl],None,fee,BASE)
                if k==BASE:
                    np.testing.assert_allclose(nbook['nav'],src['paths'][c][BASE]['native'],rtol=1e-10)
                stats[k].update(delay=delay,native=native)
                paths[k].update(delay=db['nav'],native=nbook['nav'])
            if k not in CENTERS:
                continue
            matched=base.copy()
            matched[:,1:3]*=w[:,1:3].sum(0)/base[:,1:3].sum(0)
            mc,ml=replay(src,b,data,c,matched,full=False)
            stats[k]['matched']=mc
            paths[k]['matched']=ml['nav']
            nav,ref=np.array(l['nav']),np.array(paths[BASE]['nav'])
            diff=np.diff(np.log(nav/ref))
            groups={dates[i]:float(diff[i:e].sum()) for i,e in windows}
            rows={f'{n}-{end}':robust.windows(dates[126:],nav[126:],ref[126:],n,end=='tail')
                  for n in (126,252) for end in ('head','tail')}
            def segment(i,j):
                return [robust.engine.nav_stats(v[i:j],dates[i:j])['calmar'] for v in (nav,ref)]
            details.setdefault(k,{})[c]=dict(windows=rows,events=groups,concentration=robust.concentration(groups),
                residual=float(diff.sum()-sum(groups.values())),late=segment(630,None),omit={},
                folds=[segment(i,min(len(nav),i+127)) for i in range(630,len(nav)-126,126)])
        write(folder/(c+'.json'),dict(scores=stats,ledger=paths))
    matrix={c:np.column_stack([np.diff(np.log(ledger[c][k]['nav'])) for k in CASES])[126:] for c in COSTS}
    matrix={c:np.expm1(m) for c,m in matrix.items()}
    pbo={str(n):robust.audit.pbo(matrix,n,list(CASES)) for n in (6,8)}
    gates={}
    for k in CENTERS:
        best={a['concentration']['best'] for a in details[k].values()}-{None}
        for c in COSTS:
            base=np.array(src['targets'][c][BASE])
            w=overlay(base,prices,*CASES[k])
            v=details[k][c]
            for day in sorted(best):
                i,e=next(t for t in windows if dates[t[0]]==day)
                test=w.copy()
                test[i:e]=base[i:e]
                st,_=replay(src,b,data,c,test,full=False)
                v['omit'][day]=st['calmar']
            v['dsr']=robust.dsr(matrix[c],list(CASES).index(k),len(CASES))
        def better(key,tag='normal',cmp=BASE,other='normal'):
            return all(scores[c][key][tag]['calmar']>scores[c][cmp][other]['calmar'] for c in COSTS)
        neighbors=[better(q) for q in CASES if q!=k and CASES[q][0]==CASES[k][0]]
        dv=details[k]
        gates[k]=robust.decide({c:v['windows'] for c,v in dv.items()},{c:v['dsr'] for c,v in dv.items()},
             pbo['8']['pbo'],neighbors,better(k,cmp=k,other='matched'),better(k,'delay',BASE,'delay'),better(k),
             independent_events={c:v['events'] for c,v in dv.items()},
             omissions={c:{day:value>scores[c][BASE]['normal']['calmar'] for day,value in v['omit'].items()} for c,v in dv.items()},
             walk_forward=False if any(v['late'][0]<=v['late'][1] for v in dv.values()) else None)
        print(k,gates[k],flush=True)
    write(folder/'ledger.json',dict(dates=dates,native=nd,groups=windows,paths=ledger))
    write(folder/'results.json',dict(strategy_id='Z3-ST-Pacing',strategy_version=VER,baseline=BASE,
          protocol_sha256=digest(folder/'protocol.json'),artifacts_sha256={n:digest(folder/n) for n in ('main.json','stress.json','ledger.json')},
          scores=scores,details=details,pbo=pbo,gates=gates))


if __name__=='__main__':
    dest=f.ROOT/'z3-st-pacing_20261221'
    dest.mkdir()
    with catalog_lock(dest):
        try:
            run(dest)
        except Exception as exc:
            write(dest/'failed_run.json',dict(error=repr(exc)))
            raise
