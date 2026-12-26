"""Render and bind Chinese WX07 and WX08 evidence. All computation uses archived simulations only."""
from .z8_wx08_eval_r2 import *
from . import z8_wx08_m_eval as m,z8_wx08_calendar as cc
from html import escape
import base64
import json
NOTES=r'''# WX07 与 WX08　先控库存，还是分步换仓

## 结论与研究边界

保留正式 J01。WX07 在高压力时预先减少加密目标，降低了部分极端风险，同时错过正收益。WX08 按已成交卖单放行新增，能降低新旧仓同时占用的金额，不能保证更短的重叠时间。两者联合在正常成交下保护最均衡，但两档成本均损失收益。17 个预设变体和 8 个事后反证变体均未过完整验收。没有独立前瞻、实际委托或生产变更。

2021-10-06 至 2026-12-10，共 1,300 个共同决策收益。以 2025-09-05 收盘划分无 HYPE 的 982 期和有 HYPE 的 318 期，沿用连续库存。统一用 75,000 U 固定执行规模，保留库存和各仓状态，每期只用外部现金流恢复执行尺度，净收益复合成指数。净年化与净值倍数为指数结果。主压按 10／30 基点和加密成交量上限 1%／0.5%，含资金费、步长、最低额与分档。长窗 V7 按日损益，第三仓开盘代理。原生 94 期重建加密、V7 与第三仓，另列复利本金账本。四币统一，后段的结果不直接归因 HYPE。

## 机制与执行

对照为 Z8.J01-vote-style25@0.1.0，沿用 195、351、355 及 345 报价。共同日决策只看当时已完成的日线，沿用纽约共同收盘与可见的 UTC 20 时截点。北京时间 08 时首挂、既有美股开盘改单及 24 小时到期不变。分钟只用于成交模拟。没有新买卖时点，待卖不提前释放本金。V7 和第三仓不受新规则直接改写，后续授权和仓位可能因实际库存而改变。

WX07 的 L20 先按每条腿的旧仓与新目标中绝对名义较高者，计算全部方向不利的 1.10 倍冲击相对核心权益的压力。压力从 50% 到 85% 映射至零到一，再乘流动性不足程度与 20% 上限。每个共同日最多向新折减比例走 5 个百分点，减和回都分步，仅从 J01 获批加密名义中扣除，目标归零即归零。20% 是最大折减幅度。主成本最大实际折减约 13.09%。

流动性不足程度为两个排名的均值。每币看当日名义成交量低于此前 21 个完整加密日中多少天，再看日绝对对数变动除以名义量高于此前 21 天中多少天，按各币较大名义加权。无足够历史时记中性。此指标是量价代理，无法测出真实盘口深度。R20 保留相同压力与步进，流动性固定为 0.5。10／30 为邻档。

WX08 的 B50 先以原价格、数量和保证金限制得到加密净买卖申请。首挂推迟两者名义较小者的 50%，在买单之间同比分配。只在原有开盘改单时，按此前确认卖出数量折合锚价占卖出申请的比例放行延后额，扣除已买部分，受最小额和整手约束。无改单时段或未获放行的余额在下一次日级决策按实仓重算。T50 仅等到开盘，不看成交确认。25／75 为邻档。J20-50 先应用 L20，再对照 B50 放行。

## 收益与安全的交换

主成本 J01、L20、B50、J20-50 的年化分别为 317.57%、314.79%、318.50%、315.45%，日历最大回撤为 22.31%、21.86%、22.33%、21.78%。压力成本同序年化为 286.10%、283.29%、286.93%、283.96%，回撤为 23.27%、22.84%、23.26%、22.78%。联合方案超过 15% 的回撤从 11／13 次降到 10／11 次，超过 20% 均为 3 次。最长水下天数主成本 173 降为 143，压力成本仍为 252。

L20 主压相对终值 −3.40%／−3.70%，纯压力 R20 为 −8.01%／−7.40%。在相近回撤下用流动性调节有助于保留收益，但 R20 的主成本压力峰值更低。B50 为 +1.17%／+1.12%，仅等开盘 T50 为 +0.38%／+0.34%。J20-50 为 −2.60%／−2.83%。按各仓与 J01 同期平均名义较小者分别缩放已含费用的净损益，B50 为 +3.23%／+2.98%，联合为 +6.62%／+5.92%。这是事后同敞口归因，无法用来声称实际保住收益。同预留剔除第三仓净贡献后，联合仍为 −2.62%／−2.84%。

无 HYPE 段 B50 相对终值 +1.36%／+1.27%，有 HYPE 段 −0.19%／−0.15%。同期重建无 HYPE 篮子亦为 −0.14%／−0.14%。L20 两段分别 −3.07%／−3.46%、−0.34%／−0.26%。联合分别 −2.09%／−2.46%、−0.52%／−0.39%。五次第三仓资产替换下 B50 全期增量均为正。原生重叠 2026-07-29 至 12-10，固定规模下 B50 主压相对终值 +0.10%／+0.16%，复利本金 +0.08%／+0.12%。重叠短窗不能代替独立样本外。

## 水与金　重叠金额、时间和冲击

逐笔按成交时戳重建，取已买名义与尚未卖出申请的较小者，从首挂计至 24 小时或下一共同收盘较早者。主成本 B50 相对 J01 的合计重叠从约 384.50 万降至 277.31 万 U·小时，单次最高从 36,975 降至 21,899 U，但重叠时间从 2,248 增至 2,305 小时。出现过重叠的委托日从 222 增至 224，下一共同收盘仍重叠从 83 增至 85 天。买入及时率从 79.66% 降至 76.26%。357 个换仓日合计暂缓 43.30 万 U，开盘重新放行 25.29 万 U，约 10.34 万 U 没有第二次报价窗口，另约 7.68 万 U 因卖单确认不足留待下次重算。累计金额不等于单日真实占款。

压力按历史冻结分档，用冲击损失加维持保证金的 1.05 倍，除以首挂时核心权益。原冲击按既有七腿顺序为 −40%、−40%、−40%、−40%、+45%、−45%、−15%。重点看放大 1.10 倍的强冲击，另看 1.25 倍极端情景。冻结首挂价格与核心权益，逐笔更新数量，按日内最高计；首挂前、全部新增先成和日终分别统计。V7 长窗取当时授权组合。超过 85% 作预警，达到 100% 计模拟资金不足。不是历史强平次数或实际强平概率，不含真实盘口排队、账户其他资产和盘中价格路径。

正常成交下 J01、L20、B50、联合版主成本强冲击峰值为 96.98%、93.09%、96.91%、93.09%，均未达到 100%。强冲击预警天数为 14、12、13、10 天。1.25 倍极端冲击不足日为 9、4、9、3 天，压力成本 10、2、9、2 天。若让新增仓全部先成，联合主成本不足日从 3 回升为 5。极端不足日集中在无 HYPE 阶段，不能据后段零次推断保护有效，同一危机的连续日也不独立。

## 两项反证

原压力测试在每个策略自身同步买卖日阻断卖出。B50 的主压强冲击峰值达到 100.02%／100.29%，对应 2023-11-15。11 月 14 日 J01 已无买入申请，B50 仍有约 360 U 的主成本申请，后者触发了模拟受阻，虽然当天买入实际为零。由此产生的比较混入不同的受阻日期。

追加相同受阻日期的配对测试。使用 J01 的受阻日，B50 主压相对终值 +3.03%／+3.47%，主成本强冲击峰值 92.80% 降至 91.80%。改用 B50 的受阻日，B50 相对终值 +1.61%／+2.09%，主成本峰值 101.31% 降至 100.02%，仍有一次模拟不足。两套情景中 B50 均减轻了同一批故障的损害；两套日期均由历史路径事后生成，不能估计未来故障概率。

另一个反例出现在 2025-05-08 至 09。J01 加密目标约 16.53 万 U，授权放行新增的 25%。L20 的目标缩至约 15.12 万 U，原库存更低，分档压力测试允许新增的 50%。实际申请从约 2.06 万增至 3.65 万 U，次日首挂前在 1.25 倍冲击下出现 J01 没有的缺口。为证伪，M、K 对 L、联合另加限制，以同一库存和权益取折减前后允许新增比例较低者。5 月 8 日同一库存下两者仍为 50%，未能消除该风险。只管本次订单无法修复此前数日形成的库存差。这些补测均为事后诊断，未回写原始冻结结果。

## 五行、周期与势能

木看修复前五期。成功修复样本中 B50 主成本平均 2.44%，J01 为 2.39%，只作标签归因。火看上涨捕获，联合为 98.83%。土看日历水下与回撤，联合最长水下时间仅主成本缩短。金看压力与深坑，联合降低了冲击预警，最深的回撤次数仍在。水看新旧仓同时占用，B50 降低金额但没有缩短持续时间。水改善与金改善需要分开验收。

按 21／63 共同收盘均线分层，B50 主成本在修复、扩张、转弱、收缩阶段分别贡献 +0.65、+0.67、−0.38、+0.23 个相对对数百分点。联合在扩张阶段损失约 1.52 个对数百分点。势能沿用 WX02，前 504 期无估计，B50 在上低下高组贡献约 +2.72 个对数百分点，双低组约 −1.49 个。校准未通过，仅作归因，不能用于择时。周期与势能不重复相加。

## 抗过拟合结论与下一步

B50 两档成本的 126 期 Calmar 窗口首尾均胜 9／10，252 期均胜 4／5，邻档通过。但前三正贡献阶段占 73.92%／71.48%，撤销前三阶段后 −0.61%／−0.49%，撤销三个最大单日后 +0.30%／+0.31%。延迟一个共同日后 −1.72%／−1.26%。主成本按 126 期连续块重采样，5% 至 95% 区间约为 −1.73% 至 +3.77%。后段只有 318 期，单独不够四个长窗。

五个中心与 J01 按双成本较低 Calmar 做扩展和最近 504 期滚动选择，两种训练方式均得到相同六折选择，主压相对终值 −0.78%／−0.73%。本轮预设族八块 PBO 为 75.71%，加上 WX01、WX06 同窗路径为 70.00%；含 M、K 的可复核族为 74.29%。已知样本的 DSR 高，历史搜索仍不完备，完整族 PBO、DSR 与独立前瞻均保留证据不足。无稀疏保险豁免，日数不作独立事件计。

下一步只值得验证跨日未退出库存如何约束后续新增，以及真实委托在不同市场条件下的受阻、撤单和确认延迟。不要从这批已见压力事件再挑阈值。正式 J01 与仓位检阅不变。'''
HTML=r'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>WX07 — WX08 · 库存和换仓风险</title>
<style>
*{box-sizing:border-box}body{margin:auto;background:#f4f6f5;color:#18373a;font:15px/1.65 system-ui,'Microsoft YaHei';font-variant-numeric:tabular-nums}main{max-width:1280px;margin:auto;padding:0 3vw 4rem}header{background:#123a40;color:#fff;padding:30px 3vw;border-bottom:4px solid #c99845}header div{margin:auto;max-width:1200px}h1{font-size:clamp(23px,4vw,35px);line-height:1.4;margin:6px 0}h2{font-size:20px;margin:24px 0 8px}small,.hint{color:#526c70}header small{color:#a9e3da}button,select{background:#fff;border:1px solid #abc9c9;padding:5px;font:inherit;border-radius:6px;color:inherit}label{margin-right:12px;white-space:nowrap}nav{padding:10px 0;position:sticky;top:0;z-index:1;background:#f4f6f5eF;border-bottom:1px solid #d0dcdb}section{overflow-x:auto;border-radius:9px;margin:8px 0;background:white}table{border-collapse:collapse;min-width:100%;white-space:nowrap;text-align:right;font-size:14px}td,th{padding:7px 10px;border-bottom:1px solid #e0eae9}th{background:#e2eae9}td:first-child,th:first-child{text-align:left}tbody tr:hover{background:#fff2d0}tr.sel{background:#d9f3e9;font-weight:650}tr.base{background:#eef2fc;font-weight:600}svg{width:100%;min-width:650px;display:block}svg text{font:13px system-ui;fill:#476266}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(154px,1fr));gap:8px;margin:12px 0}.cards div{background:white;border-radius:9px;padding:12px}.cards strong{display:block;font-size:22px;color:#02695d}article{max-width:950px}details{margin:14px 0;background:#fff;padding:12px;border-radius:8px}summary{cursor:pointer;font-weight:bold}p{margin:8px 0}b{color:#126b61}
</style>
<header><div><small>J01　／　WX07 + WX08　　 2021-10-06 — 2026-12-10</small>
<h1>卖出还没完成时，应当买入多少？</h1>保留正式 J01。预先控仓可以缩小极端缺口，分批买入能减轻库存重叠，两者都还没有跨阶段保住收益。</div></header>
<main><nav><label>成本 <select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select></label>
<label>区间 <select id="phase"><option value="all">完整历史</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select></label>
<label>观察 <select id="key"></select></label>
<label>情景 <select id="scenario"><option value="normal">原成交条件</option><option value="delay">延迟一天</option><option value="thin">薄量</option><option value="half">半成交</option><option value="cross5">多穿价 5 基点</option><option value="stuck">自身换仓日卖出受阻</option></select></label></nav>
<div class="cards" id="cards"></div><p id="title"></p>
<h2>01　收益与安全</h2>
<p class="hint">L 按量价和压力减仓，R 只用压力。B 按卖出确认放行，T 无需确认而等开盘。J 同用 L、B。M 与 K 是事后补测，分别给 L 和 J 增加同库存下的放行上限。L 数字为折减上限，B 数字为暂缓比例。非正常情景仅回放中心版本。</p>
<section id="metrics"></section><section id="chart"></section><p class="hint">相对净值按所选时段归零。下图展示共同收盘回撤，比较表按日历回撤。1.10 倍和 1.25 倍均为对既有严重冲击的放大倍数。压力为核心权益的占比，100% 为模拟缺口，无法据此推断真实强平概率。</p>
<h2>02　流动性与库存</h2><section id="overlap"></section><section id="real"></section>
<p class="hint">上表为下一共同收盘时的重叠。下表在首挂至原窗口截止或下一共同收盘之间，以已买与未卖的较小名义逐笔累计。金额乘时间表示持续暴露。仅原五个中心与对照在常态、半成交及自身换仓受阻时有逐笔时长复核。</p>
<h2>03　五行、周期与势能</h2><section id="five"></section><section id="phaseview"></section>
<p class="hint">木用外部市场成功修复前五期收益，火用正收益捕获，土用水下负担，金用尾损与资金压力，水用重叠。周期与势能下表固定常态。势能前 504 期缺失，上一轮未通过预测校准，保留为归因。</p>
<h2>04　如果所有版本都在相同日期卖不出去</h2>
<section id="calendar"></section><p class="hint">第一组统一使用 J01 的受阻日，第二组使用 B50 的受阻日。每组都用自己的 J01 比较。日期依据已见路径事后确定，不能推断未来出现频率。</p>
<h2>05　反证与验证</h2>
<section id="audit"></section><section id="native"></section><p class="hint">上方第一表固定完整历史。126 与 252 期分别有 10 与 5 个非重叠窗口。首尾对齐分开看，回放撤销保留原库存演化。空白或破折号表示未单独检验。第二表为有 HYPE 同期重建的无 HYPE 篮子，以及 94 期原生合约重叠段，两段均重新计算各自 J01 对照。</p>
<details open><summary>方法、反例与正式版本建议</summary><article>%%NOTES%%</article></details></main>
<script>const data=%%PAYLOAD%%;
const $=id=>document.getElementById(id),pct=n=>n==null||n===''?'—':(100*n).toFixed(2)+'%',num=(x,d=0)=>x==null||x===''?'—':Number(x).toLocaleString('zh-CN',{minimumFractionDigits:d,maximumFractionDigits:d}),keys=data.keys;
function table(id,labels,rr){$(id).innerHTML='<table><thead><tr>'+labels.split(' ').map(s=>'<th>'+s+'</th>').join('')+'</tr></thead><tbody>'+rr.map(r=>'<tr class="'+(r[0]===$('key').value?'sel':r[0]==='J01'?'base':'')+'">'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table>'}
function chart(k,c,ph,sc){
 let [l,r]=data.spans[ph],path=n=>Array.from(new Float32Array(Uint8Array.from(atob(data.v[c+n+sc]),ch=>ch.charCodeAt(0)).buffer)).slice(l,r+1),a=path(k),b=path('J01'),z=a.map((x,i)=>x/a[0]*b[0]/b[i]-1),lo=Math.min(0,...z),hi=Math.max(0,...z),diff=Math.max(.0001,hi-lo);
 let x=i=>95+823*i/(r-l),y=v=>30+120*(hi-v)/diff,dd=v=>{let h=v[0];return v.map(w=>1-w/(h=Math.max(h,w)))},p=dd(a),q=dd(b),max=Math.max(.01,...p,...q);
 let s='<svg viewBox="0 0 965 332" role="img" aria-label="相对净值和回撤路径">',txt=(i,j,t)=>'<text x="'+i+'" y="'+j+'">'+t+'</text>',line=(v,f,col)=>'<polyline stroke="'+col+'" fill="none" stroke-width="1.7" points="'+v.map((n,i)=>x(i).toFixed(1)+','+f(n).toFixed(1)).join(' ')+'"/>';
 s+=txt(15,19,'相对净值　'+k+' / J01')+txt(14,40,pct(hi))+txt(14,150,pct(lo))+txt(14,190,'共同收盘回撤　绿色 '+k+'　灰色 J01')+txt(14,212,'0%')+txt(14,299,pct(-max))+txt(95,323,data.ds[l])+txt(842,323,data.ds[r]);
 for(let t of [y(0),207,299])s+='<path d="M95 '+t+'H918" stroke="#becaca"/>';
 s+=line(z,y,'#087867')+line(q,v=>207+92*v/max,'#8997af')+line(p,v=>207+92*v/max,'#027763');$('chart').innerHTML=s+'</svg>'
}

$('key').innerHTML=data.main.map(k=>'<option>'+k+'</option>').join('');$('key').value='J20-50';
function render(){
 const k=$('key').value,c=$('cost').value,h=$('phase').value,s=$('scenario').value,sel=x=>x.cost===c&&x.phase===h,focus=x=>x.key===k&&sel(x);
 const v=data.metrics.filter(t=>sel(t)&&t.case===s),a=v.find(t=>t.key===k);
 $('cards').innerHTML=[['相对 J01 终值',pct(a.relative)],['日历回撤',pct(a.dd)],['首挂前压力峰值',pct(a.init_peak)],['1.10 倍峰值',pct(a.uplift)],['1.25 倍不足',a.fail+' 天'],['收盘重叠',a.overlap+' 天']].map(r=>'<div>'+r[0]+'<strong>'+r[1]+'</strong></div>').join('');
 $('title').innerHTML='<b>'+data.ids[k]+'</b>　按本金 75,000 U 固定执行规模核算。预警取 1.10 倍压力达到 85%，不足取 1.25 倍压力达到 100%。';
 table('metrics','策略 年化 最大回撤 终值差 平均名义 1.10倍峰值 预警天 1.25倍峰值 不足天 新增先成不足天 Calmar',v.map(t=>[t.key,pct(t.cagr),pct(t.dd),pct(t.relative),pct(t.gross),pct(t.uplift),t.hot,pct(t.breach),t.fail,t.failnew,num(t.calmar,2)]));
 chart(k,c,h,s);
 table('overlap','策略 控仓天 暂缓U 开盘放行U 留待重算U 买入及时 减仓及时 收盘重叠天 累计重叠U',v.map(t=>[t.key,t.cut_days,num(t.scheduled),num(t.unlocked),num(t.deferred),pct(t.buy_timely),pct(t.reduce_timely),t.overlap,num(t.simultaneous)]));
 table('real','策略 买卖同日 有重叠 单次最高U 合计小时 重叠U·小时 无开盘段留待U 确认不足留待U',data.over.filter(t=>sel(t)&&t.case===s).map(t=>[t.key,t.count,t.both,num(t.peak),num(t.hours,1),num(t.usd_hours),num(t.no_stage),num(t.no_sale)]));
 table('five','策略 木·修复 火·上行 土·水下均方根 最长水下日 超15%次数 超20%次数 金·尾损 水·最大重叠U 年换手 夏普 Sortino',v.map(t=>[t.key,pct(t.wood),pct(t.capture),pct(t.ulcer),t.under_days,t.n15,t.n20,pct(t.es),num(t.max_both),num(t.turn,1),num(t.sharpe,2),num(t.sortino,2)]));
 table('phaseview','常态分组 期数 卖出及时率 累计余量U 相对对数贡献 高压力期',data.ph.filter(focus).map(t=>[t.state,t.n,pct(t.rate),num(t.gap),pct(t.rel_log),t.high]));
 table('calendar','策略 受阻日来源 相对终值 最大回撤 1.10倍峰值 1.10倍不足天 1.25倍不足天 重叠U',data.match.filter(sel).map(t=>[t.key,t.anchor,pct(t.relative),pct(t.dd),pct(t.uplift),t.exceed,t.fail,num(t.simultaneous)]));
 table('audit','策略 同敞口终值差 延迟一天 撤前三日 撤前三段 前三占比 126首/尾胜数 252首/尾胜数 结论',data.rob.filter(t=>t.cost===c).map(t=>[t.key,pct(t.matched),pct(t.delay),pct(t.days3),pct(t.omit3),pct(t.top3),t['126-head']+' / '+t['126-tail'],t['252-head']+' / '+t['252-tail'],t.verdict]));
 table('native','策略 账本 区间收益 日历回撤 相对终值',data.nt.filter(t=>t.cost===c&&!t.group.startsWith('basket')).map(t=>[t.key,{two:'同期虚拟双币',fixed:'原生固定',compound:'原生复利'}[t.group],pct(t.total),pct(t.dd),pct(t.rel)]))
}
for(let id of ['cost','phase','key','scenario'])$(id).onchange=render;render();</script></html>'''
def run():
    sources={q.name:verified(q)for q in (out,test,native,final,overlap_dir,m.out,m.test,m.native,m.final,cc.challenge)}
    check_paths();m.check_paths()
    dest=cat(final)
    def union(d1,d2,n):return data(d1,n)+[r for r in data(d2,n)if r['key']!='J01']
    def extract(rows,fields):return [{k:r[k]for k in fields.split()} for r in rows]
    metrics=union(final,m.final,'metrics')
    keys=main+m.center
    versions=ids|m.ids
    ds=read_json(du.signal.sleeves/'ledger.json')['main']['dates']
    series={};trace=[]
    for directory,q in [(out,main),(m.out,m.center)]:
        for c,k,s in product(cost,q,cases):
            with np.load(directory/'parts'/f'{c}-{k}-{s}.npz')as z:
                assert z['nav'].shape==(1301,)
                series[c+k+s]=base64.b64encode(z['nav'].astype('<f4').tobytes()).decode()
                if s!='normal':continue
                a=dict(z)
            for i in range(1300):
                if a['severe'][i,0]<1 and not '2025-05-05'<=ds[i]<='2025-05-14' and not ('probe'in a and a['probe'][i,1]>a['probe'][i,2]):continue
                probe=a['probe'][i]if 'probe'in a else None
                trace.append(dict(cost=c,key=k,day=ds[i],target=a['chosen'][i,:4].sum(),held=a['book'][i,6],ask_add=a['stage'][i,5],ask_sell=a['stage'][i,6],bought=a['bought'][i],sold=a['sales'][i,:,:,1].sum(),open125=a['first'][i,2],peak125=a['severe'][i,0],adjusted_fraction=probe[1]if probe is not None else None,same_inventory_fraction=probe[2]if probe is not None else None))
    assert len(series)==96
    rowsave(final,'transitions.csv',trace)
    rob=union(final,m.final,'robust')
    gates=union(final,m.final,'gates')
    assert len(gates)==25 and all(q['status']=='未通过'for q in gates)
    for r in rob:r['verdict']=next(q['status']for q in gates if q['key']==r['key'])
    notes=NOTES+'\n\n## 版本与复算\n\n'
    notes+='Z8.WX07-08-r2、Z8.WX08-check、Z8.WX08-baskets-r2、Z8.WX08-overlap、Z8.WX08-eval-r2、Z8.WX07-monotone、Z8.WX08-monotone-check、Z8.WX08-monotone-baskets、Z8.WX08-monotone-eval、Z8.WX08-calendar 均为 @0.1.0。主账与篮子初版因买入上限变量覆盖预算序列而停止，修复后重新模拟，已生成的旧路径逐项相等。汇总初版遗漏比例函数，修复时沿用原账本。失败记录保留。主版和邻档的检验范围不同，未回放的项目以空值或证据不足表示。\n\n'
    notes+='\n\n'.join(k+'　'+v for k,v in versions.items())
    def select(n,fields):return extract(union(final,m.final,n),fields)
    payload=dict(ds=ds,spans={k:[l,r]for k,l,r in spans},keys=list(versions),v=series,ids=versions,main=keys,
        metrics=extract(metrics,'cost key phase case relative dd init_peak uplift fail overlap cagr gross hot breach failnew calmar cut_days scheduled unlocked deferred buy_timely reduce_timely simultaneous wood capture ulcer under_days n15 n20 es max_both turn sharpe sortino'),
        over=extract(data(overlap_dir,'stats'),'cost key phase case count both peak hours usd_hours no_stage no_sale'),
        match=extract(data(cc.challenge,'summary'),'cost key phase anchor relative dd uplift exceed fail simultaneous'),
        ph=extract([r for r in union(final,m.final,'phase')if r['key']in keys],'cost key phase state n rate gap rel_log high'),
        nt=[r for r in union(native,m.native,'compare')if not r['group'].startswith('basket')],
        rob=extract(rob,'key cost matched delay days3 omit3 top3 126-head 126-tail 252-head 252-tail verdict'))
    body=''.join('<h3>'+escape(t.lstrip('# '))+'</h3>' if t.startswith('#')else'<p>'+escape(t)+'</p>'for t in notes.split('\n\n'))
    doc=HTML.replace('%%NOTES%%',body).replace('%%PAYLOAD%%',json.dumps(payload,ensure_ascii=False,separators=(',',':'),allow_nan=False))
    atomic_write(final/'report.md',notes.encode())
    state=dict(goal='流动性与跨日风险预算，按已成交数量放行新增',retain=j1,forward=0,orders_enabled=False,scope='历史研究与事后反证',observed='L20改善极端压力但损失净值，B50缓解重叠金额，未压缩重叠时间，后段及延迟失效。联合有成本。',candidates=versions,protocols=list(sources),rejected='固定分档取低不能消除旧库存造成的分档差异。未批准替换。',limits='后段极端不足观察为零，故障日与真实盘口排队未知。',next='跨日未退出旧仓占用和真实报价回执核验。')
    atomic_write(final/'state.json',canonical(state));atomic_write(dest/'WX08.html',doc.encode())
    atomic_write(dest/'WX08.binding.json',canonical(dict(sources=sources,html=digest(dest/'WX08.html'),state=digest(final/'state.json'),report=digest(final/'report.md'),transitions=digest(final/'transitions.csv'),renderer=digest(Path(__file__)))))
    print(dest/'WX08.html',len(doc.encode()))
if __name__=='__main__':run()
