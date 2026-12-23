"""Render the frozen close-timing study. No account input."""
from .z3_v35_replay_r2 import *
from .z3_downrisk_report import table
def run():
    sources={s.name:z.pool.shared.old.verified(s) for s in (ROOT18,core.OUT,expiry.ROOT18)}
    data=read_json(ROOT18/'results.json');rows=data['results'];audit=data['audits']
    assert data['ablation']==digest(ROOT18/'ablation.json')
    assert read_json(ROOT18/'protocol.json')['data_visibility']['mark_hash']==digest(feed35.INPUT)
    names={B:'V18 · 08:00',**dict(zip(GROUPS,['V35 · 收盘首挂','V36 · 原到期日','V37 · 08时重报','V38 · 仅卖提前','V39 · 仅买提前','V40 · 仅早撤']))}
    keys=list(names)
    doc="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Z3 研究｜美股收盘后立即挂单</title>
<style>body{margin:auto;padding:3vw;max-width:1080px;color:#18364c;background:#f5f6f2;font:16px/1.65 system-ui,sans-serif}h1{font-size:clamp(25px,4vw,40px);margin:6px 0}h2{margin:32px 0 12px}b,small,summary{color:#086459}summary{cursor:pointer}div{overflow:auto;margin-bottom:16px}table{background:white;width:100%;border-spacing:0;font-size:14px;white-space:nowrap;font-variant-numeric:tabular-nums}th,td{padding:9px;text-align:right;border-bottom:1px solid #e4e6e6}th{color:white;background:#154456}td:first-child,th:first-child{text-align:left}tr:hover{background:#ddf6f0}nav{position:sticky;top:0;background:#f5f6f2;padding:12px 0}button{font:inherit;background:#fff;border:1px solid #176660;color:#176660;padding:6px 14px;cursor:pointer}button[aria-pressed=true]{background:#176660;color:white}aside{background:#e1efe9;padding:15px}details{margin-top:14px}</style>
<small>策略研究　/　Z3.73-20　/　V35 – V40　/　2026.12.23</small>
<h1>美股收盘后，值得提前挂单吗？</h1>
<aside><b>保留北京时间 08:00。</b> 双向提前提高了成交覆盖，主成本最大回撤加深约 1.90 个百分点。只提前买入有收益增量，但主成本 Calmar 略低，剔除前三贡献区间后两档均落后。没有变更正式规则。</aside>
<p>2021-10-06 至 2026-12-22，共 1,308 个共同收盘收益。固定 75,000 USDT 执行规模，年化按净收益指数复合，最大回撤按逐日估值，Calmar 按共同收盘。分钟只估算成交，保留原仓位目标和 V7 日收益代理，只有加密首挂时间和余量安排变化。</p>
<nav><button aria-pressed="true" onclick="swap(0)">主成本 10 bp</button><button aria-pressed="false" onclick="swap(1)">压力成本 30 bp</button></nav>
"""
    for c in COST:
        doc+='<section'+(' hidden' if c=='stress' else '')+'>'
        doc+='<h2>01　净收益与回撤</h2><p>买卖提前的时点为纽约常规收盘与 UTC 20:00 加密日线均已完成后第 1 分钟。夏令时通常为北京 04:01，冬令时为 05:01。仅在下轮仍未提交新计划时允许旧单存续，原开盘余量规则保留。</p>'
        def summary(ids):
            vals=[]
            for k in ids:
                v=rows[k][c]['fixed']
                vals.append([names.get(k,k.split('@')[0]),f"{v['cagr']:.2%}",f"{v['calendar_dd']:.3%}",f"{v['calmar']:.3f}",f"{v['delta']:+,.0f}",f"{v['all']['coverage']:.2%}",f"{v['early']:.2%}"])
            return table('版本 年化 逐日回撤 Calmar 相对08差U 覆盖 08前成交占比',vals)
        doc+=summary(keys)
        doc+='<details><summary>全部 18 个配置 · m1、m5、m15 为延后分钟数</summary>'+summary([B,*NEW])+'</details>'
        vals=[];sensitivity=[];robust=[];risk=[]
        for k in keys:
            v=rows[k][c]['fixed'];ref=rows[B][c]['fixed']
            line=[names[k]]
            for ph in ('pre','post'):
                x0=v['phase'][ph]
                line.extend([f"{x0['cagr']:.2%}",f"{x0['calendar_dd']:.2%}",f"{x0['pnl']-ref['phase'][ph]['pnl']:+,.0f}"])
            vals.append(line)
            risk.append([names[k],f"{v['sharpe']:.3f}",f"{v['sortino']:.3f}",v['dd10'],v['duration'],f"{v['cvar95']:.2%}",f"{v['gross']:.2%}",f"{v['turn']:.2f}",f"{v['fees']:,.0f}",f"{v['capture']:.2%}"])
            if k==B:continue
            u=audit[k][c]
            sensitivity.append([names[k],*[f"{rows[k][c][tag]['pnl']-rows[B][c][tag]['pnl']:+,.0f}" for tag in ('fixed','touch','immediate','buffer','thin','delay','proxy')]])
            wins=' · '.join(str(t['wins'])+'/'+str(t['count']) for t in u['windows'].values())
            robust.append([names[k],wins,f"{u['concentration']['top3']:.1%}" if u['concentration']['top3'] is not None else '—',f"{u['top']['delta']:+,.0f}",f"{u['matched']:+.3f}",f"{u['walk']['calmar_delta']:+.3f}",f"{u['sensitivity']['compound']:+.3f}"])
        doc+='<h2>02　分别看两段历史</h2><p>截至 2025-09-05 纽约收盘的 982 期归无 HYPE 段，之后 326 期归有 HYPE 段。库存连续，高水位分段重置。币篮与市场环境同步变化。</p>'+table('版本 无HYPE年化 回撤 差U 有HYPE年化 回撤 差U',vals)
        doc+='<details><summary>风险与交易成本</summary>'+table('版本 Sharpe Sortino 10%回撤次数 持续期 CVaR95 平均敞口 换手 费用U 上涨捕获',risk)+'</details>'
        doc+='<h2>03　成交假设与时钟敏感性</h2><p>各列为相对同一条件下 08:00 基准的现金差 U。严格要求整根分钟穿价，触穿指分钟内穿价，宽松另包含首分钟，加严再穿 5 bp，半量将对手成交参与上限减半。延迟为日级策略晚一轮执行。旧锚为纽约收盘成交价代理。</p>'+table('版本 严格 触穿 宽松 加严 半量 延迟 旧锚',sensitivity)
        doc+='<h2>04　抗过拟合检验</h2><p>分别显示非重叠 126 期、252 期正序和倒序胜数。按原 13 段相对对数财富增量，两成本平均贡献最大的三个正区间恢复为 08 时规则并重算后续库存。匹配、滚动、复利均为 Calmar 差。</p>'+table('版本 窗口胜数 前三占比 撤前三差U 匹配 滚动 复利',robust)
        baseline=rows[B][c]['proxy'];early=rows[GROUPS[0]][c]['proxy']
        doc+=f"<p>按上轮成交价代理复核，08 时年化 {baseline['cagr']:.2%}，双向提前年化 {early['cagr']:.2%}。主表使用正式检阅标记价，不能直接与旧锚结果相减。</p></section>"
    doc+="""<h2>05　如何复核</h2>
<p>V35 从提前首挂起计 24 小时。V36 保留原次日北京 08 时到期，遇下轮新单先到则以其为截止。V37 额外在 08 时只重报未成交余量。V38 只提前卖，V39 只提前买，V40 保持 08 时首挂但采用提前截止时点。混合方向按各自可见库存与风险重估，同币不重复发出请求。无周末新增信号。</p>
<p>主口径保留 V18 原纽约共同收盘仓位与数量折算，报价波动率截取至 UTC 20:00 的三个 24 小时区间，取合约标记收盘价为锚。盘口以提交时开价外一跳替代，未复原排队或实际计算时延。样本起始 72 小时不足时沿用原路径。首次实验在预热区间未正确禁用波动调整，已保留错误协议并整轮重跑。第二次用旧锚逐日复现原版两档净值后才纳入结果。</p>
<aside>新增 18 项全期八块 PBO 为 65.71%，入篮后 94.29%。历史累计可复核 722 项的共同截尾 PBO 为 5.71%，完整试验覆盖和独立前瞻证据均不足。只作历史研究，无委托。</aside>
<script>function swap(i){document.querySelectorAll('section').forEach((v,j)=>v.hidden=i!==j);document.querySelectorAll('button').forEach((v,j)=>v.setAttribute('aria-pressed',i===j))}</script></html>"""
    out=ROOT.parent/'backtest_catalog'/(ROOT18.name+'.html')
    atomic_write(out,doc.encode())
    atomic_write(out.with_suffix('.binding.json'),canonical(dict(sources=sources,html=digest(out),renderer=digest(Path(__file__)))))
    print(out)
if __name__=='__main__':run()
