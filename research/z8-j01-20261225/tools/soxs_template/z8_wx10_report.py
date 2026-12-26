"""Bind the Chinese WX09-10 research report to read-only archived simulations."""
from .z8_wx10_eval import *
from .z8_wx10_increment import paired
import base64,json
from html import escape
NOTES=r'''# WX09 和 WX10　跨日未平仓与连续风险额度

## 研究决定

保留正式 J01。WX09 单独减少了部分新旧仓重叠，无法证明有大幅收益或尾部保护。WX10 若按原压力尽量用满 85% 额度，会增加极端情景下资金不足的次数。把授权压力提高到原冲击的 1.10 倍后，才出现值得观察的保护效果。24 个新增配置均未通过完整验收，不改正式仓位检阅、挂价或委托权限。

重点观察预设的 X50-110。Y50-110、Z50-110 是首次运行前已编号的邻档，看过结果后才补做压力与撤销回放，证据低于预设主规格。Y 偏向保留收益，Z 偏向生存。三者都有不足，不按单一综合评分晋级。

## 数据和比较

2021-10-06 至 2026-12-10，纽约共同收盘 1,300 个收益。以 2025-09-05 收盘划分无 HYPE 的 982 期与实际入篮后的 318 期，交界不清仓、不重开。按 75,000 U 固定执行尺度回放，外部现金流仅调回执行本金，保留库存和预留状态，净收益复合成指数。年化以实际日历长度计算，最大回撤含休市日，稳健性 Calmar 用共同收盘。主成本与压力成本分别按 10 与 30 基点，加密流量上限 1% 与 0.5%，记入费用、资金费、分档保证金与手数限制。

三条旧路径分别为 Z8.J01-vote-style25@0.1.0、Z8.WX08-B50@0.1.0、Z8.WX08-J20-50@0.1.0。逐项复核两成本六种执行条件下的净值、日历账、成交和风险。日线决定目标，使用原共同日当时可见的日线，北京时间 08 时按原 345 价格首挂。仅在原有美股开盘改单时按已确认数量调整放行，未成交部分下期按实仓重算。分钟只回放成交，原期限不超过 24 小时。长窗 V7 为日级损益、第三仓为开盘代理。实盘排队、其他账户义务和真实转账延迟未知。

## WX09　未退出旧仓如何跨日占用

J01 的压力测试已经保留实际持仓。WX09 增加的是同币退出任务未完成时的买入限制。逐批记录卖出请求与实际未平数量。下次首挂核实上一委托窗口的成交，包括上一估值后才完成的成交。仅保留当前仍要减掉的数量。若目标回升，不再要求卖出的部分退出等待队列，其名义仍在实际持仓风险中。成交按最老批次优先核减。四币用同一规则，不以任何单币作特殊开关。

A50 的占用比例为 1 − 0.5ⁿ，n 为该批连续跨过的执行窗口数。跨一次、两次、三次分别暂缓 50%、75%、87.5%。按当前信号锚价估算金额，最多冻结全部新增买入。原有 B50 同日限制与跨日限制取较大值，不叠加。原开盘阶段仅释放确认卖出后不再需要的部分，未成交卖单不释放本金。邻档的初始比例为 25% 和 75%。

主成本 J01 上有 110 个决策日带入且仍需卖出的同币旧仓，其中 43 天同时需要买入。A50 路径实际额外限制 44 天，累计暂缓约 36,120 U。主成本逐笔重叠从约 384.50 万降到 371.26 万 U·小时，收盘旧卖单与已买名义重叠总额从约 160,795 降到 156,035 U。重复跨日观察不能当作实际使用过的独立本金。A50 主压相对期末净值 +0.11%／+0.13%，极端资金不足天数同 J01。

## WX10　连续授权

J01 逐档尝试新增申请的 100%、75%、50%、25%、0。新规则在已持库存、上游已批准目标、原名义上限、维护保证金分档和 85% 风险上限内，求满足约束的最大新增比例，二分 28 次并按交易步长向下取整。已有风险越限时不新增。减仓照常执行。连续额度不改变交易所的分档保证金表。初始压力和放行后压力均可在模拟路径中复核。

C 只改变订单放行，D 同时连续化上游增强审批。上游保留原 1.10 倍全不利冲击、日级加减速、第三仓预留和风险上限。订单端 100 维持原压力，105、110 各额外要求更大冲击条件下也合格。X 为 A 加 D，Y 在 B50 上加入 X，Z 在上轮 J20-50 上加入 X。J20-50 原有的流动性折减和分步恢复仍保留。新旧机制分别核算，除原生短窗外没有逐笔 V7 成交数据。

C100 与 D100 仅在少数日期改变放行，D100 主压相对终值 +2.39%／+1.19%。撤回 2025-05-08 至 08-13 这段主要贡献后为 −0.03%／−0.07%。主成本极端资金不足从 9 天升到 14 天。上游连续化相对于仅订单连续化，主成本没有新增放行变化，压力成本仅一天变化，不能归功于第二层。

2025-05-08 的主成本订单原放行约 25%，D100 接近 50%，X50-110 约 32.7%。D100 当天和次日 1.25 倍压力达到约 105.9% 与 110.2%。X50-110 将当天压到约 96.4%，次日仍接近并略超 100%。这解释了用满额度为何会放大风险。逐日授权表按信号所属共同日标注。

## 三条观察路线

X50-110 的年化为 318.27%／286.05%，最大回撤 22.29%／23.27%。相对 J01 终值 +0.88%／−0.06%。主成本压力放宽 6 天、收紧 11 天。相同平均敞口后相对终值 +1.08%／+0.38%，延迟一天 +1.28%／+0.74%，减仓只能完成一半时 −0.83%／−2.47%。跨日影响较小，回撤深度、次数与持续时间几乎没变。

Y50-110 年化 319.03%／286.77%，最大回撤 22.35%／23.26%。相对 J01 终值 +1.83%／+0.91%，相对 B50 仅 +0.65%／−0.21%。单独比较 B50，前三正贡献阶段占 96.61%／98.88%，交叉撤回前三阶段的最差终值差为 −0.20%／−0.64%。上轮挂单机制贡献较大，新增部分尚未独立成立。

Z50-110 年化 315.62%／284.25%，最大回撤 21.78%／22.78%。相对 J01 终值 −2.39%／−2.46%，相对上轮联合为 +0.22%／+0.39%。相对上轮联合撤回前三贡献阶段后，最差为 −0.15%／−0.11%。同敞口比较相对 J01 有改善，但实际账本仍承担保险代价。

## 强平风险边界

压力定义为冲击损失加历史分档维持保证金的 1.05 倍，再除以当时核心权益。原始七腿冲击依次为 −40%、−40%、−40%、−40%、+45%、−45%、−15%。固定首挂时价格和核心权益，按模拟成交更新数量，并测试新增先于减仓成交。1.10 倍冲击关注 85% 预警，1.25 倍冲击统计达到 100% 的资金不足日。这是历史仓位叠加假设冲击的敏感性，不能解释为真实强平概率。模拟不强制清算，压力结果与复合净值分列。

J01 主压强冲击峰值 96.98%／94.80%，极端冲击不足 9／10 天。X、Y 的 110 版本为 91.34%／91.08%，不足 5／3 天。Z50-110 降至 88.22%／87.95%，不足 1／0 天。主成本 J01 的 9 天只有 4 段连续事件，X 和 Y 的 5 天为 3 段。Z 仍有 2025-07-11 一天，极端峰值 100.05%，压力成本峰值也达 99.74%，安全余量依然很小。

所有策略按同一批日期阻断卖单，防止虚假比较。按 B50 受阻日，主成本 J01、B50、原联合、X50-110、Y50-110、Z50-110 的极端不足分别为 30、20、11、9、5、1 天。相对 J01 的 X、Y、Z 终值差为 −5.35%、−2.08%、−3.98%。若改按 J01 受阻日，Y50-110 的主压终值分别领先 3.56%／4.06%。故障分布足以改变收益方向，两套日历都是事后压力情景。

## 有无 HYPE、周期和势能

X50-110 在无 HYPE 段主压相对终值 +0.68%／−0.28%，有 HYPE 段 +0.20%／+0.22%。Y50-110 前段 +2.10%／+1.14%，后段 −0.26%／−0.23%。Z50-110 前段 −1.83%／−2.04%，后段 −0.57%／−0.43%。后段主规格没有出现改变订单放行比例或上游增强比例的日期。该段增量主要来自库存与原有执行规则，不能拿来验证 WX10 的极端保护。

同期虚拟无 HYPE 篮子，X 为 +0.05%／+0.06%，Y 为 −0.12%／−0.12%，Z 为 −0.61%／−0.53%。2026-07-29 至 12-10 的原生 94 期重开，固定执行规模下 X 相对 J01 +0.07%／+0.09%，Y +0.10%／+0.16%，Z −0.22%／−0.13%。复利本金、第三仓四项替换与全换另列。原生短窗不是独立前瞻。

木看成功修复前五期，主成本 J01 与 X 均约 2.39%。火看上涨捕获，X 约 100%，Z 约 98.87%。土看日历水下，主成本 J01 与 X 最长均 173 天，Z 与原联合均为 143 天。金看最深回撤，三条观察路线超过 20% 的回撤仍各 3 次。水看跨日占用，Y 的旧仓限制在 B50 之外实际只多冻结 15 天，累计约 9,423 U。

按原 21／63 周期分层，X 主成本相对净值对数增量在扩张期约 +0.98 个百分点，转弱期 −0.34 个百分点。Y 在上低下高势能组约 +2.37 个对数百分点，但此前势能预测未通过校准。前 504 期没有势能估计，两种分组不重复计功，也不发出交易指令。

## 反证与研究状态

预先登记双成本较低的共同收盘 Calmar 为选择依据。X50-110 的 126 期首尾窗口胜数为主 7／10、6／10，压 6／10、6／10；252 期为主 4／5、4／5，压 3／5、3／5。前三正贡献阶段占 74.58%／63.48%。撤销前三阶段的最差相对终值 +0.15%／−0.43%，撤销前三单日 −0.11%／−0.51%。126 期连续块重采样，压力成本 5% 至 95% 约 −1.42% 至 +0.82%。主成本改善未能跨成本成立。

Y50-110 与 Z50-110 相对 J01 也有较好的窗口胜数，但延迟一天后 Y 为 −0.22%／−0.24%，Z 为 −3.64%／−3.25%。Y 撤销前三贡献阶段后为 −0.40%／−0.89%。Y、Z 的补测没有追认邻档独立走步资格。未做的项目保留空值，不视为通过。

本轮八块 PBO 为 61.43%，与可复核的历史路径合并后为 82.86%。已知集合 DSR 较高，完整搜索族仍缺少部分历史尝试，正式 PBO 和 DSR 标为证据不足。扩展训练后相对 J01 终值 +1.20%／+0.11%，滚动 504 期训练后 +1.03%／−0.07%。均为已见历史。无独立前瞻。既有三条对照和 24 条配置全数披露。

下一步优先积累未见的高压力换仓事件。逐笔保留清仓申请、批次未平数量、下轮首挂前实仓、放行额度、实际成交和保证金变化。无 HYPE 段的少量极端日无法支撑继续选择更精细的阈值。正式 J01、策略检阅、下单权限均未改变。'''
HTML=r'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>WX09 — WX10 · 跨日库存与连续授权</title>
<style>
*{box-sizing:border-box}body{margin:auto;background:#f4f6f5;color:#18373a;font:15px/1.65 system-ui,'Microsoft YaHei';font-variant-numeric:tabular-nums}main{max-width:1280px;margin:auto;padding:0 3vw 4rem}header{background:#123a40;color:#fff;padding:30px 3vw;border-bottom:4px solid #c99845}header div{margin:auto;max-width:1200px}h1{font-size:clamp(23px,4vw,35px);line-height:1.4;margin:6px 0}h2{font-size:20px;margin:24px 0 8px}small,.hint{color:#526c70}header small{color:#a9e3da}button,select{background:#fff;border:1px solid #abc9c9;padding:5px;font:inherit;border-radius:6px;color:inherit}label{margin-right:12px;white-space:nowrap}nav{padding:10px 0;position:sticky;top:0;z-index:1;background:#f4f6f5eF;border-bottom:1px solid #d0dcdb}section{overflow-x:auto;border-radius:9px;margin:8px 0;background:white}table{border-collapse:collapse;min-width:100%;white-space:nowrap;text-align:right;font-size:14px}td,th{padding:7px 10px;border-bottom:1px solid #e0eae9}th{background:#e2eae9}td:first-child,th:first-child{text-align:left}tbody tr:hover{background:#fff2d0}tr.sel{background:#d9f3e9;font-weight:650}tr.base{background:#eef2fc;font-weight:600}svg{width:100%;min-width:650px;display:block}svg text{font:13px system-ui;fill:#476266}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(154px,1fr));gap:8px;margin:12px 0}.cards div{background:white;border-radius:9px;padding:12px}.cards strong{display:block;font-size:22px;color:#02695d}article{max-width:950px}details{margin:14px 0;background:#fff;padding:12px;border-radius:8px}summary{cursor:pointer;font-weight:bold}p{margin:8px 0}b{color:#126b61}
</style>
<header><div><small>J01　／　WX09 + WX10　　 2021-10-06 — 2026-12-10</small>
<h1>连续放行新增，能否减少库存风险？</h1>保留正式 J01。跨日未卖库存继续占用风险额度。连续授权是否有益，取决于预留的压力空间。</div></header>
<main><nav><label>成本 <select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select></label>
<label>区间 <select id="phase"><option value="all">完整历史</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select></label>
<label>对照 <select id="ctrl"><option>J01</option><option>B50</option><option>J20-50</option></select></label>
<label>观察 <select id="key"></select></label>
<label>情景 <select id="scenario"><option value="normal">原成交条件</option><option value="delay">延迟一天</option><option value="thin">薄量</option><option value="half">半成交</option><option value="cross5">多穿价 5 基点</option><option value="stuck">自身换仓日卖出受阻</option></select></label></nav>
<div class="cards" id="cards"></div><p id="title"></p>
<h2>01　收益与安全</h2>
<p class="hint">A 为跨日占用，C 将订单新增比例连续化，D 同时连续化上游增强。X 结合 A 和 D，Y 在 X 上加入 B50，Z 在 X 上加入 J20-50。末尾 100 至 110 表示授权测试冲击为原值的 1 至 1.10 倍。Y50-110 与 Z50-110 的扩展检验属于事后补测。</p>
<section id="metrics"></section><section id="chart"></section><p class="hint">相对净值按所选时段归零。上图展示共同收盘回撤，比较表按日历回撤。1.10 倍和 1.25 倍均为对既有严重冲击的放大倍数。压力为核心权益的占比，100% 为模拟缺口，无法据此推断真实强平概率。</p>
<h2>02　旧仓跨日与新增放行</h2><section id="aged"></section><p class="hint">旧仓指上期未退出且当前仍需卖出的同币数量。额外冻结取跨日规则超出当日限制部分，放宽与收紧相对同库存下的旧档位测量。累计冻结会跨日重复观察同一库存。改动增强仅统计实际系数变化。</p>
<details><summary>逐日核对关键授权及压力事件（常态）</summary><section id="decisions"></section></details>
<section id="overlap"></section><section id="real"></section>
<p class="hint">重叠天数按下一共同收盘计算。下表在首挂至原窗口截止或下一共同收盘之间，以已买与未卖的较小名义逐笔累计。金额乘时间表示持续暴露。预设主规格与对照在常态、半成交及自身换仓受阻时有逐笔时长复核。</p>
<h2>03　五行、周期与势能</h2><section id="five"></section><section id="phaseview"></section>
<p class="hint">木用外部市场成功修复前五期收益，火用正收益捕获，土用水下负担，金用尾损与资金压力，水用重叠。周期与势能下表固定常态。势能前 504 期缺失，上一轮未通过预测校准，保留为归因。</p>
<h2>04　如果所有版本都在相同日期卖不出去</h2>
<section id="calendar"></section><p class="hint">受阻日来源分 J01 与 B50 两套。每组都用自己的 J01 比较。日期依据已见路径事后确定，不能推断未来出现频率。</p>
<h2>05　反证与验证</h2>
<section id="audit"></section><section id="native"></section><p class="hint">以下检验统一对照 J01。第一表固定完整历史。126 与 252 期分别有 10 与 5 个非重叠窗口。首尾对齐分开看，回放撤销保留原库存演化。空白或破折号表示未单独检验。第二表为有 HYPE 同期重建的无 HYPE 篮子，以及 94 期原生合约重叠段，两段均重新计算各自 J01 对照。</p>
<details open><summary>方法、反例与正式版本建议</summary><article>%%NOTES%%</article></details></main>
<script>const data=%%PAYLOAD%%;
const $=id=>document.getElementById(id),pct=n=>n==null||n===''?'—':(100*n).toFixed(2)+'%',num=(x,d=0)=>x==null||x===''?'—':Number(x).toLocaleString('zh-CN',{minimumFractionDigits:d,maximumFractionDigits:d}),keys=data.keys;
function table(id,labels,rr){$(id).innerHTML='<table><thead><tr>'+labels.split(' ').map(s=>'<th>'+s+'</th>').join('')+'</tr></thead><tbody>'+rr.map(r=>'<tr class="'+(r[0]===$('key').value?'sel':r[0]===$('ctrl').value?'base':'')+'">'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table>'}
function chart(k,c,ph,sc){
 let [l,r]=data.spans[ph],path=n=>Array.from(new Float32Array(Uint8Array.from(atob(data.v[c+n+sc]),ch=>ch.charCodeAt(0)).buffer)).slice(l,r+1),a=path(k),b=path($('ctrl').value),z=a.map((x,i)=>x/a[0]*b[0]/b[i]-1),lo=Math.min(0,...z),hi=Math.max(0,...z),diff=Math.max(.0001,hi-lo);
 let x=i=>95+823*i/(r-l),y=v=>30+120*(hi-v)/diff,dd=v=>{let h=v[0];return v.map(w=>1-w/(h=Math.max(h,w)))},p=dd(a),q=dd(b),max=Math.max(.01,...p,...q);
 let s='<svg viewBox="0 0 965 332" role="img" aria-label="相对净值和回撤路径">',txt=(i,j,t)=>'<text x="'+i+'" y="'+j+'">'+t+'</text>',line=(v,f,col)=>'<polyline stroke="'+col+'" fill="none" stroke-width="1.7" points="'+v.map((n,i)=>x(i).toFixed(1)+','+f(n).toFixed(1)).join(' ')+'"/>';
 s+=txt(15,19,'相对净值　'+k+' / '+$('ctrl').value)+txt(14,40,pct(hi))+txt(14,150,pct(lo))+txt(14,190,'共同收盘回撤　绿色 '+k+'　灰色 '+$('ctrl').value)+txt(14,212,'0%')+txt(14,299,pct(-max))+txt(95,323,data.ds[l])+txt(842,323,data.ds[r]);
 for(let t of [y(0),207,299])s+='<path d="M95 '+t+'H918" stroke="#becaca"/>';
 s+=line(z,y,'#087867')+line(q,v=>207+92*v/max,'#8997af')+line(p,v=>207+92*v/max,'#027763');$('chart').innerHTML=s+'</svg>'
}

$('key').innerHTML=data.main.map(k=>'<option>'+k+'</option>').join('');$('key').value='X50-110';
function render(){
 const k=$('key').value,c=$('cost').value,h=$('phase').value,s=$('scenario').value,sel=x=>x.cost===c&&x.phase===h,focus=x=>x.key===k&&sel(x);
 const v=data.metrics.filter(t=>sel(t)&&t.case===s),a=v.find(t=>t.key===k),b=v.find(t=>t.key===$('ctrl').value),rel=t=>+t.multiple/+b.multiple-1;
 $('cards').innerHTML=[['相对 '+b.key+' 终值',pct(rel(a))],['日历回撤',pct(a.dd)],['首挂前压力峰值',pct(a.init_peak)],['1.10 倍峰值',pct(a.uplift)],['1.25 倍不足',a.fail+' 天'],['收盘重叠',a.overlap+' 天']].map(r=>'<div>'+r[0]+'<strong>'+r[1]+'</strong></div>').join('');
 $('title').innerHTML='<b>'+data.ids[k]+'</b>　按本金 75,000 U 固定执行规模核算。预警取 1.10 倍压力达到 85%，不足取 1.25 倍压力达到 100%。';
 table('metrics','策略 年化 最大回撤 终值差 平均名义 1.10倍峰值 预警天 1.25倍峰值 不足天 新增先成不足天 Calmar',v.map(t=>[t.key,pct(t.cagr),pct(t.dd),pct(rel(t)),pct(t.gross),pct(t.uplift),t.hot,pct(t.breach),t.fail,t.failnew,num(t.calmar,2)]));
 chart(k,c,h,s);
 table('aged','策略 旧仓天 与新增同日 多次未卖天 最长未成期 额外冻结U 放宽天 收紧天 改动增强天',v.map(t=>[t.key,t.old_days,t.old_added,t.multi,t.oldest,num(t.extra_lock),t.increase,t.decrease,t.boost_change]));
 table('decisions','信号日 跨日旧仓U 额外冻结U 原分档 新放行 申请买U 成交买U 1.10倍峰值 1.25倍峰值',data.detail.filter(t=>t.key===k&&t.cost===c&&t.day>=data.ds[data.spans[h][0]]&&t.day<data.ds[data.spans[h][1]]).map(t=>[t.day,num(t.stale),num(t.lock),pct(t.ord0),pct(t.ord),num(t.order),num(t.filled),pct(t.peak),pct(t.heavy)]));
 table('overlap','策略 控仓天 暂缓U 开盘放行U 留待重算U 买入及时 减仓及时 收盘重叠天 累计重叠U',v.map(t=>[t.key,t.cut_days,num(t.scheduled),num(t.unlocked),num(t.deferred),pct(t.buy_timely),pct(t.reduce_timely),t.overlap,num(t.simultaneous)]));
 table('real','策略 买卖同日 有重叠 单次最高U 合计小时 重叠U·小时 无开盘段留待U 确认不足留待U',data.over.filter(t=>sel(t)&&t.case===s).map(t=>[t.key,t.count,t.both,num(t.peak),num(t.hours,1),num(t.usd_hours),num(t.no_stage),num(t.no_sale)]));
 table('five','策略 木·修复 火·上行 土·水下均方根 最长水下日 超15%次数 超20%次数 金·尾损 水·最大重叠U 年换手 夏普 Sortino',v.map(t=>[t.key,pct(t.wood),pct(t.capture),pct(t.ulcer),t.under_days,t.n15,t.n20,pct(t.es),num(t.max_both),num(t.turn,1),num(t.sharpe,2),num(t.sortino,2)]));
 table('phaseview','常态分组 期数 卖出及时率 累计余量U 对J01对数贡献 高压力期',data.ph.filter(focus).map(t=>[t.state,t.n,pct(t.rate),num(t.gap),pct(t.rel_log),t.high]));
 table('calendar','策略 受阻日来源 相对终值 最大回撤 1.10倍峰值 1.10倍不足天 1.25倍不足天 重叠U',data.match.filter(sel).map(t=>[t.key,t.anchor,pct(t.relative),pct(t.dd),pct(t.uplift),t.exceed,t.fail,num(t.simultaneous)]));
 table('audit','策略 同敞口终值差 延迟一天 撤前三日 撤前三段 前三占比 126首/尾胜数 252首/尾胜数 结论',data.rob.filter(t=>t.cost===c).map(t=>[t.key,pct(t.matched),pct(t.delay),pct(t.days3),pct(t.omit3),pct(t.top3),t['126-head']+' / '+t['126-tail'],t['252-head']+' / '+t['252-tail'],t.verdict]));
 table('native','策略 账本 区间收益 日历回撤 相对终值',data.nt.filter(t=>t.cost===c&&!t.group.startsWith('basket')).map(t=>[t.key,{two:'同期虚拟双币',fixed:'原生固定',compound:'原生复利'}[t.group],pct(t.total),pct(t.dd),pct(t.rel)]))
}
for(let id of ['cost','phase','key','scenario','ctrl'])$(id).onchange=render;render();</script></html>'''
def run():
    evidence={q.name:verified(q)for q in (out,test,native,final,overlap_dir,challenge,paired,addendum)}
    check_paths()
    metrics=data(final,'metrics');meta=data(final,'index')
    ds=read_json(du.signal.sleeves/'ledger.json')['main']['dates']
    series={}
    with np.load(final/'summary.npz')as z:
        assert z['dates'].tolist()==ds
        for r,v in zip(meta,z['nav'],strict=True):
            if r['key']in extended:
                series[r['cost']+r['key']+r['case']]=base64.b64encode(v.astype('<f4').tobytes()).decode()
    assert len(series)==144
    def extract(rows,fields):return [{k:r[k]for k in fields.split()}for r in rows]
    rob=data(final,'robust')
    gates=data(final,'gates')
    assert len(gates)==24 and all(q['status']=='未通过'for q in gates)
    for r in rob:r['verdict']=next(q['status']for q in gates if q['key']==r['key'])
    notes=NOTES+'\n\n## 版本清单\n\n'
    notes+='Z8.WX09-10、Z8.WX10-check、Z8.WX10-baskets、Z8.WX10-calendar、Z8.WX10-overlap、Z8.WX10-neighbors、Z8.WX10-increment 和 Z8.WX10-eval 均为 @0.1.0。各配置与研究批次以冻结协议为准。\n\n'
    notes+='\n\n'.join(k+'　'+v for k,v in ids.items())
    payload=dict(ds=ds,spans={k:[l,r]for k,l,r in spans},keys=names,v=series,ids=ids,main=extended,
        metrics=extract(metrics,'cost key phase case multiple relative dd init_peak uplift fail overlap cagr gross hot breach failnew calmar cut_days scheduled unlocked deferred buy_timely reduce_timely simultaneous wood capture ulcer under_days n15 n20 es max_both turn sharpe sortino old_days old_added multi oldest extra_lock increase decrease boost_change'),
        over=extract(data(overlap_dir,'stats'),'cost key phase case count both peak hours usd_hours no_stage no_sale'),
        match=extract(data(final,'calendar'),'cost key phase anchor relative dd uplift exceed fail simultaneous'),
        detail=extract([q for q in data(final,'decision')if q['key']in extended],'day cost key stale lock ord0 ord order filled peak heavy'),
        ph=extract([q for q in data(final,'phase')if q['key']in extended],'cost key phase state n rate gap rel_log high'),
        nt=[q for q in data(final,'baskets')if not q['group'].startswith('basket')],
        rob=extract(rob,'key cost matched delay days3 omit1 omit3 top3 126-head 126-tail 252-head 252-tail verdict'))
    body=''.join('<h3>'+escape(t.lstrip('# '))+'</h3>'if t.startswith('#')else'<p>'+escape(t)+'</p>' for t in notes.split('\n\n'))
    doc=HTML.replace('%%NOTES%%',body).replace('%%PAYLOAD%%',json.dumps(payload,ensure_ascii=False,separators=(',',':'),allow_nan=False))
    atomic_write(final/'report.md',notes.encode())
    state=dict(goal='检验跨日未平库存、连续授权、压力预留能否同时保住收益与尾部安全',retain=j1,forward=0,orders_enabled=False,scope='已见历史，Y50-110、Z50-110为补测邻档',observed='未卖库存带来的边际变化小。授权连续化有扩大风险的反例。提高冲击校验降低不足日，后段未触发。',candidates=ids,protocols=list(evidence),rejected='24个候选均未过完整量化验收',limits='后段没有新增分档限制变化，独立危机、真实盘口和前瞻不足。',next='新增压力事件及真实跨期订单核验，分离实际库存与预授权。')
    atomic_write(final/'state.json',canonical(state))
    dest=cat(final);atomic_write(dest/'WX10.html',doc.encode())
    atomic_write(dest/'WX10.binding.json',canonical(dict(sources=evidence,html=digest(dest/'WX10.html'),state=digest(final/'state.json'),report=digest(final/'report.md'),renderer=digest(Path(__file__)))))
    print(dest/'WX10.html',len(doc.encode()))
if __name__=='__main__':run()
