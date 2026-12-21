"""Chinese self-contained evidence for Z3.H."""
from .z3_hype_episodes import *
from html import escape
def run():
    sources={r.name:z.pool.shared.old.verified(r) for r in (phase1.OUT,OUT,CHECK)}
    full=read_json(phase1.OUT/'results.json')
    iso=read_json(OUT/'results.json')
    tests=read_json(CHECK/'results.json')['results']
    weights=read_json(OUT/'weights.json')
    dates,plan=paths()
    feature=features(dates)[-1]
    prices=read_json(new.DUAL/'prices.json')
    days=sorted(prices[ALT[-1]])
    rr=np.diff(np.log([[prices[s][d][0] for s in ALT] for d in days[-61:]]),axis=0)
    conf=read_json(new.LAST)
    w=plan['main'][0][-1,1:4]
    b=w/w.sum()
    v=risk_weights(feature['vol'])
    raw=np.array(conf['inputs']['main']['protected'][1:]);q=raw/raw.sum()
    def rc(weights):
        cov=np.cov(rr.T)
        return weights*(cov@weights)/(weights@cov@weights)
    def pct(x):return '—' if x is None else f'{x:.2%}'
    def num(x):return '—' if x is None else f'{x:.3f}'
    def cash(x):return '—' if x is None else f'{x:+,.1f}'
    names=['正式 Z3.73-20','H01 弱化倒波动','H02 月度下行波动','H03 强势减免','H04 滚动下行波动','H05 直接奖励强势','H06 滚动总波动','H07 强势回补']
    doc=['''<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Z3.H ｜ HYPE 仓位和风险贡献</title>
<style>body{font:16px/1.75 system-ui;color:#183147;background:#f2f5f8;margin:26px auto;max-width:1210px;padding:0 14px}header,section{background:white;border-radius:14px;padding:16px 22px;margin:15px 0}header{background:#162f50;color:white}h1{font-size:26px}h2{color:#006b62;font-size:20px}div{overflow:auto}button,summary{cursor:pointer;font-weight:bold;border:0;padding:12px}button{background:#dfeeea}button.on{background:#006b62;color:white}table{border-collapse:collapse;width:100%;white-space:nowrap;font-size:14px}td,th{text-align:right;padding:7px;border-bottom:1px solid #dae2e8}td:first-child{text-align:left}th{background:#e8f4f2}tr:hover{background:#fff2d3}small{color:#486074}svg{min-width:700px;width:100%}</style>
<header>2026-12-21 纽约共同收盘　/　Z3.73-20　/　加密内部分配研究
<h1>HYPE 的基础权重最低，最终权重已超过 SOL</h1>仅改变 HYPE 份额后，减轻波动率惩罚的绝对改善很小，撤销前三个正贡献段后转负。保留现有策略。</header>
<section><h2>01　从月度系数到最终仓位</h2>''']
    def table(head,rows):
        def line(r,t):return '<tr>'+''.join(f'<{t}>{escape(str(x))}</{t}>' for x in r)+'</tr>'
        doc.append('<div><table>'+line(head.split(),'th')+''.join(line(r,'td') for r in rows)+'</table></div>')
    table('资产 21日收益 12月初波动 现60日波动 现下行均方根 月检系数 防守后占比 最终三币占比 账户目标 三币风险贡献',[[s[:-4],*[pct(y[i]) for y in [np.expm1(feature[21]),feature['vol'],feature['current'],feature['current_down'],v,q,b,w,rc(b)]]] for i,s in enumerate(ALT)])
    doc.append('<small>主成本。波动为日频，风险贡献取三币当前权重与最近60日样本协方差的方差贡献。月检系数再乘各币信号，经保护与趋势后得到最终权重。基础限幅与最终占比属于不同层次。目标是研究信号，未查询实仓或发单。</small></section><button class="on" onclick="switchCost(0)">主成本 · 10 基点</button> <button onclick="switchCost(1)">压力成本 · 30 基点</button><script>function switchCost(i){document.querySelectorAll("article").forEach((el,j)=>el.hidden=i!==j);document.querySelectorAll("button").forEach((el,j)=>el.className=i===j?"on":"")}</script>')
    for c in COST:
        doc.append('<article'+(' hidden' if c=='stress' else '')+'><section><h2>02　只调整 HYPE，保持 ETH 与 SOL 比例不变</h2><p>固定 75,000 USDT 执行，2025-09-05 起 319 个共同收盘收益，首日不额外调整。前三段按实际调整日期分组，相距不超过5个共同收盘合并，段内恢复原目标后重放。若正段不足三段，撤销全部正段。现金差为全期模拟净盈亏差。</p>')
        stats={k:v[c] for k,v in iso['results'].items()}
        ref=stats[REF]['fixed']
        table('方案 HYPE账户目标 三币内份额 调整日数 现金差U 入篮后回撤 入篮后Calmar 去最佳段U 去最多三段U',
            [[names[i],pct(u['target'][3]),pct(u['target'][3]/sum(u['target'][1:4])),u['active'],cash(t['pnl']-ref['pnl']),pct(t['phase']['post']['calendar_dd']),num(t['phase']['post']['calmar']),cash(diag.get('episode1')),cash(diag.get('episode3'))] for i,k in enumerate(NAMES) for t,u,diag in [(stats[k]['fixed'],weights[c][k],tests[k]['tests'][c] if i else {})]])
        doc.append('<p>H01 把月检倒波动倾斜向等权收回一半。H02/H04 将倾斜部分换成月度或滚动下行风险。H06 更新总波动。H03 仅为强势低基础权重币减免惩罚，H05 直接按绝对和相对强度倾斜。H07 仅在 HYPE 上涨、跑赢其余两币均值且低于等权时，向等权补一半缺口，分步执行。</p>')
        table('方案 ETH净差 SOL净差 HYPE净差 资金费差 交易费差 延迟净差 影子净差 复利终值差',[[names[i],*[cash(t['fixed']['post_amounts'][j]-ref['post_amounts'][j]) for j in (1,2,3,5,6)],*[cash(t[j]['pnl']-stats[REF][j]['pnl']) for j in ('delay','shadow')],pct(t['compound']['ending']/stats[REF]['compound']['ending']-1)] for i,k in enumerate(NAMES) if i for t in [stats[k]]])
        doc.append('<small>影子列为同窗 Z3.84 模拟。复利列为2021年起实际按变化权益模拟下单的终值相对差。已实现持仓可能与目标权重不同。</small></section><section><h2>03　完整历史与相邻设置</h2>')
        for title,r in [('首次三币通用试验',full),('仅改变 HYPE 的配对试验',iso)]:
            doc.append('<details><summary>'+title+' · 所有参数</summary>')
            table('版本 年化 逐日回撤 共同Calmar 夏普 Sortino 尾损 ≥10%回撤 水下期 平均名义 现金差U 成交费U 现金换手倍数 上涨捕获',[[k,pct(t['cagr']),pct(t['calendar_dd']),num(t['calmar']),num(t['sharpe']),num(t['sortino']),pct(t['cvar95']),t['dd10'],t['duration'],pct(t['gross']),cash(t['pnl']-ref['pnl']),round(t['fees']),num(t['turn']),pct(t['capture'])] for k,v in r['results'].items() for t in [v[c]['fixed']]])
            doc.append('</details>')
        doc.append('<p>下表仅列 HYPE 入篮后启用的隔离版。按原冻结危机与恢复段，截断后仅4段。金额与窗口归因的分组不同。半年首尾各2窗、年度各1窗。重叠样本不能相加。</p>')
        table('方案 126首尾 252首尾 最大正段 前三占比 有效正段 负对数差 等名义基准Calmar 调整DSR',[[names[i],*[' · '.join(str(q['short'][f'{h}-{side}']['wins']) for side in ['head','tail']) for h in [126,252]],pct(x0['top1']),pct(x0['top3']),num(x0['effective']),pct(x0['negative_sum']),num(q['post_match']['calmar']),pct(iso['dsr'][k][c]['adjusted'])] for i,k in enumerate(NAMES) if i for q in [iso['audits'][k][c]] for x0 in [q['post_concentration']]])
        doc.append('</section></article>')
    doc.append('<section><h2>04　研究边界</h2><p>2021-10-06 至 2026-12-21。原始日线为 UTC 20:00，修正只使用上一个纽约共同收盘时已经完成的资料。首期研究在无 HYPE 时用两币参考做泛化对照，三币阶段全体持仓才调整。官方资金配额、原风险预算、BTC、V7 和清仓指令保持不变。实际风险贡献会变化。每次调整至多三币内1个百分点，合计最多5点，保护及退出优先。08时加密限价模拟，V7沿用冻结日收益代理。固定本金的指数复合与现金盈亏分开。</p>')
    table('搜索族 全期8块PBO 入篮后8块PBO 合并历史8块PBO',[[title,*[pct(r['pbo'][j]['pbo']) for j in ('full8','hype8','history8')]] for title,r in [('第一轮22档',full),('第二轮27档',iso)]])
    doc.append('<p>与正式版的部分窗口相同，平局不算胜。共同试验族只能还原至12月10日，仍不完整。滚动选档使用扩展训练和下一段复算，既有数据均为已见历史，不能视为独立前瞻。</p></section></html>')
    output=ROOT.parent/'backtest_catalog'/'z3-hype-strength_20261222.html'
    atomic_write(output,'\n'.join(doc).encode())
    atomic_write(output.with_suffix('.binding.json'),canonical(dict(script=digest(Path(__file__)),report=digest(output),sources=sources,status='research_only')))
    print(output)
if __name__=='__main__':run()
