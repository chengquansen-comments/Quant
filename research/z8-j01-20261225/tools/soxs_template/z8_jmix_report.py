"""Focused J01 report and integrity checks. Does not alter source evidence."""
from .z8_jmix_audit import *
from html import escape
from .z3_downrisk_report import table

def chart(values,ds):
    h='<svg viewBox="0 0 1020 208" width="100%" role="img" aria-label="195、355与联合组合逐日回撤">'
    for j in range(4):
        y=12+j*55
        h+=f'<text x="3" y="{y+5}" fill="#546a75" font-size="13">{10*j}%</text><path stroke="#cfd8df" d="M48 {y}H1010"/>'
    for v,c in zip(values,['#90a5b4','#bf822b','#007763']):
        line=' '.join(f'{48+962*i/(len(v)-1):.1f},{12+550*x0:.2f}'for i,x0 in enumerate(1-v/np.maximum.accumulate(v)))
        h+=f'<polyline points="{line}" fill="none" stroke="{c}" stroke-width="1.4"/>'
    return h+f'<text x="48" y="199">{ds[0]}</text><text x="916" y="199">{ds[-1]}</text></svg>'
def run():
    hashes={p.name:verified(p)for p in [root,testdir,audit,history.out]}
    for name,h in read_json(root/'protocol.json')['data_visibility']['code'].items():assert digest(Path(__file__).with_name(name))==h
    results=read_json(audit/'results.json')['results']
    h=read_json(history.out/'results.json')['results']
    rr=data(root,'metrics');summ=data(audit,'summary');native=data(testdir,'native')
    z=np.load(root/'paths.npz');ds=z['dates'].tolist()
    names={zref:'Z3 双核心',base:'195',vote:'195＋351',style:'195＋355（25日）',j1:'J01 联合版',original:'195＋355（20日）',neighbors[j1][-1]:'联合 · 20日',neighbors[j1][0]:'联合 · 12点',neighbors[j1][1]:'联合 · 18点',neighbors[j1][2]:'联合 · 16日',other[0]:'351＋固定20日',other[2]:'351＋固定25日'}
    keyset=[zref,base,vote,style,j1]
    def row(c,k,case='normal'):return next(v for v in rr if (v['cost'],v['key'],v['scenario'])==(c,k,case))
    def m(c,k,n,case='normal'):return float(row(c,k,case)[n])
    def pct(y):return f'{float(y):.2%}'
    def f(y):return f'{float(y):.3f}'
    def mainrow(c,k,sc='normal'):
        t=row(c,k,sc)
        return [names[k],pct(t['cagr']),pct(t['calendar_dd']),f(t['calmar']),f"{float(t['ending'])/1e4:,.1f}",int(t['runs20']),int(t['days20']),pct(t['gross'])]
    config=dict(id=j1,status='research_only',orders_enabled=False,auto_promote=False,capital=100000,costs=du.u.COST,
                parent_195=base,third_policy=vote,crypto_policy=style,crypto_entry=st.old314,crypto_execution=st.jt.lead,
                volatility_vote=[63,126,252],boost=cfg[j1],style_params=st.params[style],redirect=.35,window=[ds[0],ds[-1]],hashes=hashes)
    writer=st.freeze.__globals__['writer']
    writer.write_frozen(audit/'J01.json',config)
    doc="""<!doctype html><html lang="zh-CN"><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>J01 · 第三仓 351 与加密 355</title><style>body{margin:auto;padding:3vw;max-width:1100px;background:#f5f7f2;color:#173345;font:16px/1.65 system-ui,sans-serif}h1{font-size:clamp(25px,4vw,39px);margin:5px 0}h2{margin:28px 0 10px}small,summary{color:#086459}div{overflow:auto}table{background:white;width:100%;border-spacing:0;font-size:14px;white-space:nowrap;font-variant-numeric:tabular-nums}th,td{padding:9px;text-align:right;border-bottom:1px solid #e3e9e6}th{color:white;background:#164457}td:first-child,th:first-child{text-align:left}tr:hover{background:#def3e8}nav{position:sticky;top:0;padding:10px 0;background:#f5f7f2}button{font:inherit;background:#fff;border:1px solid #176660;color:#176660;padding:6px 16px;cursor:pointer}button[aria-pressed=true]{background:#176660;color:white}aside{background:#e0efe7;padding:16px}details{margin-top:15px}svg text{fill:#425966;font-size:13px}</style>
<small>QuantSaaS　/　Z8.J01-vote-style25@0.1.0　/　2026-12-25</small><h1>195 底仓＋第三仓 351＋加密 355</h1>
<aside><b>联合版保留为研究候选。</b> 相对 195＋355，主成本年化提高 15.86 个百分点，压力成本提高 15.29 个百分点。长窗最大回撤略降，但回撤超过 20% 的主成本行情由 2 次增加到 3 次。换仓卖不出时，压力成本回撤达到 35.75%。</aside>
<p>采用三套冻结研究的共同区间 2021-10-06 至 2026-12-10，1,300 个共同收盘收益，10 万 USDT 单账户持续复利。沿用历史收盘及北京 08 时执行时钟，不把 12 月 24 日启用的新时钟追溯到旧样本。长窗 V7 使用日收益代理，第三仓按次日开盘估算成交。仅历史研究，无交易权限。</p>
<nav><button aria-pressed="true" onclick="swap(0)">主成本 · 10 bp</button><button aria-pressed="false" onclick="swap(1)">压力成本 · 30 bp</button></nav>"""
    md=['# J01｜195＋第三仓 351＋加密 355','','版本 '+j1+'。研究用，未晋升。采用 2021-10-06 至 2026-12-10 的共同历史。10 万 USDT 单账户复利。','',
        '|版本|成本|年化|自然日回撤|共同 Calmar|期末万 U|20% 回撤次数|20% 回撤天数|平均敞口|','|---|---|---|---|---|---|---|---|---|']
    for c in cost:
        doc+='<section'+(' hidden' if c=='stress'else '')+'><h2>01　完整组合</h2>'
        head='组合 年化 最大回撤 Calmar 期末万U 20%次数 20%天数 平均敞口'
        doc+=table(head,[mainrow(c,k)for k in keyset])
        doc+='<p>最大回撤按自然日，Calmar 按共同收盘。期末以万 U 计，均为模拟。下图依次为 <b style="color:#849bae">195</b>、<b style="color:#bf822b">195＋355</b> 和 <b style="color:#007763">联合版</b>。</p>'
        doc+=chart([z['cal'][rr.index(row(c,k))]for k in [base,style,j1]],ds)
        doc+='<details><summary>中心周期、增强幅度与固定周期对照</summary>'+table(head,[mainrow(c,k)for k in [original,style,j1,*neighbors[j1],other[0],other[2]]])+'</details>'
        doc+='<details><summary>风险、费用与资金占用</summary>'+table('组合 Sharpe Sortino 日尾损5% 最差共同收益 上涨捕获 年换手倍数 日均预留 实际第三仓',[[names[k],f(m(c,k,'sharpe')),f(m(c,k,'sortino')),*[pct(m(c,k,n))for n in ['es95','worst_return','capture']],f(m(c,k,'total_turn')),pct(m(c,k,'reserve')),pct(m(c,k,'mean'))]for k in keyset])+'</details>'
        doc+='<h2>02　分篮子比较</h2><p>2025-09-05 纽约收盘分界。段内重置高水位，库存连续。两个阶段的市场环境也有变化。</p>'+table('组合 无HYPE年化 回撤 有HYPE年化 回撤',[[names[k],*[pct(m(c,k,n))for n in ['pre_cagr','pre_dd','post_cagr','post_dd']]]for k in keyset])
        doc+='<h2>03　增强机制能否叠加？</h2>'
        inter=m(c,j1,'ending')*m(c,base,'ending')/(m(c,style,'ending')*m(c,vote,'ending'))-1
        doc+=f'<p>以两个单项相对 195 的期末倍数相乘为参照，联合版多 {inter:+.2%}。同预留现金对照冻结每日预留和核心倍率，用零息现金替代第三仓并重新模拟核心成交。</p>'
        doc+=table('组合 现金替代年化 第三仓相对现金终值增量 加密对数贡献 V7对数贡献 第三仓对数贡献',[[names[v['key']],pct(v['cash_cagr']),pct(v['vs_cash']),*[f(v[n])for n in ('logCrypto','logV7','logThird')]]for v in data(audit,'credit')if v['cost']==c])
        doc+='<h2>04　成交压力</h2>'+table('场景 195＋355年化 回撤 联合年化 回撤',[[tag,*[pct(m(c,k,n,sc))for k in (style,j1)for n in ('cagr','calendar_dd')]]for tag,sc in zip(['正常','晚一个决策','成交量减半','穿价加严5bp','减仓只成一半','轮换时旧仓未卖'],conditions)])
        doc+='<h2>05　原生合约重开账</h2><p>2026-07-29 至 2026-12-10 共 94 个收益日，七条核心腿和第三仓各自模拟成交。下表为累计收益。不同初始规模共用同一段行情。</p>'
        def shortrow(amt,mode):
            def rec(k):return next(v for v in native if v['cost']==c and v['key']==k and int(v['seed'])==amt and v['mode']==mode)
            return [f'{amt:,}'+(' 薄盘口'if mode=='thin'else ''),*[pct(rec(k)['total'])for k in focus],pct(rec(style)['dd']),pct(rec(j1)['dd'])]
        doc+=table('初始U 195 195＋351 195＋355 联合版 355回撤 联合回撤',[shortrow(v,'liquid')for v in nt.sizes]+[shortrow(100000,'thin')])
        doc+='<h2>06　对三个基线的抗过拟合审计</h2><p>窗口胜数为非重叠 126 期正倒排各 10 窗、252 期正倒排各 5 窗。终值增量与撤前三组均按同一基准计算，扣除前三实际重放交易，取双成本交叉撤回的较弱结果。匹配按平均总名义缩减较高的一方并扣再平衡费。</p>'
        doc+=table('对照 终值增量 匹配后 撤前三后 最大组占比 前三占比 有效正段 负段 胜数',[[names[q['ref']],*[pct(q[k])for k in ['rel','matched','after3','top1','top3']],f(q['effective']),q['negative'],' · '.join(q[t]for t in ['126-head','126-tail','252-head','252-tail'])]for q in summ if q['cost']==c])
        doc+='<details><summary>分年相对终值与替换行情</summary>'+table('年份 相对195＋355终值',[[q['year'],pct(q['relative'])]for q in data(audit,'year')if q['cost']==c])+table('替换标的 年化差 回撤差 Calmar差',[[q['tag'][6:],pct(q['gain']),pct(q['dd_delta']),f(q['calmar'])]for q in data(audit,'replacements')if q['cost']==c])+'</details></section>'
        for k in names:md.append('|'+k+'|'+c+'|'+'|'.join(map(str,mainrow(c,k)[1:]))+'|')
    notes=['195 对应无 BRK 研究账本 Z8.259-V18。351 采用第三仓分支 Z8.351-vote。第三仓有持仓或有新空间就停止新增增强。其余时点按 63、126、252 个共同收益日波动三票分配 15 个倍率点，每轮升 5 点、降 10 点，新增名义不超过权益 5%。已占用资金不提前释放。10 个主成本决策日同时存在预留和旧增强，均为退坡，无新增申请。',
           '加密 355 采用近期研究基线 25 日中心，20 日原规格保留。沿用 314 日线许可、332 逐步弱转强和 345 首挂。用此前 63 个五日窗口的方差比调节回看，限制为 5 至 60 日，每天向新值移动 20%。同号的 351-mean 不进入联合配置，初步歧义试验只保留在搜索历史与原始证据中。',
           '对 195＋355，主成本 126 期正排 5/10，低于六成。主压前三段正贡献占 65.47% / 63.30%，超过六成。最大 PBO 17.14%，累计覆盖 2,541 个试验标识，历史 DSR 通过，独立前瞻为零。年化增加不足 20 个百分点且回撤改善不足 5 个百分点。现有证据仅支持研究观察。']
    doc+='<h2>如何整合</h2>'+''.join('<p>'+escape(s)+'</p>'for s in notes)+'<script>function swap(i){document.querySelectorAll("section").forEach((v,j)=>v.hidden=i!==j);document.querySelectorAll("button").forEach((v,j)=>v.setAttribute("aria-pressed",i===j))}</script></html>'
    md+=['',*notes,'','完整冻结试验编号（含探索对照）',*['- '+k for k in spec]]
    atomic_write(audit/'report.md',('\n'.join(md)+'\n').encode())
    atomic_write(cat(audit)/'J01.html',doc.encode())
    atomic_write(cat(audit)/'J01.binding.json',canonical(dict(sources=hashes,html=digest(cat(audit)/'J01.html'),report=digest(audit/'report.md'),config=digest(audit/'J01.json'),renderer=digest(Path(__file__)))))
    print(cat(audit)/'J01.html')
if __name__=='__main__':run()
