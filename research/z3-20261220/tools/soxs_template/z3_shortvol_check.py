"""Cash and inventory attribution versus shadow84; all frozen configurations retained."""
from .z3_shortvol import *
from .z3_shortvol_audit_r2 import d,part,get
from . import z3_shortvol as study
PRIOR=ROOT/'z3-shortvol-r2_20261223'
EX=ROOT/'z3-shortvol-check_20261223'
def replay(item):
    k,c,tag,changes=item
    _,res=study.job((k,c,tag,changes))
    return item,res
def run():
    EX.mkdir(exist_ok=True)
    pr=read_json(PRIOR/'protocol.json')
    pr.update(strategy_id='z3-shortvol-check',baseline=A,scoring='事后归因。21项原配置全保留。基于固定规模现金，连续持仓分段。对影子84逐日比较，原13组按主压平均相对对数财富正贡献分段，分别在全期、HYPE段撤最佳和最多前三段，切回影子报价重算后续库存。补所有邻档的延迟、等敞口和非重叠窗口。全期现金拆为实际成交相对共同收盘锚点的价差、库存变化损益、资金费与手续费。不以成交率选择。')
    pr['data_visibility'].update(parent=z.pool.shared.old.verified(PRIOR),accounting=digest(Path(__file__)))
    jm.write_frozen(EX/'protocol.json',pr)
    src=read_json(PRIOR/'results.json');led=read_json(PRIOR/'ledger.json')
    assert digest(OUT/'target.json')==src['targets']
    ds=led['dates'];start=ds.index(HYPE);end=len(ds)-1
    tests=[];rows={};ledger={}
    for k in CASES:
        data=rows[k]={};ledger[k]={}
        for c in COST:
            a,b=[src['results'][u][c]['fixed'] for u in (k,A)]
            pathk,pathb=[led['paths'][u][c] for u in (k,A)]
            nav,ref=[np.asarray(v['nav']) for v in [pathk,pathb]]
            chg=a['pnl']-b['pnl']
            buy,sell,left,requested=(np.array(a['exec'])-b['exec']).sum(axis=0)
            fee=b['fees']-a['fees'];fund=a['funding']-b['funding']
            exposure=np.array(pathb['gross'])
            matched=g.p.dyn.prior.scale(ref,exposure,x.Z1.FEES[c],np.mean(pathk['gross'])/exposure.mean())[0]
            v=data[c]=dict(cash=chg,buy=buy,sell=sell,unfilled=left,charges=fee,funding=fund,inventory=chg-buy-sell-fee-fund,
                windows={f'{n}-{side}':gate.windows(ds[126:],nav[126:],ref[126:],n,side=='tail') for n in (126,252) for side in ('head','tail')},
                matched=a['calmar']-p.engine.nav_stats(matched,ds)['calmar'])
            for name,i,j in [('full',0,end),('post',start,end),('pre',0,start)]:
                diff=np.diff(np.log(nav/ref))
                events={ds[max(l,i)]:float(diff[max(l,i):min(j,r)].sum()) for l,r in pr['parameters']['events'] if l<j and r>i}
                v[name]=dict(events=events,concentration=gate.concentration(events),
                    cash=part(pathk,ds,i,j)['pnl']-part(pathb,ds,i,j)['pnl'])
            if k not in CENTERS:tests.append((k,c,'delay',[]))
            else:v['delay']=src['results'][k][c]['delay']['calmar']-src['results'][A][c]['delay']['calmar']
        for lab,lo in [('full',0),('post',start)]:
            ev=[(max(lo,l),r) for l,r in pr['parameters']['events'] if r>lo]
            val=lambda t:sum(data[c][lab]['events'][ds[t[0]]] for c in COST)
            top=sorted([v for v in ev if val(v)>1e-10],key=val,reverse=True)[:3]
            data[lab+'_top']=top
            for c in COST:
                for n in (1,3):tests.append((k,c,lab+str(n),[(l,r,A) for l,r in top[:n]]))
    print(len(tests),'cash challenges',flush=True)
    with ProcessPoolExecutor(max_workers=5,initializer=study.init) as pool:
        for (k,c,tag,_),t in pool.map(replay,tests,chunksize=3):
            v=rows[k][c]
            if tag=='delay':v['delay']=t['stats']['calmar']-src['results'][A][c]['delay']['calmar']
            else:
                i=start if tag.startswith('post') else 0
                ref=led['paths'][A][c]
                m=part(t['path'],ds,i,end)
                v[tag]=dict(delta=m['pnl']-part(ref,ds,i,end)['pnl'],calmar=m['calmar'],dd=m['calendar_dd'])
            ledger[k][c+tag]=t['path']['nav']
    lines=['# V01 至 V07 相对 Z3.84-risk-50@0.1.0 的增量','','全期 2021-10-06 至 2026-12-22，2025-09-05 共同收盘后入篮。固定 75000 U，单位 U。成交价差为实际成交量乘相对该单锚价的有利价差，和成交数量同时变化。库存项为现金差扣除双向锚价差和费用差，含仓位数量及后续行情影响。仅为归因。','','|版本|成本|无HYPE|有HYPE|全期|买入价差|卖出价差|库存|费用含资金费|全期撤最佳|全期撤前三|有HYPE撤最佳|有HYPE撤前三|','|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for k,r in rows.items():
        for c in COST:
            v=r[c]
            assert abs(v['cash']-v['post']['cash']-v['pre']['cash'])<1e-5
            vals=[v['pre']['cash'],v['post']['cash'],v['cash'],v['buy'],v['sell'],v['inventory'],v['charges']+v['funding'],*[v[u]['delta'] for u in ('full1','full3','post1','post3')]]
            lines.append('|'+k+'|'+c+'|'+'|'.join(f'{f0:+.2f}' for f0 in vals)+'|')
            if k==vid(1,20):print(lines[-1])
    d.save(EX,pr,dict(results=rows),dict(dates=ds,paths=ledger),lines)
if __name__=='__main__':run()
