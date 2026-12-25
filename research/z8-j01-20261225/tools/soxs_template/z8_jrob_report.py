"""One offline report from immutable joint portfolio runs."""
from .z8_jrob_offsets import *
from .z3_downrisk_report import table
from . import z8_jrob_offsets as offsets
from html import escape
def run():
    layers=[firstset,secondset];hashes={offsets.out.name:verified(offsets.out)}
    inputs=[s.root.with_name(s.root.name.replace('_2026','-'+tag+'_2026'))for s in layers for tag in ['native','history']]
    for p in [home,original_audit.audit,*inputs,*[f for s in layers for f in (s.root,s.audit,s.testdir)]]:
        hashes[p.name]=verified(p)
    primary=firstset.primary+secondset.primary;allkeys=[style,j1,*primary]
    labels=dict(zip(allkeys,['195＋355','J01 三窗投票','J07 平分','J08 投票和平分各半','J09 连续逆波动','J10 投票＋旧仓限制','J11 平分＋旧仓限制','J12 仅加密半份','J13 仅V7半份','J14 平分＋本金上限']))
    rows={};sm={};nv={};credit={};changes={}
    for s in layers:
        for t in data(s.root,'metrics'):rows[t['key'],t['cost'],t['scenario']]=t
        for t in data(s.audit,'summary'):sm[t['key'],t['cost'],t['ref']]=t
        for t in data(s.audit,'credit'):credit[t['key'],t['cost']]=t
        for t in data(s.audit,'replacements'):changes[t['key'],t['cost'],t['tag']]=t
        for t in data(s.root.with_name(s.root.name.replace('_2026','-native_2026')),'native'):
            if t['mode']=='liquid':nv[t['key'],t['cost'],int(t['seed'])]=t
    for t in data(original_audit.audit,'summary'):sm[j1,t['cost'],t['ref']]=t
    co={(t['key'],t['ref'],t['cost'],int(t['width'])):t for t in data(out,'summary')}
    paired={(t['key'],t['ref'],int(t['step'])):t for t in data(out,'paired')}
    pct=lambda v:f'{float(v):.2%}'
    fmt=lambda x:f'{float(x):.3f}'
    def line(c,k):
        t=rows[k,c,'normal'];v=rows.get((k,c,'stuck'))
        return [labels.get(k,k),pct(t['cagr']),pct(t['calendar_dd']),t['runs20'],t['days20'],fmt(t['calmar']),pct(v['calendar_dd']) if v else '—',pct(t['gross'])]
    md=['# J01 抗过拟合复核 · J07 至 J14','','主线 195 无 BRK、第三仓 351 与加密 355 动态25日。2021-10-06 至 2026-12-10，持续复利 10 万 U，主压单边 10 与 30 基点。','','|版本|成本|年化|回撤|20%事件|20%天数|Calmar|换仓受阻回撤|平均敞口|','|---|---|---|---|---|---|---|---|---|']
    doc="""<!doctype html><html lang="zh-CN"><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>J01 抗过拟合检验</title><style>body{margin:auto;padding:3vw;max-width:1100px;background:#f5f7f2;color:#173345;font:16px/1.65 system-ui,sans-serif}h1{font-size:clamp(25px,4vw,39px);margin:5px 0}h2{margin:28px 0 10px}small,summary{color:#086459}div{overflow:auto}table{background:white;width:100%;border-spacing:0;font-size:14px;white-space:nowrap;font-variant-numeric:tabular-nums}th,td{padding:9px;text-align:right;border-bottom:1px solid #e3e9e6}th{color:white;background:#164457}td:first-child,th:first-child{text-align:left}tr:hover{background:#def3e8}nav{position:sticky;top:0;padding:10px 0;background:#f5f7f2}button{font:inherit;background:#fff;border:1px solid #176660;color:#176660;padding:6px 16px;cursor:pointer}button[aria-pressed=true]{background:#176660;color:white}aside{background:#e0efe7;padding:16px}details{margin-top:15px}svg text{fill:#425966;font-size:13px}</style>
<small>QuantSaaS　/　Z8.J07–J14　/　2026-12-25</small><h1>分散收益来源，会付出多少代价？</h1>
<aside><b>维持 J01 作为联合研究对照。</b> J11 提高了半年窗口的稳定性，但一年期倒排仅赢 2/5，旧仓退出受阻时损失更重。J10 降低了换仓积压的回撤，仍未解决贡献集中。全部新版本维持观察，不影响正式 Z3 和报价。</aside>
<p>同一笔 10 万 USDT 复利，2021-10-06 至 2026-12-10，共 1,300 个共同收盘收益。全程保留 195、加密 355 动态 25 日与 345 报价。只变更增强额度。原第三仓 351-vote 是 J01 的分配方式，不使用同号加密 351。沿用冻结历史时钟，12 月 24 日启用的新规则未追溯。长窗 V7 用日收益代理。</p>
<nav><button aria-pressed="true" onclick="swap(0)">主成本 · 10 bp</button><button aria-pressed="false" onclick="swap(1)">压力成本 · 30 bp</button></nav>"""
    for c in cost:
        doc+='<section'+(' hidden' if c=='stress' else '')+'>'
        head='组合 年化 最大回撤 20%次数 20%天数 Calmar 旧仓积压回撤 平均敞口'
        doc+='<h2>01　先看退出能力和深回撤</h2><p>最大回撤按逐日估值，Calmar 按共同收盘。旧仓积压让换仓减单不成交，新增继续经过原保证金审查。20% 次数按离开前高至恢复前高的一段只计一次。</p>'+table(head,[line(c,k) for k in allkeys])
        variants=[*firstset.family,*secondset.family]
        for k in [style,j1,*variants]:md.append('|'+k+'|'+c+'|'+'|'.join(map(str,line(c,k)[1:]))+'|')
        doc+='<details><summary>全部 24 个冻结版本</summary>'+table(head,[line(c,k)for k in variants])+'</details>'
        counts=[];risk=[];money=[];native=[];crosses=[];period=[];dist=[]
        for k in allkeys:
            v=rows[k,c,'normal']
            risk.append([labels[k],pct(v['es95']),pct(v['worst_return']),fmt(v['sharpe']),fmt(v['sortino']),pct(v['capture']),fmt(v['total_turn']),v['duration'],pct(v['peakgross'])])
            money.append([labels[k],f"{float(v['ending'])/1e4:,.1f}",pct(v['reserve']),pct(v['mean']),pct(credit[k,c]['vs_cash']),pct(rows[k,c,'delay']['calendar_dd']),pct(rows[k,c,'half']['calendar_dd']),pct(rows[k,c,'thin']['calendar_dd'])])
            native.append([labels[k],*[pct(nv[k,c,n]['total']) for n in nt.sizes],pct(nv[k,c,100000]['dd'])])
            period.append([labels[k],*[pct(v[x0]) for x0 in ['pre_cagr','pre_dd','post_cagr','post_dd']]])
            if k==style:continue
            q=sm[k,c,style]
            w=' · '.join(q[t] for t in ('126-head','126-tail','252-head','252-tail'))
            counts.append([labels[k],w,pct(q['top1']),pct(q['top3']),pct(co[k,style,c,126]['merged_top3']),fmt(q['effective']),q['negative']])
            dist.append([labels[k],pct(co[k,style,c,126]['offset_pass']),pct(co[k,style,c,252]['offset_pass']),pct(q['matched']),pct(q['after3']) if q['after3']else '—',pct(sm[k,c,j1]['matched']) if k!=j1 else '—'])
            if k!=j1:
                vs=[t for (key,charge,name),t in changes.items()if key==k and charge==c]
                assert len(vs)==5
                crosses.append([labels[k],sum(float(t['calmar'])>0 for t in vs),pct(min(float(t['gain'])for t in vs)),pct(max(float(t['dd_delta'])for t in vs))])
        doc+='<details><summary>风险和费用</summary>'+table('组合 尾部日均损失 最差共同收益 Sharpe Sortino 上涨捕获 年换手倍数 恢复期 峰值名义',risk)+'</details>'
        doc+='<h2>02　稳定性对照</h2><p>统一对 195＋355。依次列出 126 期正倒排胜数（各 10 窗），252 期正倒排胜数（各 5 窗）。合并列将相邻第 5、6 段合成同一行情再算前三占比。</p>'+table('组合 窗口胜数 最大正段 前三正段 合并后前三 有效正段 负段',counts)
        doc+='<h2>03　结果是否依赖开账日？</h2><p>依次平移每个窗口的起点，每次仍使用不重叠区间，统计能赢至少 60% 窗口的起点比例。不同起点不独立。终值增幅均以 195＋355 为准，末列另以 J01 为准。匹配缩减平均总敞口较高的一方，并计入费用。撤前三按每套方案的正贡献重放，取双成本交叉撤回中较差者。</p>'+table('组合 126期达标起点 252期达标起点 匹配后终值 撤前三终值 匹配后对J01',dist)
        doc+='<h2>04　有无 HYPE</h2><p>以 2025-09-05 收盘切分，库存连续，段内回撤重置。</p>'+table('组合 无HYPE年化 回撤 有HYPE年化 回撤',period)
        doc+='<details><summary>资金、成交与同预留对照</summary><p>冻结相同预留与实际核心倍率，把第三仓换成现金，重算原有执行和调拨成本。后三列为不同压力下的回撤。</p>'+table('组合 期末万U 平均预留 第三仓 对现金终值 晚一轮 半卖 半容量',money)+'</details>'
        doc+='<h2>05　原生合约和第三仓替换</h2><p>2026-07-29 至 2026-12-10，94 个共同收盘收益，分本金独立重开。各本金列为累计收益。四个规模不等于四组独立样本。</p>'+table('组合 1万U 5万U 10万U 20万U 10万回撤',native)
        doc+='<details><summary>五种资产替换</summary><p>第三仓分别换为 XLV、IAU、SIVR、USO 及四项同时替换，对同篮子 195＋355。</p>'+table('组合 Calmar领先数 最小年化增幅 最大回撤变化',crosses)+'</details></section>'
    doc+='<h2>06　直接挑战 J01</h2><p>在两档成本下用相同区块配对重抽 5,000 次，观察年化和 Calmar 同时超过 J01 的频次。它只衡量既有历史的敏感性。</p>'+table('组合 63期区块 126期区块',[[labels[k],*[pct(paired[k,j1,n]['both']) for n in (63,126)]]for k in primary])
    notes=['第三仓没有已有库存且没有新增空间时才申请增强，仍按预留、库存、分档压力和每日名义限速核算。J07 平分 15 个倍率点，J08 对半混合投票与平分，J09 平均三个期限的倒波动份额。J10、J11 分别在原投票、平分上加旧仓限制。对目标为零或换向却仍有库存的腿，合计其绝对名义占比 U，申请量乘 5%/(5%+U)。','J12、J13 分别只启用加密或 V7 的一半增强额度。J14 在平分的基础上，每仓额外名义再限制于对应本金的 7.5%。两轮共 24 个配置。原始收益与风险门槛均保留。旧仓积压仅回放中心版本，邻档标为未测。','新族八块 PBO 为 52.86%，超过 20% 门槛。累计 2,565 项的截尾历史八块 PBO 为 8.57%，不能代替局部检验。没有独立前瞻，也没有一套新中心方案在两档相同敞口下同时赢过 J01。停止同窗调参。']
    doc+=''.join('<p>'+t+'</p>' for t in notes)+'<script>function swap(i){document.querySelectorAll("section").forEach((s,j)=>s.hidden=i!==j);document.querySelectorAll("button").forEach((s,j)=>s.setAttribute("aria-pressed",i===j))}</script></html>'
    md+=['',*notes,'','## 证据','策略主表、年度与撤销结果、原生合约重开及全起点统计分别存于独立冻结目录。正式策略与委托保持不变。']
    atomic_write(out/'report.md',('\n'.join(md)+'\n').encode())
    atomic_write(cat(out)/'J01-robustness.html',doc.encode())
    atomic_write(out/'state.json',canonical(dict(goal='降低J01历史依赖与旧仓风险',retain=j1,execution='research_only',orders_enabled=False,variants=firstset.settings|secondset.settings,observation=[primary[3],primary[4]],evidence=hashes,conclusion=notes,next='锁定J01、J10、J11及195＋355，在未见的换仓和强趋势中按实际库存记录，不追溯改变样本。',forward=0)))
    atomic_write(cat(out)/'J01-robustness.binding.json',canonical(dict(sources=hashes,html=digest(cat(out)/'J01-robustness.html'),report=digest(out/'report.md'),state=digest(out/'state.json'),renderer=digest(Path(__file__)))))
if __name__=='__main__':run()
