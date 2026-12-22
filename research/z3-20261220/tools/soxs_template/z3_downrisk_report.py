"""Render the verified Z3.H08–H14 studies as one offline report."""
from .z3_downrisk_pairs import *

def table(header,rows):
    h=''.join(f'<th>{s}</th>' for s in header.split())
    body=''.join('<tr>'+''.join(f'<td>{s}</td>' for s in row)+'</tr>' for row in rows)
    return f'<div><table><thead><tr>{h}</tr></thead><tbody>{body}</tbody></table></div>'

def run():
    sources={p.name:z.pool.shared.old.verified(p) for p in [OUT,check.OUT,AUX]}
    a,b,pairs=[read_json(p/'results.json') for p in [OUT,check.OUT,AUX]]
    for p,data in [(OUT,a),(check.OUT,b)]:
        assert digest(p/'target.json')==data['targets']
    assert digest(AUX/'paired.csv')==pairs['csv']
    dates,p=paths()
    f=signal(dates)[-1]
    v=p['main'][0][-1,1:4];w=v/v.sum();S=f['S']
    risk=w*(S@w)/(w@S@w)
    assets=table('币种 21日涨跌 全账户目标 三币内占比 60日下行风险贡献 下行等风险理论占比',
        [[n,*[f'{x:.2%}' for x in row]] for n,*row in zip(['ETH','SOL','HYPE'],np.expm1(f[21]),v,w,risk,f['erc'])])
    doc="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Z3 研究｜强势币值得多配吗</title>
<style>body{margin:auto;padding:3vw;max-width:1080px;color:#18364c;background:#f5f6f2;font:16px/1.65 system-ui,sans-serif}h1{font-size:clamp(25px,4vw,40px);margin:6px 0}h2{margin:32px 0 12px}b,small,summary{color:#086459}summary{cursor:pointer}div{overflow:auto;margin-bottom:16px}table{background:white;width:100%;border-spacing:0;font-size:14px;white-space:nowrap;font-variant-numeric:tabular-nums}th,td{padding:9px;text-align:right;border-bottom:1px solid #e4e6e6}th{color:white;background:#154456}td:first-child,th:first-child{text-align:left}tr:hover{background:#ddf6f0}nav{position:sticky;top:0;background:#f5f6f2;padding:12px 0}button{font:inherit;background:#fff;border:1px solid #176660;color:#176660;padding:6px 14px;cursor:pointer}button[aria-pressed=true]{background:#176660;color:white}aside{background:#e1efe9;padding:15px}details{margin-top:14px}</style>
<small>策略研究　/　Z3.73-20　/　H08 – H14　/　2026.12.23</small>
<h1>强势币值得多配吗？</h1>
<aside><b>保留正式配额。</b> HYPE 在最近 21 日跌幅最小，三币中名义权重居第二，下行风险贡献接近三分之一。单独给它追加预算的历史优势集中在少数行情。两轮共 50 项配置，均无晋级依据。</aside>
<h2>01　最新已完成共同收盘</h2>"""+assets+f"""<p>纽约 {dates[-1]}。日级特征截至 {f['cut']} 20:00 UTC。主成本模型目标，独立于实际账户。以最近 60 日日对数收益负部的二阶矩阵 S 估计，贡献份额为 wᵢ(Sw)ᵢ / (wᵀSw)。理论等风险列未叠加交易约束。当前预算倍数 {budgets('main',dates)[-1]:.3f}，低于追加要求，三币也都没有 21 日绝对涨幅。</p>
<nav><button aria-pressed="true" onclick="swap(0)">主成本 10 bp</button><button aria-pressed="false" onclick="swap(1)">压力成本 30 bp</button></nav>"""
    for c in COST:
        rows=[];more=[];audit=[];scenarios=[]
        for data in (a,b):
            base=data['results'][REF][c]
            for k in ([REF] if data is a else [])+list(data['audits']):
                x=data['results'][k][c];r=x['fixed'];post=x['postonly']['post']
                n=k.split('-p')[0].replace('Z3.','').split('@')[0]
                rows.append([n,f"{r['cagr']:.2%}",f"{r['calendar_dd']:.3%}",f"{r['calmar']:.3f}",f"{r['pnl']-base['fixed']['pnl']:+.2f}",f"{post['pnl']-base['postonly']['post']['pnl']:+.2f}",f"{post['calendar_dd']:.3%}"])
                more.append([n,f"{r['sharpe']:.3f}",f"{r['sortino']:.3f}",r['dd10'],r['duration'],f"{r['cvar95']:.2%}",f"{r['gross']:.2%}",f"{r['fees']:,.0f}",f"{r['capture']:.2%}"])
                if k==REF:continue
                item=data['audits'][k][c];conc=item['concentration']
                wins=lambda t:' · '.join(str(t[q]['wins'])+'/'+str(t[q]['count']) for q in sorted(t))
                fmt=lambda u,d:format(conc[u],d) if conc[u]!=None else '—'
                audit.append([n,wins(item['windows']),fmt('top1','.1%'),fmt('top3','.1%'),fmt('effective','.1f'),conc['negative'],f"{x['fixed']['calmar']-item['matched']['calmar']:+.3f}",f"{item['walk']['calmar']-base['fixed']['phase']['test']['calmar']:+.3f}"])
                scenarios.append([n,*[f"{x[tag]['calmar']-base[tag]['calmar']:+.3f}" for tag in ('small','large','compound','shadow','delay')]])
        doc+='<section'+(' hidden' if c=='stress' else '')+'>'
        doc+='<h2>02　同一天、同额度，押谁更好？</h2><p>表内为现金净差 USDT。入篮后从正式库存启动，差异日相隔不超过五个共同收盘合并为一段。按双成本平均正贡献排序，逐段换回对照并重算后续成交，最多撤三段。按目标名义配对，实际成交敞口可有差异。</p>'
        paired=[]
        for k,x in pairs['results'].items():
            t=x[c];label=lambda u:u.split('-p')[0][3:]
            paired.append([label(k)+' / '+label(x['control']),t['n'],len(x['groups']),*[f'{t[u]:+.2f}' for u in ('fixed_diff','cash_diff','pair1','pair3')]])
        doc+=table('方案/对照 入篮后差异日 段数 全期差 入篮后差 撤最佳 撤最多三段',paired)
        doc+='<p>H14 只拿 H10 原会分给 HYPE 的新增部分，与同日等额分给 ETH 和 SOL 比较。放宽额度的最大贡献段始于 2026-06-09，至 06-29 前，双成本平均约 +200 U。分组按信号间隔划分，包含成交后续影响。</p>'
        doc+='<h2>03　完整组合与正式版对比</h2><p>2021-10-06 至 2026-12-22，共 1,308 个共同收盘收益。另从 2025-09-05 起才启用候选，共 326 个收益。固定 75,000 USDT 执行规模，年化按收益指数复合计算，现金差按日累计。回撤按逐日权益，Calmar 按共同收盘计算。各列都以相同成本的正式版为参照。</p>'
        doc+=table('中心版本 年化 最大回撤 Calmar 全期差U 入篮后差U 入篮后回撤',rows)
        doc+='<details><summary>风险与成本</summary>'+table('版本 Sharpe Sortino 10%回撤次数 持续期 CVaR95 平均敞口 费用U 上涨捕获',more)+'</details>'
        doc+='<h2>04　抗过拟合检验</h2><p>按 126 日正排、倒排及 252 日正排、倒排给出非重叠窗口胜数。前一及前三占比用冻结事件组的正贡献计算，与上表另做的逐段替换检验分开。敞口匹配与滚动选型列为 Calmar 差值。</p>'
        doc+=table('版本 窗口胜数 前一 前三 有效正事件 负事件 匹配差 滚动差',audit)
        doc+='<details><summary>执行、规模与复利敏感性 · 相对正式版 Calmar 差值</summary>'+table('版本 5万 10万 复利 影子挂法 延迟一轮',scenarios)+'</details></section>'
    doc+="""<h2>05　如何解释结果</h2>
<p>H08 将原三币权重向下行等风险靠拢一半，diag 忽略币间联动。H09 用趋势分配风险。H11 给唯一上涨币小幅倾斜。H12 保留原趋势，用下行风险替代原倒波动系数，H13 只替换相关性部分。仓内调整分步进行。</p>
<p>H10 要求 21 日上涨且跑赢同伴。只在预算倍数至少为 1 时追加，不挤占旧仓。中央配置最多追加账户的 5%，首步每币 0.5 个百分点，确认后每步 1 个百分点。保留总名义上限及压力保护。wide 放开原 1.2 倍预算限制，pro 将同额资金按原比例分配。H14 的 peer 为两币对照。</p>
<p>两轮试验族各自的八分块 PBO 在全期为 40% 和 70%，入篮后为 71.43% 和 61.43%。历史合并族存在截尾和试验覆盖不足，PBO 和 DSR 均未获完整认证。入篮后只有两个完整 126 日窗口和一个 252 日窗口，无独立前瞻。后续须积累新的强势与反转事件再评估。</p>
<aside>本报告只复盘已见历史。沿用原资金和风险预算路径，纽约共同收盘决策，北京时间 08:00 模拟挂单。分钟行情仅判定加密成交，V7 采用冻结日收益代理。未接入实盘委托，不改变 Z3.73-20 或 Z3.84。</aside>
<script>function swap(i){document.querySelectorAll('section').forEach((v,j)=>v.hidden=i!==j);document.querySelectorAll('button').forEach((v,j)=>v.setAttribute('aria-pressed',i===j))}</script></html>"""
    out=ROOT.parent/'backtest_catalog'/(OUT.name+'.html')
    atomic_write(out,doc.encode())
    atomic_write(out.with_suffix('.binding.json'),canonical(dict(sources=sources,html=digest(out),renderer=digest(Path(__file__)))))
    print(out)

if __name__=='__main__':run()
