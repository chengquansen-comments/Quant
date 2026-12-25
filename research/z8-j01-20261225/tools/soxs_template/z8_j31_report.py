"""J30-J31 portable research and audit index."""
from .z8_j31_analysis import *
from . import z8_j31_state as st31,z8_j31_analysis as analysis
dest=cat(report)
def render():
    sources={d.name:verified(d) for d in (root,extra,review,diag,state31,report)}
    idx=inputs()
    rows=data(report,'summary');execution=data(report,'execution')
    co=data(report,'coins');scenarios=data(report,'stress')
    native=data(extra,'native');original=data(extra,'compound')
    rob=data(review,'summary');res=read_json(review/'results.json')['results']
    Q={(int(q['size']),q['cost'],q['phase'],q['key']):q for q in rows}
    assert len(Q)==144
    assert all(float(Q[s,c,'all',j1][k])>float(Q[s,c,'all',t][k]) for s,c,k,t in product(sizes,cost,['cash','cagr'],angles))
    assert not any(float(q['bracket'])for q in rows)
    a=books(idx,75000,'main',j1)
    ds=feeds29()
    events=[]
    for c,k in product(cost,mains):
        z=books(idx,75000,c,k)
        for i,j in np.argwhere(z['hold'][:,:,4]>1.e-6):
            h=z['hold'][i,j];o=z['order'][i,j,2]
            events.append(dict(cost=c,key=k,signal=ds[i],close=ds[i+1],asset=coins[j],excess=h[4],late=-h[5],unfilled=o[3],qty=h[4]/h[12],mark=h[12]))
    rowsave(report,'stale75.csv',events)
    notes=[
    '完整 1300 期，J01 的指数年化和固定本金净现金盈亏在六种规模、两档成本下都排第一。J28 是全期最接近的备选。7.5 万 U 后段 J25、J28 的相对指数终值均只多约 1.1%，每档现金差约 600 U，前段机会成本高。维持 J01 研究基线，正式策略、影子、前瞻和交易权限不变。',
    '7.5 万 U 按每次共同收盘用外部现金流调回固定本金。原持仓、未平库存、第三仓和预算状态延续。现金盈亏为各期净损益之和。年化与回撤由扣除外部现金流的收益指数计算，指数增长不扩大订单。J01 主成本全期累计净现金 623,238 U，折合每年约 120,379 U，现金年均收益 / 本金 160.51%，收益指数年化 317.57%。二者均为历史模拟。',
    '无 HYPE 的 982 期中，J25 相对 J01 主成本少 68,006 U，其中 SOL 净损益少约 68,692 U。加入 HYPE 的 318 期仅多 589 U，J28 多 613 U。撤销原 M16 一次长段限额后，J25 的全期指数终值仍低 25.49%。分界为 2025-09-05 共同收盘。两段连续记账，回撤各自重设高水位。后段并不代表 HYPE 的独立因果效果。',
    '原 10 万起步复利账本入篮时，J01 规模已约 1054 万 U，J25 约 565 万 U。后段加密成交率分别为 43.79% 和 53.02%，触及历史最高名义档的决策日为 28 与 15。固定 7.5 万 U 后，成交率为 85.35% 和 84.49%，均未触及最高档。J25 原来 9.61% 的后段主成本相对终值优势缩小到 1.09%。同一 J01 前序账户再切换到 J25 得到约 1.13%。固定规模同时改变资金路径、取整、库存和成交，不能把差额全算成限额成本。',
    '7.5 万 U 的 J01 主成本有 11 个提交日缩减新增，最高名义档未触发，全部属于原模型的组合压力约束。另有 25 次增强倍率受限，两个计数不相加。原始下单意图被压力约束削去约 6.03% 名义；数量取整和最小名义拦截约 3303 U 与 39 U，均为全期累计。交易前限制与订单未成交分开统计。85% 为新增检查线，市值漂移后可超过，不能当作最大损失或强平概率。',
    '7.5 万 U 的 J01 主成本未成交请求中，约 98.96% 因报价未被严格穿过，约 1.04% 是穿价后可成交量不足。模拟取消已穿价订单的数量限制仅多 64 U。100 万 U 同一对照多约 129,882 U。该对照仍保留报价和风险约束，未模拟无限盘口或真实排队。不能把差异当作必然可回收的利润。',
    '7.5 万 U 的 J01 主成本，平均收盘超目标库存 363 U，其中零目标旧仓平均 49 U，平均缺口 1405 U。2025-07-25 的 SOL 零目标存量约 49,839 U，随后在该笔模拟挂单剩余期限内成交。2026-06-02 BTC 和 2026-11-16 HYPE 的零目标余量在原期限内未完全成交。收盘存量和订单到期余量的估值时间不同。缺口包含未提交、限额、漂移及未成交，不等于挂单余额。',
    '按加密请求信号锚价加权，累计请求中已成交数量乘原锚价为分子。订单全成率另按笔数。主压单边 10 / 30 基点，成交量参与率 1% / 0.5%。V7 主窗按日净收益，第三仓按历史开盘代理，不能据此声称全组合真实成交率。另列 2026-07-29 至 12-10 仅 94 期原生合约模拟。日线定点，分钟仅估计执行，未用小时数据产生交易时点。原策略预授权仍为10万参考，提交按执行账户当时规模查冻结分档。',
    '收盘名义为加密持仓、V7 名义和第三仓市值的绝对值之和除固定本金，可能超过 100%。这与保证金占用及现金余额不同。第三仓预留包含旧仓占用和拟买预算，不能和已用名义重复相加。加密手续费、资金费为已包含项。压力情景按冻结账本的加密 −40%、SOXS +45%、SOXL −45%、SPY −15% 及分档维持保证金计算，只用于双核心存量诊断，不含第三仓冲击。',
    '固定执行规模不改变历史信号。重点账本的 10 个配置八块 PBO 为 0%，去掉前 126 期为 7.14%，这是局部选型诊断。扩展与 504 期滚动重选各六轮都选了 J01。原有 2611 项历史族未在固定规模全部重演，仅复算 DSR 试验次数敏感性，不能据此授予全族验证通过。未有独立前瞻。三组挑战者对 J01 的邻域均为 0/2，后段只有 2 个 126 期与 1 个 252 期窗口。']
    md=['# J30—J31 · 固定执行规模与成交归因','',notes[0],'','主成本 / 压力成本。金额为 USDT，回撤按日历收益指数计算。','','|本金|策略|指数年化|回撤|累计净现金|加密成交率|减仓含清仓|平均总名义|','|---:|---|---:|---:|---:|---:|---:|---:|']
    nd=lambda n:format(float(n),',.0f')
    pc=lambda n:format(float(n),'.2%')
    for s0 in sorted(sizes):
        for k in mains:
            couple=lambda t,fn:' / '.join(fn(Q[s0,c,'all',k][t])for c in cost)
            md.append('|'+str(s0)+'|'+k[3:6]+'|'+'|'.join(couple(t,nd if t=='cash'else pc)for t in ['cagr','dd','cash','fill','cut_fill','gross'])+'|')
    md+=['','## 7.5 万分段','','|区间|策略|指数年化|回撤|净现金|相对终值|平均超额库存|平均缺口|','|---|---|---:|---:|---:|---:|---:|---:|']
    for ph,k in product(['pre','post'],mains):
        couple=lambda t,fn:' / '.join(fn(Q[75000,c,ph,k][t])for c in cost)
        md.append('|'+ph+'|'+k[3:6]+'|'+'|'.join(couple(t,nd if t in ('cash','over_avg','gap_avg')else pc)for t in ['cagr','dd','cash','relative','over_avg','gap_avg'])+'|')
    md+=['','## 核算说明与证据边界','']+sum(([v,'']for v in notes[1:]),[])+['## 版本','']+['- '+k for k in variants]
    md+=['','研究模块 Z8.J30-fixed、Z8.J30-robust、Z8.J31-verification、Z8.J31-capacity、Z8.J31-switch、Z8.J31-analysis 均为 @0.1.0。参数、执行干预和对照按各自协议冻结。累计族风险未清零。']
    payload=dict(summary=rows,coins=co,robust=rob,execution=execution,stress=scenarios,native=native,original=original,stale=events,states=data(state31,'matched'),two=data(report,'two'),keys=mains)
    doc=HTML+''.join('<p>'+t+'</p>'for t in notes)+'</article><script>const D='+json.dumps(payload,ensure_ascii=False,default=lambda v:v.item(),allow_nan=False,separators=(',',':'))+';'+JS+'</script></html>'
    atomic_write(report/'report.md',('\n'.join(md)+'\n').encode())
    atomic_write(report/'state.json',canonical(dict(goal='分离执行规模和策略增量，重点75000',retain=j1,results=notes,versions=variants,forward=0,orders_enabled=False,decision='未获得晋级证据',next='结合独立挂单记录校准价格未穿越、部分成交与旧仓退出，优先研究真实约束下的退出风险。')))
    dest=cat(report);atomic_write(dest/'J31.html',doc.encode())
    atomic_write(dest/'J31.binding.json',canonical(dict(sources=sources,html=digest(dest/'J31.html'),state=digest(report/'state.json'),report=digest(report/'report.md'),extra=digest(report/'stale75.csv'),renderer=digest(Path(__file__)))))
    print(dest/'J31.html')
HTML="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>J30—J31 · 账户规模诊断</title><style>
body{font:16px/1.65 system-ui;color:#173542;background:#f3f6f7;max-width:1230px;margin:auto;padding:3vw}header{background:#103948;color:#fff;border-radius:16px;padding:24px}header b{color:#f6d387}h1{font-size:clamp(22px,4vw,34px);margin:8px 0}h2{font-size:20px;margin:24px 0 10px}section{overflow:auto}table{width:100%;white-space:nowrap;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums;background:white;text-align:right}th,td{padding:8px;border-bottom:1px solid #dce7ea}th{background:#dce9ec}tr.focus{background:#e3f5ee;font-weight:600}tr:hover{background:#fff2d8}td:first-child,th:first-child{text-align:left}article{max-width:970px}select{font:inherit;background:white;padding:6px;border-radius:6px;border:1px solid #85a3a8;margin:3px;cursor:pointer}#menu{position:sticky;top:0;background:#f3f6f7;padding:8px 0;z-index:2}#cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(142px,1fr));gap:10px}#cards div{background:white;padding:12px;border-radius:10px}strong{display:block;font-size:22px;color:#006e66}small{color:#506575}summary{cursor:pointer;margin-top:16px}svg{width:100%;max-height:238px;background:white}svg text{font:14px system-ui;fill:#204051}</style>
<header>J30 — J31　/　2021-10-06 至 2026-12-10　/　历史模拟<h1>从 5 万到 100 万，成交和库存怎样变化</h1><b>六档全期均保留 J01</b>　本金固定，订单和库存延续。年化来自复合指数，实际模拟现金盈亏单列。</header>
<div id="menu"><label>本金 U<select id="size"><option>50000</option><option selected>75000</option><option>100000</option><option>200000</option><option>500000</option><option>1000000</option></select></label><label>成本<select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select></label><label>阶段<select id="phase"><option value="all">完整历史</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select></label><label>关注<select id="key"><option>J01</option><option>J25</option><option>J28</option><option>J29</option></select></label></div>
<div id="cards"></div><h2>01　组合业绩 · <span id="period"></span></h2><section id="overview"></section>
<small>净现金为固定执行规模每期净损益之和。指数复合收益不用于放大下期订单。相对终值、等平均总敞口后的相对终值均对同期 J01。</small>
<h2>02　加密仓的成交分解</h2><section id="orders"></section><small>成交率为报价有效期内按请求锚价加权。首段按第一档计，减仓包含清仓。第三仓和 V7 的原生短窗另列。</small>
<h2>03　规模与成交率 · 所选策略</h2><div id="plot"></div><section id="scales"></section>
<h2>04　限额、库存和资金利用</h2><section id="limits"></section><section id="capital"></section>
<small>超目标与目标缺口各按收盘绝对名义计算。零目标旧仓是超目标的子集。压力限额只统计提交阶段。第三仓预留已覆盖实际持有，不能重复相加。</small>
<details open><summary>按币种查看所选策略</summary><section id="assets"></section></details>
<details><summary>两项执行假设敏感性，均不可直接交易</summary><section id="sens"></section></details>
<details><summary>回撤及风险指标</summary><section id="risk"></section></details>
<h2>05　7.5 万专项 · 随成本切换</h2><section id="rob"></section>
<small>全期胜场分别以 10 个 126 期或 5 个 252 期非重叠窗口计。两个数字依次为正排和倒排。三名挑战者均未通过。</small>
<details open><summary>HYPE 入篮后 318 期的配对对照</summary><section id="switches"></section></details>
<details><summary>全期执行压力</summary><section id="stress"></section></details>
<details><summary>全期零目标旧仓明细</summary><section id="old"></section></details>
<details open><summary>原生合约重叠短窗 · 2026-07-29 至 12-10</summary><section id="native"></section></details>
<article><h2>研究解释与限制</h2>"""
JS=r"""
const $=id=>document.getElementById(id),pc=x=>x==null||x===''?'—':(100*Number(x)).toFixed(2)+'%',id=x=>x.key.slice(3,6),num=x=>Number(x).toLocaleString('en-US',{maximumFractionDigits:0}),n=x=>Number(x).toFixed(2);
function table(name,head,rows){
 $(name).innerHTML='<table><thead><tr>'+head.split(' ').map(h=>'<th>'+h+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr class="'+([$('key').value,num($('size').value)].includes(row[0])?'focus':'')+'">'+row.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
}
function chart(q){
 const v=q.flatMap(x=>[+x.fill,+x.cut_fill]),h=Math.ceil(Math.max(...v)*100)/100,l=Math.floor(Math.min(...v)*100)/100-.01;
 const X=i=>80+152*i,Y=t=>35+125*(h-t)/(h-l);
 let svg='<svg role="img" aria-label="各执行规模加密成交率" viewBox="0 0 930 220">';
 for(const [k,col,label,offset] of [['cut_fill','#00786c','减仓含清仓',-11],['fill','#bf5823','全部',18]]){
  svg+='<polyline fill="none" stroke="'+col+'" stroke-width="2.5" points="'+q.map((r,i)=>X(i)+','+Y(r[k])).join(' ')+'"/>';
  q.forEach((r,i)=>{svg+='<circle cx="'+X(i)+'" cy="'+Y(r[k])+'" r="4" fill="'+col+'"/><text x="'+X(i)+'" y="'+(Y(r[k])+offset)+'" text-anchor="middle">'+pc(r[k])+'</text>'})
  svg+='<text x="7" y="'+(Y(q[0][k])+3)+'" style="fill:'+col+'">'+(k==='fill'?'全部':'减仓')+'</text>'
 }
 q.forEach((r,i)=>svg+='<text x="'+X(i)+'" y="207" text-anchor="middle">'+num(r.size)+' U</text>');
 $('plot').innerHTML=svg+'</svg>';
}
function render(){
 const s=$('size').value,c=$('cost').value,p=$('phase').value,k=$('key').value;
 const selected=x=>x.phase===p&&x.cost===c,sel=x=>selected(x)&&x.size===s;
 const q=D.summary.filter(sel),one=q.find(x=>id(x)===k);
 $('period').textContent=one.start+' 至 '+one.stop+'，'+one.periods+' 期';
 $('cards').innerHTML=[['关注策略',k],['净现金 U',num(one.cash)],['指数年化',pc(one.cagr)],['日历回撤',pc(one.dd)],['加密成交率',pc(one.fill)],['平均名义',pc(one.gross)]].map(r=>'<div><small>'+r[0]+'</small><strong>'+r[1]+'</strong></div>').join('');
 table('overview','方案 净现金U 年均现金U 指数年化 日历回撤 ＞10%次数 ＞15%次数 ＞20%次数 对J01终值 等敞口后',q.map(r=>[id(r),num(r.cash),num(r.cash_per_year),pc(r.cagr),pc(r.dd),r.runs10,r.runs15,r.runs20,pc(r.relative),pc(r.matched)]));
 table('orders','策略 全部 加仓 减仓 清仓 首段 全成笔数比 部分成交笔数比 未穿价占余量 量不足占余量',q.map(r=>[id(r),...[r.fill,r.buy_fill,r.cut_fill,r.exit_fill,r.front_rate,r.complete,r.partial_rate,r.no_cross_share,r.depth_share].map(pc)]));
 const a=D.summary.filter(r=>selected(r)&&id(r)===k).sort((a,b)=>a.size-b.size);
 chart(a);
 table('scales','本金U 年化 回撤 全部成交 减仓成交 平均超额U 超额占本金 压力限制天数 累计净现金U',a.map(r=>[num(r.size),pc(r.cagr),pc(r.dd),pc(r.fill),pc(r.cut_fill),num(r.over_avg),pc(r.over_pct),num(r.clipped),num(r.cash)]));
 table('limits','方案 压力限制天数 顶档天数 压缩名义占比 平均超额U 峰值超额U 平均缺口U 零目标旧仓天数 峰值旧仓U',q.map(r=>[id(r),num(r.pressure),num(r.bracket),pc(r.limit_pct),num(r.over_avg),num(r.over_peak),num(r.gap_avg),r.stale_days,num(r.stale_peak)]));
 table('capital','方案 平均名义 加密 V7 第三仓 第三仓预留 峰值名义 峰值压力 年换手倍',q.map(r=>[id(r),...[r.gross,r.crypto_used,r.v7_used,r.third_used,r.locked,r.peak_gross,r.stress_peak].map(pc),n(r.annual_turn)]));
 table('assets','币种 加仓成交 减仓成交 请求额U 未成交额U 平均超额U 平均缺口U 平均名义 净损益U',D.coins.filter(r=>sel(r)&&id(r)===k).map(r=>[r.symbol,pc(r.buy_fill),pc(r.cut_fill),num(r.requested),num(r.left),num(r.over_avg),num(r.gap_avg),pc(r.mean_long),num(r.pnl)]));
 table('sens','方案 假设 成交率 现金差U 相对原终值 年化 回撤',D.execution.filter(sel).map(r=>[id(r),r.scenario==='fine_lot'?'细步长和取消最小额':'取消穿价后量限',pc(r.fill),num(r.cash_diff),pc(r.relative),pc(r.cagr),pc(r.dd)]));
 table('risk','方案 共同Calmar Sharpe Sortino ES95 上涨捕获 ≥20%天数 最长水下天数 加密手续费U 资金费净额U',q.map(r=>[id(r),n(r.calmar),n(r.sharpe),n(r.sortino),pc(r.cvar95),pc(r.capture),r.days20,r.underwater,num(r.fee),num(r.fund)]));
 table('rob','方案 全期对J01 等敞口 延迟 126胜 252胜 通过邻档 前三正贡献 撤前三后',D.robust.filter(r=>r.cost===c).map(r=>[id(r),pc(r.rel),pc(r.matched),pc(r.delay),r['126-head']+'/'+r['126-tail'],r['252-head']+'/'+r['252-tail'],r.near+'/2',pc(r.top3),pc(r.after3)]));
 table('switches','方案 原10万起复利成交率 固定7.5万成交率 固定相对终值 同J01库存起点 虚拟双币增量',D.summary.filter(r=>r.size==='75000'&&r.phase==='post'&&r.cost===c).map(r=>[id(r),pc(D.original.find(x=>x.cost===c&&x.phase==='post'&&x.key===r.key).fill),pc(r.fill),pc(r.relative),pc(D.states.find(x=>x.cost===c&&x.key===r.key&&x.test==='same')?.relative),pc(D.two.find(x=>x.cost===c&&x.key===r.key).relative)]));
 const names={delay:'延迟一天',half:'减仓半成',stuck:'换仓受阻',thin:'薄成交',cross5:'穿价5bp'};
 table('stress','策略 情景 现金U 年化 回撤 成交率 相对J01',D.stress.filter(r=>r.size==='75000'&&r.phase==='all'&&r.cost===c).map(r=>[id(r),names[r.scenario],num(r.cash),pc(r.cagr),pc(r.dd),pc(r.fill),pc(r.relative)]));
 table('old','策略 信号日 收盘日 标的 收盘市值U 收盘后成交按收盘价折U 原期限未成交锚价U',D.stale.filter(r=>r.cost===c).map(r=>[id(r),r.signal,r.close,r.asset,num(r.excess),num(r.late),num(r.unfilled)]));
 table('native','策略 区间收益 日历回撤 净现金U 加密成交 V7成交 第三仓成交',D.native.filter(r=>r.cost===c).map(r=>[id(r),pc(r.total),pc(r.dd),num(r.cash),pc(r.crypto_fill),pc(r.V7_fill),pc(r.third_fill)]));
}
for(const n of ['size','cost','phase','key'])$(n).onchange=render;
render();"""
if __name__=='__main__':render()
