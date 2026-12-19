"""Z3.91 historical insurance diagnostic. Only prospective evidence may confirm it."""
from . import z3_retry85 as v,z3_causes87 as w,z3_unfilled82 as data
from .z3_factorial77 import d
from .z3_unfilled82 import ROOT,read_json,sha,jm,canonical,atomic_write,x,np,z,COST,LABEL
from .z3_size80 import gate
from datetime import date,datetime,timezone
from pathlib import Path
RUN=ROOT/'z3-insurance-91_20261220'
SHADOW=v.key('84-risk')
FLAT=w.key('87-allflat')
RULE=dict(min_independent=5,min_share=.60,min_tail_improvement=.10,max_premium=.005,adverse=.05,checks=[.03,.05,.07],merge=21,span=2,tail=.20)
def classify(rows,days,targets,limit):
    hits={}
    for r in rows:
        i=r['i']
        if r['qty']>=0 or any(targets[i][:4]) or r['minutes']!=1440:continue
        hits[i]=max(hits.get(i,-1.),1.-r['mark']/r['entry'])
    cluster=[]
    for i in sorted(hits):
        if not cluster or i-cluster[-1][-1]>RULE['merge']:cluster.append([])
        cluster[-1].append(i)
    return [q for q in cluster if any(hits[i]>=limit for i in q)]
def diagnostic(y,b,events):
    extra=np.diff(np.log(y/b))
    mask=np.zeros(len(extra),bool)
    ratios=[]
    for group in events:
        idx=np.zeros(len(mask),bool)
        for i in group:idx[i:i+RULE['span']]=True
        assert not (mask&idx).any()
        mask|=idx
        ratios.append(float(extra[idx].sum()))
    def tail(nav):
        ret=np.diff(nav)/nav[:-1]
        if not mask.any():return None
        return float(-np.sort(ret[mask])[:int(np.ceil(mask.sum()*RULE['tail']))].mean())
    left,right=tail(b),tail(y)
    reduction=1-right/left if left and left>0 else None
    premium=float(-extra[~mask].sum()*252/max(1,(~mask).sum()))
    share=sum(a>1e-10 for a in ratios)/len(events) if events else None
    return dict(events=len(events),wins=sum(a>1e-10 for a in ratios),coverage=share,tail_ref=left,tail=right,improvement=reduction,premium=premium,
        log_diff=ratios,periods=int(mask.sum()),independent_sufficient=len(events)>=RULE['min_independent'])
def run():
    RUN.mkdir(exist_ok=True)
    path=RUN/'protocol.json'
    source=read_json(v.OUT/'protocol.json')
    plans=read_json(data.SOURCE/'plans.json')
    req=read_json(data.R/'requests.json')
    dates=plans['dates']
    groups={c:{str(t):classify(req[c],dates,plans['plans'][c]['20'][0],t) for t in RULE['checks']} for c in COST}
    if not path.exists():
        protocol=dict(strategy_id='z3-insurance-91',strategy_version='0.1.0',baseline=LABEL,variants=[SHADOW,FLAT],
           parameters=dict(gates=RULE,support=groups,events=source['parameters']['events'],old_standard=gate.ID,
           neighbors=[v.key('84-risk',25),v.key('84-risk',75),w.key('87-allflat',25),w.key('87-allflat',75)]),
           capital=data.SIZE,costs=x.Z1.FEES,windows=source['windows'],execution=source['execution'],
           scoring='Z3.91@0.1.0 仅作保险诊断。全体加密目标归零且原挂法有减仓请求，任一应卖币从首挂至满24小时下跌至少5%，3%和7%仅敏感性。21个共同决策内清仓合并，任一达标整组计入；各清仓起两期共同收益取并集。要求至少5组、严格改善至少60%事件、危机期最差20%收益均损相对降低至少10%、非危机年化对数拖累不超过0.5个百分点，均须双成本。只在独立前瞻检验单独整仓退出机制时才允许替代窗口胜率；84整体仍作普通验收。保留既有集中度、邻档、延迟、等敞口、撤销和时序外推等门槛。历史不追认前瞻。',
           data_visibility=dict(frozen_utc=datetime.now(timezone.utc).isoformat(),source={a.name:z.pool.shared.old.verified(a) for a in (v.OUT,w.OUT,data.R)},script=sha(Path(__file__))))
        jm.write_frozen(path,protocol)
    protocol=read_json(path)
    assert protocol['data_visibility']['script']==sha(Path(__file__))
    results={};ledger={}
    lines=['# Z3.91@0.1.0 低频保险诊断','',protocol['scoring'],'','|执行规则|成本|危机门槛|改善组数|原尾损|新尾损|尾损降幅|非危机年化对数拖累|','|---|---|---|---|---|---|---|---|']
    for k,folder in [(SHADOW,v.OUT),(FLAT,w.OUT)]:
        l=read_json(folder/'ledger.json')
        parent=read_json(folder/'results.json')
        assert dates==l['dates']
        a=parent['audits'][k][LABEL]
        results[k]=dict(ordinary=a['decision'],windows={c:a[c]['windows'] for c in COST},historical={},forward='PENDING')
        ledger[k]={}
        for c in COST:
            y,b=[np.array(l['paths'][u][c]['nav']) for u in (k,LABEL)]
            hist=results[k]['historical'][c]={}
            for label,events in groups[c].items():
                q=hist[label]=diagnostic(y,b,events)
                def fmt(u):return '缺失' if u is None else f'{u:.2%}'
                lines.append(f"|{k}|{c}|{float(label):.0%}|{q['wins']}/{q['events']}|"+''.join(fmt(q[n])+'|' for n in ('tail_ref','tail','improvement','premium')))
            ledger[k][c]=[[dates[i] for i in group] for group in groups[c]['0.05']]
        h=[m['0.05'] for m in results[k]['historical'].values()]
        results[k]['insurance_checks']=dict(independent_crises=all(t['independent_sufficient'] for t in h),coverage=all((t['coverage'] or 0)>=.6 for t in h),
              tail_improvement=all((t['improvement'] or 0)>=.1 for t in h),premium=all(t['premium']<=.005 for t in h))
        lines.append('')
    lines.extend(['','负拖累表示非危机期有增益。危机分类只在事后使用。重叠事件合并只能减少重复计票，不能证明独立性。两种历史路径均不得据此晋升。'])
    d.save(RUN,protocol,dict(results=results),ledger,lines)
if __name__=='__main__':run()
