from .z3_budget79_audit import *
from . import z3_budget79_mechanism as mech,z3_budget79_leg as leg
from html import escape
def generate():
    evidence={a.name:z.pool.shared.old.verified(a) for a in (OUT,AUD,sz.CHECK,mech.CHECK,leg.CHECK)}
    phases=read_json(AUD/'ledger.json')['phase']
    r=read_json(AUD/'results.json')
    def result(folder):return read_json(folder/'results.json')['results']
    sizes=result(sz.CHECK);special=result(mech.CHECK);pieces=result(leg.CHECK)
    for c,t in result(ROOT/'z3-budget-79-equal-retry_20261220').items():
        for k,v in t.items():assert v['ending']==sizes[c]['100000-'+k]['ending']
    doc=['''<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Z3.78—79 ｜ 同期篮子与成交容量</title><style>body{margin:3% auto;max-width:1160px;background:#f1f5f6;color:#183547;padding:0 15px;font:16px/1.75 system-ui}
header,section{padding:18px 24px;border-radius:14px;margin:12px 0;background:white}header{background:#113549;color:white}h1{font-size:26px}h2,summary{color:#006859}div{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px}td,th{white-space:nowrap;padding:7px 9px;text-align:right;border-bottom:1px solid #dbe5ea}td:first-child,th:first-child{text-align:left}th,button{background:#e2f1ee}tr:hover{background:#fff2d5}button,summary{font-weight:bold;cursor:pointer;padding:10px;border:none;border-radius:8px}button.on{color:white;background:#006859}small{color:#426073}</style>
<header>2025-09-05 至 2026-12-10 ｜ 318 个纽约共同收盘收益<h1>Z3.78 / 79　HYPE、账户规模和额外预算</h1>连续账本中，含 HYPE 组合的额外预算回报较弱，但回撤较浅。相同小本金下两篮子均获益。模拟成交容量可以解释大部分规模差异，尚不能据此删除 HYPE 或提高实盘杠杆。</header>
<button class=on onclick="pick(0)">主成本 · 10 基点</button> <button onclick="pick(1)">压力成本 · 30 基点</button>
<script>function pick(i){document.querySelectorAll('article').forEach((v,j)=>v.hidden=i!==j);document.querySelectorAll('button').forEach((v,j)=>v.className=i===j?'on':'')}</script>''']
    def table(head,rows):
        def row(v,tag):return '<tr>'+''.join(f'<{tag}>{escape(str(x))}</{tag}>' for x in v)+'</tr>'
        doc.append('<div><table>'+row(head.split(),'th')+''.join(row(v,'td') for v in rows)+'</table></div>')
    def section(s):doc.append('<section><h2>'+s+'</h2>')
    def detail(s):doc.append('<details><summary>'+s+'</summary>')
    def pct(v):return '—' if v is None else f'{v:.2%}'
    def num(v):return '—' if v is None else f'{v:.2f}'
    def label(h):return '含 HYPE' if h else '无 HYPE'
    def rel(t,h,v):return t[idof(h,v)]['ending']/t[idof(h,0)]['ending']-1
    def keyset(c,size):return {k: sizes[c][str(size)+'-'+k] for h in (True,False) for u in [-1,*MAIN] for k in [idof(h,u)]}
    for c in ('main','stress'):
        doc.append('<article'+(' hidden' if c=='stress' else '')+'>')
        a=phases[c]['post']
        section('01　连续复利账本')
        doc.append('<p>从2021-10-06的10万 USDT 连续运行至入篮日。同档两篮子的净值在分叉前逐日相同，不同档的起始权益不同。0%保留下行防守，仅取消正向放大。增量为同篮子相对0%的终值变化，回撤为自然日，Calmar 采用共同收盘。</p>')
        table('篮子 上限 分叉时权益U 累计 年化 回撤 Calmar 增量 平均名义 ≥10%回撤段',[[label(h),str(u)+'%' if u>=0 else 'Z2规则',f"{v['start']:,.0f}",pct(v['total']),pct(v['cagr']),pct(v['calendar_dd']),num(v['calmar']),pct(v['relative']) if u>=0 else '—',pct(v['gross']),v['dd10']] for h in (True,False) for u in [-1,*MAIN] for v in [a[idof(h,u)]]])
        detail('全部邻档、风险与费用')
        table('版本 夏普 Sortino 最差5%均损 最长水下期 上涨捕获 换手倍数 交易费U 资金费净额U 加密资金占比',[[k,num(v['sharpe']),num(v['sortino']),pct(v['cvar95']),v['duration'],pct(v['capture']),num(v['turnover']),round(v['fees']),round(v['funding']),pct(v['crypto_share'])] for k,v in a.items()])
        doc.append('上涨捕获相对各篮子0%版。显式费用仅计模拟成交腿。</details></section>')
        section('02　相同起始权益，保留信号预热')
        doc.append('<p>按 Z3.62.2 在入篮日重新初始化目标仓位，没有继承旧单。此处的结果与连续账本分别解读。下表最后两列为20%和60%相对0%的终值增量在含 HYPE 减无 HYPE 后的差，单位为百分点。</p>')
        table('起始本金 篮子 10%增量 20%增量 60%增量 60%成交覆盖 20%差 60%差',[[size,label(h),*[pct(rel(t,h,u)) for u in MAIN[1:]],pct(t[idof(h,60)]['all']['coverage']),*[f'{100*(rel(t,True,u)-rel(t,False,u)):+.2f}' if h else '—' for u in (20,60)]] for size in (100000,1000000,4000000) for t in [keyset(c,size)] for h in (True,False)])
        detail('重开后各档收益、回撤及成交覆盖')
        table('本金 篮子 上限 累计 回撤 Calmar 成交覆盖 受限决策数',[[size,label(h),u,pct(v['total']),pct(v['calendar_dd']),num(v['calmar']),pct(v['all']['coverage']),v['blocked']] for size in (100000,1000000,4000000) for h in [True,False] for u in MAIN for v in [keyset(c,size)[idof(h,u)]]])
        doc.append('</details></section>')
        section('03　反证与归因')
        table('无HYPE本金 上限 前318期增量 后318期增量',[[size,u,pct(rel(special['before'+str(size)][c],False,u)),pct(rel(keyset(c,size),False,u))] for size in [100000,4000000] for u in MAIN[1:]])
        doc.append('<p>保持含 HYPE、400万本金、价格、报价规则和分档不变，仅将指定腿的模拟可用量乘40。属于事后容量反证，不能视作可实现业绩。各行有交互作用，不相加。</p>')
        table('放宽容量 10%增量 20%增量 60%增量 60%成交覆盖',[[name,*[pct(rel(t,True,u)) for u in MAIN[1:]],pct(t[OFF]['all']['coverage'])] for name,t in [('不变',keyset(c,4000000)),('仅 HYPE',pieces['HYPE'][c]),('仅其余三币',pieces['others'][c]),('全部',special['volume404000000'][c])]])
        doc.append('</section>')
        section('04　同篮子对0%的反证')
        table('版本 126首尾 252首尾 Calmar 等名义对照 延迟一天 去最佳后最低 修正DSR 正段数',[[k,*[' / '.join(str(win[f'{u}-{side}']['wins']) for side in ('head','tail')) for u in (126,252)],num(v['calmar']),num(b['matched']['calmar']),num(v['delay']['calmar']),num(min([y['calmar'] for y in b['omit'].values()],default=None)),pct(r['dsr'][k][c]['adjusted']),b['concentration']['positive']] for h in (True,False) for u in MAIN[1:] for k in [idof(h,u)] for v,b in [(a[k],r['audits'][k][c])] for win in [v['windows'][idof(h,0)]]])
        doc.append('<p>126日首尾各2窗、252日各1窗，四组危机与恢复段不足5个独立正事件。去最佳按双成本最大段交叉替换目标重放。等名义按0%净值缩放并计平衡费。DSR 只作诊断。时序扩展从首126期后504期开始，每126期按双成本较低 Calmar 重选，隔一轮应用。</p>')
        table('篮子 0%延迟Calmar 0%正常Calmar 滚动选档Calmar',[[label(h),num(a[k]['delay']['calmar']),num(a[k]['calmar']),num(r['walk'][k][c]['calmar'])] for h in (True,False) for k in [idof(h,0)]])
        table('双成本检查 全期 等名义 延迟 邻档 时序 事件集中 撤最佳 验收',[[k,*[u['decision']['gates'][j] for j in ['full','matched','delay','neighbors','walk_forward','concentration','omit_best']],u['decision']['status']] for k,u in r['audits'].items()])
        doc.append('</section></article>')
    section('05　研究边界')
    table('范围 PBO 中位平局数',[[name,pct(v['pbo']),sum(b['rank_fraction']==.5 for b in v['splits'])] for name,v in zip(['105组6块','105组8块','入篮后18组8块'],[r['pbo'][j] for j in ('6','8','post')])])
    doc.append('<p>两篮子分别沿用 JM8 三腿或切换至四腿，重建原生权重、压力与广度、周线保护、趋势、资金调拨及风险预算。这里比较整套模型切换，不能解释为 HYPE 单币的因果效应。日级决策，分钟量限制主／压为1%／0.5%，V7 用冻结日收益代理。无新前瞻，早期试验族不完整。正式版维持 Z3.73-20。下一步使用实际排队及成交样本验证容量模型。</p></section></html>')
    out=ROOT.parent/'backtest_catalog'/(OUT.name+'.html')
    atomic_write(out,'\n'.join(doc).encode())
    atomic_write(out.with_suffix('.binding.json'),canonical(dict(report=digest(out),generator=digest(Path(__file__)),evidence=evidence,status='research_only')))
    print(out)
if __name__=='__main__':generate()
