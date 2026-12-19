from .z3_budget_overlap import *
from .z3_overlap_attribution import OUT
from html import escape
from tools.data_center.storage import atomic_write
import json

def build():
    z.pool.shared.old.verified(RUN)
    r=read_json(RUN/'results.json')
    l=read_json(RUN/'ledger.json')
    dates=l['dates']
    keys=[*CTRL,*CENTERS]
    z.pool.shared.old.verified(OUT)
    attr=read_json(OUT/'results.json')['results']
    labels=dict(zip(keys,['Z2','无空头','Z3.66','Z3.69','Z3.70','Z3.71','Z3.72']))
    show=lambda a: '—' if a is None else f'{a:.2%}'
    doc=['''<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Z3 · 重复防守与上涨机会成本</title><style>
body{margin:3% auto;padding:0 20px;max-width:1190px;color:#153345;background:#f6f8fa;font:16px/1.65 system-ui}
header{background:#13334a;color:white;padding:22px 30px;border-radius:14px}h1{font-size:28px}h2,summary{color:#006558}section{padding:8px 18px;background:white;border-radius:12px;margin:12px 0}
div{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px}th,td{border-bottom:1px solid #dae4eb;text-align:right;padding:7px;white-space:nowrap}th,button{background:#d7eeed}tr:hover{background:#fef4d8}td:first-child,th:first-child{text-align:left}summary,button{cursor:pointer;font-weight:bold}button{border:0;border-radius:10px;padding:10px 22px;margin:18px 6px}button[aria-pressed=true]{background:#006558;color:white}summary{padding:10px}small{color:#536879}svg{width:100%;min-width:700px}details{margin:12px 0}</style>
<header>量化研究　/　Z3.62.2　/　2021-10-06 至 2026-12-10<h1>双层减仓造成多少损失？</h1>
Z3.71 协调重复减仓后收益略增。Z3.69 放松趋势要求后回撤回升。四个方向均未通过抗过拟合验收，保留原双轨。</header>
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
        for j,(k,color) in enumerate(zip(keys,['#6c7780','#2656b7','#00876e','#cc7020','#904684','#bd4252','#31717d'])):
            v=np.array(paths[k]['nav']);dd=1-v/np.maximum.accumulate(v)
            points=' '.join(f'{50+i*1010/(len(dd)-1):.1f},{35+550*b:.2f}' for i,b in enumerate(dd))
            doc.append(f'<text fill="{color}" x="{60+j*145}" y="20">{labels[k]}</text><polyline fill="none" stroke="{color}" stroke-width="1.3" points="{points}"/>')
        for i,day in enumerate(dates):
            if i and day[:4]!=dates[i-1][:4]:doc.append(f'<text x="{50+i*1010/1300}" y="235">{day[:4]}</text>')
        doc.append('</svg></div>')
        detail('十三档及对照的完整结果')
        table('策略 年化 累计 终值U 逐日回撤 Calmar 全程换手倍数 成交费U 资金费净额U',
          [[k,show(v['cagr']),show(v['total']),f"{v['ending']:,.0f}",show(v['calendar_dd']),f"{v['calmar']:.3f}",f"{v['turn']:.2f}",f"{v['fees']:,.0f}",f"{v['funding']:,.0f}"] for k,v in norm.items()])
        doc.append('</details></section>')
        section('归因　上行少赚与下行少亏')
        doc.append('<p>各行是所列方案减对照，按可用币等权对数收益方向拆分。数值为全期累计对数百分点，不是年化。正值表示组合获益。双层指决策日底层保护留存与51已生效预算同步低于1。71按信号日的期望预算协调，仓位下一轮生效。分组可重叠，不跨行相加。</p>')
        labels[CROSS]='71叠加66'
        def splitrows(rows):
            table('策略 对照 条件 期数 篮子涨 篮子跌 合计 其中交易费 其中资金费',
              [[labels[a['k']],labels[a['ctrl']],a['name'],a['n'],*[f'{v*100:+.3f}' for v in [a['up'],a['down'],a['net'],a['parts'][3],a['parts'][2]]]] for a in rows])
        splitrows([a for a in attr[c] if a['name']=='全部' or a['k'] in (SIX,CENTERS[0]) and a['name']=='趋势折减' or a['k'] in (CENTERS[2],CROSS) and a['name'] in ['双层收缩','71预算提高']])
        detail('按底层保护、预算状态及后续五个共同收盘拆分')
        splitrows(attr[c])
        doc.append('</details></section>')
        del labels[CROSS]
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
        def windows(k,ctrl):
            return [gate.windows(dates[126:],np.array(paths[k]['nav'][126:]),np.array(paths[ctrl]['nav'][126:]),w,tail) for w in [126,252] for tail in [False,True]]
        for ctrl in CTRL:
            doc.append('<p>相对'+labels[ctrl]+'，单元格为 Calmar 胜数 / 完整窗口数，括号内为收益不降且回撤减小的窗口数。</p>')
            table('策略 126首 126尾 252首 252尾',[[labels[k],*[f"{a['wins']}/{a['count']} ({sum(row['joint'] for row in a['rows'])})" for a in windows(k,ctrl)]] for k in keys if k!=ctrl])
        doc.append('<small>先排除126个收益，126和252两种切法余段分别为40和166个收益。首尾有重叠，分开判断。</small>')
        table('策略 延迟Calmar 原生短窗累计 等敞口无空头Calmar 固定后段Calmar 滚动选择Calmar 修正DSR',[[labels[k],f"{t[k]['delay']['calmar']:.2f}",show(t[k]['native']['total']),f"{r['audits'][k][OFF]['comparisons'][c]['matched']['calmar']:.2f}" if k in CENTERS else '—',f"{r['walk'][k if k in CENTERS else CENTERS[0]][c][k]['calmar']:.2f}",f"{r['walk'][k][c]['selected']['calmar']:.2f}" if k in CENTERS else '—',show(r['dsr'][k][c]['adjusted']) if k in CENTERS else '—'] for k in keys])
        doc.append('<p>原生七合约为 2026-07-29 至 12-10。排除预热后以 504 个收益起训，扩展训练，每 126 个收益按双成本较低 Calmar 重选同组配置，隔一日拼接。已见历史，不能替代独立前瞻。</p>')
        detail('各项门槛及贡献集中度')
        for ctrl in CTRL:
            doc.append('<b>相对'+labels[ctrl]+'</b>')
            table('策略 最大段 前三段 有效正段 正段 负段 负贡献对数和 撤销后最低Calmar',[ [labels[k],show(q['top1']),show(q['top3']),round(q['effective'] or 0,2),q['positive'],q['negative'],show(q['negative_sum']),round(min((j['calmar'] for j in a['omit'].values()),default=0),3) if a['omit'] else '—'] for k in CENTERS for a in [r['audits'][k][ctrl]['comparisons'][c]] for q in [a['concentration']]])
            table('策略 全期 等敞口 延迟 邻档 时序 集中度 撤最佳 126 252 综合约束',[[labels[k],*[r['audits'][k][ctrl]['decision']['gates'][q] for q in ['full','matched','delay','neighbors','walk_forward','concentration','omit_best','126','252','original_limits']]] for k in CENTERS])
        doc.append('</details></section></article>')
    doc.append('<section><h2>04　方法与结论</h2><p>原风险预算依据21与252日下行波动，区间0.4至1.6倍，每日调整至多5点。纽约共同收盘只看已知数据，预算下一轮生效，北京08:00被动报价。分钟仅用于成交。未修改正式策略。</p>')
    doc.append('<p>69 保留66趋势折减的25%、50%、75%。70 在66上按5、10、15期篮子强度将回补上限从5点提高到最多10点。71 在无空头版上，底层保护留存与期望预算均低于1时，把相乘后的目标向两者较小值靠拢25%、50%、75%，另在66上固定50%交叉诊断。72 用42、63、84期底层收益的对数增长边际代理 r/(1+r) 抑制低效率放大。中心均取中档，邻档不重选。</p>')
    table('试验族 PBO 中位平局数',[[name,show(v['pbo']),sum(j['rank_fraction']==.5 for j in v['splits'])] for name,v in zip(['49组6块','49组8块','新增13组8块'],[r['pbo'][j] for j in ['6','8','local']])])
    doc.append('<p>已知试验族 PBO 超过 20% 门槛，更早搜索记录不完整。高 DSR 不能消除该风险。无空头版仍为对照，保留66作防守对照。71只抵消明确的保护层重叠，未撤销策略自身择时或分档限仓。暂不继续寻找最佳抵消比例。</p></section></html>')
    root=RUN.parent.parent/'backtest_catalog'
    root.mkdir(exist_ok=True)
    file=root/(RUN.name+'.html')
    atomic_write(file,('\n'.join(doc)).encode('utf8'))
    binding=dict(report=file.name,report_sha256=digest(file),source=RUN.name,results_sha256=digest(RUN/'results.json'),protocol_sha256=digest(RUN/'protocol.json'),generator=digest(Path(__file__)),attribution=digest(OUT/'results.json'),paired=checks,decision='research_only')
    atomic_write(file.with_suffix('.binding.json'),json.dumps(binding,indent=2).encode())
    print(file)
if __name__=='__main__':build()
