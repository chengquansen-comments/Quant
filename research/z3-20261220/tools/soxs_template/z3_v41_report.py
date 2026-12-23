"""Static HTML with local cost selector. No personal account data."""
from .z3_v41_all_r2 import *
from .z3_downrisk_report import table
def run():
    paths=[first41.ROOT18,sell.ROOT18,OUT41,POOL]
    sources={folder.name:z.pool.shared.old.verified(folder) for folder in paths}
    a,b,one,all0=[read_json(folder/'results.json') for folder in paths]
    for folder,record in zip(paths,(a,b)):
        assert digest(folder/'signals.json')==record['features']
    assert a['results'][B]==b['results'][B]
    rows=a['results']|b['results'];audit=a['audits']|b['audits']
    ids=[B,*first41.GROUPS,*sell.GROUPS]
    names=dict(zip(ids,['V18 原报价','V41 买入涨跌幅','V42 买入波动差','V43 买入合成','V44 买入总波动','V45 买入逆向','V46 卖出合成','V47 双向合成','V48 仅提高买价','V49 仅降低买价','V50 卖出涨跌幅','V51 卖出波动差','V52 仅归零','V53 仅调减','V54 仅漂移','V55 固定靠近','V56 仅下行波动']))
    fmt=lambda k:names.get(k,k.split('@')[0])
    doc="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Z3 研究｜收盘至北京早八的涨跌与波动</title>
<style>body{margin:auto;padding:3vw;max-width:1080px;color:#18364c;background:#f5f6f2;font:16px/1.65 system-ui,sans-serif}h1{font-size:clamp(25px,4vw,40px);margin:6px 0}h2{margin:32px 0 12px}b,small,summary{color:#086459}summary{cursor:pointer}div{overflow:auto;margin-bottom:16px}table{background:white;width:100%;border-spacing:0;font-size:14px;white-space:nowrap;font-variant-numeric:tabular-nums}th,td{padding:9px;text-align:right;border-bottom:1px solid #e4e6e6}th{color:white;background:#154456}td:first-child,th:first-child{text-align:left}tr:hover{background:#ddf6f0}nav{position:sticky;top:0;background:#f5f6f2;padding:12px 0}button{font:inherit;background:#fff;border:1px solid #176660;color:#176660;padding:6px 14px;cursor:pointer}button[aria-pressed=true]{background:#176660;color:white}aside{background:#e1efe9;padding:15px}details{margin-top:14px}</style>
<small>策略研究　/　Z3.73-20　/　V41 – V56　/　2026.12.23</small>
<h1>盘后行情能改善 08 时首挂吗？</h1>
<aside><b>保留 V18。</b> 收盘后走弱就把买价压得更低，在两个历史阶段都损失收益。卖单按下跌程度靠近盘口能改善部分清仓成交，收益却集中在少数日期。48 个配置未能证明跨期的稳定优势。</aside>
<p>2021-10-06 至 2026-12-22，固定 75,000 U 执行，收益指数按期复合。纽约实际收盘至北京时间 07:59 的完整成交行情用于 08:00 的报价调整。原日级目标、净额核算、卖出保护、开盘余量规则和 24 小时期限保持一致。V7 沿用冻结日收益代理。没有新的交易时点。</p>
<nav><button aria-pressed="true" onclick="swap(0)">主成本 10 bp</button><button aria-pressed="false" onclick="swap(1)">压力成本 30 bp</button></nav>"""
    for c in COST:
        doc+='<section'+(' hidden' if c=='stress' else '')+'>'
        def summary(keys):
            vals=[]
            for k in keys:
                v=rows[k][c]['fixed'];p0=all0['results'].get(k,{}).get(c,{})
                vals.append([fmt(k),f"{v['cagr']:.2%}",f"{v['calendar_dd']:.3%}",f"{v['calmar']:.3f}",f"{v['delta']:+,.0f}",f"{p0.get('ex3',0):+,.0f}",f"{v['all']['coverage']:.2%}"])
            return table('版本 年化 逐日回撤 Calmar 对V18差U 撤前三差U 成交覆盖',vals)
        doc+='<h2>01　全期收益与回撤</h2><p>主表为固定强度 50% 的中心版本。上下行波动分别累积，合成信号各取一半。买价随信号同向调整，逆向版取反。卖出仅向被动边界靠近。V50 至 V56 为观察第一轮后追加的反证，全部区间均已见。</p>'+summary(ids)
        doc+='<details><summary>全部 48 项配置，包括不利结果</summary>'+summary(all0['results'])+'</details>'
        phases=[];risk=[];sens=[];checks=[]
        for k in ids:
            m=rows[k][c]['fixed'];v0=m['phase'];ref=rows[B][c]['fixed']['phase']
            line=[fmt(k)]
            for ph in ('pre','post'):
                v=v0[ph]
                line.extend([f"{v['cagr']:.2%}",f"{v['calendar_dd']:.2%}",f"{v['pnl']-ref[ph]['pnl']:+,.0f}"])
            phases.append(line)
            risk.append([fmt(k),f"{m['sharpe']:.2f}",f"{m['sortino']:.2f}",m['dd10'],m['duration'],f"{m['cvar95']:.2%}",f"{m['gross']:.2%}",f"{m['fees']:.0f}",f"{m['turn']:.1f}",f"{m['capture']:.2%}"])
            if k==B:continue
            q=audit[k][c];d0=one['results'][k][c]
            wins=' · '.join(str(t['wins'])+'/'+str(t['count']) for t in q['windows'].values())
            top=q['concentration']['top3']
            checks.append([fmt(k),wins,f"{top:.1%}" if top is not None else '—',f"{q['matched']:+.3f}",f"{q['walk']['calmar_delta']:+.3f}",f"{q['sensitivity']['delay']:+.3f}",f"{d0['aug']:+,.0f}"])
            sens.append([fmt(k),*[f"{rows[k][c][t]['pnl']-rows[B][c][t]['pnl']:+,.0f}" for t in ['fixed','one','five','early','hour','touch']]])
        doc+='<h2>02　无 HYPE 和有 HYPE</h2><p>2025-09-05 纽约共同收盘为分界，前 982 期，后 326 期。单独计算回撤，连续衔接库存。收益差相对同段 V18。两段市场环境也有变化。</p>'+table('版本 无HYPE年化 回撤 差U 有HYPE年化 回撤 差U',phases)
        doc+='<details><summary>风险、换手与成本</summary>'+table('版本 Sharpe Sortino 10%回撤次数 持续期 CVaR95 平均敞口 费用U 换手 上涨捕获',risk)+'</details>'
        doc+='<h2>03　抗过拟合检验</h2><p>非重叠 126、252 期首尾对齐。匹配、滚动与延迟一轮列为 Calmar 差。末列仅将 2024-08-02 信号对应的首挂换回 V18，保留全部行情和后续库存。全期表中撤前三则使用原 13 段的双成本平均正对数增量排名。</p>'+table('版本 窗口胜数 前三占比 匹配 滚动 延迟 撤该轮U',checks)
        doc+='<details><summary>采样频率、截止时间和成交假设敏感性</summary><p>相对 08 时同条件 V18 的现金差 U。触穿列放宽为分钟内穿过报价。前五列均要求整根分钟穿过限价。</p>'+table('版本 5分至07:59 1分至07:59 5分至07:55 5分至07:00 小时至07:00 触穿',sens)+'</details></section>'
    doc+='<h2>04　关键案例 · 2024-08-02 的 BTC 清仓信号</h2><p>下表为主成本下模拟订单。BTC 从纽约收盘至 07:59 下跌约 1.82%。V46 和 V50 降低卖价，成交后避开了后续部分下跌。少数报价横跨成交边界会造成显著净值差，无法据此断言报价越低越好。</p>'
    doc+=table('版本 模拟卖价U 申请BTC 成交BTC 成交额U',[[fmt(k),f"{p0['first']:,.1f}",p0['quantity'],p0['filled'],f"{p0['usd']:,.2f}"] for k,vs in one['august'].items() for p0 in vs])
    doc+="""<h2>05　信号口径与局限</h2><p>北京 08:00 下单前预留 1 分钟。以 5 分钟切分收盘后对数收益，最后一段为 4 分钟。正、负收益各自平方求和开根，得到 U、D。R 为全窗净对数涨幅，S 为 V18 三日波动率乘观察时长占一日比例的平方根。涨跌分数为 tanh(R/S)，波动差为 tanh((U−D)/S)。两者均有界，只对首挂价格产生影响。调整额为原标记价锚乘原计划偏离宽度、分数及强度。始终受限于被动边界和最小步长。</p>
<p>V44 对总波动使用 tanh(1−总波动/S)，V55 为固定分数 −0.25，V56 用 −tanh(D/S)。V52 只看目标归零，V53 只看下调未归零，V54 只看目标未降的卖出。敏感性测试用最后完整小时截至北京 07:00，仅作风险参考。小时和分钟都不改变交易时点。实际盘口队列未复原。</p>
<aside>48 项八块 PBO 全期 60.00%，无 HYPE 47.14%，有 HYPE 44.29%。770 项可还原历史族截尾 PBO 为 5.71%，历史试验覆盖及独立前瞻不足。仅 V50 强度 75% 在撤前三后双成本现金仍领先，Calmar 均落后，入篮后双成本均少赚约 425 U。保留所有负面试验。首版合并校验读取索引位置错误，已更正并对照原事件清单。正式版本没有改变。</aside>
<script>function swap(i){document.querySelectorAll('section').forEach((v,j)=>v.hidden=i!==j);document.querySelectorAll('button').forEach((v,j)=>v.setAttribute('aria-pressed',i===j))}</script></html>"""
    out=ROOT.parent/'backtest_catalog'/(first41.ROOT18.name+'.html')
    atomic_write(out,doc.encode())
    atomic_write(out.with_suffix('.binding.json'),canonical(dict(sources=sources,html=digest(out),renderer=digest(Path(__file__)))))
    print(out)
if __name__=='__main__':run()
