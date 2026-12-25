"""Chinese portable report for the frozen J15-J17 runs."""
from .z8_j17_evidence import *
from .z3_downrisk_report import table
from html import escape
dest=cat(extra17)
def pc(v):return f'{float(v):.2%}'
def signed(v):return f'{float(v):+.2%}'
def nm(v):return f'{float(v):.2f}'
def plot(z,idx,c,l,r,ds):
    v=z['nav'][idx[c,primary[2]],l:r+1]/z['nav'][idx[c,j1],l:r+1]
    v=100*(v/v[0]-1)
    L=float(np.floor(v.min()));H=float(np.ceil(v.max()))
    if H-L<1:H=L+1
    xx=lambda i:44+830*i/(len(v)-1)
    yy=lambda y:16+145*(H-y)/(H-L)
    points=' '.join(f'{xx(i):.1f},{yy(x):.1f}'for i,x in enumerate(v))
    svg='<svg viewBox="0 0 960 193" role="img" aria-label="J17 对 J01 累计相对终值曲线">'
    for t in sorted({L,H,0}):
        svg+=f'<text x="0" y="{yy(t)+4}">{int(t)}%</text><path d="M44 {yy(t)}h830" stroke="#c8d5df"/>'
    if l==0 and r==1300:svg+=f'<path d="M{xx(982)} 16v145" stroke="#b27c19" stroke-dasharray="4 3"/><text x="{xx(982)+4}" y="182">HYPE 入篮</text>'
    return svg+f'<polyline points="{points}" stroke="#00756e" stroke-width="2.2" fill="none"/><text x="880" y="{yy(v[-1])+4}">{v[-1]:+.2f}%</text><text x="44" y="182">{ds[l]}</text><text x="793" y="182">{ds[r]}</text></svg>'
def render():
    folders=[root,seg,testdir,native_dir,history,audit,extra17]
    refs={q.name:verified(q) for q in folders}
    s=data(seg,'segments');a=data(root,'metrics');x=data(extra17,'paired')
    gate0=read_json(audit/'results.json')['results']['details']
    trial=read_json(history/'results.json')['results']
    h=data(audit,'summary')
    q={(t['phase'],t['cost'],t['key'],t['scenario']):t for t in s}
    z=dict(np.load(root/'paths.npz'));ds=z['dates'].tolist()
    idx={(t['cost'],t['key']):i for i,t in enumerate(a)if t['scenario']=='normal'}
    labels={k:k[3:6] for k in probe}
    labels.update(dict(zip(family[-3:],['禁止 HYPE 接收','取消强度留现','全部释放额留现'])))
    names={'all':'完整历史','pre':'无 HYPE','post':'有 HYPE'}
    price={'main':'主成本','stress':'压力成本'}
    focus=primary[2]
    phases=[('all',0,1300),('pre',0,982),('post',982,1300)]
    def get(k,t='normal'):return q[ph,c,k,t]
    intro=['J17 降低了平均单币集中度，但全期主压终值较 J01 低 7.30% / 8.28%，主成本最大回撤仅缩小 0.004 个百分点。J15、J16、J17 均未通过替换标准。保留 J01 作为研究基线，正式策略和已登记的独立前瞻保持不变。',
        '无 HYPE 的 982 期，J17 两档终值分别落后 8.78% / 8.81%。主成本 2024 年相对终值落后 5.45%。有 HYPE 的 318 期，J17 终值领先 1.62% / 0.58%，日历最大回撤缩小 0.28 / 0.24 个百分点，主成本最长水下期从 66 天延长至 79 天。两段市场环境不同，不能把差异都归给 HYPE。',
        '有 HYPE 段只禁止 HYPE 承接新增额度，仍保留 HYPE 原仓，终值相对 J01 领先 1.49% / 0.47%。允许承接只多贡献约 0.12% / 0.11% 相对终值。J17 在 27 个决策日增加了 HYPE 目标，共 11 个连续区间。禁止全部转配的留现对照在后段领先 2.53% / 0.90%，在前段却落后 14.13% / 13.74%。留现收益依赖行情，证据不足以支持按入篮日期切换规则。',
        'J15 沿用原分配，ETH 自身得分不正时禁止承接。J16 给 HYPE 开放承接，按自身与相对 BTC 中较弱分数竞争。J17 对三币均要求这两个分数为正，用最强合格分数乘可转配额度，再按各币较弱分数乘 314 目标分配，余量留现。承接后单腿不超过 314 目标的 1.35 倍。HYPE 发生反转调整时禁接，首步上限为原腿 5%，连续确认后新增上限 10%。另测中心 20、30 日和三组机制拆分。所有版本沿用 195、351、314、355 减仓及 345 报价。',
        '同一 10 万 USDT 复利账本，主压单边 10 / 30 基点，计入资金费、成交数量和未平库存。按冻结历史日级时钟，未回填 12 月 24 日的新决策时钟。分钟线只模拟执行。2025-09-05 收盘为首次 HYPE 目标，至该收盘的收益归前段，之后归后段。各段重设高水位，未重启组合。全期为历史代理回放，V7 使用日净收益，真实合约重叠另测 94 期。年化为区间收益折年，不能视为未来回报。',
        '集中度按各共同收盘模拟成交后 BTC、ETH、SOL、HYPE 的绝对名义计算。加密内部取最大币种份额在非空日的均值，HHI 为各币份额平方和的均值。占账户取最大币种名义除总权益，含空仓日。日历回撤含休市估值。10% / 20% 次数按相邻权益新高间的独立水下段统计。等敞口按事后平均总名义缩小较高一方，并计再平衡费。仅作归因。',
        '有 HYPE 段只有两个完整 126 期窗口和一个 252 期窗口，未达到各四窗要求。切分后涉及四个事件区间，正贡献不足五个。逐段撤销后 J17 的后段相对终值仍为正，压力成本下配对重抽的第 5 分位为负。重抽是既有路径的敏感性分析，不是新行情。前瞻为零。',
        '本轮 12 项八块 PBO 为 41.43%，六块为 40.00%，剔除 126 个收益后八块为 54.29%。累计 2577 项自 2022-10-07 起的八块 PBO 为 8.57%。各组 DSR 均高于 95%，反映整体收益的夏普强度，不能替代对 J01 的增量检验。所有中心的邻域通过数为 0/2。执行延迟一日，J17 全期主成本年化 219.19%，J01 为 223.24%。五组第三仓替换下 J17 全期年化均落后。',
        'J17 全期最大及前三段正贡献占比分别为 31.09% / 38.39% 和 68.05% / 68.04%。交叉撤回前三段并重新成交，最差相对终值为 −8.71% / −8.79%。扩展和滚动 504 期训练在 J01、J15、J16、J17 间每 126 期重选，隔离一日，所得策略族路径均落后 J01。分段输出第一次因字段重名中止，修正列名后沿用原路径，保留失败记录。']
    assert all(t['check']['status']==gate.FAIL for t in gate0.values())
    md=['# J15 至 J17 与 J01 的集中度及回撤检验','',intro[0],'','主压顺序均为主成本 / 压力成本。','','|窗口|方案|年化|日历最大回撤|最大单币平均占加密仓|相对终值|','|---|---|---:|---:|---:|---:|']
    doc="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>J17 转配检验</title><style>
body{font:16px/1.65 system-ui;background:#f5f8fa;color:#173343;margin:0 auto;max-width:1210px;padding:3vw}header{padding:24px;border-radius:16px;background:#103846;color:white}h1{font-size:clamp(22px,4vw,36px);margin:5px 0}h2{margin:24px 0 8px}p{max-width:95ch}button,select{padding:8px 12px;background:white;border:1px solid #73989c;font:inherit;border-radius:8px;margin:5px 4px}button[aria-pressed=true]{color:white;background:#00756e}div{overflow-x:auto}table{width:100%;font-size:14px;border-collapse:collapse;background:white;white-space:nowrap;text-align:right;font-variant-numeric:tabular-nums}td,th{padding:8px;border-bottom:1px solid #e1e7ef}th{background:#e3edf1}td:first-child,th:first-child{position:sticky;left:0;background:#eaf4f5;text-align:left}tr:hover{background:#edfaf5}summary{cursor:pointer;font-weight:600;padding:10px 0}svg{width:100%;max-width:1020px;background:white;margin-top:6px}svg text{font-size:14px;fill:#325262}small{color:#4c6475}header b{color:#fed089}details{margin-top:9px}strong{color:#00756e}</style>
<header>J15 – J17　/　2026-12-25　/　已见历史<h1>单币占比下降，长期收益未能保住</h1><b>维持 J01 研究基线</b>　独立前瞻未计入　·　无交易授权</header>"""
    doc+='<p>'+intro[1]+'</p><label>区间<select id="range"><option>完整历史</option><option>无 HYPE</option><option>有 HYPE</option></select></label><button onclick="show(0)">主成本</button><button onclick="show(1)">压力成本</button>'
    for ph,left,right in phases:
        for k in probe:
            pair=lambda name:' / '.join(pc(q[ph,c1,k,'normal'][name])for c1 in cost)
            md.append('|'+names[ph]+'|'+labels[k]+'|'+'|'.join(pair(n)for n in ['cagr','daydd','largest','relative_end'])+'|')
        for c in cost:
            doc+='<section'+('' if ph=='all'and c=='main'else ' hidden')+f'><h2>{names[ph]}　{price[c]} · {right-left} 个收益日</h2><strong>J17 相对 J01 的累计终值变化</strong>'+plot(z,idx,c,left,right,ds)
            def tb(fields,header,ks=probe):
                return table('方案 '+header,[[labels[k],*[fn(get(k)[n])for n,fn in fields]]for k in ks])
            doc+=tb([(n,pc)for n in ['cagr','daydd','largest','multi_largest','account','account95']]+[('hhi',nm),('relative_end',signed),('matched',signed)],'年化 日历回撤 最大币/加密 多币期最大份额 最大币/账户 账户95分位 HHI 相对终值 匹配后终值')
            doc+='<small>相对终值及匹配后终值均对比同期 J01。账户 95 分位指最大币种占账户比例的第 95 百分位。</small><h2>保留 HYPE 原仓，单独改变承接方式</h2>'
            doc+=tb([(n,pc)for n in ['cagr','daydd','largest','account']]+[('relative_end',signed)],'年化 日历回撤 最大币/加密 最大币/账户 相对终值',[j1,focus,*family[-3:]])
            doc+='<details><summary>组合风险、收益和交易成本</summary>'+tb([('total',pc),('ending',nm),('daily_calmar',nm),('sharpe',nm),('sortino',nm),('cvar95',pc),('capture',pc),('average',pc),('turn',nm)],'累计收益 期末权益U 日历Calmar Sharpe Sortino ES95 上涨捕获 平均敞口 年换手倍')
            doc+=tb([(n,str)for n in ('runs10','runs20','days20','underwater','live','multi','w126head','w126tail','w252head','w252tail')],'≥10%次数 ≥20%次数 ≥20%天数 最长水下天数 持币期 多币期 126正胜 126倒胜 252正胜 252倒胜')
            doc+='<small>终值为连续账本的期末权益，累计收益从选中区间起点计算。净收益已含费用。正倒排按共同收盘 Calmar 严格胜出计数。</small></details>'
            doc+='<details><summary>执行压力与区块重抽</summary>'+table('情景 J01年化 J17年化 J01回撤 J17回撤 相对终值',[[tag,pc(get(j1,t)['cagr']),pc(get(focus,t)['cagr']),pc(get(j1,t)['daydd']),pc(get(focus,t)['daydd']),signed(get(focus,t)['relative_end'])]for t,tag in zip(conditions,['正常','延迟一天','流动性减半','穿透5基点','减仓半成','换仓受阻'])])
            doc+=table('J17配对区块 重抽领先频率 第5分位 中位 第95分位',[[t['width'],pc(t['positive']),*[signed(t[u])for u in ('p05','median','p95')]]for t in x if (t['key'],t['phase'],t['cost'])==(focus,ph,c)])+'</details></section>'
    for title,ids in [('结果归因',[2]),('规则与账本',[3,4,5]),('抗过拟合与失败记录',[6,7,8])]:
        doc+='<h2>'+title+'</h2>'+''.join('<p>'+intro[i]+'</p>'for i in ids)
        md+=['','## '+title,'']+sum(([intro[i],'']for i in ids),[])
    checks=['full','matched','delay','126','252','neighbors','concentration','omit_best','pbo','dsr','walk_forward','forward']
    doc+=table('版本 Calmar 等敞口 延迟 126 252 邻域 集中度 撤最佳 PBO DSR 时序外推 前瞻',[[labels[k],*[gate0[k+'#'+j1]['check']['gates'][n]for n in checks]]for k in primary])
    doc+='<p>原生合约重叠段仅 94 个收益日，10 万 U 正常深度下，J17 与 J01 主成本累计分别为 48.408% 和 48.407%，未见足以改变判断的差异。</p>'
    md+=['## 全部版本与复核','']+['- '+k for k in spec]
    md+=['','原工作区执行顺序为 z8_j17_run、z8_j17_checks native、z8_j17_checks tests、z8_j17_checks adjust、z8_j17_checks audit、z8_j17_segments_r2、z8_j17_evidence、z8_j17_report。使用 python -B -m tools.soxs_template.模块名。依赖 J01 和此前冻结路径。原分段失败文件仅作追溯。']
    doc+='<details><summary>冻结版本</summary>'+'<br>'.join(spec)+'</details><script>const sel=document.getElementById("range");let side=0;function show(v){side=v;document.querySelectorAll("section").forEach((x,i)=>x.hidden=i!==2*sel.selectedIndex+side);document.querySelectorAll("button").forEach((x,i)=>x.setAttribute("aria-pressed",i===side))}sel.onchange=()=>show(side);show(0)</script></html>'
    atomic_write(extra17/'report.md',('\n'.join(md)+'\n').encode())
    atomic_write(extra17/'state.json',canonical(dict(goal='降低单币集中度及组合回撤并保住年化',status='三组均不替换J01',versions=list(spec),results=intro,negative=['前段失效','双成本邻域0/2','时序外推落后'],bottleneck='后段318期且只11段新增HYPE配额，无法独立识别入篮效应',next='保持冻结前瞻。若获得更多独立趋势和回撤，优先检验留现机会成本与全仓高集中风险。',orders_enabled=False,forward=0)))
    atomic_write(dest/'J17.html',doc.encode())
    atomic_write(dest/'J17.binding.json',canonical(dict(sources=refs,html=digest(dest/'J17.html'),state=digest(extra17/'state.json'),report=digest(extra17/'report.md'),renderer=digest(Path(__file__)))))
    print(dest/'J17.html')
if __name__=='__main__':render()
