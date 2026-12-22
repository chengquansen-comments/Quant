"""Report from public-price simulations only. Never load exchange records here."""
from .z3_v29_events import *
from .z3_downrisk_report import table
def run():
    sources={s.name:z.pool.shared.old.verified(s) for s in (ROOT18,EX)}
    data=read_json(ROOT18/'results.json')
    ch=read_json(EX/'results.json')['results']
    names=[A,V18,*GROUPS];rows=data['results'];audit=data['audits']
    label=lambda k:k.split('@')[0].replace('Z3.V','V').replace('-q100','')
    dates=read_json(EX/'ledger.json')['dates']
    streak={}
    for k in names:
        for c in COST:
            trace=load0(k,c)['stats']['trace']
            np.testing.assert_array_equal(load0(k,c)['path']['nav'],read_json(ROOT18/'ledger.json')['paths'][k][c]['nav'])
            previous={};counts=[]
            for i,j,cat,gap,amt,l,left,*_ in trace:
                if amt<=0:continue
                last=previous.get(j,(-2,0))
                age=(last[1]+1 if i==last[0]+1 else 1) if left>=amt-1e-5 else 0
                if age>=2:counts.append((age,dates[i],j))
                previous[j]=i,age
            streak[k,c]=counts
    doc="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Z3 研究｜跨周末挂单与异常行情</title>
<style>body{margin:auto;padding:3vw;max-width:1080px;color:#18364c;background:#f5f6f2;font:16px/1.65 system-ui,sans-serif}h1{font-size:clamp(25px,4vw,40px);margin:6px 0}h2{margin:32px 0 12px}b,small,summary{color:#086459}summary{cursor:pointer}div{overflow:auto;margin-bottom:16px}table{background:white;width:100%;border-spacing:0;font-size:14px;white-space:nowrap;font-variant-numeric:tabular-nums}th,td{padding:9px;text-align:right;border-bottom:1px solid #e4e6e6}th{color:white;background:#154456}td:first-child,th:first-child{text-align:left}tr:hover{background:#ddf6f0}nav{position:sticky;top:0;background:#f5f6f2;padding:12px 0}button{font:inherit;background:#fff;border:1px solid #176660;color:#176660;padding:6px 14px;cursor:pointer}button[aria-pressed=true]{background:#176660;color:white}aside{background:#e1efe9;padding:15px}details{margin-top:14px}</style>
<small>策略研究　/　Z3.73-20　/　V29 – V34　/　2026.12.23</small>
<h1>挂满 24 小时，还要继续等吗？</h1>
<aside><b>保留 V18 的 24 小时规则。</b> V29 原价续挂在较早的无 HYPE 段获利，但在入篮后小幅落后。按新增成交日期撤销贡献最大的三组后，两档成本下均转负。研究仅比较模拟报价规则，没有改变正式版或影子版。</aside>
<p>固定 75,000 U 执行规模。2021-10-06 至 2026-12-22，共 1,308 期。纽约共同收盘定目标，北京 08 时首挂。下次美股开盘在首挂 24 小时之后才改变余量处理。终止时点最晚为下一轮 08 时提交前。没有新的盘中或周末买卖信号。V7 冻结日收益代理。</p>
<nav><button aria-pressed="true" onclick="swap(0)">主成本 10 bp</button><button aria-pressed="false" onclick="swap(1)">压力成本 30 bp</button></nav>
"""
    for c in COST:
        doc+='<section'+(' hidden' if c=='stress' else '')+'>'
        doc+='<h2>01　完整组合</h2><p>V29 延续原价。V30 到期先撤、下个美股开盘按原收盘锚价和 V18 规则重挂。V31 先续挂再于开盘重报。V32 仅续买单，V33 仅续卖单。V34 与 V30 同时重报，但重设锚价到美股开盘时行情。主档保留全部余量，q50、q75 分别只保留一半和四分之三。</p>'
        def overview(ids):
            body=[]
            for k in ids:
                v=rows[k][c]['fixed'];b=rows[V18][c]['fixed']
                body.append([label(k),f"{v['cagr']:.2%}",f"{v['calendar_dd']:.3%}",f"{v['calmar']:.3f}",f"{v['pnl']-b['pnl']:+,.0f}",f"{v['all']['coverage']:.2%}",f"{v['gross']:.2%}"])
            return table('版本 年化 逐日回撤 Calmar 相对V18差U 名义覆盖 平均敞口',body)
        doc+=overview(names)+'<details><summary>全部参数</summary>'+overview(NEW)+'</details>'
        phase=[];risks=[];tail=[];omits=[];stresses=[]
        for k in names:
            v=rows[k][c]['fixed'];b=rows[V18][c]['fixed']
            parts=[label(k)]
            for ph in ['pre','post']:
                y=v['phase'][ph]
                parts.extend([f"{y['cagr']:.2%}",f"{y['calendar_dd']:.2%}",f"{y['pnl']-b['phase'][ph]['pnl']:+,.0f}"])
            phase.append(parts)
            risks.append([label(k),f"{v['sharpe']:.3f}",f"{v['sortino']:.3f}",v['dd10'],v['duration'],f"{v['cvar95']:.2%}",f"{v['fees']:,.0f}",f"{v['turn']:.2f}",f"{v['capture']:.2%}"])
            cc=streak[k,c]
            x1,x0=[item['expiry']['full'] for item in (v,b)]
            tail.append([label(k),len(cc),max([x[0] for x in cc] or [0]),f"{x1['up_net']-x0['up_net']:+,.0f}",f"{x1['down_net']-x0['down_net']:+,.0f}",x1['count']])
            if k not in GROUPS:continue
            u=ch[k];q0=u[c];r=audit[k][c]
            omits.append([label(k),len(u['groups']),*[f"{q0[s0][0]:+,.0f}" for s0 in ('fixed','best1','best3')],dates[u['peak']],dates[u['low']]])
            wins=' · '.join(str(z0['wins'])+'/'+str(z0['count']) for z0 in r['windows'].values())
            stresses.append([label(k),wins,f"{r['matched']:+.3f}",f"{r['walk']['calmar_delta']:+.3f}",*[f"{r['sensitivity'][t0]:+.3f}" for t0 in ('delay','compound','touch','immediate','buffer')]])
        doc+='<details><summary>风险与成本</summary>'+table('版本 Sharpe Sortino 10%回撤次数 持续期 CVaR95 费用U 换手倍数 上涨捕获',risks)+'</details>'
        doc+='<h2>02　按 HYPE 入篮日分段</h2><p>截至 2025-09-05 共同收盘归前段 982 期，其后为 326 期。仓位连续，段内重置高水位。</p>'+table('版本 无HYPE年化 回撤 对V18差U 有HYPE年化 回撤 对V18差U',phase)
        doc+='<h2>03　踏空与买入后的继续下跌</h2><p>把 V18 的买入请求按首挂至下一共同收盘的币价变动排序，使用先前三日波动率和时长平方根标准化。上下各 5% 对应的共同收盘区间去重后，比较同窗组合现金差。连空记录同币连续两轮及以上整单零成交，从第二轮起逐轮计。新增笔数为 24 小时后有成交的请求数。</p>'+table('版本 连空记录 最长连空 上涨尾部差U 下跌尾部差U 新增笔数',tail)
        m=data['tails'][c]['full'];u=m['worstMiss'];v=m['worstFill']
        doc+=f"""<p>V18 有 {m['total']} 笔合格买入请求，每端取 {m['n']} 笔。最大踏空估值为 {u['signal']} 的 {u['symbol']}，约 {u['miss']:,.0f} U，按未买数量乘首挂至收盘价差估算。最大买后浮亏为 {v['signal']} 的 {v['symbol']}，约 {v['mtm']:,.0f} U。以上为单笔估值，不能视为可实现收益或直接叠加到账本。</p>"""
        doc+='<h2>04　撤掉关键行情</h2><p>新增成交的信号日相隔五个共同收盘以内合并；按双成本现金贡献撤销报价变化，其他成交和库存重算。极值日按新增成交到下轮 08 前的估值选取，表中列的是原始信号日期。</p>'+table('版本 组数 现金差U 撤最佳 撤前三 最有利日 最不利日',omits)
        doc+='<h2>05　稳健性</h2><p>对 V18。窗口依次为 126 期正倒排、252 期正倒排。其余列为同口径 Calmar 差。复利执行从历史起点启动。触穿放宽为分钟内穿过限价，宽松再计入首分钟，加严要求整根分钟多穿 5 bp。</p>'+table('版本 窗口胜数 匹配 滚动 延迟 复利 触穿 宽松 加严',stresses)+'</section>'
    doc+="""<aside>新增 18 项配置的全期八块 PBO 为 92.86%，有 HYPE 段 94.29%。历史累计可重建 704 项截尾 PBO 为 5.71%，覆盖不全，未获独立前瞻认证。仅使用模拟账本。实单校准保留在本机，未上传账户记录。</aside>
<p>分钟模拟排除各新挂阶段首尾分钟，续挂时不重开订单，按主压 1% 和 0.5% 的对手成交量估算。未复原真实队列，未授权任何实际延长、追价或下单。</p>
"""+"""<script>function swap(i){document.querySelectorAll('section').forEach((v,j)=>v.hidden=i!==j);document.querySelectorAll('button').forEach((v,j)=>v.setAttribute('aria-pressed',i===j))}</script></html>"""
    out=ROOT.parent/'backtest_catalog'/(ROOT18.name+'.html')
    atomic_write(out,doc.encode())
    atomic_write(out.with_suffix('.binding.json'),canonical(dict(sources=sources,html=digest(out),renderer=digest(Path(__file__)))))
    print(out)
if __name__=='__main__':run()
