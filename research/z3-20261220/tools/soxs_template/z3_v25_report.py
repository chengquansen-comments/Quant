"""Offline bilingual-identifier, Chinese report on portfolio recovery quotes."""
from .z3_v25_events_r2 import *
from .z3_downrisk_report import table
def run():
    sources={r.name:z.pool.shared.old.verified(r) for r in [ROOT18,FIX]}
    a=read_json(ROOT18/'results.json');e=read_json(FIX/'results.json')
    assert digest(ROOT18/'episodes.json')==a['episodes']
    assert read_json(FIX/'protocol.json')['data_visibility']['parent']==sources[ROOT18.name]
    rows=a['results'];names=[A,V17,V18,*GROUPS];v25,v26,v27,v28=GROUPS
    label=lambda k:k.split('@')[0].replace('Z3.V','V').replace('-u50','')
    doc="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Z3 研究｜清仓恢复时要不要分两档买入</title>
<style>body{margin:auto;padding:3vw;max-width:1080px;color:#18364c;background:#f5f6f2;font:16px/1.65 system-ui,sans-serif}h1{font-size:clamp(25px,4vw,40px);margin:6px 0}h2{margin:32px 0 12px}b,small,summary{color:#086459}summary{cursor:pointer}div{overflow:auto;margin-bottom:16px}table{background:white;width:100%;border-spacing:0;font-size:14px;white-space:nowrap;font-variant-numeric:tabular-nums}th,td{padding:9px;text-align:right;border-bottom:1px solid #e4e6e6}th{color:white;background:#154456}td:first-child,th:first-child{text-align:left}tr:hover{background:#ddf6f0}nav{position:sticky;top:0;background:#f5f6f2;padding:12px 0}button{font:inherit;background:#fff;border:1px solid #176660;color:#176660;padding:6px 14px;cursor:pointer}button[aria-pressed=true]{background:#176660;color:white}aside{background:#e1efe9;padding:15px}details{margin-top:14px}</style>
<small>策略研究　/　Z3.73-20　/　V25 – V28　/　2026.12.23</small>
<h1>清仓恢复时，分两档买入能减少踏空吗？</h1>
<aside><b>保留 V18 研究候选。</b> 36 次恢复中，V26 将一半挂在影子买价，另一半等待回落。主成本首轮名义成交覆盖比 V25 提高 1.66 个百分点，全期少赚 2,842 U。分档没有改善收益回撤比。V25 的简化方案接近 V18，仍缺少跨期优势。</aside>
<p>2021-10-06 至 2026-12-22，固定 75,000 USDT 执行，收益指数逐期复合。2025-09-05 纽约收盘切分，前 982 期无 HYPE，后 326 期有 HYPE。库存连续，分段回撤重置高水位。V7 冻结日收益代理。无实盘委托。</p>
<nav><button onclick="swap(0)" aria-pressed="true">主成本 10 bp</button><button onclick="swap(1)" aria-pressed="false">压力成本 30 bp</button></nav>"""
    for c in COST:
        doc+='<section'+(' hidden' if c=='stress' else '')+'>'
        def show(keys):
            vals=[]
            for k in keys:
                v=rows[k][c]['fixed']
                vals.append([label(k),f"{v['cagr']:.2%}",f"{v['calendar_dd']:.3%}",f"{v['calmar']:.3f}",f"{v['pnl']-rows[A][c]['fixed']['pnl']:+,.0f}",f"{v['pnl']-rows[V18][c]['fixed']['pnl']:+,.0f}",f"{v['restart']['full']['covered']:.2%}"])
            return table('版本 年化 逐日回撤 Calmar 对84差U 对18差U 恢复覆盖',vals)
        doc+='<h2>01　组合比较</h2><p>V17 仅加快主动加仓，V18 另对所有首建等待。V25 只在全加密目标从零恢复时等待。V26 两档，V27 按原因，V28 按 BTC 回升程度。恢复覆盖仅统计恢复第一轮空库存买单，按请求名义加权。</p>'+show(names)
        doc+='<details><summary>全部邻档与对照</summary>'+show(list(NEW))+'</details>'
        vals=[];risk=[]
        for k in names:
            v=rows[k][c]['fixed'];line=[label(k)]
            for ph in ('pre','post'):
                b=v['phase'][ph]
                line.extend([f"{b['cagr']:.2%}",f"{b['calendar_dd']:.2%}",f"{b['pnl']-rows[V18][c]['fixed']['phase'][ph]['pnl']:+,.1f}"])
            vals.append(line)
            risk.append([label(k),f"{v['sharpe']:.3f}",f"{v['sortino']:.3f}",v['dd10'],v['duration'],f"{v['cvar95']:.2%}",f"{v['gross']:.2%}",f"{v['turn']:.2f}",f"{v['fees']:,.0f}",f"{v['capture']:.2%}"])
        doc+='<h2>02　分篮子对 V18</h2>'+table('版本 无HYPE年化 回撤 差U 有HYPE年化 回撤 差U',vals)
        doc+='<details><summary>风险与成本</summary>'+table('版本 Sharpe Sortino 10%回撤次数 持续期 CVaR95 平均敞口 换手 费用U 上涨捕获',risk)+'</details>'
        doc+='<h2>03　反弹出现后，分档补到多少收益？</h2><p>按北京 08 时至下次纽约共同收盘的恢复币篮涨跌事后分组，并检验最长三期，遇下次恢复或清仓截断。按恢复日原目标分配权重。统计各窗口内相对 V25 的组合现金差，正数代表多赚或少亏。窗口外库存影响不在本表中。标签不用于报价。</p>'
        vals=[]
        for lab,name in [('full','全段'),('pre','无 HYPE'),('post','有 HYPE')]:
            for h,t in [('one','一期'),('three','最多三期')]:
                for u,l in [('up','上涨'),('down','非上涨')]:
                    v=a['episode_summary'][c][lab+'/'+h+'/'+u]
                    vals.append([name,t,l,v['n'],*[f"{v['delta'][k]:+,.1f}" for k in [v26,v27,v28]]])
        doc+=table('区间 期限 方向 次数 V26差U V27差U V28差U',vals)
        causes={'native':'JM8 原生','margin':'保证金保护','pressure':'底部跌压'}
        vals=[]
        for n,txt in causes.items():
            k=variant('27-'+n)
            col=[txt]
            for ph in ('pre','post'):
                subset=[x0 for x0 in e['rebounds'][c] if (x0['resume']<HYPE)==(ph=='pre') and x0['cause']==n]
                gap=rows[k][c]['fixed']['phase'][ph]['pnl']-rows[V17][c]['fixed']['phase'][ph]['pnl']
                col.extend([len(subset),f'{gap:+,.1f}' if subset else '—'])
            vals.append(col)
        doc+='<h2>04　按最先归零的机制拆解</h2><p>仅对指定原因的恢复等待，与只加快主动加仓的 V17 比较。两档成本下均有 30 次原生、4 次保证金保护、2 次跌压触发的归零。周线最高保留 10% 现金，无法独自清仓。空仓期内有周线保护的 3 次和出现跌压清空的 5 次作为重叠标签，不能叠加计数。</p>'+table('原因 无HYPE次数 等待增量U 有HYPE次数 等待增量U',vals)
        detail=[]
        for row in e['rebounds'][c]:
            one=row['windows']['one'];change=one['profits'][v26]-one['profits'][v25]
            detail.append([row['exit'],row['resume'],causes[row['cause']],f"{row['btc_rise']:.2%}",f"{one['move']:.2%}",f'{change:+.2f}'])
        doc+='<details><summary>全部 36 次恢复</summary>'+table('归零 收盘恢复 归因 BTC自低点回升 一期币篮 V26对25差U',detail)+'</details>'
        vals=[];audit=[]
        for k in GROUPS:
            m=e['tests'][k]
            vals.append([label(k),label(m['reference']),*[f'{v:+,.1f}' for v in m[c]['full']]])
            q=a['audits']['v18'+k][c]
            wins=' · '.join(str(s['wins'])+'/'+str(s['count']) for s in q['windows'].values())
            audit.append([label(k),wins,f"{q['top']['delta']:+,.1f}",f"{q['matched']:+.3f}",f"{q['sensitivity']['delay']:+.3f}",f"{q['walk']['calmar_delta']:+.3f}"])
        doc+='<h2>05　恢复组撤销与稳健性</h2><p>将恢复间隔不超过五个共同收盘的事件合并，得到 28 组。按两档成本平均现金贡献选最多三组，只换回对照报价，后续库存和成交全部重算。</p>'+table('版本 对照 全期差U 撤最佳后 撤前三后',vals)
        doc+='<p>以下统一对 V18，窗口为 126 期首尾和 252 期首尾。撤前三采用原 13 个历史区间。匹配、延迟一轮与滚动选型均为共同收盘 Calmar 差。</p>'+table('版本 窗口胜数 撤前三差U 匹配差 延迟差 滚动差',audit)+'</section>'
    doc+="""<h2>报价和模拟边界</h2><p>共同日收盘决策，北京 08 时挂单，美股开盘重报余量，每轮最长 24 小时。当期已有仓且目标上调时，买价按 V18 向被动边界靠近一半。恢复后首次买入使用三日波动率乘 30%，取与影子报价较低者，慢价距离限制 0.1% 至 2%。V26 按手数拆为 25%、50%、75% 的近价份额，剩余挂慢价，分钟容量共享，近价优先。极小单合并。V27 原生全慢，另外两类拆单。V28 近价份额由 BTC 空仓期自最低收盘的对数涨幅除同期日收益平方和根、经 tanh 压缩后决定。卖出沿用影子。</p>
<aside>新试验族八块 PBO 为 42.86%，有 HYPE 段为 78.57%。累计历史可还原 686 项的截尾 PBO 为 5.71%，历史覆盖和独立前瞻仍不足。首版事件撤销误将前三组同时用于最佳单组，已分别重放并与逐组撤销逐期核验。复核结果以第二版为准。保留 Z3.84 影子，V18 继续研究，均无自动交易。</aside>
"""+"""<script>function swap(i){document.querySelectorAll('section').forEach((v,j)=>v.hidden=i!==j);document.querySelectorAll('button').forEach((v,j)=>v.setAttribute('aria-pressed',i===j))}</script></html>"""
    out=ROOT.parent/'backtest_catalog'/(ROOT18.name+'.html')
    atomic_write(out,doc.encode())
    atomic_write(out.with_suffix('.binding.json'),canonical(dict(sources=sources,html=digest(out),renderer=digest(Path(__file__)))))
    print(out)
if __name__=='__main__':run()
