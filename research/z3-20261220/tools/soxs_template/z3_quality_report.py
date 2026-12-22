"""Generate the interactive research file from frozen local evidence."""
from .z3_quality_pairs_r2 import *
from . import z3_expansion as check
from .z3_downrisk_report import table

def run():
    sources={p.name:z.pool.shared.old.verified(p) for p in [OUT,check.OUT,AUX]}
    a,b,pairs=[read_json(p/'results.json') for p in [OUT,check.OUT,AUX]]
    for p,data in [(OUT,a),(check.OUT,b)]:
        assert digest(p/'target.json')==data['targets']
    assert a['results'][REF]==b['results'][REF]
    doc="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Z3 研究｜趋势质量与波动扩张</title>
<style>body{margin:auto;padding:3vw;max-width:1080px;color:#18364c;background:#f5f6f2;font:16px/1.65 system-ui,sans-serif}h1{font-size:clamp(25px,4vw,40px);margin:6px 0}h2{margin:32px 0 12px}b,small,summary{color:#086459}summary{cursor:pointer}div{overflow:auto;margin-bottom:16px}table{background:white;width:100%;border-spacing:0;font-size:14px;white-space:nowrap;font-variant-numeric:tabular-nums}th,td{padding:9px;text-align:right;border-bottom:1px solid #e4e6e6}th{color:white;background:#154456}td:first-child,th:first-child{text-align:left}tr:hover{background:#ddf6f0}nav{position:sticky;top:0;background:#f5f6f2;padding:12px 0}button{font:inherit;background:#fff;border:1px solid #176660;color:#176660;padding:6px 14px;cursor:pointer}button[aria-pressed=true]{background:#176660;color:white}aside{background:#e1efe9;padding:15px}details{margin-top:14px}</style>
<small>策略研究　/　Z3.73-20　/　H15 – H24　/　2026.12.23</small>
<h1>趋势走得更稳，值得多配吗？</h1>
<aside><b>保留 Z3.73-20 和 Z3.84 影子挂法。</b> 两轮 50 个配置中，只有 H15 的 14 日邻档在两种成本下全期 Calmar 都略好。主成本从 9.213 升至 9.218，压力成本从 8.073 升至 8.076，两档年化均下降，中心配置未复现。没有通过验收的候选。</aside>
<p>这轮研究把选币和减总仓分开。H15 看涨幅，H16 看上涨路径的效率和利润保留。H17 在从高位回落时减仓，H18 叠加 H16，H19 每天减同样的总额、按原权重分摊。H20 只按负动量减仓。</p>
<nav><button aria-pressed="true" onclick="swap(0)">主成本 10 bp</button><button aria-pressed="false" onclick="swap(1)">压力成本 30 bp</button></nav>"""
    for c in COST:
        rows=[];more=[];audit=[];scenarios=[]
        for data in (a,b):
            base=data['results'][REF][c]
            for k in ([REF] if data is a else [])+list(data['audits']):
                x=data['results'][k][c];r=x['fixed'];post=x['postonly']['post']
                n=k.split('-p')[0].replace('Z3.','').split('@')[0]
                rows.append([n,f"{r['cagr']:.2%}",f"{r['calendar_dd']:.3%}",f"{r['calmar']:.3f}",f"{r['pnl']-base['fixed']['pnl']:+.2f}",f"{post['pnl']-base['postonly']['post']['pnl']:+.2f}",f"{post['calendar_dd']:.3%}"])
                more.append([n,f"{r['sharpe']:.3f}",f"{r['sortino']:.3f}",r['dd10'],r['duration'],f"{r['cvar95']:.2%}",f"{r['gross']:.2%}",f"{r['turn']:.2f}",f"{r['fees']:,.0f}",f"{r['capture']:.2%}"])
                if k==REF:continue
                item=data['audits'][k][c];conc=item['concentration']
                wins=lambda t:' · '.join(str(t[q]['wins'])+'/'+str(t[q]['count']) for q in sorted(t))
                fmt=lambda u,d:format(conc[u],d) if conc[u]!=None else '—'
                audit.append([n,wins(item['windows']),fmt('top1','.1%'),fmt('top3','.1%'),fmt('effective','.1f'),conc['negative'],f"{x['fixed']['calmar']-item['matched']['calmar']:+.3f}",f"{item['walk']['calmar']-base['fixed']['phase']['test']['calmar']:+.3f}"])
                scenarios.append([n,*[f"{x[tag]['calmar']-base[tag]['calmar']:+.3f}" for tag in ('small','large','compound','shadow','delay')]])
        doc+='<section'+(' hidden' if c=='stress' else '')+'>'
        doc+='<h2>01　减仓省下多少，又错过多少？</h2><p>以正式组合在每个共同收盘区间的净收益正负分组，左两列相加等于全期现金差。右侧为 HYPE 入篮后才启用时的各腿交易损益差，资金费与手续费另列。单位为 USDT。</p>'
        parts=[]
        for k in a['audits']:
            full,post=[pairs['attribution'][t][k+'/'+c] for t in ('fixed','postonly')]
            parts.append([k[3:6],*[f'{x:+,.1f}' for x in (full['up'],full['down'],*post['parts'][1:4],*post['parts'][5:])]])
        doc+=table('版本 正收益期 非正期 ETH SOL HYPE 资金费 手续费',parts)
        diag=pairs['attribution']['postonly'][key('17')+'/'+c]['hype']
        doc+=f"<p>H17 的 HYPE 腿，在决策可见的 21 日下跌且高波动状态后贡献差为 {diag['highDown']:+.1f} U，低波动下跌状态后为 {diag['lowDown']:+.1f} U。含未平库存及未成交影响。高波动以窗口日收益均方根大于 60 日标准差定义。主成本三币均有仓且 HYPE 高波动下跌只有 31 天，按间隔五个共同收盘合并仅三段。</p>"
        doc+='<h2>02　区分选币与仓位变化</h2><p>冻结 13 段，按两档成本的平均现金差选最大正段，切换回对照并重放其后库存与成交。H17 对 H20 同时改变了总敞口，其余三对逐日目标总额相同。撤三段时最多只撤正贡献段。</p>'
        blocks=[]
        for k,v in pairs['results']['fixed'].items():
            other=pairs['results']['postonly'][k]
            blocks.append(['H'+k.replace('/',' / H'),*[f'{q[c][t]:+.2f}' for q in [v,other] for t in ['diff','ex1','ex3']]])
        doc+=table('候选/对照 全期差U 撤最佳 撤三段 入篮后差U 撤最佳 撤三段',blocks)
        doc+='<p>根据首轮归因，第二轮检验波动放大时才加强防守。H21 使用峰值回落，H22 使用负动量，H23 按原配比减去与 H22 相同的总额，H24 反过来只在低波动时防守。这些均是已见历史上的后续试验。</p>'
        doc+='<h2>03　完整组合与正式版对比</h2><p>2021-10-06 至 2026-12-22，共 1,308 个共同收盘收益。另从 2025-09-05 起才启用候选，共 326 个收益。固定 75,000 USDT 执行规模，年化按收益指数复合计算，现金差按日累计。回撤按逐日权益，Calmar 按共同收盘计算。各列都以相同成本的正式版为参照。</p>'
        doc+=table('中心版本 年化 最大回撤 Calmar 全期差U 入篮后差U 入篮后回撤',rows)
        doc+='<details><summary>风险与成本</summary>'+table('版本 Sharpe Sortino 10%回撤次数 持续期 CVaR95 平均敞口 换手倍数 费用U 上涨捕获',more)+'</details>'
        doc+='<h2>04　抗过拟合检验</h2><p>按 126 日正排、倒排及 252 日正排、倒排给出非重叠窗口胜数。前一及前三占比用冻结事件组的正贡献计算，与上表另做的逐段替换检验分开。敞口匹配与滚动选型列为 Calmar 差值。</p>'
        doc+=table('版本 窗口胜数 前一 前三 有效正事件 负事件 匹配差 滚动差',audit)
        doc+='<details><summary>执行、规模与复利敏感性 · 相对正式版 Calmar 差值</summary>'+table('版本 5万 10万 复利 影子挂法 延迟一轮',scenarios)+'</details></section>'
    doc+="""<h2>05　证据边界与后续条件</h2>
<p>从入篮日新启用 H20，主成本净增 180 U，压力成本净增 225 U，撤最佳段后分别为 −75 U 和 −68 U。H22 净增 116 U 和 116 U，撤最佳段后为 −11 U 和 −15 U。H22 在主成本 252 日正排只赢 0/4，倒排 1/4。</p>
<p>两轮试验族各自的八分块 PBO 全期为 77.14% 和 65.71%，入篮后为 60% 和 35.71%。累计 502 项搜索记录的截尾共同区间为 20%，历史覆盖有限，PBO 和 DSR 审核均标记证据不足。入篮后只有两个 126 日窗口和一个 252 日窗口。没有独立前瞻。先积累不同币种、不同市场阶段的独立下跌和修复事件，再按冻结规则验收。</p>
<details><summary>计算约定与限制</summary><p>采用上个纽约共同收盘前最后已完成的加密日线，下一共同收盘应用，随后北京时间 08:00 模拟被动挂单。分钟只判定成交。V7 使用冻结日收益代理，保留原资金路径。沿用原 85% 压力保护。正式版与候选的日级目标、分钟成交和固定执行规模相同口径。未模拟真实排队优先级。</p>
<p>H16 的趋势效率是净涨幅正部除每日绝对对数涨跌之和，乘期限平方根后用 tanh 压缩，再乘剩余盈利占峰值盈利的比例。H17 用回落占回落与涨幅峰值之和的比例，乘经窗口波动标准化和 tanh 压缩的回落幅度。H22 取标准化负动量强度，乘 max(0, 1−1/v²)，v 为窗口日收益均方根除 60 日标准差。窗口中心 21 日，相邻 14 和 30 日。首步最多减原目标的 0.5%，连续确认后逐步提高，中心总上限 25%。</p>
<p>首轮配对工具因零长度前缀赋值失败，另存失败记录，修复后只跳过空操作，未调整试验规则。</p></details>
<aside>本报告只复盘已见历史。沿用原资金和风险预算路径，纽约共同收盘决策，北京时间 08:00 模拟挂单。分钟行情仅判定加密成交，V7 采用冻结日收益代理。未接入实盘委托，不改变 Z3.73-20 或 Z3.84。</aside>
<script>function swap(i){document.querySelectorAll('section').forEach((v,j)=>v.hidden=i!==j);document.querySelectorAll('button').forEach((v,j)=>v.setAttribute('aria-pressed',i===j))}</script></html>"""
    out=ROOT.parent/'backtest_catalog'/(OUT.name+'.html')
    atomic_write(out,doc.encode())
    atomic_write(out.with_suffix('.binding.json'),canonical(dict(sources=sources,html=digest(out),renderer=digest(Path(__file__)))))
    print(out)

if __name__=='__main__':run()
