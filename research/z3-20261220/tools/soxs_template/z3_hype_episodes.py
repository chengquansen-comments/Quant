"""Post-hoc paired diagnostics for the fixed HYPE-only rules. Never reselect a model."""
from .z3_hype_isolation_audit import *
import csv,io
from datetime import date
CHECK=ROOT/'z3-hype-episodes_20261222'
def run():
    CHECK.mkdir(exist_ok=True)
    meta=read_json(OUT/'protocol.json')
    meta.update(strategy_id='z3-hype-episodes',scoring='事后归因，不增删候选。按两档任一有目标差的日期，间隔不超过五个共同收盘合并，至下一段前计入余量影响；按双成本平均现金排序。替换最佳1/3个正段、另替换单日最强决策并重放。保留滚动风险贡献与逐日差额。')
    meta['data_visibility'].update(code=digest(Path(__file__)),source=z.pool.shared.old.verified(OUT))
    jm.write_frozen(CHECK/'protocol.json',meta)
    l=read_json(OUT/'ledger.json');dates=l['dates'];targets=read_json(OUT/'target.json')
    start=dates.index(HYPE);end=len(dates)-1
    tasks=[];events={};paths0={};frame=io.StringIO()
    writer=csv.writer(frame)
    writer.writerow(['策略','成本','决策日期','区间末日','HYPE原目标','HYPE新目标','原三币名义','新三币名义','净现金差U'])
    for k in CENTERS:
        deltas={}
        changes=[]
        for c in COST:
            x0,y=[np.array(l['paths'][q][c]['nav']) for q in (k,REF)]
            cash=(np.diff(x0)/x0[:-1]-np.diff(y)/y[:-1])*SIZE
            deltas[c]=cash
            a,b=[np.array(targets[c][q]) for q in (k,REF)]
            np.testing.assert_allclose(a[:,1:4].sum(1),b[:,1:4].sum(1),rtol=0,atol=1e-12)
            changes.append(abs(a[:-1,3]-b[:-1,3])>1e-10)
            for i in range(start,end):
                writer.writerow([k,c,dates[i],dates[i+1],b[i,3],a[i,3],b[i,1:4].sum(),a[i,1:4].sum(),cash[i]])
        ids=np.flatnonzero(np.logical_or(*changes))
        begins=[i for j,i in enumerate(ids) if not j or i-ids[j-1]>5]
        groups=[(int(i),int(j)) for i,j in zip(begins,begins[1:]+[end])]
        score=(deltas['main']+deltas['stress'])/2
        positive=sorted([g for g in groups if score[slice(*g)].sum()>1e-7],key=lambda g:-score[slice(*g)].sum())
        best=int(np.argmax(score))
        events[k]=dict(groups=groups,best=positive[:3],best_day=dates[best],gain={c:[float(m[i:j].sum()) for i,j in groups] for c,m in deltas.items()})
        for c in COST:
            for name,ranges in [('episode1',positive[:1]),('episode3',positive[:3]),('one_day',[(best,best+1)])]:
                tasks.append((k,c,name,[(i,j,REF) for i,j in ranges]))
    execute(tasks)
    lines=['# Z3.H 单币配额反证','','主参固定，组间按相邻信号截断。单日撤销是恢复该日目标，不删除该日收益。基准 '+REF+'。','','|版本|成本|组数|原现金差U|最佳信号日|撤销该日|撤销最大段|撤销最多前三段|','|---|---|---|---|---|---|---|---|']
    for k,e in events.items():
        e['tests']={}
        for c in COST:
            orig=get(REF,c)['stats']['pnl']
            e['tests'][c]={name:get(k,c,name)['stats']['pnl']-orig for name in ('fixed','one_day','episode1','episode3')}
            j=e['tests'][c]
            paths0[k+c]=[get(k,c,name)['path']['nav'][start:] for name in ('one_day','episode1','episode3')]
            lines.append(f"|{k}|{c}|{len(e['groups'])}|{j['fixed']:+.2f}|{e['best_day']}|{j['one_day']:+.2f}|{j['episode1']:+.2f}|{j['episode3']:+.2f}|")
            print(lines[-1])
    atomic_write(CHECK/'daily.csv',frame.getvalue().encode('utf-8-sig'))
    d.save(CHECK,meta,dict(results=events,detail=digest(CHECK/'daily.csv')),paths0,lines)
if __name__=='__main__':run()
