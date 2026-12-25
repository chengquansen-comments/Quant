"""Chinese portable report for the frozen J15-J20 runs."""
from .z8_j20_diagnostic import *
from .z3_downrisk_report import table
from html import escape
dest=cat(check20)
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
    svg='<svg viewBox="0 0 960 193" role="img" aria-label="J20 对 J01 累计相对终值曲线">'
    for t in sorted({L,H,0}):
        svg+=f'<text x="0" y="{yy(t)+4}">{int(t)}%</text><path d="M44 {yy(t)}h830" stroke="#c8d5df"/>'
    if l==0 and r==1300:svg+=f'<path d="M{xx(982)} 16v145" stroke="#b27c19" stroke-dasharray="4 3"/><text x="{xx(982)+4}" y="182">HYPE 入篮</text>'
    return svg+f'<polyline points="{points}" stroke="#00756e" stroke-width="2.2" fill="none"/><text x="880" y="{yy(v[-1])+4}">{v[-1]:+.2f}%</text><text x="44" y="182">{ds[l]}</text><text x="793" y="182">{ds[r]}</text></svg>'
def render():
    folders=[root,seg,testdir,native_dir,history,audit,check20]
    refs={q.name:verified(q)for q in folders}
    q={(r['phase'],r['cost'],r['key'],r['scenario']):r for r in data(seg,'segments')}
    z=dict(np.load(root/'paths.npz'));ds=z['dates'].tolist()
    idx={(t['cost'],t['key']):i for i,t in enumerate(data(root,'metrics'))if t['scenario']=='normal'}
    gate0=read_json(audit/'results.json')['results']['details']
    sm=data(audit,'summary')
    labels={k:k[3:6] for k in probe};labels[cash0]='简单留现'
    labels.update(dict(zip(family[-4:],['仅看加密风险','等名义上限','补足可接额度','等额按趋势分配'])))
    costname={'main':'主成本','stress':'压力成本'}
    phases=[('all',0,1300,'完整历史'),('pre',0,982,'无 HYPE'),('post',982,1300,'有 HYPE')]
    support0=data(check20,'support');reset=data(check20,'reset')
    matched=data(check20,'pair');short=data(native_dir,'native')
    txt=['J18 至 J20 均未达到替换标准。J20 将主成本下最大币种占加密下行风险的比例从 60.05% 降至 59.32%，但全期主压终值分别落后 11.17% 和 12.34%。维持 J01 研究基线，正式策略、交易权限和既有前瞻均不变。',
        'J20 在无 HYPE 段主压终值落后 13.05% / 12.84%，有 HYPE 段领先 2.16% / 0.58%。后段相对简单留现却落后 0.36% / 0.32%。后段主成本最大回撤较 J01 少 0.37 个百分点，最长水下期从 66 天延至 79 天。两段所处环境不同，无法从中分离 HYPE 入篮的因果影响。',
        '估风险时先按当日 355 减仓后的仓位计算同步收益，加上过去同期 J01 的 V7 和第三仓净损益率，使用上一期已知核心缩放系数。只用截至当天的 63 个共同收盘合约收益，含资金费。令 D 为组合收益负部的均方根，某币边际贡献等于该币单位收益与组合负部乘积的均值除以 D。将减仓前获准山寨币的正风险预算均分，扣除现有风险后，按各腿尚能接收的名义额度分配。BTC 不接收增量。风险按当前仓位线性估算，背景是冻结 J01 路径。实际评价按各候选自身成交和费用独立核算。',
        'J18 在等权加密篮子累计上涨时按原强度转配。J19 用胜率乘平均盈利，减去不盈利频率乘平均损失，再除以下行半偏差，正值乘原目标分配。沿用 ETH 相对 BTC、SOL 自身、HYPE 二者较弱的正趋势许可。HYPE 受反转调整时禁止新增。单腿最多为原目标 1.35 倍，首次新增分别不超过原腿的 10%、10%、5%，持续获准可提高步长。邻档 42 和 84 期。简单留现保留原 355 减仓，只把释放的额度留作现金。',
        '四币的实际下行风险按模拟成交净损益分解。每期各腿净损益除以期初总权益，乘以组合净收益的负部，取均值并除以组合下行半偏差。四币、V7 和第三仓贡献之和等于组合下行半偏差。集中度为四币最大正贡献占四币正贡献之和。负贡献不抹掉，单独保留在分腿表。名义集中度按有币仓的共同收盘计算。主压均以 SOL 为最大风险来源。',
        '排除 J20 自身预热后，主成本有 597 个决策日释放额度。J20 在 70 天承接，使用累计释放比例的 2.68%，同窗 J01 为 41.00%。两者以每日原始目标权重求和，未按后续账户净值放大。相同转配总额下，改按 J20 分配仅令终值多 0.13% / 0.09%。逐日比较只有 22 天分配不同。把 V7 与第三仓移出风险估计，全期结果也非常接近。可供重新分配的空间有限。',
        '全期主成本最深回撤出现在 2021 年 11 月，尚在预热期。事后统一剔除开头 84 期，日历回撤由 21.94% 降至 21.26%，但年化从 305.36% 降至 295.56%。同期简单留现的回撤为 21.24%，年化 295.66%。保留原始区间，不用截断期改变验收结论。无 HYPE 段 SOL 的净对数收益贡献比 J01 少约 14.81 个百分点，是最大机会成本来源。',
        '完整历史 2021-10-06 至 2026-12-10，10 万 USDT 连续复利，主压单边 10 / 30 基点，沿用日级决策、345 报价、351 及 195，分钟只模拟执行。V7 按日净损益，第三仓用历史代理，真实合约重叠另测 94 期。无 HYPE 段截至 2025-09-05 收盘，有 HYPE 段从该收盘后的第一笔收益开始，分段重置峰值。主规格开头 63 期和入篮后 17 期沿用 J01，不用占位价。所有结果均为已见历史。',
        '本轮 13 个试验八块 PBO 为 28.57%，六块为 45.00%。累计 2590 项自 2022-10-07 起的八块 PBO 为 8.57%。累计和局部样本不同，两组都保留。DSR 反映整体夏普强度，不能据此推断有增量。有 HYPE 段只有两个完整 126 期、一段 252 期，均不足四段。63 期配对重抽 5000 次，后段压力成本相对 J01 的终值差第 5 至 95 分位为 −1.16% 至 +1.48%。重抽仅作诊断，独立前瞻为零。']
    md=['# J18 至 J20 下行风险预算检验','',txt[0],'','双成本均按主 / 压力列示。','','|阶段|方案|年化|日历最大回撤|最大币风险占比|相对 J01 终值|','|---|---|---:|---:|---:|---:|']
    doc="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>J20 风险贡献与转配</title><style>
body{font:16px/1.65 system-ui;background:#f5f8fa;color:#173343;margin:0 auto;max-width:1210px;padding:3vw}header{padding:24px;border-radius:16px;background:#103846;color:white}h1{font-size:clamp(22px,4vw,36px);margin:5px 0}h2{margin:24px 0 8px}p{max-width:95ch}button,select{padding:8px 12px;background:white;border:1px solid #73989c;font:inherit;border-radius:8px;margin:5px 4px}button[aria-pressed=true]{color:white;background:#00756e}div{overflow-x:auto}table{width:100%;font-size:14px;border-collapse:collapse;background:white;white-space:nowrap;text-align:right;font-variant-numeric:tabular-nums}td,th{padding:8px;border-bottom:1px solid #e1e7ef}th{background:#e3edf1}td:first-child,th:first-child{position:sticky;left:0;background:#eaf4f5;text-align:left}tr:hover{background:#edfaf5}summary{cursor:pointer;font-weight:600;padding:10px 0}svg{width:100%;max-width:1020px;background:white;margin-top:6px}svg text{font-size:14px;fill:#325262}small{color:#4c6475}header b{color:#fed089}details{margin-top:9px}strong{color:#00756e}</style>
<header>J18 — J20　/　2026-12-25　/　历史回放<h1>风险预算压低了转配量，收益未保住</h1><b>维持 J01 研究基线</b>　主成本全期最大回撤相同，J20 终值低 11.17%</header>"""
    txt.append('扩展训练重选路径与 J01 持平，滚动 504 期重选路径的主压相对终值为 +0.20% / −0.02%，均为策略族外推。J20 撤销前三大贡献段后全期相对终值为 −12.06% / −12.81%。五组第三仓替换两档年化均落后。J20 延迟一个决策后的全期终值相对同样延迟的 J01 低 8.49% / 8.04%。')
    doc+='<p>'+txt[1]+'</p><label>区间<select id="range"><option>完整历史</option><option>无 HYPE</option><option>有 HYPE</option></select></label><button onclick="show(0)">主成本</button><button onclick="show(1)">压力成本</button>'
    for ph,left,right,name in phases:
        for k in probe:
            pair=lambda n:' / '.join(pc(q[ph,c0,k,'normal'][n])for c0 in cost)
            md.append('|'+name+'|'+labels[k]+'|'+'|'.join(pair(n) for n in ('cagr','daydd','rc_share','relative_end'))+'|')
        for c in cost:
            def get(k,t='normal'):return q[ph,c,k,t]
            def tb(fields,header,ks=probe):
                return table('方案 '+header,[[labels[k],*[fn(get(k)[n])for n,fn in fields]]for k in ks])
            bp=lambda x:f'{float(x)*1e4:.2f}'
            doc+='<section'+('' if ph=='all'and c=='main'else ' hidden')+f'><h2>{name}　{costname[c]} · {right-left} 个收益日</h2><strong>J20 相对 J01 的累计终值变化</strong>'+plot(z,idx,c,left,right,ds)
            doc+=tb([(n,pc)for n in ('cagr','daydd','rc_share','rc_accountshare','largest')]+[('rc_risk',bp),('relative_end',signed),('matched',signed)],'年化 回撤 最大币/币风险 最大币/全组合风险 最大币名义份额 下行风险bp 相对终值 匹配后终值')
            doc+='<small>两列终值均对比同期 J01。风险份额以各项正贡献之和为分母，最大币为 SOL。下行风险按每个共同收盘收益计，100 bp 等于 1%。</small>'
            doc+='<h2>各腿对组合下行风险的贡献 · bp</h2>'+tb([('rc_'+n,bp)for n in ('btc','eth','sol','hype','v7','third','risk')]+[('rc_hhi',nm),('rc_loss_weighted',pc)],'BTC ETH SOL HYPE V7 第三仓 合计 币风险HHI 亏损日最大币损失占比')
            doc+='<h2>J20 的收益来自哪里</h2>'+tb([(n,pc)for n in ('cagr','daydd','rc_share','average')]+[('vs_J17',signed),('vs_cash',signed),('relative_end',signed)],'年化 回撤 最大币风险份额 平均敞口 对J17终值 对留现终值 对J01终值',[focus,*family[-4:]])
            doc+='<small>等额按趋势分配仅作归因，按 J20 每天相同的转配总量分给趋势分数较高的腿。等名义上限把各币边际设为 1。补足可接额度将风险排序后尚未使用的额度按趋势再分配。</small>'
            doc+='<details><summary>交易成本后的收益、回撤次数与分窗胜场</summary>'+tb([('total',pc),('ending',nm),('daily_calmar',nm),('sharpe',nm),('sortino',nm),('cvar95',pc),('capture',pc),('turn',nm)],'累计收益 期末权益U 日历Calmar Sharpe Sortino ES95 上涨捕获 年换手倍')
            doc+=tb([(n,str)for n in ('runs10','runs20','days20','underwater','w126head','w126tail','w252head','w252tail')],'≥10%次数 ≥20%次数 ≥20%天数 最长水下天数 126正胜 126倒胜 252正胜 252倒胜')
            doc+='<small>连续账本期末权益与分段累计收益分别列示。胜场按共同收盘 Calmar 严格高于 J01 统计。10% / 20% 次数按相邻权益新高之间的独立回撤计算。</small></details>'
            doc+='<details><summary>执行压力与新增额度使用</summary>'+table('情景 J01年化 J20年化 J01回撤 J20回撤 留现回撤 相对J01终值',[[tag,pc(get(j1,t)['cagr']),pc(get(focus,t)['cagr']),pc(get(j1,t)['daydd']),pc(get(focus,t)['daydd']),pc(get(cash0,t)['daydd']),signed(get(focus,t)['relative_end'])]for t,tag in zip(conditions,['正常','延迟一天','薄成交','穿价5bp','减仓半成','换仓受阻'])])
            doc+=table('版本 有效期 释放期 转配期 多币接收期 使用比例',[[labels[t['key']],t['eligible'],t['pool_days'],t['transfer'],t['joint'],pc(t['portion'])]for t in support0 if t['phase']==ph and t['cost']==c])+'</details></section>'
    for title,ix in [('归因与预热期',[5,6]),('设计与计量',[2,3,4,7]),('稳健性',[8,9])]:
        doc+='<h2>'+title+'</h2>'+''.join('<p>'+txt[i]+'</p>'for i in ix)
        md+=['','## '+title,'']+sum(([txt[i],'']for i in ix),[])
    md.insert(3,txt[1])
    checks=['full','matched','delay','126','252','neighbors','concentration','omit_best','pbo','dsr','walk_forward','forward']
    doc+=table('版本 Calmar 等敞口 延迟 126 252 邻域 事件集中度 撤最佳 PBO DSR 时序外推 前瞻',[[labels[k],*[gate0[k+'#'+j1]['check']['gates'][n]for n in checks]]for k in primary])
    doc+=table('版本 成本 最大正段 前三段 有效正段数 负贡献和 匹配后终值 撤前三终值',[[labels[t['key']],costname[t['cost']],pc(t['top1']),pc(t['top3']),nm(t['effective']),nm(t['negative_sum']),pc(t['matched']),pc(t['after3']) if t['after3'] else '不足'] for t in sm])
    doc+='<h2>原生合约重叠 · 10 万 U · 2026-07-29 至 12-10</h2>'+table('方案 成本 累计收益 回撤',[[labels[t['key']],costname[t['cost']],pc(t['total']),pc(t['dd'])]for t in short if int(t['seed'])==100000 and t['mode']=='liquid'])
    md+=['## 独立版本','']+['- '+k for k in spec]
    md+=['','按顺序用 python -B -m tools.soxs_template.模块名执行 z8_j20_run、z8_j20_checks native、z8_j20_checks tests、z8_j20_history、z8_j20_checks audit、z8_j20_segments、z8_j20_diagnostic、z8_j20_report。历史累计以独立 z8_j20_history 为准。早期检查文件中未使用的 adjust 入口含旧前缀断言，不用于复现。需工作区冻结历史源数据和依赖。']
    doc+='<details><summary>配置名称及版本</summary>'+'<br>'.join(spec)+'</details><script>const sel=document.getElementById("range");let side=0;function show(v){side=v;document.querySelectorAll("section").forEach((x,i)=>x.hidden=i!==2*sel.selectedIndex+side);document.querySelectorAll("button").forEach((x,i)=>x.setAttribute("aria-pressed",i===side))}sel.onchange=()=>show(side);show(0)</script></html>'
    atomic_write(check20/'report.md',('\n'.join(md)+'\n').encode())
    atomic_write(check20/'state.json',canonical(dict(goal='按新增下行风险分配额度并保住两段收益',results=txt,retain=j1,decision='不替换J01',variants=list(spec),next='停止围绕转配比例微调，区分SOL原有仓位和新增额度风险，优先研究大幅回撤来源。',limits='后段只有318个收益日，完整分窗不足。',orders_enabled=False,forward=0)))
    atomic_write(dest/'J20.html',doc.encode())
    atomic_write(dest/'J20.binding.json',canonical(dict(sources=refs,html=digest(dest/'J20.html'),state=digest(check20/'state.json'),report=digest(check20/'report.md'),renderer=digest(Path(__file__)))))
    print(dest/'J20.html')
if __name__=='__main__':render()
