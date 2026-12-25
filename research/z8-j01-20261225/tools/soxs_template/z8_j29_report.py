"""J26-29 reproducible research summary. No external scripts or network in the report."""
from .z8_j29_paired import *
from .z8_j27_events_r2 import failed
dest=cat(check29)
names={k:k[3:6]for k in probe}
pair=lambda a:' / '.join(f'{float(x):.2%}'for x in a)
def render():
    folders=[basket,match26,eventsdir,j27,solnet,root,alt,seg,testdir,native_dir,audit,history,check29]
    refs0={p.name:verified(p)for p in folders}
    E=data(solnet,'episodes');S=[q for q in data(j27,'stats')if q['method']=='isolated']
    A=data(audit,'summary');B=data(check29,'baskets');D=data(match26,'decomp');T=data(check29,'trials')
    U=data(solnet,'totals');M=data(seg,'segments');groups0=data(j27,'groups')
    assert len(E)==198 and len(S)==6 and len(B)==96
    assert all(v['check']['status']==gate.FAIL for v in read_json(audit/'results.json')['results']['details'].values())
    payload=dict(episodes=E,stats=S,aggregate=U,books=B,decomp=D,trials=T,audit=A,keys=probe,metrics=[v for v in M if v['key']in probe])
    points=[
     '保留 J01。入篮后的 318 期，即使只保留 ETH、SOL 及原有 BTC 轮换，J25 仍改善了同期组合。相同起始账户下，两币的改善稍大。没有证据支持把 HYPE 入篮日期当作启用开关。',
     '原账本含 HYPE 时主成本后段终值优势为 9.61%。J01 在入篮日已滚至 1054.38 万 U，J25 为 565.12 万 U。若均继承 J01 资金和库存，在当天才切换 SOL 风控，后段优势为 3.40%。均继承 J25 则为 2.87%。两个方向的对数差取平均，J25 规则对应 3.13%，前序状态对应 6.28%。两部分按乘法合成，不能把全部差异归为账户规模。压力成本对应 3.23% 与 3.50%。',
     '无 HYPE 早期，J25 主成本在 435 个决策日减仓。减仓期平均少配 SOL 约占总权益 11.86 个百分点，后段 110 日仅 2.00 点。前段 22 次 SOL 上行事件仅 1 次减仓有利，15 次下行事件中 13 次有利。按当次已发生涨跌分组只能用于事后解释。前段降低仓位恰逢多轮大幅上涨，后段实际减仓小、单次失误代价明显下降。',
     'M16 从 2023-10-12 到 2024-01-16 连续 64 个共同决策日，SOL 单位合约净收益近 +340%，平均少配 26.64 个账户百分点。至下一事件开始前，保留该次减仓相对单独撤销该次损失 35.67%。撤销最亏 1 次和 3 次后，前段主成本相对 J01 仍落后 21.34% 与 9.31%，压力成本落后 18.72% 与 7.29%。',
     '后段主成本 13 段中 6 胜、4 负、3 平，均盈 0.51%，均亏 0.06%，盈亏比 8.56。压力成本 12 段中 7 胜、4 负、1 平，盈亏比 7.50。前三次正贡献占比 81.91% / 78.38%，均亏样本各只有 4 次，不能当作稳定赔率。',
     'J28 使用 SOL 相对 ETH 的正向趋势，J29 使用 SOL 自身正向对数收益相对下行波动的补偿。以过去 63 个共同日收益计算，分母分别为相对收益平方和、SOL 负收益平方和的平方根。正部经 tanh 连续映射后降低 J25 应减比例，仍按首次 5 点、持续 10 点、恢复 5 点，上限 50%。另测 42 和 84 期，不以入篮日期决定交易。',
     'J28 与 J29 全期主成本分别比 J25 多 39.77% 和 34.50%，相对 J01 仍少 17.88% 和 20.98%。按 M16 原日期窗直接比较四条实际连续路径，J25、J28、J29 相对 J01 分别为 −35.57%、−6.20%、−13.00%。完整账本同窗和单次撤回使用不同对照，不能互换。',
     '新增 6 个配置的 8 块 PBO 为 45.71%，6 块为 75.00%，累计 2611 项截尾同窗 8 块为 8.57%。DSR 通过但对 J01 两方案的 42、84 期邻档均未通过，延迟、等平均敞口和时序外推也未通过。对 J25，两方案的新增正贡献在前三段占比均超过 96%。后段只有 2 个完整 126 期和 1 个 252 期，达不到独立验证要求。']
    methods=[
     '2021-10-06 至 2026-12-10，初始 10 万 USDT，连续复利，主压单边 10 / 30 基点。按原冻结纽约共同收盘决策与北京时间 08:00 被动报价，分钟只模拟成交，保留部分成交、未平库存及资金费。V7 日净收益、第三仓历史代理，均为已见历史。无委托或自动晋级。正式策略、J01 前瞻不变。',
     'J26 采用冻结 Z3.79 双币底座及 BTC 轮换。双币不迁移底层模型，重建 ETH、SOL 广度、周线保护、252 日资金比例、趋势预算、V7 和第三仓可用空间，按 314、355、351、195 和 345 的相同逻辑连续成交。双币承接入篮前 ETH 参数。分界为 2025-09-05 收盘，之前 982 期，之后 318 期。验证入篮前各自净值与库存相同、两币 HYPE 全程为零。反事实含未迁移模型及其联动影响。',
     'J27 以原始 SOL 目标比 J01 低逾 1e−10 的连续决策段为一次减仓。逐笔把该段切回 J01，其他日期保留 J25，独立重演整个组合。胜负按保留该段相对撤回路径至下一组触发前或期末的净收益，绝对值不超过 1e−12 为平。所有段含平局作分母，盈亏比为盈利段均值除以亏损段平均绝对值。跨界事件 M37、S38 在两段各计切片，整期各计一次。撤回路径不能直接连乘。',
     '避损和错失分别取 SOL 每日净亏损减少及正收益减少的正部，额外亏损、额外盈利单列。两条路径都用自身事件起始权益归一为百分点，包含费用、恢复期及成交差异。单笔期间可能复利超过起始权益。避损减错失不等于组合相对收益，其他腿、路径和收益分母也会变化。事件贡献集中度为正贡献排序。阶段收益率均为各自净值之比，折算年化与终值变化分列。',
     'J28、J29 的抗过拟合检验包括主压、全期及分段、双币、平均敞口对照、原生 94 期、执行延迟、减仓半成、换仓阻断、五组第三仓替换、同预留现金、13 段撤回、首尾分窗与历史扩展及滚动重选。累计族按共同可用样本计。独立前瞻 0。',
     '保留三个中止记录。J27 首轮统计时 Calmar 字段引用错误；J28/J29 初版误将 SOXS 空头视作非法负权重，第二次对照索引顺序颠倒。修复仅涉及计算校验与读取，没有修改交易公式或门槛。']
    md=['# J26—J29 · SOL 减仓的收益来源','',points[0],'','## J26 同期篮子与同一账户起点','','|篮子|成本|原连续相对终值|同 J01 起点|同 J25 起点|规则部分|前序状态部分|','|---|---|---:|---:|---:|---:|---:|']
    for q in D:md.append('|'+('三币'if q['basket']=='three'else'双币')+'|'+q['cost']+'|'+'|'.join(f"{float(q[k]):.2%}"for k in ('total','same_J01','same_J25','mean_policy','inherited'))+'|')
    md+=['','## J27 逐次撤回','','|阶段|成本|胜/负/平|胜率|平均盈利|平均亏损幅度|盈亏比|','|---|---|---|---:|---:|---:|---:|']
    for q in S:md.append(f"|{q['phase']}|{q['cost']}|{q['wins']}/{q['losses']}/{q['flat']}|{float(q['rate']):.2%}|{float(q['avgwin']):.2%}|{float(q['avgloss']):.2%}|{float(q['payoff']):.2f}|")
    md+=['','## J28、J29 完整组合，主 / 压','','|阶段|方案|年化|日历最大回撤|相对 J01 终值|','|---|---|---:|---:|---:|']
    for ph in ('all','pre','post'):
        for k in probe:
            q=[next(r for r in M if(r['phase'],r['cost'],r['key'],r['scenario'])==(ph,c,k,'normal'))for c in cost]
            md+=['|'+ph+'|'+names[k]+'|'+'|'.join(pair(r[n]for r in q)for n in ('cagr','daydd','relative_end'))+'|']
    md+=['','## 解释与复核','']+sum(([s,'']for s in points[1:]+methods),[])
    for c in cost:
        md+=['## '+c+' · 49 次事件（避损、错失为起始权益百分点）','','|编号|首次减仓|恢复原目标日或终点|核算至|天数|避损|错失|保留减仓的相对收益|','|---|---|---|---|---:|---:|---:|---:|']
        for r in E:
            if r['cost']==c and r['phase']=='all':md.append(f"|{r['id']}|{r['signal']}|{r['stop']}|{r['settle']}|{r['cut_days']}|{100*float(r['avoided']):.3f}|{100*float(r['missed']):.3f}|{float(r['isolated']):+.3%}|")
    md+=['','## 策略及版本','']+['- '+k for k in spec]
    for d0 in (basket,eventsdir,match26,check29):
        md+=['- '+read_json(d0/'protocol.json')['strategy_id']+'@0.1.0 · [全部变体编号](../'+d0.name+'/protocol.json)']
    md+=['','J27 的事件编号均为诊断性反事实，逐一登记在撤回协议。主表来自 r3 复算，部分子目录沿用冻结 r2 目录名，父摘要绑定至 r3。']
    doc=HTML+''.join('<p>'+v+'</p>'for v in points[1:])+'<h2>方法与证据边界</h2>'+''.join('<p>'+v+'</p>'for v in methods)+'</article><script>const D='+json.dumps(payload,ensure_ascii=False,separators=(',',':'))+';'+JS+'</script></html>'
    atomic_write(check29/'report.md',('\n'.join(md)+'\n').encode())
    atomic_write(check29/'state.json',canonical(dict(goal='分离入篮、持仓路径与SOL减仓影响',results=points,methods=methods,variants=settings,retain=j1,decision='J25、J28、J29不晋级',next='保留J01。优先做统一执行规模下的资金路径与成交归因，不按入篮时间切换规则。',forward=0,orders_enabled=False)))
    atomic_write(dest/'J29.html',doc.encode())
    atomic_write(dest/'J29.binding.json',canonical(dict(sources=refs0,html=digest(dest/'J29.html'),report=digest(check29/'report.md'),state=digest(check29/'state.json'),renderer=digest(Path(__file__)))))
    print(dest/'J29.html')
HTML="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>J26—J29 · SOL 逐次减仓检验</title><style>
body{font:16px/1.68 system-ui;color:#163442;background:#f5f8fa;max-width:1180px;margin:auto;padding:3vw}header{background:#103644;color:#fff;border-radius:16px;padding:24px}h1{font-size:clamp(22px,4vw,35px);margin:7px 0}h2{font-size:21px;margin:25px 0 10px}select,button{font:inherit;background:white;border:1px solid #8ea7ac;padding:6px;border-radius:6px;margin:5px;color:#193948;cursor:pointer}table{font:14px/1.5 system-ui;font-variant-numeric:tabular-nums;border-collapse:collapse;width:100%;background:white;white-space:nowrap;text-align:right}td,th{padding:9px;border-bottom:1px solid #dce6ea}th{position:sticky;top:0;background:#dfecef;z-index:1}td:first-child,th:first-child{text-align:left}section{overflow:auto}#list{max-height:430px}tr:hover{background:#fff5db}.up{color:#007468}.down{color:#b23918}article{max-width:960px}small{color:#536578}strong{color:#ffdaa6}.bar{display:inline-block;height:9px;border-radius:4px;margin-left:5px}summary{cursor:pointer;margin:12px 0}#controls{position:sticky;top:0;background:#f5f8fa;z-index:2;padding:8px 0}</style>
<header>J26—J29　·　2021-10-06 至 2026-12-10<h1>减少 SOL，避开了多少下跌，又错过多少上涨</h1><strong>保留 J01</strong>　入篮后同一时期的双币组合也有改善。前序资金与库存解释部分增量。</header>
<div id="controls"><label>成本<select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select></label><label>阶段<select id="phase"><option value="all">完整历史</option><option value="pre">入篮前</option><option value="post">入篮后</option></select></label></div>
<h2>01　入篮后的 318 期 · 固定同窗</h2><section id="state"></section><small>J25 相对同篮子 J01 的累计终值增量。分别在两种历史账户上切换政策，最后两列按乘法合成原结果。</small>
<h2>02　J27 逐次撤销同一段减仓</h2><section id="stats"></section><small>避损和错失按每段起点权益的百分点计算。胜率分母含平局。盈亏比为平均盈利除以平均亏损幅度。跨界一笔在分段表各列一次。</small>
<label>排序<select id="sort"><option value="signal">按信号日期</option><option value="low">最大损失优先</option><option value="high">最大收益优先</option></select></label><section id="list"></section>
<small>比较保留与撤销本次减仓，核算至下一次减仓前或样本末。SOL 收益为减仓期间单位合约净收益。避损与错失只含 SOL，组合相对收益还受其他腿影响。＊ 跨界切片。</small>
<h2>03　完整组合 · <span id="period"></span></h2>
<label>币篮<select id="basket"><option value="three">实际路径，入篮后含 HYPE</option><option value="two">虚拟双币，始终不含 HYPE</option></select></label>
<section id="book"></section><small>累计收益和年化从区间起点算起。两组均保留 BTC 轮换、V7 和第三仓。匹配项按平均总名义降低较高一方，计入合成再平衡费。</small>
<h2>04　入篮日继承同一 J01 账户 · 固定同窗</h2><section id="cross"></section>
<h2>05　完整历史抗过拟合</h2><section id="audit"></section><small>正倒排胜场以 Calmar 严格超过对照计算。全期 126 期有 10 窗，252 期有 5 窗。</small>
<article><h2>归因、反例及结论</h2>"""
JS=r"""
const $=s=>document.getElementById(s),pct=x=>(100*Number(x)).toFixed(2)+'%',pts=x=>(100*Number(x)).toFixed(3),tag=k=>k.slice(3,6);
const color=x=>'<span class="'+(+x>=0?'up':'down')+'">'+pct(x)+'</span>';
const grid=(h,a)=>'<table><thead><tr>'+h.split(' ').map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+a.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
function show(){
 const c=$('cost').value,p=$('phase').value,b=$('basket').value,match=r=>r.cost===c&&r.phase===p;
 $('state').innerHTML=grid('组合 原连续终值增量 同J01起点 同J25起点 规则部分 前序状态部分',D.decomp.filter(r=>r.cost===c).map(r=>[r.basket==='three'?'含 HYPE':'不含 HYPE',...[r.total,r.same_J01,r.same_J25,r.mean_policy,r.inherited].map(color)]));
 const v=D.stats.find(match),agg=D.aggregate.find(match);
 $('stats').innerHTML=grid('样本 胜/负/平 胜率 盈亏比 平均盈利 平均亏损幅度 平均避损点 平均错失点 前三正贡献',[[v.events,[v.wins,v.losses,v.flat].join('/'),pct(v.rate),(+v.payoff).toFixed(2),pct(v.avgwin),pct(v.avgloss),pts(+agg.avoided/v.events),pts(+agg.missed/v.events),pct(agg.top3)]]);
 const rows=D.episodes.filter(match),s=$('sort').value;
 if(s!=='signal')rows.sort((a,b)=>(s==='low'?1:-1)*(a.isolated-b.isolated));
 const max=Math.max(...rows.map(r=>Math.abs(r.isolated)));
 $('list').innerHTML=grid('编号 起点 减仓至 核算至 决策数 SOL收益 避损点 错失点 额外损失点 额外盈利点 组合相对收益',rows.map(r=>[r.id+(+r.cross?'＊':''),r.signal,r.stop,r.settle,r.cut_days,pct(r.sol_underlying),pts(r.avoided),pts(r.missed),pts(r.extra_loss),pts(r.extra_gain),color(r.isolated)+'<i class="bar" style="width:'+Math.abs(r.isolated)/max*80+'px;background:'+(+r.isolated>0?'#008574':'#cf6a40')+'"></i>']));
 $('period').textContent={all:'完整历史',pre:'982期',post:'318期'}[p];
 $('book').innerHTML=grid('策略 区间收益 年化 最大回撤 ＞15%次数 下行尾损 夏普 Calmar 年换手倍 对J01终值 匹配后 对J25终值',D.keys.map(k=>{let a=D.books.filter(r=>match(r)&&r.basket===b&&r.key===k),u=a[0];return[tag(k),pct(u.total),pct(u.cagr),pct(u.dd),u.runs15,pct(u.cvar95),(+u.sharpe).toFixed(2),(+u.calmar).toFixed(2),(+u.turn).toFixed(2),color(u.relative),color(u.matched),color(a[1].relative)]}));
 $('cross').innerHTML=grid('方案 相对J01终值 年化 最大回撤',D.trials.filter(r=>r.tag==='same'&&r.cost===c&&r.basket===b).map(r=>[tag(r.key),color(r.end),pct(r.ann),pct(r.dd)]));
 $('audit').innerHTML=grid('候选 对照 126正/倒 252正/倒 等总敞口 最大正段 前三正段 撤销前三',D.audit.filter(r=>r.cost===c).map(r=>[tag(r.key),tag(r.ref),r['126-head']+'/'+r['126-tail'],r['252-head']+'/'+r['252-tail'],color(r.matched),pct(r.top1),pct(r.top3),color(r.after3)]));
}
for(const n of ['cost','phase','sort','basket'])$(n).onchange=show;
show();"""
if __name__=='__main__':render()
