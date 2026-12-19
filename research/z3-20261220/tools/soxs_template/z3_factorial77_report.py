from .z3_factorial77_audit import *
from tools.data_center.storage import atomic_write
from html import escape
import json
def run():
    for folder in (RUN,OUT):z.pool.shared.old.verified(folder)
    results=read_json(RUN/'results.json')['results']
    ledger=read_json(RUN/'ledger.json')
    dts=ledger['dates']
    audit=read_json(OUT/'results.json')
    diagnostics=read_json(OUT/'ledger.json')
    names={BASE:'正式 Z2',TEN:'73·10',OFF:'51 无空头',FULL:'73·20',n.OLD:'去动态预算',marg.ZERO:'只保留下行预算',
        CENTERS[1]:'去趋势',CENTERS[2]:'去 1.05 倍',CENTERS[3]:'去趋势和放大',CENTERS[4]:'去保证金保护'}
    doc=['''<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Z3.77 ｜ 组件与行情拆解</title><style>
body{max-width:1200px;margin:3% auto;padding:0 18px;font:16px/1.7 system-ui;background:#f3f6f7;color:#153445}section,header{padding:16px 22px;margin:16px auto;border-radius:14px;background:white}header{background:#13334a;color:white}h1{font-size:27px}h2,summary{color:#00675d}button,summary{cursor:pointer;font-weight:bold}button{border:0;background:#d6edeb;padding:12px 24px;border-radius:8px;margin:8px}button[aria-pressed=true]{background:#00675d;color:white}div{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:right;white-space:nowrap;padding:7px;border-bottom:1px solid #dce6ea}th{background:#eaf3f4}tr:hover{background:#fff6da}td:first-child,th:first-child{text-align:left}summary{padding:8px}small{color:#4e6370}</style>
<header>Z3.77　/　2021-10-06 至 2026-12-10　/　10 万 USDT 连续复利<h1>拆开 Z3.73-20 的四个组件</h1>动态预算的下行部分承担主要回撤保护。比较简化版时同时看收益、分段风险和执行压力。全部为已见历史，保留正式 Z2。</header>
<button aria-pressed="true" onclick="pick(0)">主成本 · 10 基点</button><button aria-pressed="false" onclick="pick(1)">压力成本 · 30 基点</button>
<script>function pick(i){document.querySelectorAll("article").forEach((v,j)=>v.hidden=i!==j);document.querySelectorAll("button").forEach((v,j)=>v.setAttribute("aria-pressed",i===j))}</script>''']
    def table(head,rows):
        def row(x,t):return '<tr>'+''.join(f'<{t}>{escape(str(k))}</{t}>' for k in x)+'</tr>'
        doc.append('<div><table>'+row(head.split(),'th')+''.join(row(x,'td') for x in rows)+'</table></div>')
    def section(title):doc.append('<section><h2>'+title+'</h2>')
    def detail(title):doc.append('<details><summary>'+title+'</summary>')
    def pct(x):return '—' if x is None else f'{x:.2%}'
    def num(x):return '—' if x is None else f'{x:.3f}'
    def wins(v):return [f'{a}/{b}' for a,b,_ in v['wins']]
    label=['仓内趋势','基础放大','保证金保护','动态预算']
    sensitivity={}
    for c,t in results.items():
        phase=diagnostics['phase'][c];sh=diagnostics['shapley'][c];paths=ledger['paths'][c]
        doc.append('<article'+(' hidden' if c=='stress' else '')+'>')
        section('01　逐项删除，其他组件保持不变')
        table('版本 年化 逐日回撤 共同Calmar 夏普 Sortino 平均名义 ≥10%回撤段 最长水下期 尾损 上涨捕获',[[name,pct(v['cagr']),pct(v['calendar_dd']),num(v['calmar']),num(v['sharpe']),num(v['sortino']),pct(v['gross']),v['dd10'],v['duration'],pct(v['cvar95']),pct(v['capture'])] for k,name in names.items() for v in [t[k]['normal']]])
        doc.append('<p>去动态预算为预算恒定 1 倍，保留趋势、基础放大与保护。只保留下行预算为原乘数截顶至 1 倍。73·10、73·20、51 无空头分别截顶至 1.1、1.2、1.6 倍。长窗 V7 用冻结日收益，显式成交来自加密分钟模拟。</p>')
        detail('所有版本、邻档与交易费用')
        table('版本 趋势 放大 保护 上限 年化 逐日回撤 累计 终值U 换手倍数 成交费U 资金费U',[[k,*flags[:3],flags[3] if flags[3]>=0 else '关闭',pct(v['cagr']),pct(v['calendar_dd']),pct(v['total']),round(v['ending']),num(v['turn']),round(v['fees']),round(v['funding'])] for k,flags in CASES.items() for v in [t[k]['normal']]])
        doc.append('</details></section>')
        section('02　两个资产阶段')
        doc.append('<p>2025-09-05 首次给出 HYPE 目标。以当日共同收盘为界，之前 982 个、之后 318 个收益，沿用原权益、持仓和未成交状态。分段重置高水位。价格从 8 月 1 日可见，旧口径另列。市场和篮子同时变化，不能直接推断 HYPE 的因果影响。</p>')
        for a,b in [('pre','post'),('price_pre','price_post')]:
            if a!='pre':detail('以 2025-08-01 价格可用日切分')
            table('版本 前期累计 前期年化 前期逐日回撤 前期Calmar 后期累计 后期年化 后期逐日回撤 后期Calmar',[[name,*[y for j in (a,b) for v in [phase[j][k]] for y in (pct(v['total']),pct(v['cagr']),pct(v['calendar_dd']),num(v['calmar']))]] for k,name in names.items()])
            if a!='pre':doc.append('</details>')
        doc.append('</section>')
        section('03　跨窗口改善从哪里来')
        doc.append('<p>以正式 Z2 的同窗 Calmar 为门槛，首尾独立列示。全期与前段先排除 126 期。后段沿用已有预热，只有 2 个完整半年窗与 1 个年度窗，未达到独立验收下限。重叠窗口不合并计票。</p>')
        for j,title in [('full','全期'),('pre','无 HYPE'),('post','有 HYPE')]:
            if j!='full':detail(title+'分段窗口及归因')
            table('版本 126首 126尾 252首 252尾 收益不降且回撤降低的窗数（依次）',[[name,*wins(v),' / '.join(str(u[2]) for u in v['wins'])] for k,name in names.items() for v in [phase[j][k]]])
            doc.append('<p>Shapley 归因，遍历四项组件的 24 种加入顺序，对比每项加入前后。收益是累计对数百分点，回撤为逐日回撤变动百分点，负数代表改善。末四列为超过 Z2 的胜率变化百分点。Z2 与自身平局不计胜，故胜率归因仅用于解释该门槛。</p>')
            table('组件 对数收益 回撤变化 Calmar变化 126首 126尾 252首 252尾',[[label[i],*[f'{x*(1 if k==2 else 100):+.3f}' for k,x in enumerate(v)]] for i,v in enumerate(sh[j]['values'])])
            if j!='full':doc.append('</details>')
        doc.append('<p>交叉核对，每项开关分别在其他三项的八种组合中配对。另将动态预算拆成下行收缩和正向放大。数字表示改善的组合数，不是独立行情数。</p>')
        sensitivity[c]={}
        for j in ('full','pre','post'):
            a=phase[j];rows=[]
            for i,lab in enumerate(label+['仅加入下行防守','下行防守再加20%']):
                diffs=[]
                for bits in product(range(2),repeat=3):
                    if i<3:
                        u=list(bits);u.insert(i,0);v=u.copy();v[i]=1
                        low,high=[case(*w[:3],20 if w[3] else -1) for w in (u,v)]
                    else:low,high=[case(*bits,x) for x in [(-1,20),(-1,0),(0,20)][i-3]]
                    diffs.append([a[high][q]-a[low][q] for q in ('cagr','calendar_dd','calmar')])
                m=np.array(diffs)
                rows.append([lab,int(sum(m[:,0]>1e-10)),int(sum(m[:,1]<-1e-10)),int(sum(m[:,2]>1e-10)),pct(m[:,0].mean()),pct(m[:,1].mean()),num(m[:,2].mean())])
            sensitivity[c][j]=rows
            if j!='full':detail('配对比较 · '+j.replace('pre','无 HYPE').replace('post','有 HYPE'))
            table('组件 年化提高 回撤降低 Calmar改善 平均年化差 平均回撤差 平均Calmar差',rows)
            if j!='full':doc.append('</details>')
        doc.append('</section>')
        section('04　执行压力与保持收益的代价')
        doc.append('<p>逐分钟将加密价格向持仓不利方向冲击44%，SOXS、SOXL 冲击49.5%，SPY 冲击16.5%，并计入冻结分档维持保证金乘1.05。发生覆盖不足的共同交易日只计一次。长窗 V7 为代理。此为极端情景，不是实际强平记录。移除保护同时关闭预测限制和下单时85%门槛，保留合约最大名义限制。</p>')
        table('版本 正常不足日 最差余量 晚一日不足日 晚一日最差余量 晚一日Calmar 七合约短窗累计',[[name,*[y for tag in ('normal','delay') for q in [t[k][tag]['risk']] for y in [q['days'],pct(q['min_buffer'])]],num(t[k]['delay']['calmar']),pct(t[k]['native']['total'])] for k,name in names.items()])
        doc.append('<small>七合约原生短窗从 2026-07-29 到 2026-12-10，独立起始本金，不与长窗累加。</small></section>')
        section('05　验收明细')
        for ctrl in CTRL:
            detail('相对 '+names[ctrl])
            table('版本 126首尾 252首尾 等名义Calmar 修正DSR 最大段 前三段 有效正段 负贡献 撤销最佳后最低Calmar',
              [[names[k],*[str(w[f'{h}-head']['wins'])+' / '+str(w[f'{h}-tail']['wins']) for h in (126,252)],num(q['matched']['calmar']),pct(audit['dsr'][k][c]['adjusted']),pct(u['top1']),pct(u['top3']),num(u['effective']),pct(u['negative_sum']),num(min((v['calmar'] for v in q['omit'].values()),default=None))] for k in CENTERS if k!=ctrl for q in [audit['audits'][k][ctrl]['comparisons'][c]] for w,u in [(q['windows'],q['concentration'])]])
            table('双成本门槛 全期 等敞口 延迟 邻档 时序 集中度 撤最佳 126 252 综合约束',[[names[k],*[audit['audits'][k][ctrl]['decision']['gates'][q] for q in ['full','matched','delay','neighbors','walk_forward','concentration','omit_best','126','252','original_limits']]] for k in CENTERS if k!=ctrl])
            doc.append('</details>')
        table('版本 固定后段Calmar 时序选择Calmar',[[names[k],num(audit['walk'][k][c][k]['calmar']),num(audit['walk'][k][c]['selected']['calmar'])] for k in CENTERS])
        doc.append('<p>前126个收益后起训504期，每126期按双成本较低 Calmar 在10、20、30三个上限中重选，隔一个决策后切换。撤销按冻结的13个事件组替换目标和V7收益，保留受测路径执行门控。预算10、60作为对照。关闭保护只做诊断。</p></section></article>')
    section('06　研究状态')
    table('试验族 PBO 中位平局',[[name,pct(v['pbo']),sum(s['rank_fraction']==.5 for s in v['splits'])] for name,v in zip([f'{len(FAMILY)}组6块',f'{len(FAMILY)}组8块',f'{len(CASES)-1}组8块'],[audit['pbo'][i] for i in ('6','8','local')])])
    doc.append('<p>早期搜索未完整覆盖，PBO 与 DSR 仅作诊断。独立前瞻未完成。保留原双轨，继续观察 73·20。后续重点为含 HYPE 的独立行情、真实执行余量和极端保护。没有生产切换或委托。</p></section></html>')
    file=RUN.parent.parent/'backtest_catalog'/(RUN.name+'.html')
    atomic_write(file,('\n'.join(doc)).encode('utf8'))
    binding=dict(status='research_only',script=digest(Path(__file__)),report=digest(file),results=digest(RUN/'results.json'),audit=digest(OUT/'results.json'),paired=sensitivity)
    atomic_write(file.with_suffix('.binding.json'),json.dumps(binding,ensure_ascii=False,indent=2).encode())
    print(file)
if __name__=='__main__':run()
