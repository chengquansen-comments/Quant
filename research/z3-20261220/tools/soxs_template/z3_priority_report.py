"""Offline report for the two priority experiments."""
from .z3_priority_check import *
from .z3_downrisk_report import table
def run():
    sources={s.name:z.pool.shared.old.verified(s) for s in (FIRST,OUT,CHECK)}
    a,b,extra=[read_json(folder/'results.json') for folder in (FIRST,OUT,CHECK)]
    assert a['targets']==digest(firstpass.OUT/'target.json') and b['targets']==digest(OUT/'target.json')
    for k in (REF,A):assert a['results'][k]==b['results'][k]
    stats=a['results']|b['results']
    audit=a['audits']|b['audits']
    names=[REF,A,*firstpass.CENTERS,*CENTERS]
    cases=firstpass.CASES|CASES
    label=lambda k:k.split('@')[0].replace('Z3.V','V').replace('-u50','')
    doc="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Z3 研究｜首建仓与主动加仓的报价优先级</title>
<style>body{margin:auto;padding:3vw;max-width:1080px;color:#18364c;background:#f5f6f2;font:16px/1.65 system-ui,sans-serif}h1{font-size:clamp(25px,4vw,40px);margin:6px 0}h2{margin:32px 0 12px}b,small,summary{color:#086459}summary{cursor:pointer}div{overflow:auto;margin-bottom:16px}table{background:white;width:100%;border-spacing:0;font-size:14px;white-space:nowrap;font-variant-numeric:tabular-nums}th,td{padding:9px;text-align:right;border-bottom:1px solid #e4e6e6}th{color:white;background:#154456}td:first-child,th:first-child{text-align:left}tr:hover{background:#ddf6f0}nav{position:sticky;top:0;background:#f5f6f2;padding:12px 0}button{font:inherit;background:#fff;border:1px solid #176660;color:#176660;padding:6px 14px;cursor:pointer}button[aria-pressed=true]{background:#176660;color:white}aside{background:#e1efe9;padding:15px}details{margin-top:14px}</style>
<small>策略研究　/　Z3.73-20　/　V08 – V21　/　2026.12.23</small>
<h1>何时值得等一个更低的买价？</h1>
<aside><b>V18 值得前瞻观察。</b> 历史结果支持在没有持仓时等待回落，在已有仓位且日级目标上调时优先补足。相对 Z3.84，主成本全期多赚 12,430 U，逐日最大回撤加深 0.058 个百分点。压力成本延迟一轮未过关，保留现有正式与影子挂法。</aside>
<p>V18-u50 仅改买入报价。每币首建使用收盘前 3 个 24 小时的高低对数振幅均方根，除以 √(4 ln 2)，乘 30%，偏离限制在 0.1% 至 2%。与影子买价取低。已有仓位且目标权重上调时，从影子买价向该阶段开价下一跳靠近一半，并向下取整。其余买卖沿用影子。</p>
<p>2021-10-06 至 2026-12-22，纽约共同收盘 1,308 个收益。固定 75,000 USDT 执行，净收益指数按期复合。V7 采用冻结日收益代理，报价只调整加密部分。主成本 10 bp、成交参与上限 1%，压力成本 30 bp、参与上限 0.5%。没有独立前瞻。</p>
<nav><button aria-pressed="true" onclick="swap(0)">主成本</button><button aria-pressed="false" onclick="swap(1)">压力成本</button></nav>
"""
    for c in COST:
        doc+='<section'+(' hidden' if c=='stress' else '')+'>'
        def overview(ids):
            rows=[]
            for k in ids:
                v=stats[k][c]['fixed'];ref=stats[A][c]['fixed']
                rows.append([label(k),f"{v['cagr']:.2%}",f"{v['calendar_dd']:.3%}",f"{v['calmar']:.3f}",f"{v['pnl']-ref['pnl']:+,.0f}",f"{v['gross']:.2%}",f"{v['all']['coverage']:.2%}"])
            return table('版本 年化 逐日回撤 Calmar 相对84差U 平均敞口 成交覆盖',rows)
        doc+='<h2>01　拆开首次建仓和主动加仓</h2><p>首轮验证 V10 首建快、已有仓慢。第二轮根据首轮结果反向测试。V16 仅首建慢，V17 仅目标上调时已有仓快，V18 两者叠加。V19 额外放慢漂移补仓。V20 首建和主动加仓都快。V21 仅首建首挂放慢，开盘回影子价。</p>'
        doc+=overview([REF,A,firstpass.uid(10),*CENTERS])
        doc+='<details><summary>全部 42 项配置与两套对照</summary>'+overview([REF,A,*cases])+'</details>'
        doc+='<h2>02　分篮子 · 2025-09-05 纽约收盘为界</h2><p>连续库存，分段重置回撤高水位。前 982 期为 ETH 和 SOL，后 326 期加入 HYPE。均保留 BTC 轮换和 V7。</p>'
        phase=[];risk=[];gates=[]
        for k in names:
            v=stats[k][c]['fixed'];fields=[label(k)]
            for lab in ('pre','post'):
                m=v['phase'][lab];base0=stats[A][c]['fixed']['phase'][lab]
                fields.extend([f"{m['cagr']:.2%}",f"{m['calendar_dd']:.2%}",f"{m['pnl']-base0['pnl']:+,.0f}"])
            phase.append(fields)
            risk.append([label(k),f"{v['sharpe']:.3f}",f"{v['sortino']:.3f}",v['dd10'],v['duration'],f"{v['cvar95']:.2%}",f"{v['fees']:,.0f}",f"{v['turn']:.2f}",f"{v['capture']:.2%}"])
            if k in (REF,A):continue
            u=audit[k][c]
            wins=' · '.join(str(t['wins'])+'/'+str(t['count']) for t in u['windows'].values())
            alt=u['top3']['pnl']-stats[A][c]['fixed']['pnl']
            delayed=stats[k][c]['delay']['calmar']-stats[A][c]['delay']['calmar']
            gates.append([label(k),wins,f"{u['concentration']['top3']:.1%}" if u['concentration']['top3'] is not None else '—',f"{alt:+,.0f}",f"{delayed:+.3f}",f"{v['calmar']-u['matched']['calmar']:+.3f}",f"{u['walk']['calmar']-stats[A][c]['fixed']['phase']['test']['calmar']:+.3f}"])
        doc+=table('版本 无HYPE年化 回撤 相对84差U 有HYPE年化 回撤 相对84差U',phase)
        doc+='<details><summary>风险和费用</summary>'+table('版本 Sharpe Sortino 10%回撤次数 持续期 CVaR95 费用U 换手倍数 上涨捕获',risk)+'</details>'
        doc+='<h2>03　V18 贡献和反证</h2><p>现金差按 USDT 计，相对每种环境对应的影子路径。V7 目标不动。虚拟双币延续 ETH 和 SOL，独立重算 252 日倒波动及预算。加严要求整根分钟价格多穿越限价 2 或 5 基点。</p>'
        rows=[]
        for tag,n in [('normal','原条件'),('dual','虚拟双币'),('b2','加严2bp'),('b5','加严5bp')]:
            for l,t in [('full','全期'),('post','入篮后')]:
                u=extra['results'][tag][c][l];p0=u['parts']
                rows.append([n,t,f"{u['delta']:+,.0f}",f"{u['dd']:+.3%}",*[f"{s:+,.0f}" for s in (*p0[:4],sum(p0[5:]))]])
        doc+=table('环境 区间 净差U 回撤差 BTC ETH SOL HYPE 费用含资金费',rows)
        doc+='<h2>04　稳健性复核</h2><p>窗口列依次是 126 期首尾、252 期首尾。累计 13 组事件按相对对数财富撤销双成本平均前三正段并重放成交。延迟、敞口匹配及滚动选型列为相对影子 Calmar 差。滚动训练从 504 期起，每 126 期选一次，隔一轮应用。</p>'
        doc+=table('版本 窗口胜数 前三占比 撤三段后U 延迟差 匹配差 滚动差',gates)
        doc+='</section>'
    doc+="""<h2>05　能否替代影子挂法？</h2>
<p>现阶段不能。首轮和第二轮各自全期八块 PBO 为 64.29% 和 35.71%。565 项累计可还原历史截尾 PBO 为 8.57%，搜索历史覆盖不足，PBO 和 DSR 未获完整认证。V18 在有 HYPE 段只有四组贡献区间，前三组正贡献约占 99%，尚无独立前瞻。</p>
<p>首轮 V08 仅首建快，V09 仅已有仓慢，V10 两者叠加。V11 只放慢漂移补仓，V12 只放慢主动加仓。V13 按买量占买后数量的比例在慢快两价之间分配，V14 首建快且漂移慢，V15 首建快，已有仓按三日上涨效率在慢价和影子价之间调整。u25、u50、u75 分别对应靠近 25%、50%、75% 及波动率乘 20%、30%、40%。</p>
<p>纽约共同收盘决策，北京 08 时首挂，美股开盘余量重报，24 小时到期。首次建仓指提交前该币模拟库存为零，未成交后下一轮仍为空仓则仍按首建处理。主动加仓要求库存非零且该币日目标权重上调，其他买入为漂移补仓。严格整根分钟穿价并约束参与量，首尾分钟排除，实际盘口排队和真实成交未复原。首轮审计曾因加载顺序中断，修正后复用同一批 192 条原路径。</p>
"""+"""<script>function swap(i){document.querySelectorAll('section').forEach((v,j)=>v.hidden=i!==j);document.querySelectorAll('button').forEach((v,j)=>v.setAttribute('aria-pressed',i===j))}</script></html>"""
    out=ROOT.parent/'backtest_catalog'/(CHECK.name+'.html')
    atomic_write(out,doc.encode())
    atomic_write(out.with_suffix('.binding.json'),canonical(dict(sources=sources,html=digest(out),renderer=digest(Path(__file__)))))
    print(out)
if __name__=='__main__':run()
