"""Chinese portable report for the frozen J22-J25 runs."""
from .z8_j24_events import *
from .z8_j24_solcheck import solcom,match
from .z8_j24_native_r2 import second
from .z3_downrisk_report import table
from html import escape
dest=cat(detail)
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
    svg='<svg viewBox="0 0 960 193" role="img" aria-label="J22+24 对 J01 累计相对终值曲线">'
    for t in sorted({L,H,0}):
        svg+=f'<text x="0" y="{yy(t)+4}">{int(t)}%</text><path d="M44 {yy(t)}h830" stroke="#c8d5df"/>'
    if l==0 and r==1300:svg+=f'<path d="M{xx(982)} 16v145" stroke="#b27c19" stroke-dasharray="4 3"/><text x="{xx(982)+4}" y="182">HYPE 入篮</text>'
    return svg+f'<polyline points="{points}" stroke="#00756e" stroke-width="2.2" fill="none"/><text x="880" y="{yy(v[-1])+4}">{v[-1]:+.2f}%</text><text x="44" y="182">{ds[l]}</text><text x="793" y="182">{ds[r]}</text></svg>'
def render():
    sources={q.name:verified(q)for q in (root,testdir,history,seg,second,match,solcom,audit,detail)}
    names=dict(zip(probe,['J01','J22','J23','J22＋24','J23＋24','J25']))
    cn={'main':'主成本','stress':'压力成本'}
    z=dict(np.load(root/'paths.npz'));ds=z['dates'].tolist()
    idx={(t['cost'],t['key']):i for i,t in enumerate(data(root,'metrics'))if t['scenario']=='normal'}
    s={(t['phase'],t['cost'],t['key'],t['scenario']):t for t in data(seg,'segments')}
    dd={(t['phase'],t['cost'],t['key']):t for t in data(detail,'drawdowns')}
    ev={(q['id'],q['key']):q for q in data(detail,'events')}
    checks=read_json(audit/'results.json')['results']['details']
    assert all(v['check']['status']==gate.FAIL for v in checks.values())
    fixed=data(match,'matched');sm=data(audit,'summary')
    text0=['五个主规格都未通过替换标准。保留 J01 研究基线，不改正式策略及前瞻。固定防守能缩小部分深回撤，长期损失的上涨收益更大。加快恢复能弥补一部分损失，但强势时提前解除限额也使急跌前失去保护。',
        '有 HYPE 段，J22 在主成本下将超过 15% 的独立回撤由 5 次降至 0 次，最大回撤由 19.96% 降到 14.99%。同期上涨捕获由 100% 降至 79.70%，累计终值落后 41.92%。压力成本下仍有 1 次超过 15%。加入快速回补后，主成本上涨捕获回升至 97.76%，但回撤又升至 19.59%，超过 15% 的事件恢复到 4 次。',
        'J22＋24 的全期主成本最大回撤为 24.32%，发生在 2023-02-02 至 2023-05-11。J01 原先 4 月 25 日见底，随后至 5 月 25 日反弹 28.47%，J22＋24 在同一段只涨 15.21%。原 J01 的五次后段深回撤内，J22＋24 下跌段相对对数收益合计改善 6.08 个百分点，恢复段少 15.71 个百分点，其他时段多 0.96 个百分点。各项对数差可加，相对终值按指数换算。',
        '2025-10-09 收盘，J22 将 V7 保留为原允许目标的 57.3%，J22＋24 已恢复到 100%。随后 J01 下跌 19.59%，J22 降为 12.41%，J22＋24 为 19.59%。2026-05-19 见底后，J22＋24 从原许可的 50% 逐步回到 65%、90%、100%，前三个共同收盘组合仅涨 14.47%，J01 为 24.26%。恢复速度和解除条件会同时影响下一次下跌。',
        'J25 的 SOL 存量限制在后段两档终值领先 9.61% / 6.84%，但前段主成本终值落后 46.40%。后段 42、63 和 84 期均为正。追加事后对照用各段估算的 SOL 固定比例各跑一条完整路径，后段相对终值仍领先 8.41% / 6.32%，前段却落后 22.82% / 23.07%。对照平均 SOL 目标与候选最大差约 0.067 个账户百分点。两段市场环境不同，缺少独立证据，不能按入篮日期选择开关。',
        'J22 在 SOXS 空头与 SOXL 多头并存时，两者绝对目标名义之和乘 3 估计行业方向敞口，参照 J01 原可用目标。超过权益 1.5 倍时按超出部分同比收缩整个 V7，包含 SPY。首次减最多 10 点，连续加深最多 20 点，累计最多 50 点，常速每天回补 5 点。它是分步软上限，未按真实贝塔估计。邻档 1.25 和 1.75 倍。J23 在此基础上要求 SOXX 和 SMH 均收在自身 5 日均线下。',
        'J24 是恢复规则。共同收盘两者均上涨时最多恢复 15 点，连续同涨且均在 5 日均线上或相等时最多恢复 25 点。J22＋24 在已有减仓且同步上涨并收回均线后，解除软限额直到再度同时转弱或同向状态结束。J23＋24 沿用 J23 的触发条件，单独加快回补。J25 比较 SOL 与 ETH 原目标乘过去 63 期下行半偏差。仅两者均有仓、SOL 更高时，按差额占合计的比例降低 SOL，首次 5 点、持续最多 10 点、累计最多 50 点，每日恢复 5 点。',
        '2021-10-06 至 2026-12-10，10 万 USDT 连续复利，主压单边 10 / 30 基点，净收益含资金费和倍率调整费。日级目标，沿用原历史时钟与加密 345 成交口径，不使用小时线决定买卖。主窗 V7 按日净损益缩放，不能代表精确盘前成交。仅 V7 限幅滞后、部分成交和连续两次减仓受阻均为额度模拟。新增现金不主动转配。2025-09-05 共同收盘切分 982 和 318 期，分段重置高水位。所有历史已见。',
        '原生合约重叠段只有 94 个收益日。主压估计的方向敞口最大仅约 0.83 倍，四组 V7 防守均未触发，不能验证高风险下的执行。首次原生核对误将既有模拟库存替换为前一目标，J01 回报相差约 0.022 个百分点。保留失败记录，修复后沿用原模拟库存并对减仓未平保留较大占用。四种本金及薄成交下的基准均通过原有精度核验。',
        '本轮 15 个配置八块 PBO 94.29%，六块 95.00%。累计 2605 项在公共截尾区间八块 PBO 10.00%。DSR 通过只能说明整体夏普强度。五个主规格邻档均为 0/2。扩展训练路径与 J01 持平，504 期滚动训练重选策略族相对终值领先 1.59% / 1.12%，单独候选没有通过时序外推。后段仅有两个 126 期和一个 252 期窗口，均不足四个。独立前瞻 0。']
    md=['# J22 至 J25 · V7 同向敞口、恢复与 SOL 存量检验','',text0[0],'','表中主成本 / 压力成本，回撤次数按各策略自己的前高重算。','','|区间|策略|年化|日历回撤|相对 J01 终值|超过 10%、15%、20% 次数（主成本）|','|---|---|---:|---:|---:|---:|']
    doc="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>J22 至 J25 回测</title><style>
body{font:16px/1.65 system-ui;background:#f5f8fa;color:#173343;margin:0 auto;max-width:1210px;padding:3vw}header{padding:24px;border-radius:16px;background:#103846;color:white}h1{font-size:clamp(22px,4vw,36px);margin:5px 0}h2{margin:24px 0 8px}p{max-width:95ch}button,select{padding:8px 12px;background:white;border:1px solid #73989c;font:inherit;border-radius:8px;margin:5px 4px}button[aria-pressed=true]{color:white;background:#00756e}div{overflow-x:auto}table{width:100%;font-size:14px;border-collapse:collapse;background:white;white-space:nowrap;text-align:right;font-variant-numeric:tabular-nums}td,th{padding:8px;border-bottom:1px solid #e1e7ef}th{background:#e3edf1}td:first-child,th:first-child{position:sticky;left:0;background:#eaf4f5;text-align:left}tr:hover{background:#edfaf5}summary{cursor:pointer;font-weight:600;padding:10px 0}svg{width:100%;max-width:1020px;background:white;margin-top:6px}svg text{font-size:14px;fill:#325262}small{color:#4c6475}header b{color:#fed089}details{margin-top:9px}strong{color:#00756e}</style>
<header>J22 — J25　·　双成本完整组合　·　2026-12-25<h1>限制半导体同向敞口，错过了多少反弹</h1><b>保留 J01</b>　全期收益未保住，后段 SOL 改善只作观察。</header>"""
    doc+='<p>'+text0[1]+'</p><label>时期<select id="range"><option>完整历史</option><option>无 HYPE</option><option>有 HYPE</option></select></label><button onclick="show(0)">主成本</button><button onclick="show(1)">压力成本</button>'
    for ph,l,r,title in [('all',0,1300,'完整历史'),('pre',0,982,'无 HYPE'),('post',982,1300,'有 HYPE')]:
        for k in probe:
            pair=lambda n:' / '.join(pc(s[ph,c,k,'normal'][n])for c in cost)
            counts=' / '.join(dd[ph,'main',k]['n'+n]for n in ('10','15','20'))
            md.append('|'+title+'|'+names[k]+'|'+'|'.join(pair(n)for n in ['cagr','daydd','relative_end'])+'|'+counts+'|')
        for c in cost:
            def get(k,t='normal'):return s[ph,c,k,t]
            def tb(fields,header,ks=probe):
                return table('方案 '+header,[[names[k],*[fn(get(k)[n])for n,fn in fields]]for k in ks])
            doc+='<section'+(''if ph=='all'and c=='main'else ' hidden')+f'><h2>{title}　{cn[c]}　{r-l} 期</h2><strong>J22＋24 相对 J01 的累计终值变化</strong>'+plot(z,idx,c,l,r,ds)
            doc+=tb([(n,pc)for n in ['cagr','daydd','capture','average','relative_end','matched']]+[('daily_calmar',nm),('turn',nm)],'年化 回撤 上涨捕获 平均总敞口 相对终值 等总敞口后 日历Calmar 年换手倍')
            doc+='<small>相对终值均按当前区间，基准 J01。等总敞口通过缩小平均总名义较高的一方并计再平衡费得到，属于事后对照。</small>'
            doc+=table('方案 前高 谷底 ＞5% ＞10% ＞15% ＞20% 最长水下天数',[[names[k],*[dd[ph,c,k][n]for n in ['peak','low','n5','n10','n15','n20']],get(k)['underwater']]for k in probe])
            doc+='<h2>J21 深回撤原日期 · 同窗对比</h2><small>前高到原谷底跌幅 / 原谷底到首次收复期间的涨幅。用固定日期检验保护和反弹，区别于上表各自实际最大回撤。</small>'
            ids=[key for (key,k),v in ev.items() if k==j1 and v['cost']==c and (ph=='all'or v['phase']==ph)and float(v['original'])>.15]
            doc+=table('编号 谷底 '+' '.join(names.values()),[[key,ev[key,j1]['trough'],*[pc(ev[key,k]['loss'])+' / '+pc(ev[key,k]['rebound'])for k in probe]]for key in ids])
            doc+='<details><summary>J22＋24 执行敏感性</summary>'+table('情景 J01年化 J22＋24年化 J01回撤 J22＋24回撤 相对终值',[[label,pc(get(j1,t)['cagr']),pc(get(focus,t)['cagr']),pc(get(j1,t)['daydd']),pc(get(focus,t)['daydd']),pc(get(focus,t)['relative_end'])]for t,label in zip(conditions,['正常','整体延迟一天','薄成交','穿价5bp','减仓半成','换仓受阻','V7限幅延后','V7差额半成','V7连续两次受阻'])])+'</details>'
            doc+='<details><summary>净收益、尾损与窗口胜场</summary>'+tb([('total',pc),('ending',nm),('sharpe',nm),('sortino',nm),('cvar95',pc),*[ (n,str)for n in ('w126head','w126tail','w252head','w252tail')]],'累计收益 期末权益U Sharpe Sortino ES95 126正胜 126倒胜 252正胜 252倒胜')+'</details></section>'
    doc+='<h2>全期只匹配受影响子仓</h2><small>按各自成本的平均目标名义反推固定比例，J25 缩放 SOL，其余缩放 V7，重新成交。路径反馈造成小量残差，详见表中差额。</small>'+table('方案 成本 固定比例 平均敞口差 固定版年化 固定版回撤 动态相对终值',[[names[t['key']],cn[t['cost']],pc(t['factor']),f"{float(t['gap'])*10000:+.3f} bp",pc(t['constant_cagr']),pc(t['constant_mdd']),signed(t['relative'])]for t in fixed])
    doc+='<h2>双成本稳健性</h2>'+table('方案 成本 126正/倒 252正/倒 单段最大 前三段贡献 撤前三相对终值',[[names[t['key']],cn[t['cost']],t['126-head']+' / '+t['126-tail'],t['252-head']+' / '+t['252-tail'],pc(t['top1']),pc(t['top3']),signed(t['after3'])]for t in sm])
    for title,ids in [('结果与原因',[1,2,3,4]),('规则与成本',[5,6,7]),('执行校验与证据边界',[8,9])]:
        doc+='<h2>'+title+'</h2>'+''.join('<p>'+text0[i]+'</p>'for i in ids)
        md+=['','## '+title,'']+sum(([text0[i],'']for i in ids),[])
    md+=['## 策略名称与版本','']+['- '+k for k in spec]+['- '+r['control']for r in fixed if r['cost']=='main']+['- Z8.J25-diagnostic-pre@0.1.0','- Z8.J25-diagnostic-post@0.1.0','',
        '在已具备冻结上游文件的 Quant 工作区依次用 python -B -m tools.soxs_template.模块名执行 z8_j24_run、z8_j24_checks tests、z8_j24_history、z8_j24_segments、z8_j24_native_r2、z8_j24_native_r2 audit、z8_j24_events、z8_j24_match、z8_j24_solcheck、z8_j24_report。保留原生首轮中止协议，原生与审计使用 r2。']
    doc+='<details><summary>冻结版本</summary>'+'<br>'.join(spec)+'</details><script>const sel=document.getElementById("range");let side=0;function show(v){side=v;document.querySelectorAll("section").forEach((x,i)=>x.hidden=i!==2*sel.selectedIndex+side);document.querySelectorAll("button").forEach((x,i)=>x.setAttribute("aria-pressed",i===side))}sel.onchange=()=>show(side);show(0)</script></html>'
    atomic_write(detail/'report.md',('\n'.join(md)+'\n').encode())
    atomic_write(detail/'state.json',canonical(dict(goal='降低深回撤并保住上涨',decision='全部未通过，J01保留',retain=j1,variants=settings,results=text0,orders_enabled=False,forward=0,next='暂停静态限额和均线回补调参，拆解J25在前后两段方向相反的原因，区分SOL趋势、风险与真实入篮效应。')))
    atomic_write(dest/'J24.html',doc.encode())
    atomic_write(dest/'J24.binding.json',canonical(dict(sources=sources,html=digest(dest/'J24.html'),state=digest(detail/'state.json'),report=digest(detail/'report.md'),renderer=digest(Path(__file__)))))
    print(dest/'J24.html')
if __name__=='__main__':render()
