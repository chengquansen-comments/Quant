"""H15-H24 phase accounting. Same targets, same fills, no parameter selection."""
from .z3_quality_audit import *
from . import z3_expansion as more
SEG=ROOT/'z3-quality-segments_20261223'
STUDIES=(study,more)
MIDS=study.CENTERS+more.CENTERS
FAMILY=list(study.CASES)+list(more.CASES)

def boot():
    study.init()
    moretargets=read_json(more.OUT/'target.json')
    for c in COST:
        assert study.targets[c][REF]==moretargets[c][REF]
        study.targets[c].update(moretargets[c])

def replay(task):
    k,c,i,j=task
    _,v=study.job((k,c,'segment',[(i,j,REF)]))
    return task,v['path']

def run():
    SEG.mkdir(exist_ok=True)
    sources={s.OUT.name:z.pool.shared.old.verified(s.OUT) for s in STUDIES}
    proto=read_json(OUT/'protocol.json')
    dates=read_json(OUT/'ledger.json')['dates']
    cut=dates.index(HYPE);end=len(dates)-1
    periods={'pre':(0,cut),'post':(cut,end)}
    proto.update(strategy_id='z3-quality-segments',variants=study.CASES|more.CASES,
        scoring='已见历史归因，沿用原试验及中心配置，不再选优。按HYPE目标首次非零的收盘切开，前一段含截至当日的收益，后一段从下一期开始。连续持仓，段内重置高水位。主压相同，比较年化、逐日回撤、共同Calmar与固定规模现金差。另列入篮后才启用的旧回放。前段窗口扣除原126预热，后段不重复扣除。段内截取既有事件，按相对对数财富，交叉撤销两档各自最大正贡献段，从正式目标重放，保留其他日期候选目标。等敞口按段平均缩放基准，仅作事后归因。分段50项PBO仅作诊断。')
    proto['parameters']=dict(events=proto['parameters']['events'],periods=periods,primary=MIDS,neighbors=study.NEAR|more.NEAR,
        rules='所有参数、时钟、成本、原分组与策略版本完整继承绑定的两份源协议。H15—20为首轮，H21—24为看过首轮后的补充。')
    proto['data_visibility']=dict(code=digest(Path(__file__)),parents=sources,cut=HYPE)
    for s in STUDIES:
        pr=read_json(s.OUT/'protocol.json')
        assert pr['parameters']['events']==proto['parameters']['events'] and digest(Path(s.__file__))==pr['data_visibility']['code']
        assert digest(s.OUT/'target.json')==read_json(s.OUT/'results.json')['targets']
        for c,ps in read_json(s.OUT/'target.json').items():
            assert np.where(np.array(ps[REF])[:,3]!=0)[0][0]==cut
            for v in ps.values():assert np.all(np.array(v)[:cut,3]==0)
    jm.write_frozen(SEG/'protocol.json',proto)
    paths0={};stats={}
    for s in STUDIES:
        data=read_json(s.OUT/'ledger.json');assert dates==data['dates']
        if paths0:assert paths0[REF]==data['paths'][REF]
        paths0.update(data['paths'])
        stats.update(read_json(s.OUT/'results.json')['results'])
    analyses={};tasks=set();evmap={};pbo={}
    for name,(i,j) in periods.items():
        start=max(i,126)
        group=analyses[name]={}
        eventbounds={dates[max(i,l)]:(max(i,l),min(j,r)) for l,r in proto['parameters']['events'] if i<r and j>l}
        evmap[name]=eventbounds
        mat={}
        for c in COST:
            arr=np.array([paths0[k][c]['nav'][start:j+1] for k in FAMILY]).T
            mat[c]=np.diff(arr,axis=0)/arr[:-1]
        pbo[name]={str(n):gate.audit.pbo(mat,n,FAMILY) for n in (6,8)}
        for k in [REF,*FAMILY]:
            row=group[k]={};best=set()
            for c in COST:
                nav,base=[np.array(paths0[t][c]['nav']) for t in (k,REF)]
                metrics=part(paths0[k][c],dates,i,j)
                for attr in ['cagr','calendar_dd','pnl','calmar']:
                    assert abs(metrics[attr]-stats[k][c]['fixed']['phase'][name][attr])<1e-7
                metrics['ending']=float(nav[j]/nav[i])
                metrics['delta']=metrics['pnl']-group[REF][c]['pnl'] if k!=REF else 0.
                y=row[c]=metrics
                y['gross']=float(np.mean(paths0[k][c]['gross'][i:j]))
                if k==REF:continue
                y['windows']={f'{n}-{align}':gate.windows(dates[start:j+1],nav[start:j+1],base[start:j+1],n,align=='tail') for n in (126,252) for align in ('head','tail')}
                relative=np.diff(np.log(nav/base))
                events={t:float(relative[l:r].sum()) for t,(l,r) in eventbounds.items()}
                y['events']=events;y['concentration']=gate.concentration(events)
                assert abs(sum(events.values())-relative[i:j].sum())<1e-8
                gross=np.array(paths0[REF][c]['gross'][i:j+1])
                cn=g.p.dyn.prior.scale(base[i:j+1],gross,x.Z1.FEES[c],y['gross']/gross[:-1].mean())[0]
                y['matched_delta']=y['calmar']-p.engine.nav_stats(cn,dates[i:j+1])['calmar']
                if k in MIDS:
                    y['omit']={}
                    if y['concentration']['best']:best.add(y['concentration']['best'])
                    if name=='post':
                        alt=stats[k][c]['postonly']['post']
                        y['alternate']={t:alt[t] for t in ['cagr','calendar_dd','calmar','pnl']}
                        y['alternate']['delta']=alt['pnl']-group[REF][c]['pnl']
                        y['post_amounts']=[u-v for u,v in zip(stats[k][c]['postonly']['post_amounts'],stats[REF][c]['postonly']['post_amounts'])]
            if k in MIDS:
                for t in best:
                    for c in COST:tasks.add((k,c,*eventbounds[t]))
        print(name,pbo[name]['8']['pbo'],len(tasks),flush=True)
    for k in [REF,*FAMILY]:
        for c in COST:assert abs(sum(v[k][c]['pnl'] for v in analyses.values())-stats[k][c]['fixed']['pnl'])<1e-5
    ledger={}
    with ProcessPoolExecutor(max_workers=5,initializer=boot) as pool:
        for (k,c,l,r),v in pool.map(replay,sorted(tasks)):
            name='pre' if l<cut else 'post'
            i,j=periods[name];t=dates[l]
            np.testing.assert_allclose(v['nav'][:l+1],paths0[k][c]['nav'][:l+1],rtol=1e-10)
            m=part(v,dates,i,j)
            rec=analyses[name][k][c]['omit'][t]=dict(delta=m['pnl']-analyses[name][REF][c]['pnl'],calmar=m['calmar'],cagr=m['cagr'],calendar_dd=m['calendar_dd'])
            ledger['/'.join((name,k,c,t))]=v['nav'][i:j+1]
    lines=['# Z3.H15—H24 分篮子历史归因 @0.1.0','','固定 75000 U，正式 '+REF+'。各段独立计算收益和回撤，保留跨界资金与库存。无 HYPE 用 ETH、SOL，有 HYPE 后使用三币，同期保留原 BTC 和 V7。分期不可解释为单独加入 HYPE 的因果收益。']
    for name,(i,j) in periods.items():
        group=analyses[name]
        lines+=['',f"## {dates[i]} 至 {dates[j]} · {j-i} 个收益 · 八块 PBO {pbo[name]['8']['pbo']:.2%}",'','|版本|成本|年化|逐日回撤|共同 Calmar|现金差 U|126 首尾|252 首尾|撤最佳后差 U|','|---|---|---|---|---|---|---|---|---|']
        for k in [REF,*MIDS,*[q for q in FAMILY if q not in MIDS]]:
            for c,y in group[k].items():
                def wins(n):
                    if k==REF:return '—'
                    return ' · '.join(str(u['wins'])+'/'+str(u['count']) for u in [y['windows'][f'{n}-{side}'] for side in ['head','tail']])
                omit=' / '.join(f"{v['delta']:+.2f}" for v in y.get('omit',{}).values()) or '—'
                lines.append(f"|{k}|{c}|{y['cagr']:.2%}|{y['calendar_dd']:.3%}|{y['calmar']:.3f}|{y['delta']:+.2f}|{wins(126)}|{wins(252)}|{omit}|")
    d.save(SEG,proto,dict(results=analyses,pbo=pbo,bounds=evmap),dict(dates=dates,paths=ledger),lines)
if __name__=='__main__':run()
