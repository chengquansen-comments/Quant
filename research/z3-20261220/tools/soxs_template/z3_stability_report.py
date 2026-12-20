from .z3_stability99 import *
from . import z3_stability_check as check,z3_stability_blocks as test
def run():
    folders=[first.OUT,OUT,check.CHECK,test.CHECK2]
    evidence={r.name:z.pool.shared.old.verified(r) for r in folders}
    doc=['''<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Z3.84 抗过拟合复核</title>
<style>body{font:16px/1.7 system-ui;color:#14354a;background:#f1f5f7;margin:24px auto;max-width:1190px;padding:0 14px}header,section{padding:15px 22px;border-radius:14px;background:white;margin:15px 0}header{background:#133650;color:white}h1{font-size:26px}h2{color:#00645b;font-size:20px}button,summary{cursor:pointer;font-weight:bold;padding:10px;border:none}button{background:#deeee9}button.on{background:#007264;color:white}div{overflow:auto}table{width:100%;border-collapse:collapse;font-size:14px;white-space:nowrap}td,th{text-align:right;border-bottom:1px solid #dbe5ec;padding:7px}td:first-child{text-align:left}th{background:#e3f1ef}tr:hover{background:#fff2d3}</style>
<header>2021-10-06 至 2026-12-18　/　75,000 USDT 固定执行
<h1>把整仓保护与单币退出分开</h1>保留 Z3.84 正式影子。Z3.99-half-50 的增量较分散，但压力回撤更深，延迟和邻档未过。前瞻仅用已有双报价核验。</header>
<button class=on onclick="swap(0)">主成本 · 10 基点</button> <button onclick="swap(1)">压力成本 · 30 基点</button>
<script>function swap(n){document.querySelectorAll('article').forEach((v,i)=>v.hidden=i!==n);document.querySelectorAll('button').forEach((v,i)=>v.className=i===n?'on':'')}</script>''']
    def table(head,rows):
        def row(v,tag):return '<tr>'+''.join(f'<{tag}>{x0}</{tag}>' for x0 in v)+'</tr>'
        doc.append('<div><table>'+row(head.split(),'th')+''.join(row(v,'td') for v in rows)+'</table></div>')
    def pct(u):return '—' if u is None else f'{u:.2%}'
    def num(u):return '—' if u is None else f'{u:.3f}'
    def diff(u):return f'{u:+,.0f}'
    data=[read_json(r/'results.json') for r in folders]
    allrows=data[0]['results']|data[1]['results']
    keys=CONTROLS+first.CENTERS+CENTERS
    labels=dict(zip(keys,['原挂法','84 影子','95 三档','96 风险限距','97 双向限距','98 加仓限距','99 整仓半程','99 整仓贴近','99 整仓拆分']))
    for c in COST:
        doc.append('<article'+(' hidden' if c=='stress' else '')+'>')
        t={k:v[c] for k,v in allrows.items()}
        st={k:v['fixed'] for k,v in t.items()}
        def audit(k,ctrl):return data[int(k in CENTERS)]['audits'][k][ctrl]
        doc.append('<section><h2>01　整段结果</h2>卖单的整仓退出指全部加密目标同时为零。99 半程只取消局部退出时的加速，其余与84一致。共同收盘收益复合成年化指数，最大回撤按自然日权益，Calmar 按共同收盘。现金差为每个共同收盘重置本金后的累计差。')
        table('版本 年化 最大回撤 Calmar 减仓覆盖 总覆盖 平均名义 ≥10%段数 水下期 相对84净差U',[[labels[k],pct(v['cagr']),pct(v['calendar_dd']),num(v['calmar']),pct(v['exit']['coverage']),pct(v['all']['coverage']),pct(v['gross']),v['dd10'],v['duration'],diff(v['pnl']-st[A]['pnl'])] for k in keys for v in [st[k]]])
        doc.append('<details><summary>21个新配置及两个对照</summary>')
        table('版本 累计指数收益 年化 回撤 夏普 Sortino 尾部均损 上涨捕获 换手倍数 现金净盈亏U 成交费U',[[k,pct(v['total']),pct(v['cagr']),pct(v['calendar_dd']),num(v['sharpe']),num(v['sortino']),pct(v['cvar95']),pct(v['capture']),num(v['turn']),round(v['pnl']),round(v['fees'])] for k,v in st.items()])
        doc.append('</details></section><section><h2>02　撤销增量贡献与稳健性</h2>13个危机与恢复段按主压力两档的平均对数增量排序。将最多三个正贡献段恢复为对应对照报价，重新计算库存、成交和费用。窗口胜数按126和252期首尾分列。')
        for ctrl in (LABEL,A):
            doc.append('<h3>相对'+labels[ctrl]+'</h3>')
            rows=[]
            for k in keys:
                if k==ctrl or k==LABEL:continue
                m=audit(k,ctrl)[c];j=m['concentration']
                wins=[m['windows'][str(h)+'-'+side]['wins'] for h in (126,252) for side in ('head','tail')]
                rows.append([labels[k],pct(j['top1']),pct(j['top3']),num(j['effective']),pct(j['negative_sum']),diff(m['top3']['pnl']-st[ctrl]['pnl']),pct(m['top3']['calendar_dd']),'/'.join(map(str,wins[:2])),'/'.join(map(str,wins[2:]))])
            table('策略 最大段 前三段 有效正段 负贡献对数差 撤销后净差U 撤销后回撤 半年胜数各9 年度胜数各4',rows)
            table('双成本 全期 等名义 延迟 126 252 集中度 邻档 撤最佳 时序 经济门槛',[[labels[k],*[audit(k,ctrl)['decision']['gates'][j] for j in ('full','matched','delay','126','252','concentration','neighbors','omit_best','walk_forward','original_limits')]] for k in keys[2:]])
        doc.append('</section><section><h2>03　执行扰动与分段重抽</h2>逐币反证仅将该币报价恢复原价，保留其他币候选报价。下表各单元为共同 Calmar。')
        table('策略 5万 10万 复利 延迟一日 半量 慢成交 2bp穿价 5bp穿价 撤SOL',[[labels[k],*[num(t[k][tag]['calmar']) for tag in ('small','large','compound','delay','thin','slow')],*[num(data[2]['results'][k][c][tag]['calmar']) for tag in ('buffer2','buffer5','SOL')]] for k in keys])
        doc.append('<p>一万次循环分块配对重抽，列全期现金差的95%经验区间。区间跨零说明优势对样本组合敏感，不是未来盈利概率。未校正重复搜索。</p>')
        table('比较 21期块 63期块 126期块',[[name,*[' 至 '.join(diff(v) for v in row[str(i)]['interval']) for i in (21,63,126)]] for name,row in data[3]['bootstrap'][c].items()])
        doc.append('</section></article>')
    doc.append('<section><h2>04　历史口径和结论</h2>95加密风险减仓分三档，首挂和开盘各自重分余量，共享分钟上限；96至98将盘口距离限制在原计划偏离的一定比例内。99局部清仓不改，整仓分别靠近50%、100%或分三档。其邻档扰动只针对部分减仓。95最小名义回退单列。纽约共同日线授权，北京08与开盘被动限价，分钟量参与率1%或0.5%，V7采用日收益代理。无真实排队证据。<p>累计353条可恢复历史路径八块PBO 12.86%，第二轮9个新增配置八块22.86%，六块25%。历史不完整，拒绝只按低PBO升级。没有独立前瞻，正式及影子均未变更。</p></section></html>')
    dest=ROOT.parent/'backtest_catalog'/'z3-stability95-99.html'
    atomic_write(dest,'\n'.join(doc).encode())
    atomic_write(dest.with_suffix('.binding.json'),canonical(dict(script=digest(Path(__file__)),report=digest(dest),evidence=evidence,status='research_only')))
if __name__=='__main__':run()
