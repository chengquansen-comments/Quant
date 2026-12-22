"""Offline interactive report for matched entry cohorts and quote treatments."""
from .z3_v18_replay import *
from . import z3_v18_follow as follow,z3_v18_events as events,z3_v18_overlap as overlap,z3_v18_cash_events as cash
from .z3_downrisk_report import table
def run():
    folders=[ROOT18,follow.ROOT18,events.EX,overlap.RECON,cash.EX]
    sources={s.name:z.pool.shared.old.verified(s) for s in folders}
    a,b,check,alt,ex=[read_json(p0/'results.json') for p0 in folders]
    assert a['ablation']==digest(ROOT18/'ablation.json') and b['ablation']==digest(follow.ROOT18/'ablation.json')
    stats=a['results']|b['results'];audit=a['audits']
    ds,plans=paths()
    short=['底部首次建仓','趋势突破','清仓后恢复','BTC 轮换','其他']
    label={A:'Z3.84 影子',V16:'V16 仅首建等待',V17:'V17 仅主动加仓提速',V18:'V18 双机制',follow.vid(22):'V22 只等首轮',follow.vid(23):'V23 突破豁免',follow.vid(24):'V24 两者结合'}
    label.update({ident(m):'仅'+s0 for m,s0 in zip(SINGLES,short)})
    label.update({ident(m,mode='restore'):'仅'+s0 for m,s0 in zip(SINGLES,short)})
    keys=[A,V17,V16,V18,*follow.GROUPS]
    doc="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Z3 研究｜等待低价的收益来自哪里</title>
<style>body{margin:auto;padding:3vw;max-width:1080px;color:#18364c;background:#f5f6f2;font:16px/1.65 system-ui,sans-serif}h1{font-size:clamp(25px,4vw,40px);margin:6px 0}h2{margin:32px 0 12px}b,small,summary{color:#086459}summary{cursor:pointer}div{overflow:auto;margin-bottom:16px}table{background:white;width:100%;border-spacing:0;font-size:14px;white-space:nowrap;font-variant-numeric:tabular-nums}th,td{padding:9px;text-align:right;border-bottom:1px solid #e4e6e6}th{color:white;background:#154456}td:first-child,th:first-child{text-align:left}tr:hover{background:#ddf6f0}nav{position:sticky;top:0;background:#f5f6f2;padding:12px 0}button{font:inherit;background:#fff;border:1px solid #176660;color:#176660;padding:6px 14px;cursor:pointer}button[aria-pressed=true]{background:#176660;color:white}aside{background:#e1efe9;padding:15px}details{margin-top:14px}</style>
<small>策略研究　/　Z3.73-20　/　V18　/　2026.12.23</small>
<h1>V18 等待低价的收益来自哪里？</h1>
<aside>主成本下，V18 比 Z3.84 多赚 <b>12,430 U</b>。以 V17 固定主动加仓提速后，首建等待贡献 <b>6,185 U</b>。将所有清仓后恢复优先归类，该类贡献 6,140 U。底部和恢复高度重叠，分类切换可以看到同一批交易被放在哪一组。</aside>
<p>2021-10-06 至 2026-12-22，固定 75,000 USDT 执行。2025-09-05 纽约收盘为 HYPE 入篮分界。之前 982 期，之后 326 期，保留连续库存，分段重置高水位。全程保留 BTC 轮换及 V7 日收益代理。加密分钟成交模拟，实际排队与盘口未复原。</p>
<nav><button onclick="show(0)" aria-pressed="true">主成本 10 bp</button><button onclick="show(1)" aria-pressed="false">压力成本 30 bp</button>
<select aria-label="分类顺序" style="padding:9px" onchange="group(this.value)"><option value="0">清仓恢复优先 · 重叠复核</option><option value="1">原分组 · BTC 与底部优先</option></select></nav>"""
    for c in COST:
        doc+='<section'+(' hidden' if c=='stress' else '')+'>'
        def summary(h):
            rows=[]
            for k in keys:
                row=[label[k]]
                for phase in h:
                    m=stats[k][c]['fixed']['phase'][phase]
                    row+=[f"{m['cagr']:.2%}",f"{m['calendar_dd']:.3%}",f"{m['calmar']:.3f}",f"{m['pnl']-stats[A][c]['fixed']['phase'][phase]['pnl']:+,.0f}"]
                rows.append(row)
            return rows
        doc+='<h2>01　V18 与影子版同窗</h2>'+table('版本 无HYPE年化 回撤 Calmar 差U 有HYPE年化 回撤 Calmar 差U',summary(['pre','post']))
        doc+='<details><summary>全期表现</summary>'+table('版本 年化 回撤 Calmar 差U',summary(['full']))+'</details>'
        doc+='<h2>02　拆分等待的贡献</h2><p>每类现金差通过全部组合重放后，计算加入该类等待在所有顺序下的平均增量，即 Shapley 值。五组相加等于 V18 减 V17。起因按日级目标由零转正时确定，同一目标下多次未买到沿用原分类。组数按同类发起日之间不超过五个共同收盘合并。各类可能同日发生，不能把组数加成独立样本数。</p>'
        tab=labels(ds,plans[c][0])
        for priority in (True,False):
            doc+='<article'+('' if priority else ' hidden')+'>'
            doc+=('<p>优先分出上期全加密目标为零的恢复，再判 BTC 轮换、底部、突破和其他。这项复核用来处理标签重叠。目标清零并不保证旧单已经全部成交。</p>' if priority else '<p>事前主分组顺序为 BTC、底部、趋势突破、清仓后恢复、其他。BTC 包含从全仓清空后重新开仓的情况。</p>')
            money=[];drop=[];single=[]
            for j,name in enumerate(NAMES0):
                title=short[j] if j!=3 or priority else 'BTC 全部新开'
                mode='restore' if priority else 'main'
                births=[birth for _,leg,birth,*_ in stats[V18][c]['fixed']['entries'] if classify(tab[birth][leg],20,mode)==j]
                def count(post):
                    seq=sorted({birth for birth in births if (ds[birth]>=HYPE)==post})
                    return sum(not i or birth-seq[i-1]>5 for i,birth in enumerate(seq))
                v=alt['results'][c]['attribution'][name] if priority else [a['attribution'][c][phase]['rows'][name]['conditional'] for phase in ('pre','post','full')]
                e=(ex if priority else check)['results'][str(j)]
                np.testing.assert_allclose(v,e['base'][c],atol=.05)
                money.append([title,count(False),f'{v[0]:+,.1f}',count(True),f'{v[1]:+,.1f}',f'{v[2]:+,.1f}'])
                drop.append([title,*[f"{e['joint'][k][c][n]:+,.1f}" for k,n in [('top1',2),('top3',2)]+([('pre',0),('post',1)] if priority else [])]])
                u=ident(SINGLES[j],mode=mode)
                single.append([title,*[f"{stats[u][c]['fixed']['phase'][ph]['pnl']-stats[A][c]['fixed']['phase'][ph]['pnl']:+,.1f}" for ph in ['pre','post','full']]])
            money.append(['首建等待合计','',f"{a['attribution'][c]['pre']['wait']:+,.1f}",'',f"{a['attribution'][c]['post']['wait']:+,.1f}",f"{a['attribution'][c]['full']['wait']:+,.1f}"])
            doc+=table('起因 前段组数 无HYPE差U 后段组数 有HYPE差U 全期差U',money)
            doc+='<p>撤销正贡献事件后，各类等待相对不等的增量。按双成本现金影响排序，只切回对应报价，后续库存、成交和成本全部重算。各段独立排名，最多撤三组。</p>'
            doc+=table('起因 全期撤最佳 全期撤前三'+(' 无HYPE撤前三 有HYPE撤前三' if priority else ''),drop)
            doc+='<details><summary>逐类单独启用等待 · 直接对 Z3.84</summary>'+table('起因 无HYPE差U 有HYPE差U 全期差U',single)+'</details></article>'
        doc+='<h2>03　突破时不等，能否稳定获益？</h2><p>2024-02-26 的 ETH 首次建仓，V22 在 02-27 信号对应的下一轮模拟成交，V18 到 03-04 信号对应的一轮才成交。以下对照保留全部行情，仅让 02-26 这次建仓及其连续重试采用 V18 报价。V23 和 V24 的突破豁免用事前分组。</p>'
        rows=[]
        for k in follow.GROUPS:
            ev=check['results'][str(follow.NEW[k][0])]
            rows.append([label[k],*[f"{v0:+,.1f}" for v0 in [*ev['base'][c],ev['joint']['top1'][c][2],ev['joint']['top3'][c][2]]]])
        doc+=table('相对V18 无HYPE 有HYPE 全期 撤最佳 撤前三',rows)
        doc+=f"<p>单独去掉这笔 ETH 报价差异后，V22 相对 V18 为 {alt['results'][c]['v22_without_eth'][2]:+,.1f} U，原分组下突破等待贡献变为 {alt['results'][c]['break_without_eth'][2]:+,.1f} U。</p>"
        doc+='<h2>04　稳健性</h2><p>下表使用原分组，默认与影子版比较。126 期正排与倒排、252 期正排与倒排分别统计。前三为正对数财富增量占比，按原 13 组区间计算。表中延迟、匹配与滚动均为相对 Calmar 差。两段的短窗口胜数与逐折选择保存在证据文件中。</p>'
        rows=[]
        for k in [V18,'wait',*map(ident,SINGLES),*follow.GROUPS,'alt'+follow.vid(22)]:
            m=audit[k][c];wins=' · '.join(f"{t['wins']}/{t['count']}" for t in m['windows'].values())
            rows.append([label.get(k,'V18 对 V17' if k=='wait' else 'V22 对 V18'),wins,f"{m['concentration']['top3']:.1%}" if m['concentration']['top3']!=None else '—',f"{m['top']['delta']:+,.0f}",f"{m['sensitivity']['delay']:+.3f}",f"{m['matched']:+.3f}",f"{m['walk']['calmar_delta']:+.3f}"])
        doc+=table('对照 窗口胜数 前三占比 撤前三U 延迟 匹配 滚动',rows)
        doc+='<details><summary>风险和交易成本</summary>'+table('版本 Sharpe Sortino 10%回撤次数 持续期 CVaR95 平均敞口 换手倍数 费用U',[[label[k],f"{v0['sharpe']:.3f}",f"{v0['sortino']:.3f}",v0['dd10'],v0['duration'],f"{v0['cvar95']:.2%}",f"{v0['gross']:.2%}",f"{v0['turn']:.2f}",f"{v0['fees']:,.0f}"] for k in keys for v0 in [stats[k][c]['fixed']]])+'</details></section>'
    doc+="""<h2>05　规则与判断</h2><p>底部采用原 JM8 熊市保底、深坑反弹档。突破定义为该币截至决策可见的日收盘高于此前 20 个日收盘，10 日和 30 日重做对照。其他包括普通单腿恢复和篮子变更。买入资格由提交前的实际模拟库存决定。V18 首建慢、主动加仓快，其他订单沿用影子。首挂北京 08 时，美股开盘余量重报，24 小时失效。V22 只等目标由零转正的首轮。V23 豁免突破，V24 二者叠加。</p>
<aside>保留 Z3.84 影子和 V18 研究观察。V18 全期最大回撤略深，延迟一轮后的压力成本 Calmar 落后。首建等待单独的前三段集中度超过 60%。101 项新增非重复编号配置的八块 PBO 全期 7.14%，有 HYPE 28.57%。累计可还原 666 项截尾 PBO 5.71%，缺少完整历史搜索族和独立前瞻。分组重排与事件剔除属于归因诊断。没有策略晋级或下单。</aside>
<script>function show(i){document.querySelectorAll('section').forEach((s,j)=>s.hidden=i!==j);document.querySelectorAll('button').forEach((s,j)=>s.setAttribute('aria-pressed',i===j))}function group(i){document.querySelectorAll('section').forEach(s=>s.querySelectorAll('article').forEach((a,j)=>a.hidden=j!==+i))}</script></html>"""
    out=ROOT.parent/'backtest_catalog'/'z3-v18-origins_20261223.html'
    atomic_write(out,doc.encode())
    atomic_write(out.with_suffix('.binding.json'),canonical(dict(sources=sources,html=digest(out),renderer=digest(Path(__file__)))))
    print(out)
if __name__=='__main__':run()
