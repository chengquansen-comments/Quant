from .z3_marginal_attribution import *
from .z3_marginal_offsets import CHECK
from html import escape
from tools.data_center.storage import atomic_write
import json

def build():
    z.pool.shared.old.verified(RUN)
    r=read_json(RUN/'results.json')
    l=read_json(RUN/'ledger.json')
    dates=l['dates']
    z.pool.shared.old.verified(CHECK)
    rates=read_json(CHECK/'ledger.json')['offsets']
    keys=[*CTRL,ZERO,*CENTERS]
    z.pool.shared.old.verified(OUT)
    margin=read_json(OUT/'results.json')['results']
    labels=dict(zip(keys,['正式Z2','无空头','Z3.66','73·0%','73·20%','73·40%','Z3.74','Z3.75','Z3.76']))
    show=lambda a: '—' if a is None else f'{a:.2%}'
    doc=['''<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Z3 · 额外预算的边际收益</title><style>
body{margin:3% auto;padding:0 20px;max-width:1190px;color:#153345;background:#f6f8fa;font:16px/1.65 system-ui}
header{background:#13334a;color:white;padding:22px 30px;border-radius:14px}h1{font-size:28px}h2,summary{color:#006558}section{padding:8px 18px;background:white;border-radius:12px;margin:12px 0}
div{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px}th,td{border-bottom:1px solid #dae4eb;text-align:right;padding:7px;white-space:nowrap}th,button{background:#d7eeed}tr:hover{background:#fef4d8}td:first-child,th:first-child{text-align:left}summary,button{cursor:pointer;font-weight:bold}button{border:0;border-radius:10px;padding:10px 22px;margin:18px 6px}button[aria-pressed=true]{background:#006558;color:white}summary{padding:10px}small{color:#536879}svg{width:100%;min-width:700px}details{margin:12px 0}</style>
<header>量化研究　/　Z3.62.2　/　2021-10-06 至 2026-12-10<h1>额外 0～60% 加密风险预算，哪一段贡献最大？</h1>
Z3.73 至 Z3.76　·　低档额外预算贡献更大，抬高上限的增益逐步收窄。保留正式 Z2 和无空头版双轨观察。</header>
<button aria-pressed="true" onclick="pick(0)">主成本 · 10 基点</button><button aria-pressed="false" onclick="pick(1)">压力成本 · 30 基点</button>
<script>function pick(i){document.querySelectorAll("article").forEach((v,j)=>v.hidden=i!==j);document.querySelectorAll("button").forEach((v,j)=>v.setAttribute("aria-pressed",i===j))}</script>''']
    def table(head,rows):
        def cells(row,t):return '<tr>'+''.join(f'<{t}>{escape(str(v))}</{t}>' for v in row)+'</tr>'
        doc.append('<div><table>'+cells(head.split(),'th')+''.join(cells(row,'td') for row in rows)+'</table></div>')
    def section(title):doc.append('<section><h2>'+title+'</h2>')
    def detail(title):doc.append('<details><summary>'+title+'</summary>')
    checks={}
    for c in ('main','stress'):
        doc.append('<article'+(' hidden' if c=='stress' else '')+'>')
        t=r['results'][c];paths=l['paths'][c];h=r['shocks'][c]
        norm={k:v['normal'] for k,v in t.items()}
        section('01　全期表现与回撤路径')
        table('策略 年化 逐日最大回撤 共同Calmar 夏普 Sortino ≥10%回撤段 最长水下期 尾部均损 平均名义 上涨捕获',
          [[labels[k],show(v['cagr']),show(v['calendar_dd']),*(f'{v[j]:.2f}' for j in ['calmar','sharpe','sortino']),v['dd10'],v['duration'],*[show(v[j]) for j in ('cvar95','gross','capture')]] for k in keys for v in [norm[k]]])
        doc.append('<p>共同收盘回撤曲线。长窗加密使用分钟成交模拟，V7 使用冻结日收益代理。起始 10 万 USDT 连续复利。成交费与换手只统计显式成交腿。</p><div><svg viewBox="0 0 1080 238">')
        for y in range(4):
            doc.append(f'<path d="M50 {35+55*y}h1010" stroke="#ddd"/><text x="0" y="{40+55*y}">{-10*y}%</text>')
        for j,(k,color) in enumerate(zip(keys,['#6c7780','#2656b7','#00876e','#cc7020','#904684','#ac4354','#3e758e','#97a52b','#7d463c'])):
            v=np.array(paths[k]['nav']);dd=1-v/np.maximum.accumulate(v)
            points=' '.join(f'{50+i*1010/(len(dd)-1):.1f},{35+550*b:.2f}' for i,b in enumerate(dd))
            doc.append(f'<text fill="{color}" x="{50+j*113}" y="20">{labels[k]}</text><polyline fill="none" stroke="{color}" stroke-width="1.3" points="{points}"/>')
        for i,day in enumerate(dates):
            if i and day[:4]!=dates[i-1][:4]:doc.append(f'<text x="{50+i*1010/1300}" y="235">{day[:4]}</text>')
        doc.append('</svg></div>')
        detail('十五档及对照的完整结果')
        table('策略 年化 累计 终值U 逐日回撤 Calmar 全程换手倍数 成交费U 资金费净额U',
          [[k,show(v['cagr']),show(v['total']),f"{v['ending']:,.0f}",show(v['calendar_dd']),f"{v['calmar']:.3f}",f"{v['turn']:.2f}",f"{v['fees']:,.0f}",f"{v['funding']:,.0f}"] for k,v in norm.items()])
        doc.append('</details></section>')
        section('Z3.73　相邻预算上限与边际收益')
        doc.append('<p>上限仅作用于原无空头版高于1倍的加密预算。0%仍保留底层仓、负预算、趋势配额、1.05倍基础系数和保证金保护，60%就是无空头原版。除预算外，资本、费率、信号及执行时钟一致。</p>')
        result=margin[c]
        def num(v):return '—' if v is None else f'{v:.2f}'
        table('上限 年化 比上档多 年化增量对应逐日回撤变化 逐日最大回撤 Calmar 期末净值U',
              [[f'{i}%',show(a['cagr']),f"{100*(a['cagr']-b['cagr']):+.2f}点" if i else '—',f"{100*(a['calendar_dd']-b['calendar_dd']):+.2f}点" if i else '—',show(a['calendar_dd']),num(a['calmar']),f"{a['ending']:,.0f}"] for i in range(0,61,10) for a,b in [(norm[cap(i)],norm[cap(max(0,i-10))])]])
        doc.append('<p>生效指原版预算超过较低上限。对两套独立复利、含成交成本的账本，取相同区间的对数净收益差。胜率只计非零差，盈亏比是平均正差除以平均负差绝对值。均值含零差。区间为相邻纽约共同收盘，连续段按条件连续满足合并。段数不等于独立样本数。</p>')
        def metrics(items):
            rows=[]
            for name,group in items:
                a=group['day'];e=group['episode']
                rows.append([name,a['n'],a['flat'],show(a['win']),num(a['odds']),num(a['mean']*1e4 if a['n'] else None),num(a['net']*100),e['n'],show(e['win']),num(e['odds']),num(e['exclude_best']*100 if e['n'] else None)])
            table('分组 区间 零差 胜率 盈亏比 均值bp 对数点 连续段 段胜率 段盈亏比 去最佳段对数点',rows)
        metrics([(f'{lo}～{hi}%',result[f'{lo}-{hi}']['groups']['生效']) for lo,hi in PAIRS[:4]])
        doc.append('<p>全路径包括预算回落后未完成换仓、账户规模和取整差。下表按原先合并的13段危机与恢复期撤销双成本最大正贡献段，按原时钟从头重放，列最差相对终值。等敞口为低档净收益恒定缩放并计再平衡成本。</p>')
        table('分档 全路径终值增量 残余对数点 最大段占比 有效正段 撤销后终值增量 高档Calmar 等敞口低档Calmar',
          [[f'{lo}～{hi}%',show(a['relative']),num(a['groups']['残余']['day']['net']*100),show(a['concentration']['top1']),num(a['concentration']['effective']),show(min([v['relative'] for v in a['omit'].values()],default=None)),num(norm[cap(hi)]['calmar']),num(a['matched']['matched']['calmar'])] for lo,hi in PAIRS[:4] for a in [result[f'{lo}-{hi}']]])
        doc.append('<p>市场状态取预算决定收盘已知的可用币等权对数收益方向，中期63期、短期21期。分组收益含执行滞后，稀疏分组仅作观察。年份分组含全部区间，其余分组仅列生效期。</p>')
        for lo,hi in PAIRS:
            name=f'{lo}-{hi}'
            doc.append('<details'+(' open' if hi-lo>=20 else '')+'><summary>'+name+'% ｜ 行情、篮子与分年明细</summary>')
            metrics(result[name]['groups'].items())
            doc.append('</details>')
        doc.append('</section>')
        section('02　固定同一批高预算突跌日')
        sample=h['1.3/-1']
        doc.append(f"<p>无空头预算至少 1.3 倍，按可用币等权平均对数收益最差 5% 筛选，命中 {len(sample['days'])} 个区间。间隔不超过五个共同收盘合并，只累加命中区间。分组用于归因，未参与交易决策。上涨列独立选取同预算最好 5%。</p>")
        table('策略 突跌均值 最差 低至1.2 高至1.4 无HYPE段 有HYPE段 上涨均值 胜无空头组数',
          [[labels[k],show(a['mean']),show(a['worst']),*[show(h[q]['stats'][k]['mean']) for q in ['1.2/-1','1.4/-1']],*map(show,a['split']),show(h['1.3/1']['stats'][k]['mean']),f"{a['wins']}/{len(a['groups'])}" if k!=OFF else '—'] for k in keys for a in [sample['stats'][k]]])
        doc.append('<p>上轮发现的四个已知区间，单列复核，未要求全落入上述样本。</p>')
        table('截止日 '+' '.join(labels.values()),[[day,*[show(b[k]) for k in keys]] for day,b in h['known'].items()])
        detail('逐次突跌与等敞口对照')
        ids=np.array([dates.index(day)-1 for day in sample['days']])
        def returns(v):return np.diff(v)/np.array(v[:-1])
        table('截止日 '+' '.join(labels.values()),[[dates[i+1],*[show(returns(paths[k]['nav'])[i]) for k in keys]] for i in ids])
        checks[c]={}
        for k in CENTERS:
            a=r['audits'][k][OFF]['comparisons'][c]
            ref=g.p.dyn.prior.scale(np.array(paths[OFF]['nav']),np.array(paths[OFF]['gross']),x.Z1.FEES[c],a['scale'])[0]
            assert abs(p.engine.nav_stats(ref,dates)['calmar']-a['matched']['calmar'])<1e-8
            gain=returns(paths[k]['nav'])[ids]-returns(ref)[ids]
            groups=np.split(np.arange(len(ids)),np.where(np.diff(ids)>5)[0]+1)
            sums=np.array([gain[u].sum() for u in groups]);count=np.array(list(map(len,groups)))
            draw=np.random.default_rng(36668).integers(0,len(groups),(10000,len(groups)))
            ci=np.quantile(sums[draw].sum(1)/count[draw].sum(1),[.025,.975])
            checks[c][k]=[float(returns(ref)[ids].mean()),float(gain.mean()),*ci.tolist()]
            print(c,k,checks[c][k])
        table('策略 等敞口无空头均值 相对改善 重抽下界 重抽上界',[[labels[k],*map(show,b)] for k,b in checks[c].items()])
        doc.append('<p>事后补充诊断。原无空头净收益按全期平均名义比例恒定缩放并计再平衡费用。对突跌组配对有放回重抽一万次，列均值差的 2.5% 和 97.5% 分位。未校正多重比较，不作为晋升依据。</p></details></section>')
        section('03　非重叠窗口和抗过拟合')
        doc.append('<p>上限改变后的切分敏感性。每隔一个完整窗口取样，移动首次起点。下表只列具有至少4个完整窗口的切法，达标比例指其中 Calmar 胜正式 Z2 的窗口占比达到60%的切法比例。各切法互相重叠，仅为事后诊断。</p>')
        def validrates(i,width):
            a=np.asarray(rates[c][f'{BASE}-{i}-{width}'])
            return a[:min(len(a),len(dates)-126-4*width)]
        table('额外上限 126达标切法 126最低胜率 252达标切法 252最低胜率',[[f'{i}%',*[v for width in (126,252) for a in [validrates(i,width)] for v in [f'{sum(a>=.6)}/{len(a)}',show(a.min())]]] for i in range(0,61,10)])
        def windows(k,ctrl):
            return [gate.windows(dates[126:],np.array(paths[k]['nav'][126:]),np.array(paths[ctrl]['nav'][126:]),w,tail) for w in [126,252] for tail in [False,True]]
        for ctrl in CTRL:
            doc.append('<p>相对'+labels[ctrl]+'，单元格为 Calmar 胜数 / 完整窗口数，括号内为收益不降且回撤减小的窗口数。</p>')
            table('策略 126首 126尾 252首 252尾',[[labels[k],*[f"{a['wins']}/{a['count']} ({sum(row['joint'] for row in a['rows'])})" for a in windows(k,ctrl)]] for k in keys if k!=ctrl])
        doc.append('<small>先排除126个收益，126和252两种切法余段分别为40和166个收益。首尾有重叠，分开判断。</small>')
        table('策略 延迟Calmar 原生短窗累计 等敞口无空头Calmar 固定后段Calmar 滚动选择Calmar 修正DSR',[[labels[k],f"{t[k]['delay']['calmar']:.2f}",show(t[k]['native']['total']),f"{r['audits'][k][OFF]['comparisons'][c]['matched']['calmar']:.2f}" if k in CENTERS else '—',f"{p.engine.nav_stats(paths[k]['nav'][631:],dates[631:])['calmar']:.2f}",f"{r['walk'][k][c]['selected']['calmar']:.2f}" if k in CENTERS else '—',show(r['dsr'][k][c]['adjusted']) if k in CENTERS else '—'] for k in keys])
        doc.append('<p>原生七合约为 2026-07-29 至 12-10。排除预热后以 504 个收益起训，扩展训练，每 126 个收益按双成本较低 Calmar 重选同组配置，隔一日拼接。已见历史，不能替代独立前瞻。</p>')
        detail('各项门槛及贡献集中度')
        for ctrl in CTRL:
            doc.append('<b>相对'+labels[ctrl]+'</b>')
            table('策略 最大段 前三段 有效正段 正段 负段 负贡献对数和 撤销后最低Calmar',[ [labels[k],show(q['top1']),show(q['top3']),num(q['effective']),q['positive'],q['negative'],show(q['negative_sum']),num(min((j['calmar'] for j in a['omit'].values()),default=None))] for k in CENTERS for a in [r['audits'][k][ctrl]['comparisons'][c]] for q in [a['concentration']]])
            table('策略 全期 等敞口 延迟 邻档 时序 集中度 撤最佳 126 252 综合约束',[[labels[k],*[r['audits'][k][ctrl]['decision']['gates'][q] for q in ['full','matched','delay','neighbors','walk_forward','concentration','omit_best','126','252','original_limits']]] for k in CENTERS])
        doc.append('</details></section></article>')
    doc.append('<section><h2>04　方法与结论</h2><p>原风险预算依据 21 与 252 日下行波动，区间 0.4 至 1.6 倍，每日调整至多 5 点。73截顶已递推的正预算。74至76只调整原正增量目标，再执行每日5点限制。只用纽约共同日收盘已知信息，预算下一轮生效，北京 08:00 模拟被动执行。未改变正式策略。</p>')
    doc.append('<p>74至76在同一行情下观察当时已结算的60%与0%净对数收益差。仅统计原预算高于1且差异非零的区间。有盈有亏后，74用均值除均方根，75用胜率减盈亏平衡胜率，76用均值除下行均方根再减样本数平方根倒数。仅负值经双曲正切折减，按 n/(n+63) 缩减调整幅度，邻档42和84。统一日级决策，禁止用当期未结算收益。控制组额外延迟仅延迟交易，影子标签继续按原时钟。</p>')
    table('试验族 PBO 中位平局数',[[name,show(v['pbo']),sum(j['rank_fraction']==.5 for j in v['splits'])] for name,v in zip(['64组6块','64组8块','新增15组8块'],[r['pbo'][j] for j in ['6','8','local']])])
    doc.append('<p>现有试验族 PBO 高于 20%，早期搜索不完整，DSR 仅供诊断。所有行情均为已见历史，无独立前瞻。0%只是归因端点，20%与40%按相邻10点扰动检验。正式版本不变。</p></section></html>')
    root=RUN.parent.parent/'backtest_catalog'
    root.mkdir(exist_ok=True)
    file=root/(RUN.name+'.html')
    atomic_write(file,('\n'.join(doc)).encode('utf8'))
    binding=dict(report=file.name,report_sha256=digest(file),source=RUN.name,results_sha256=digest(RUN/'results.json'),protocol_sha256=digest(RUN/'protocol.json'),offsets=digest(CHECK/'results.json'),attribution=digest(OUT/"results.json"),generator=digest(Path(__file__)),paired=checks,decision='research_only')
    atomic_write(file.with_suffix('.binding.json'),json.dumps(binding,indent=2).encode())
    print(file)
if __name__=='__main__':build()
