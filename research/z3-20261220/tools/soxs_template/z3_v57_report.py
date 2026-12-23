"""Offline Z3.V57–59 report. Recheck the extreme August observation independently."""
from .z3_v57_events import *
from .z3_downrisk_report import table
def run():
    sources={r.name:z.pool.shared.old.verified(r) for r in [ROOT18,EX]}
    a=read_json(ROOT18/'results.json');e=read_json(EX/'results.json')
    assert digest(ROOT18/'ablation.json')==a['ablation']
    results=a['results'];audit=a['audits'];d0=read_json(ROOT18/'ledger.json')
    dates=d0['dates'];paths0=read_json(EX/'ledger.json')['paths']
    names={B:'V18 正式',**dict(zip(GROUPS,['V57 单价靠近','V58 等量拆单','V59 风险拆单','V59 只看释放','V59 只看占用','V59 风险单价','V59 仅整仓','V59 仅单腿']))}
    short=[B,*PRIMARY]
    doc="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Z3 研究｜清仓时的成交与剩余风险</title>
<style>body{margin:auto;padding:3vw;max-width:1080px;color:#18364c;background:#f5f6f2;font:16px/1.65 system-ui,sans-serif}h1{font-size:clamp(25px,4vw,40px);margin:6px 0}h2{margin:32px 0 12px}b,small,summary{color:#086459}summary{cursor:pointer}div{overflow:auto;margin-bottom:16px}table{background:white;width:100%;border-spacing:0;font-size:14px;white-space:nowrap;font-variant-numeric:tabular-nums}th,td{padding:9px;text-align:right;border-bottom:1px solid #e4e6e6}th{color:white;background:#154456}td:first-child,th:first-child{text-align:left}tr:hover{background:#ddf6f0}nav{position:sticky;top:0;background:#f5f6f2;padding:12px 0}button{font:inherit;background:#fff;border:1px solid #176660;color:#176660;padding:6px 14px;cursor:pointer}button[aria-pressed=true]{background:#176660;color:white}aside{background:#e1efe9;padding:15px}details{margin-top:14px}</style>
<small>策略研究　/　Z3.73-20　/　V57 – V59　/　2026.12.23</small>
<h1>清仓时，少等几小时值多少钱？</h1>
<aside><b>保留正式 V18。</b> V57 大幅降低清仓单到期残量，收益却依赖 2024 年 8 月的一次 BTC 退出。V59 会给高风险持仓分配更多近价数量，但双成本下全期和两个阶段的净收益都落后。未提交任何委托。</aside>
<p>固定执行规模 75,000 U，纽约共同收盘确定仓位，次一北京 08 时模拟首挂，开盘只重报余量，最长 24 小时。仅改变有库存且该币目标为零的卖单，V7 保留日收益代理。分钟线仅判成交与事后风险，非盘口队列复原。固定规模现金差按期相加，累计指数按期复合，回撤逐日估值，Calmar 使用共同收盘。</p>
<nav><button aria-pressed="true" onclick="swap(0)">主成本 10 bp</button><button aria-pressed="false" onclick="swap(1)">压力成本 30 bp</button></nav>"""
    for c in COST:
        doc+='<section'+(' hidden' if c=='stress' else '')+'>'
        def overview(keys):
            rows=[]
            for k in keys:
                m=results[k][c]['fixed'];p0=m['profile']['full/both']
                rows.append([names.get(k,k.split('@')[0]),f"{m['cagr']:.2%}",f"{m['calendar_dd']:.3%}",f"{m['calmar']:.3f}",f"{m['delta']:+,.0f}",f"{p0['hour']:.2%}",f"{p0['coverage']:.2%}",f"{p0['weighted_hours']:.2f}"])
            return table('方案 年化 回撤 Calmar 差U 首小时覆盖 到期覆盖 未平小时',rows)
        doc+='<h2>01　全组合与清仓成交</h2><p>2021-10-06 至 2026-12-22，1,308 期。仅清仓请求进入覆盖率分母，以 08 时名义加权。未平小时把已成交数量按等待时长、未成交数量按剩余全期计算。</p>'+overview(names)
        doc+='<details><summary>24 项配置与强度扰动</summary>'+overview(NEW)+'</details>'
        phases=[];costs=[];exposure=[];checks=[];outliers=[];shocks=[]
        r0=results[B][c]['fixed'];ref=d0['paths'][B][c]['nav']
        def pnl(nav):return SIZE*np.diff(nav)/nav[:-1]
        for k in names:
            v=results[k][c]['fixed'];row=[names[k]]
            for ph in ['pre','post']:
                t=v['phase'][ph]
                row.extend([f"{t['cagr']:.2%}",f"{t['calendar_dd']:.2%}",f"{t['pnl']-r0['phase'][ph]['pnl']:+,.0f}",f"{v['profile'][ph+'/both']['coverage']:.1%}"])
            phases.append(row)
            costs.append([names[k],f"{v['sharpe']:.3f}",f"{v['sortino']:.3f}",v['dd10'],v['duration'],f"{v['cvar95']:.2%}",f"{v['gross']:.2%}",f"{v['turn']:.1f}",f"{v['fees']:,.0f}",f"{v['capture']:.2%}"])
            pressure=e['risk'][k][c]
            risk=np.array([s0['exit_risk_u'] for s0 in pressure.values()])
            exposure.append([names[k],len(risk),*[f'{n:,.0f}' for n in risk.mean(0)],f'{risk[:,2].max():,.0f}',v['profile']['full/both']['pending']])
            if k==B:continue
            q=audit[k][c]
            checks.append([names[k],' · '.join(str(z0['wins'])+'/'+str(z0['count']) for z0 in q['windows'].values()),f"{q['concentration']['top3']:.1%}",f"{q['top']['delta']:+,.0f}",*[f"{m0:+.3f}" for m0 in (q['matched'],q['walk']['calmar_delta'],q['sensitivity']['delay'],q['sensitivity']['compound'])]])
            if k not in PRIMARY:continue
            s0=e['results'][k][c]
            outliers.append([names[k],*[f"{s0[tag][0]:+,.0f}" for tag in ('fixed','aug','revert1','revert3')]])
            values=[]
            for h0 in ('0.03','0.05','0.07'):
                crisis=e['crisis'][c][h0];baseline=crisis['rows'][B]['tail']
                values.append(f"{1-crisis['rows'][k]['tail']/baseline:+.2%}")
                if h0=='0.05':
                    ids=sorted({dates.index(day)+b for day in crisis['dates'] for b in (0,1)})
                    tail=-np.mean(np.sort(pnl(paths0[k+'/'+c+'/aug'])[ids])[:int(np.ceil(.2*len(ids)))])
                    post=f"{1-tail/baseline:+.2%}"
            shocks.append([names[k],*values,post])
        doc+='<details><summary>费用、风险与换手</summary>'+table('方案 Sharpe Sortino 10%回撤次数 持续期 CVaR95 平均敞口 换手 费用U 上涨捕获',costs)+'</details>'
        doc+='<h2>02　分篮子比较</h2><p>以 2025-09-05 纽约收盘为界。前段 982 期，后段 326 期。保留原库存，分段重置高水位。各列现金均相对 V18。</p>'+table('版本 无HYPE年化 回撤 差U 覆盖 有HYPE年化 回撤 差U 覆盖',phases)
        doc+='<h2>03　待清仓位的风险</h2><p>以下为历史模拟清仓请求日的平均风险金额。冻结 08 时持仓价格，假设其他新增买单先成交，对仍未平的币腿施加下跌 40% 的冲击，计入冲击后的分档维持保证金乘 1.05。各路径可能因余量重试出现不同请求日数。结果不能解释为强平概率或已经发生的亏损。</p>'+table('版本 请求日 首挂U 一小时后U 到期U 最差到期U 残单数',exposure)
        doc+='<h2>04　极端行情反证</h2><p>以 V18 清仓标的在首挂后 24 小时的跌幅定义危机。阈值 3%、5%、7% 分别有 14、10、5 个合并组。取触发起两期收益的并集，统计其中最差 20% 组合平均损失，相对 V18 的下降比例为正代表改善。最后一列仅将 2024-08-02 的报价还原。</p>'+table('版本 跌3% 跌5% 跌7% 跌5%撤8月2日后',shocks)
        doc+='<p>按清仓请求日期间隔 21 个共同收盘合并为 25 组，两成本平均现金贡献最大的组统一换回 V18，后续成交、成本和库存重新计算。没有删去市场收益。</p>'+table('版本 全期差U 撤8月2日 撤最佳组 撤前三组',outliers)
        doc+='<h2>05　稳健性</h2><p>窗口列依次为 126 和 252 期正倒排胜数。前三占比及撤前三按另一套原始 13 组历史区间统计。匹配、滚动、延迟与复利列为同条件下相对 V18 的 Calmar 差值。</p>'+table('版本 窗口胜数 前三占比 撤前三U 匹配 滚动 延迟 复利',checks)+'</section>'
    doc+="""<h2>规则与限制</h2><p>V18 目标归零时从原报价向卖一边界靠近 50%。V57 继续走剩余距离的一半。V58 近价与 V18 各一半。V59 在 08 时计算全组合压力占用 P 和清仓后可释放的压力 L，用 L / (L + max(0, 0.85 − P)) 分配近价比例，开盘各自保留余量。订单按整手拆分，共用对手方成交上限。极小单合并。历史盘口采用开价外一跳，触发条件要求整根分钟穿过报价。</p>
<p>V59 拆解对照包括只用压力释放或总占用、改为单一插值价格，以及只在全仓或单腿触发。使用既有分档快照，未计其他真实账户负债。主压成交参与率分别为 1% 与 0.5%。</p>
<aside>24 项新配置八块 PBO 全期 8.57%，无 HYPE 12.86%，有 HYPE 92.86%。历史可还原的 794 项截尾 PBO 为 5.71%，整体试验覆盖及独立前瞻仍不足。未采用低频保险豁免，未晋级。</aside>
<script>function swap(i){document.querySelectorAll('section').forEach((v,j)=>v.hidden=i!==j);document.querySelectorAll('button').forEach((v,j)=>v.setAttribute('aria-pressed',i===j))}</script></html>"""
    out=ROOT.parent/'backtest_catalog'/(ROOT18.name+'.html')
    atomic_write(out,doc.encode())
    atomic_write(out.with_suffix('.binding.json'),canonical(dict(sources=sources,html=digest(out),renderer=digest(Path(__file__)))))
    print(out)
if __name__=='__main__':run()
