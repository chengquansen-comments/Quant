"""Interactive execution audit for the two historical baskets."""
from .z3_shortvol_check import *
from .z3_downrisk_report import table
def run():
    sources={s.name:z.pool.shared.old.verified(s) for s in (PRIOR,EX)}
    src=read_json(PRIOR/'results.json');data=src['results'];rows=read_json(EX/'results.json')['results']
    assert src['targets']==digest(OUT/'target.json')
    assert not any(r['main']['full1']['delta']>0 for r in rows.values())
    doc="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Z3 研究｜短期波动率报价与未成交余量</title>
<style>body{margin:auto;padding:3vw;max-width:1080px;color:#18364c;background:#f5f6f2;font:16px/1.65 system-ui,sans-serif}h1{font-size:clamp(25px,4vw,40px);margin:6px 0}h2{margin:32px 0 12px}b,small,summary{color:#086459}summary{cursor:pointer}div{overflow:auto;margin-bottom:16px}table{background:white;width:100%;border-spacing:0;font-size:14px;white-space:nowrap;font-variant-numeric:tabular-nums}th,td{padding:9px;text-align:right;border-bottom:1px solid #e4e6e6}th{color:white;background:#154456}td:first-child,th:first-child{text-align:left}tr:hover{background:#ddf6f0}nav{position:sticky;top:0;background:#f5f6f2;padding:12px 0}button{font:inherit;background:#fff;border:1px solid #176660;color:#176660;padding:6px 14px;cursor:pointer}button[aria-pressed=true]{background:#176660;color:white}aside{background:#e1efe9;padding:15px}details{margin-top:14px}</style>
<small>策略研究　/　Z3.73-20　/　V01 – V07　/　2026.12.23</small>
<h1>多等一个好价，值得吗？</h1>
<aside><b>保持原价与 Z3.84 双轨。</b> 21 个新配置只有 V01 和 V03 的 20% 档在两档成本下都超过影子版现金净利，撤掉各自贡献最大的一段后均落后。两者为事后观察的邻档，未通过晋级标准。</aside>
<p>2021-10-06 至 2026-12-22，纽约共同收盘 1,308 个收益。固定 75,000 USDT 执行，净收益指数按期复合。V7 采用冻结日收益代理，报价只调整加密部分。主成本 10 bp、成交参与上限 1%，压力成本 30 bp、参与上限 0.5%。没有独立前瞻。</p>
<nav><button aria-pressed="true" onclick="swap(0)">主成本</button><button aria-pressed="false" onclick="swap(1)">压力成本</button></nav>
"""
    for c in COST:
        doc+='<section'+(' hidden' if c=='stress' else '')+'>'
        doc+='<h2>01　完整组合 · 先看持有到期末的经济结果</h2>'
        summary=[];periods=[];cash=[];robust=[];risk=[]
        for k in [REF,A,*CASES]:
            v=data[k][c]['fixed'];n=k.split('@')[0]
            diff=v['pnl']-data[A][c]['fixed']['pnl']
            summary.append([n,f"{v['cagr']:.2%}",f"{v['calendar_dd']:.2%}",f"{v['calmar']:.3f}",f"{v['pnl']:,.0f}",f"{diff:+,.0f}",f"{v['gross']:.2%}",f"{v['all']['coverage']:.2%}"])
            risk.append([n,f"{v['sharpe']:.3f}",f"{v['sortino']:.3f}",v['dd10'],v['duration'],f"{v['cvar95']:.2%}",f"{v['fees']:,.0f}",f"{v['turn']:.2f}",f"{v['capture']:.2%}"])
            fields=[n]
            for seg in ('pre','post'):
                f=v['phase'][seg];u=data[A][c]['fixed']['phase'][seg]
                fields.extend([f"{f['cagr']:.2%}",f"{f['calendar_dd']:.2%}",f"{f['pnl']-u['pnl']:+,.0f}"])
            periods.append(fields)
            if k in (REF,A):continue
            row=rows[k][c]
            money=[row['buy'],row['sell'],row['inventory'],row['charges']+row['funding']]
            assert abs(sum(money)-diff)<1e-5
            cash.append([n,*[f'{m:+,.1f}' for m in money+[diff,row['full1']['delta'],row['full3']['delta'],row['post3']['delta']]]])
            wins=' · '.join(str(s['wins'])+'/'+str(s['count']) for s in row['windows'].values())
            t=row['full']['concentration']['top3']
            robust.append([n,wins,f"{row['matched']:+.3f}",f"{row['delay']:+.3f}",f'{t:.1%}' if t is not None else '—'])
        doc+=table('版本 年化 逐日回撤 Calmar 现金净利U 相对84差U 平均敞口 成交覆盖',summary)
        doc+='<details><summary>风险与成本明细</summary>'+table('版本 Sharpe Sortino 10%回撤次数 持续期 CVaR95 费用U 换手倍数 上涨捕获',risk)+'</details>'
        doc+='<h2>02　分篮子比较 · 连续库存</h2><p>2025-09-05 纽约共同收盘切分。此前 982 期，之后 326 期。各段重置回撤高水位。现金差均相对 Z3.84。</p>'
        doc+=table('版本 无HYPE年化 回撤 差U 有HYPE年化 回撤 差U',periods)
        doc+='<h2>03　报价收益与持仓代价</h2><p>全部为相对影子版的现金差 U。按实际成交量计算相对该笔收盘锚价的买卖价差。库存项为总差扣掉两项价差、资金费及手续费差后的剩余值，含跨日持仓和行情变化。成交量也会变化，价差不可当作单独可赚取的利润。</p>'
        doc+=table('版本 买入价差 卖出价差 库存 费用 净差 撤最佳 撤前三 有HYPE撤前三',cash)
        doc+='<h2>04　稳定性</h2><p>相对 Z3.84，按 126 日正倒排、252 日正倒排显示非重叠窗口 Calmar 胜数。平均敞口匹配与延迟一轮列均为 Calmar 差。13 组历史事件按双成本平均相对对数财富正贡献撤回影子报价，最多三段，余量与库存重算。八块 PBO 新配置全期 67.14%，有 HYPE 段 31.43%，累计可还原族截尾 21.43%。</p>'
        doc+=table('版本 窗口胜数 匹配差 延迟差 前三占比',robust)+'</section>'
    doc+="""<h2>05　规则和边界</h2>
<p>正式与影子报价首挂在北京 08:00，按纽约共同收盘锚价。原首挂偏离使用前三个 24 小时的高低对数振幅均方根，除以 √(4 ln 2) 后乘 18%，限制在 0.1% 到 0.6%。美股开盘仅重报余量，偏离 0.5%。影子在目标下调且未归零时将卖价向市场靠近 25%，归零靠近 50%。</p>
<p>新版本默认只改买入。V01 用 3 日，V02 用 1 日，偏离限制在 0.1% 到 2%，开盘按同一锚价及偏离重报。V03 用 1 日，开盘余量回到 0.5%。V04 用 1 日，整轮保留首挂。V05 在 V04 基础上，若上一轮未买够且新净额仍买，报价不超过上一轮未加跨日限制的报价。V06 固定 0.67%、1%、1.33%。V07 在 V02 基础上也调整目标未下降的卖单。p20、p30、p40 为波动估计的 20%、30%、40%，中心预设 p30。</p>
<p>每轮最长 24 小时，期满旧单撤销，按新目标和实际模拟仓位重算。无周末新信号。首尾分钟不计，严格整根分钟价格穿越限价，按对手量约束。此为历史代理，不含真实排队优先级。覆盖按本轮请求名义加权，仅作诊断。研究报价不用于自动委托。</p>
<p>首轮审计因分段日期长度错配中断，修复后复用完全相同的 172 条路径。保留失败记录。完整参数、相对正式版的审计和延迟结果见冻结文件。</p>
<script>function swap(i){document.querySelectorAll('section').forEach((v,j)=>v.hidden=i!==j);document.querySelectorAll('button').forEach((v,j)=>v.setAttribute('aria-pressed',i===j))}</script></html>"""
    out=ROOT.parent/'backtest_catalog'/(OUT.name+'.html')
    atomic_write(out,doc.encode())
    atomic_write(out.with_suffix('.binding.json'),canonical(dict(sources=sources,html=digest(out),renderer=digest(Path(__file__)))))
    print(out)

if __name__=='__main__':run()
