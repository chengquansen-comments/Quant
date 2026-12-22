"""Compare both historical baskets. All rows use the frozen continuous ledger."""
from .z3_quality_segments import *
from .z3_downrisk_report import table
def run():
    a=read_json(SEG/'results.json')
    sources={SEG.name:z.pool.shared.old.verified(SEG)}
    for s in STUDIES:sources[s.OUT.name]=z.pool.shared.old.verified(s.OUT)
    for n,h in read_json(SEG/'protocol.json')['data_visibility']['parents'].items():assert h==sources[n]
    doc="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Z3 研究｜HYPE 入篮前后分段</title>
<style>body{margin:auto;padding:3vw;max-width:1080px;color:#18364c;background:#f5f6f2;font:16px/1.65 system-ui,sans-serif}h1{font-size:clamp(25px,4vw,40px);margin:6px 0}h2{margin:32px 0 12px}b,small,summary{color:#086459}summary{cursor:pointer}div{overflow:auto;margin-bottom:16px}table{background:white;width:100%;border-spacing:0;font-size:14px;white-space:nowrap;font-variant-numeric:tabular-nums}th,td{padding:9px;text-align:right;border-bottom:1px solid #e4e6e6}th{color:white;background:#154456}td:first-child,th:first-child{text-align:left}tr:hover{background:#ddf6f0}nav{position:sticky;top:0;background:#f5f6f2;padding:12px 0}button{font:inherit;background:#fff;border:1px solid #176660;color:#176660;padding:6px 14px;cursor:pointer}button[aria-pressed=true]{background:#176660;color:white}aside{background:#e1efe9;padding:15px}details{margin-top:14px}</style>
<small>策略研究　/　Z3.73-20　/　H15 – H24　/　2026.12.23</small>
<h1>HYPE 入篮前后，防守效果分化</h1>
<aside>无 HYPE 段没有一个配置能在两种成本下同时保住年化、降低回撤。有 HYPE 段有 22 个。50 个配置包含邻档，互有关联。两个阶段的市场环境也变了，无法单独识别 HYPE 的因果影响。</aside>
<p>正式 Z3.73-20。原 BTC 与 V7 持续运行。2025-09-05 纽约收盘首次出现 HYPE 目标，截至该收盘的收益归前段，下一期起归后段。按日重置 75,000 USDT 执行规模，年化由净收益指数计算，现金差按每日损益累加。库存连续，段内重置高水位。主表为预定 21 日中心版本。</p>
<nav><button aria-pressed="true" onclick="swap(0)">主成本 10 bp</button><button aria-pressed="false" onclick="swap(1)">压力成本 30 bp</button></nav>"""
    for c in COST:
        doc+='<section'+(' hidden' if c=='stress' else '')+'>'
        for phase,label in [('pre','无 HYPE · ETH、SOL · 2021-10-06 至 2025-09-05 · 982 期'),('post','有 HYPE · ETH、SOL、HYPE · 2025-09-05 至 2026-12-22 · 326 期')]:
            d0=a['results'][phase]
            doc+=f'<h2>{label}</h2>'
            rows=[];audit=[];alt=[]
            for k in [REF,*MIDS]:
                v=d0[k][c];n=k.split('-p')[0].split('@')[0]
                rows.append([n,f"{v['cagr']:.2%}",f"{v['calendar_dd']:.3%}",f"{v['calmar']:.3f}",f"{v['pnl']:,.0f}",f"{v['delta']:+,.2f}",f"{v['gross']:.2%}"])
                if k==REF:continue
                wins=' · '.join(str(q['wins'])+'/'+str(q['count']) for q in v['windows'].values())
                t=v['concentration']['best'];omit=v['omit'].get(t)
                audit.append([n,wins,f"{v['matched_delta']:+.3f}",t or '—',f"{omit['delta']:+.2f}" if omit else '—',f"{omit['calmar']:.4f}" if omit else '—'])
                if 'alternate' in v:
                    alt.append([n,f"{v['delta']:+.2f}",f"{v['alternate']['delta']:+.2f}",*[f"{z0:+.1f}" for z0 in v['post_amounts'][1:4]]])
            doc+=table('版本 年化 逐日回撤 Calmar 现金损益U 相对正式U 平均敞口',rows)
            doc+=f"<p>50 项双成本八块 PBO {a['pbo'][phase]['8']['pbo']:.2%}。窗口按 126 首尾、252 首尾排列，前段窗口和 PBO 扣原预热 126 期，后段沿用已有预热。撤销按相对对数财富最大正贡献段，改回正式目标并重放。匹配差为相对平均敞口匹配对照的 Calmar 差。</p>"
            doc+=table('版本 窗口胜数 匹配差 撤销段起点 撤后差U 撤后Calmar',audit)
            if alt:
                doc+='<details><summary>核对入篮后才启用的结果 · USDT</summary><p>切换版入篮前使用正式持仓，最后三列仅列切换版各币交易损益差，资金费和交易费另计。</p>'+table('版本 连续差 切换差 ETH SOL HYPE',alt)+'</details>'
        doc+='</section>'
    doc+="""<h2>解释边界</h2><p>H15 正动量，H16 趋势效率与利润保留，H17 高点回落减仓，H18 叠加 H16，H19 按 H17 同额分摊，H20 负动量减仓。H21、H22 在波动扩张时分别启用回落与负动量防守，H23 按 H22 同额分摊，H24 为低波动对照。</p>
<p>H20 撤销的是 2026-07-09 至样本末的整段策略变化，保留这段行情。后段只有两个 126 期窗口和一个 252 期窗口。PBO 仅作已见样本诊断，未通过独立前瞻。初始配额与风险预算沿用原路径。北京时间 08:00 被动挂单模拟，分钟只判定成交。V7 采用冻结日收益代理。Calmar 使用共同收盘回撤。</p>
<script>function swap(i){document.querySelectorAll('section').forEach((v,j)=>v.hidden=i!==j);document.querySelectorAll('button').forEach((v,j)=>v.setAttribute('aria-pressed',i===j))}</script></html>"""
    out=ROOT.parent/'backtest_catalog'/(SEG.name+'.html')
    atomic_write(out,doc.encode())
    atomic_write(out.with_suffix('.binding.json'),canonical(dict(sources=sources,html=digest(out),renderer=digest(Path(__file__)))))
    print(out)

if __name__=='__main__':run()
