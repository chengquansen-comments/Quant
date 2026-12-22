"""Matched historical extension of two registered research versions, no new rule."""
from .z3_two_coin_inputs import *
from . import z3_two_coin_inputs as source
from .z3_quality_audit import part
from .z3_downrisk_report import table

def run():
    RUN2.mkdir(exist_ok=True)
    ds,targets=plans();i=ds.index(HYPE);j=len(ds)-1
    assert ds[-1]==STOP
    parent=read_json(q.OUT/'protocol.json')
    bounds=[(max(i,l),r) for l,r in parent['parameters']['events'] if r>i]
    files=[Path(__file__),Path(source.__file__),Path(inp.__file__),Path(build.__file__),Path(original.__file__),Path(q.base.__file__),Path(feed.__file__),feed.DUAL/'v7.json',feed.RUN/'receipts.json',OUT/'plans.json',SNAP/'state.json',*[FOLDER/(c+'.json') for c in q.COST]]
    files+=[SNAP/(k+'.json') for k in read_json(SNAP/'state.json')['stage_manifest']]
    proto=dict(strategy_id='z3-two-coin',strategy_version='0.1.0',baseline=FULL,variants={TWO:'ETH SOL',FULL:'ETH SOL HYPE'},capital=q.SIZE,
      parameters=dict(events=bounds,budget=.20,source_family=read_json(OUT/'protocol.json')['parameters']['family']),
      windows=[ds[0],HYPE,STOP],costs=x.Z1.FEES,
      execution='沿用Z3.79双币及Z3.73-20正式版。原BTC轮换及V7，双币不迁移，JM8、广度、周线保护、252日倒波动、趋势及预算按各自历史重算。纽约共同收盘决策，北京08:00模拟被动执行。分钟仅判成交，小时仅估值。V7日收益代理。固定75000U执行为主，复利从2021年起及延迟一个共同收盘作诊断。',
      scoring='历史查询，未选参。2025-09-05收盘以后同窗，承接库存，重置高水位。报告指数累计、年化、逐日回撤、共同Calmar、固定现金盈亏与加密净贡献。非重叠首尾126及252、等平均敞口、事件集中度。仅326期，拒绝推断长期优劣，不作新候选验收。',
      data_visibility=dict(previous={u.name:z.pool.shared.old.verified(u) for u in [OUT,q.OUT]},hashes={v.relative_to(x.Z1.REPO).as_posix():digest(v) for v in files}))
    jm.write_frozen(RUN2/'protocol.json',proto)
    atomic_write(RUN2/'plans.json',canonical(dict(dates=ds,plans=targets)))
    tape0=q.tape();sim=q.base.compile_engine()
    ref=read_json(q.OUT/'ledger.json')['paths'][FULL]
    results={};ledger={};checks={}
    lines=['# HYPE 入篮后虚拟双币与正式三币同窗 · v0.1.0','','2025-09-05 至 2026-12-22，326 期。均包含 BTC 原生轮换与 V7。固定规模累计是净收益指数复合值，现金损益按 75000 U 固定规模逐日累计。复利执行从 2021 年连续启动，单独列示。','','|路径|版本|成本|累计|年化|逐日回撤|共同Calmar|现金损益U|加密净贡献U|','|---|---|---|---|---|---|---|---|---|']
    for tag in ('fixed','compound','delay'):
        ledger[tag]={};results[tag]={};checks[tag]={}
        for c in q.COST:
            l=ledger[tag][c]={};r=results[tag][c]={}
            for k in [FULL,TWO]:
                w,y=map(np.array,targets[c][k])
                _,b=sim(tape0,ds,w,y,x.Z1.FEES[c],FULL,tag='delay' if tag=='delay' else 'normal',seed=q.SIZE,fixed=tag!='compound',full=tag=='fixed')
                l[k]={t:b[t] for t in ('nav','calendar','gross')}
                np.testing.assert_allclose(b['nav'][:i+1],l[FULL]['nav'][:i+1],rtol=1e-11)
                m=r[k]=part(l[k],ds,i,j)
                m['ending']=1+m['total']
                if tag=='fixed':
                    if k==FULL:np.testing.assert_allclose(b['nav'],ref[c]['nav'],rtol=1e-11)
                    rows=[v for v in b['ledger'] if v[0]>HYPE]
                    amt=np.array([[*v[7][:4],v[8],v[9],v[10]] for v in rows]).sum(0)
                    if k==TWO:assert amt[3]==0 and all(abs(row[5][3])<1e-12 for row in rows)
                    assert abs(amt.sum()-m['pnl'])<1e-5
                    m.update(parts=amt.tolist(),crypto=float(amt.sum()-amt[4]),turn=sum(u[11] for u in rows)/q.SIZE)
                else:m.pop('pnl')
                cash=f"{m['pnl']:,.2f}|{m['crypto']:,.2f}" if tag=='fixed' else '—|—'
                lines.append(f"|{tag}|{k}|{c}|{m['total']:.2%}|{m['cagr']:.2%}|{m['calendar_dd']:.2%}|{m['calmar']:.3f}|{cash}|")
                print(lines[-1],flush=True)
            nav,base=[np.asarray(l[k]['nav']) for k in (TWO,FULL)]
            gross=np.asarray(l[FULL]['gross'][i:])
            matched=g.p.dyn.prior.scale(base[i:],gross,x.Z1.FEES[c],r[TWO]['gross']/gross.mean())[0]
            diff=np.diff(np.log(nav/base))
            events={ds[u]:float(diff[u:v].sum()) for u,v in bounds}
            checks[tag][c]=dict(windows={f'{n}-{side}':gate.windows(ds[i:],nav[i:],base[i:],n,side=='tail') for n in [126,252] for side in ['head','tail']},
                events=events,concentration=gate.concentration(events),matched_calmar=q.p.engine.nav_stats(matched,ds[i:])['calmar'])
    lines+=['','前两种成本为主成本10及压力成本30基点。日级信号，北京08:00模拟被动执行。V7为日收益代理。最大回撤按逐日估值，Calmar按共同收盘。历史反事实，不是实盘。仅2个126期和1个252期窗口，观察不足，不作晋级。']
    d.save(RUN2,proto,dict(results=results,checks=checks,plans=digest(RUN2/'plans.json')),dict(dates=ds,paths=ledger),lines)
    out=ROOT.parent/'backtest_catalog'/(RUN2.name+'.html')
    html='<!doctype html><html lang="zh"><meta charset="utf-8"><title>双币同窗复核</title><style>body{max-width:1080px;margin:4% auto;color:#123749;font:16px/1.7 system-ui}div{overflow:auto}td,th{white-space:nowrap;padding:7px;text-align:right;border-bottom:1px solid #ccd}th{background:#135967;color:white}summary{cursor:pointer}</style><h1>HYPE 入篮后，如果只保留 ETH 与 SOL</h1><p>'+lines[2]+'</p>'
    for idx,label in enumerate(['固定规模 · 主比较','复利执行 · 诊断','延迟一轮 · 诊断']):
        html+='<details'+(' open' if not idx else '')+'><summary>'+label+'</summary>'+table('版本 成本 累计 年化 逐日回撤 Calmar 现金损益U 加密净贡献U',[v.split('|')[2:-1] for v in lines[6+4*idx:10+4*idx]])+'</details>'
    html+='<p>Z3.79-three-20 为虚拟双币，Z3.73-20 为正式三币。'+lines[-1]+'</p></html>'
    atomic_write(out,html.encode())
    atomic_write(out.with_suffix('.binding.json'),canonical(dict(sources=z.pool.shared.old.verified(RUN2),report=digest(out))))
if __name__=='__main__':run()
