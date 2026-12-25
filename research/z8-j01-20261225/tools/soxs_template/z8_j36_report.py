"""Self-contained J32-J36 report and reproducible decisions."""
from .z8_j36_attribution_r2 import *
from .z8_j33_factorial import keys33
dest=cat(assessment)
labels=dict(zip(probe,['J01','J34 限制新增','J35 收缩存量','J36 换仓留现','三项联合']))
notes=[
'继续使用 J01。压力偏高的时段也贡献了上涨，统一压低敞口或在一次亏损后收缩旧仓均损害长期净收益。换仓留现最接近基线，无法稳定改善回撤。没有修改正式策略、前瞻或委托状态。',
'在主成本账本中，SOXS 空头与 SOXL 多头同时存在、且任一核心获得额外倍率的 270 个决策日，次期组合平均收益为 1.53%，最差 5% 收益均值为 −8.54%。同向但没有增强的 251 日分别为 0.63% 和 −6.87%。这是条件统计，两组所处行情不同。市场回报与风险同时升高，不能只凭共现判断增强有害。',
'压力超过 42.5% 且 5 期与 21 期趋势均弱的情况只有 24 天、14 段。下一共同收盘 18 次上涨。后段仅 6 天，不能据此设反向买点。此次把趋势观察与真实交易分开。',
'追加对照保留原投票，只关掉一侧或两侧的增强申请。主成本两侧都关时年化 294.14%、回撤 22.45%，仅加密为 306.54% 和 22.45%，仅 V7 为 305.22% 和 22.31%，两侧允许为 317.57% 和 22.31%。两侧都关可把超过 15% 的回撤从 11 次降到 9 次。两侧允许相对两侧关闭的主压终值高 34.85% / 35.37%。固定方案的历史分解不代表四组均有样本外验证。',
'联合方案在 J01 下跌的共同期相对多保留 22,046 U，在 J01 上涨的共同期少赚 45,452 U，合计少 23,406 U。按日历日固定原 J01 超过 15% 的事件，峰谷期相对对数收益合计增加 5.97 个百分点，收复期减少 5.48 个百分点，其余时段减少 25.04 个百分点。主要损耗在深回撤之外，单纯加快回补不能消除这部分成本。',
'有 HYPE 段，J36 主压相对终值为 −2.38% / −2.51%。全期模拟换仓减仓受阻时主成本年化 300.38%，同条件 J01 为 299.66%，但 J36 超过 20% 的回撤为 4 次，J01 为 3 次。不能因此采用常态留现。J36 约束的是目标轮换时的潜在买卖重叠，尚未单独建模真实订单撤回时延。',
'当期 13 个配置八块 PBO 为 31.43%，六块为 45.00%。与 J30 可重建的同口径配置去重合并为 22 项，八块 7.14%。累计 2623 次只作 DSR 次数敏感性，未重演全部历史族。所有主规格 2 个邻档均未同时通过双成本检验。扩展和滚动重选路径的相对终值都是 +0.26% / −0.74%。五组第三仓替换下，四项主规格全期终值都低于同篮子 J01。',
'J34、J35、联合方案在 13 个固定区间中，主成本为正的仅 3、2、2 段。未够五个独立正贡献事件，集中度不足以验证。J36 的前三段占正贡献 72.20% / 79.60%。所有方案独立前瞻为零，不能晋升。']
method=[
'主账本以 75,000 USDT 固定执行，2021-10-06 至 2026-12-10 共 1300 个收益期。每日共同收盘仅用外部现金流归位本金，库存和风险状态延续。年化和最大回撤按净收益复合指数，现金盈亏单列。2025-09-05 收盘划分 982 期和 318 期，分段重置峰值，不重置账户。双成本单边 10 / 30 基点，已计资金费与增减仓成本。',
'原组合保留 195、351、314、355、345，纽约共同收盘作日级决策，分钟只模拟成交。历史 V7 使用日净损益，第三仓用历史开盘代理。另做 10 万 U 起始连续复利以及 94 期原生合约模拟。风险参考取同一条 7.5 万 J01 影子路径在当时已知的持仓和目标，复利和原生为相同信号的执行敏感性，不代表重新估计了实盘信号。',
'J32 木按各币对数收益和 SOXX、SMH 方向收益，在 5、21 期内对累计收益除以收益平方和的平方根，再按双核心名义加权。J33 火按当前目标超过已持名义的正差计算扩仓，同时观察同向风险与增强共现。诊断从完成 21 期后开始。第一版库存表用之后估值标记目标，时点核验不符即停止；修订后使用当日目标权重、预留与倍率，后续价格只做一致性核验。',
'J34 土按双核心各腿持仓和目标绝对值的较大者，合并四币 −40%、SOXS +45%、SOXL −45%、SPY −15% 的压力损失及 1.05 倍分档维持保证金。压力从权益 42.5% 至 85% 时，限制新增部分的比例由零升至全部，仍受分步及单腿上限约束。该指标不是强平概率。V7 由整个子仓的净增量决定。',
'J35 金在 21 期加权趋势仍正且上一期组合出现净亏损时，按同样压力斜坡减持，最高为原目标的 25%。J36 水对拟买与拟卖的重叠额扣除 5% 权益缓冲后，按超出额占拟买额比例限制净新增。三项联合对每腿取较严限制，现金不主动转投。首次最多减原目标 5 点，持续最多再减 10 点，常速每次恢复 5 点。仅限制新增的单项在无新增时撤销限幅。邻档为 35% / 50% 与 2.5% / 10%。',
'三次中止记录均保留。除趋势数据时点核验外，首次原生对照在无限额日误用了 V7 计划库存，改用真实模拟库存后 J01 原生日历和共同净值逐点一致。事件归因程序首次未初始化日期，改由封存文件读取。均未修改选优标准。无新增交易授权。']
def render():
    sources={q.name:verified(q)for q in (runpath,out,checks,ablation,native_ok,assessment)}
    rr=data(assessment,'summary');decomp=data(assessment,'decomp')
    a=data(checks,'summary');ab=data(ablation,'summary');ev=data(assessment,'events')
    y=read_json(checks/'results.json')['results']
    assert all(v['local']['status']==gate.FAIL for v in y['diagnostics'].values())
    sel={(q['key'],q['phase'],q['cost'],q['scenario']):q for q in rr}
    keep=lambda rows:[v for v in rows if v['key']in probe]
    obj=dict(labels=labels,keys=probe,rows=keep(rr),impact=keep(decomp),robust=a,events=ev,boost=ab,scan=data(out,'scan'),native=data(native_ok,'native'))
    md=['# J32 至 J36 · 趋势、压力与现金管理','',notes[0],'','主成本 / 压力成本。回撤次数按各自日历权益独立计算。','','|阶段|方案|指数年化|逐日最大回撤|相对终值|主成本超过10% / 15% / 20%次数|','|---|---|---:|---:|---:|---:|']
    for ph,title in [('all','全期'),('pre','无 HYPE'),('post','有 HYPE')]:
        for k in probe:
            v=[sel[k,ph,c,'normal']for c in cost]
            pair=lambda n:' / '.join(f'{float(t[n]):.2%}'for t in v)
            md+=['|'+title+'|'+labels[k]+'|'+'|'.join(pair(n)for n in ('cagr','dd','relative'))+'|'+' / '.join(v[0][n]for n in ('n10','n15','n20'))+'|']
    md+=['','## 解释与证据','']+sum(([v,''] for v in notes[1:]+method),[])
    md+=['## 版本与复核','']+['- '+k for k in [*allkeys,*list(keys33.values())[1:],'Z8.J32-trend@0.1.0','Z8.J33-expansion@0.1.0']]
    md+=['','保留中止协议，按顺序在原 Quant 冻结工作区使用 python -B -m tools.soxs_template.模块名执行 z8_j32_scan_r2、z8_j34_run、z8_j34_audit、z8_j34_native_r2、z8_j33_factorial、z8_j36_attribution_r2、z8_j36_report。']
    doc=HEAD+''.join('<p>'+q+'</p>'for q in notes)+'<h2>计量及局限</h2>'+''.join('<p>'+q+'</p>'for q in method)+'</article><script>const D='+json.dumps(obj,ensure_ascii=False,separators=(',',':'))+';'+JS+'</script></html>'
    atomic_write(assessment/'report.md',('\n'.join(md)+'\n').encode())
    atomic_write(assessment/'state.json',canonical(dict(goal='检验重复增强、错误退出与现金循环的实际收益风险影响',decision='不替换J01',keep=j1,versions=specs,evidence=notes,limits=method,next='停止广泛限额调参。用独立成交回报验证减仓受阻时的真实叠加风险，保留原增强和趋势，避免用未来标签开关。',orders_enabled=False,forward=0)))
    atomic_write(dest/'J36.html',doc.encode())
    atomic_write(dest/'J36.binding.json',canonical(dict(sources=sources,html=digest(dest/'J36.html'),report=digest(assessment/'report.md'),state=digest(assessment/'state.json'),renderer=digest(Path(__file__)))))
    print(dest/'J36.html')
HEAD="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>J32—J36 · 组合风险研究</title>
<style>body{font:16px/1.65 system-ui;color:#183544;background:#f4f7f8;max-width:1190px;margin:auto;padding:3vw}header{background:#143b46;color:white;padding:24px;border-radius:14px}header b{color:#ffdc94}h1{font-size:clamp(22px,4vw,36px);margin:8px 0}h2{font-size:20px;margin:25px 0 9px}section{overflow:auto}table{width:100%;font-size:14px;font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap;border-collapse:collapse;background:white}td,th{padding:8px;border-bottom:1px solid #dce8ed}td:first-child,th:first-child{text-align:left}th{background:#dce9ee}tr.focus{background:#dff3ec;font-weight:600}tr:hover{background:#fff1da}select{font:inherit;border:1px solid #719aa3;border-radius:7px;background:white;padding:6px;margin:5px}#menu{position:sticky;top:0;background:#f4f7f8;z-index:2;padding:6px 0}small{color:#456273}.good{color:#056951}.bad{color:#a23d1a}article{max-width:950px}summary{cursor:pointer;margin:14px 0}svg{width:100%;background:white;max-height:250px}svg text{font:15px system-ui;fill:#213942}</style>
<header>J32 — J36　·　2026-12-25　·　历史回放<h1>过早减仓的代价在哪里</h1><b>保留 J01</b>　联合防守缩短深度回撤时间，但损失了更多上涨收益。</header>
<div id="menu"><label>阶段<select id="phase"><option value="all">完整历史</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select></label><label>成本<select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select></label><label>关注<select id="pick"><option value="4">三项联合</option><option value="1">J34 限制新增</option><option value="2">J35 收缩存量</option><option value="3">J36 换仓留现</option></select></label></div>
<h2>01　固定执行 75,000 U · <span id="range"></span></h2><section id="performance"></section><small>相对终值均与同窗 J01 比较。次数为严格超过相应深度的独立水下段。日历回撤包含休市估值。</small>
<h2>02　相对收益分解 · 对数百分点</h2><div id="plot"></div><section id="parts"></section><small>图按基准原有超过 15% 的回撤事件拆分，三段合计为相对终值的对数变化。表内另按 J01 每个共同收盘期间的涨跌拆分现金差，包含所有仓位和费用。两种分组不能相加。</small>
<details open><summary>按原 J01 固定日期逐次查看</summary><section id="episodes"></section></details>
<h2>03　J32 / J33 · 趋势与风险叠加</h2><section id="scan"></section><small>各组可重叠，观察后续一期的实际组合净收益。全样本开头 21 期为预热。最差 5% 均值越负，尾部损失越大。</small>
<h2>04　关掉增强后如何变化</h2><section id="boost"></section><small>按原分配申请单独关闭一侧，不把份额转给另一仓。属于追加拆分，不参加候选选优。</small>
<details><summary>固定规模更多指标</summary><section id="risk"></section></details>
<details open><summary>执行扰动与原 10 万 U 连续复利</summary><section id="stress"></section></details>
<h2>05　稳健性 · 全期</h2><section id="checks"></section><small>126 期共 10 窗，252 期共 5 窗，分别列正排与倒排胜场。正事件少于 3 个不列撤前三。负贡献和有效正事件数见数据表。</small>
<details><summary>原生合约重叠期 · 94 期</summary><section id="native"></section></details><article><h2>结论与反证</h2>"""
JS=r"""
const $=n=>document.getElementById(n),pc=x=>(x===''||x==null)?'—':(100*x).toFixed(2)+'%',fmt=x=>Number(x).toFixed(2),money=x=>Number(x).toLocaleString('en-US',{maximumFractionDigits:0}),color=x=>'<span class="'+(+x>0?'good':'bad')+'">'+pc(x)+'</span>';
const tbl=(name,head,rows)=>$(name).innerHTML='<table><thead><tr>'+head.split(' ').map(n=>'<th>'+n+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr class="'+(r[0]===D.labels[D.keys[+$('pick').value]]?'focus':'')+'">'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
function render(){
const p=$('phase').value,c=$('cost').value,k=D.keys[+$('pick').value],lab=D.labels,b=D.keys[0],f=r=>r.phase===p&&r.cost===c;
const get=(key,scenario='normal')=>D.rows.find(r=>f(r)&&r.key===key&&r.scenario===scenario);
const a=D.keys.map(x=>get(x)),cols=D.impact.filter(f),v=cols.find(r=>r.key===k);
$('range').textContent=a[0].start+' 至 '+a[0].end;
tbl('performance','方案 年化 最大回撤 ＞10% ＞15% ＞20% ≥20%天数 现金净损益U 相对终值 等敞口后',a.map(q=>[lab[q.key],pc(q.cagr),pc(q.dd),q.n10,q.n15,q.n20,q.days20,money(q.cash),color(q.relative),color(q.matched)]));
const vs=[+v.down_log,+v.rebound_log,+v.other_log],xmax=Math.max(.001,...vs.map(t=>Math.abs(t)));
let h='<svg viewBox="0 0 920 168"><path d="M497 6v151" stroke="#526878"/>';
vs.forEach((t,i)=>{let w=Math.abs(t)*307/xmax,y=12+52*i;h+='<text x="14" y="'+(y+21)+'">'+['前高到谷底','谷底到收复','其他时段'][i]+'</text><rect x="'+(t<0?497-w:497)+'" y="'+y+'" height="30" width="'+w+'" fill="'+(t<0?'#c75e39':'#087e72')+'"/><text x="'+(t<0?435-w:505+w)+'" y="'+(y+21)+'">'+(t>0?'+':'')+fmt(100*t)+'</text>'});
$('plot').innerHTML=h+'</svg>';
tbl('parts','方案 限制天数 连续段 基准下跌时U 基准上涨时U 加密差U V7差U 第三仓差U',cols.map(r=>[lab[r.key],r.days,r.groups,...[r.in_down,r.in_up,r.crypto,r.v7,r.third].map(money)]));
tbl('episodes','峰日 谷底 截止 J01跌幅 候选跌幅 J01前三期反弹 候选前三期反弹 整段相对终值',D.events.filter(r=>r.key===k&&r.cost===c&&(p==='all'||(p==='pre'?r.peak<'2025-09-05':r.peak>='2025-09-05'))).map(r=>[r.peak,r.bottom,r.end,pc(r.base_loss),pc(r.loss),pc(r.base3),pc(r.first3),color(r.relative)]));
let names={all:'全部',rise:'新增风险',double:'V7 同向且有核心增强',both_only:'V7 同向无增强',high:'高压力',high_rise:'高压力并扩仓',high_weak:'高压力且双弱',high_other:'高压力其余'};
tbl('scan','状态 决策日 连续段 次期均值 正收益率 最差5%均值 最差单期',D.scan.filter(r=>f(r)&&names[r.tag]).map(r=>[names[r.tag],r.n,r.runs,pc(r.mean),pc(r.win),pc(r.tail),pc(r.worst)]));
const boost={both:'J01 原增强',none:'两侧关闭',v7:'仅留 V7',crypto:'仅留加密'};
tbl('boost','允许的增强 年化 回撤 ＞15% ＞20% 现金U 相对J01',D.boost.filter(r=>f(r)&&r.scenario==='normal').map(r=>[boost[r.mode],pc(r.cagr),pc(r.dd),r.n15,r.n20,money(r.cash),color(r.relative)]));
tbl('risk','方案 Calmar Sharpe Sortino 尾损 上涨捕获 最长水下天数 年换手倍 总敞口 成交率 峰值压力',a.map(q=>[lab[q.key],fmt(q.calmar),fmt(q.sharpe),fmt(q.sortino),pc(q.cvar95),pc(q.capture),q.duration,fmt(q.turn),pc(q.gross),pc(q.fill),pc(q.peak_pressure)]));
let cases={normal:'常规',delay:'延迟一天',thin:'薄成交',cross5:'穿价5bp',half:'减仓半成',stuck:'换仓受阻',compound:'10万起复利'};
tbl('stress','情景 J01年化 候选年化 J01回撤 候选回撤 相对终值',Object.keys(cases).map(x=>[cases[x],pc(get(b,x).cagr),pc(get(k,x).cagr),pc(get(b,x).dd),pc(get(k,x).dd),color(get(k,x).relative)]));
tbl('checks','方案 126胜 252胜 邻档通过 最大事件 前三事件 撤前三后 延迟',D.robust.filter(r=>r.cost===c).map(t=>[lab[t.key],t['126-head']+' / '+t['126-tail'],t['252-head']+' / '+t['252-tail'],t.near+'/2',pc(t.top1),pc(t.top3),pc(t.after3),color(t.delay)]));
tbl('native','方案 收益 回撤 加密成交 V7成交 第三仓成交',D.native.filter(r=>r.cost===c).map(t=>[lab[t.key],pc(t.total),pc(t.dd),pc(t.crypto_fill),pc(t.v7_fill),pc(t.third_fill)]));
}
for(let s of ['cost','pick','phase'])$(s).onchange=render;render();"""
if __name__=='__main__':render()
