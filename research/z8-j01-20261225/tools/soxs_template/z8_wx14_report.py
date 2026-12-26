"""WX13-14: bind a Chinese offline report to the frozen study and its falsifications."""
from .z8_wx14_eval import *
from .z8_wx14_increment import paired
from . import z8_wx14_add_eval as add,z8_wx14_add_increment as pair2
from .z8_wx14_reversal import eventdir
from .z8_wx14_synthesis import combined,diagnostic
import base64,json
from html import escape
NOTES=r'''# WX13、WX14　多币同步下跌与联合退出预算

## 决策

保留正式 J01。最值得观察的 G04 降低了最差多币清仓时的浮亏，但收益集中在开账首月的一次建仓，超过 15% 的回撤次数也没有减少。首轮 24 项与后续 6 项均未通过完整验收。G04 是看到首轮问题后建立的反证版本。全部属于已见历史，未修改正式检阅、仓位目标或交易权限。

## 样本与时间

2021-10-06 至 2026-12-10，1,300 个纽约共同收盘收益，含 1,891 个完整加密自然日。2025-09-05 收盘前后连续划分 982／318 期。前段市场篮子为 BTC、ETH、SOL，后段加入 HYPE，四币规则统一。按当时已完成的 UTC 20 日线计算，周末计入滚动历史，不增加共同日交易点。分钟只回放成交与估值。

按 75,000 U 固定执行规模回放，保留原库存和预留，现金流恢复执行尺度，组合收益复合成指数。主压成本 10／30 基点，成交量上限 1%／0.5%，含费用、资金费、数量限制与分档。沿用北京时间 08 时首挂、原开盘余量与 345 价格。原生重叠 94 期另列固定与复利本金。长窗 V7 与第三仓保留日级和开盘代理。X50-110、Y50-110、T95 及正式 J01 的旧路径均按两档成本和六种执行条件核对。

## 同步下跌和清仓是两个问题

当至少三分之二的币各自一天对数跌幅达到过去 63 个完整日样本标准差的 1 倍时，记一个同步下跌日，0.75 与 1.25 倍另列。前段要求三币至少两币、后段四币至少三币，原始次数不能直接推断 HYPE 的影响。

J01 主成本有 209 个同步下跌日，日初已持至少两币的只有 94 个，其中无 HYPE 69 个，有 HYPE 25 个。对这 94 天，各方案固定使用相同日期，按真实历史分钟行情重建模拟持仓。只计加密腿，日初至 UTC 20 收盘的平均损失占本金 2.66%，95 分位 7.02%，日内最大浮亏 95 分位 9.14%。无 HYPE 段平均 2.95%、收盘损失 95 分位 7.39%，有 HYPE 段为 1.88%、5.80%。同一危机可能连续多天。

2021-10-27 是 J01 最重的一天。前一日篮子两两平均相关仅 0.244。加密仓日初名义为账户 1.66 倍，日内最深亏损为本金的 18.38%，收盘损失 11.65%，其中 ETH 约 3,093 U、SOL 约 5,648 U。入篮后收盘最差是 2026-08-28，ETH、SOL、HYPE 分别亏约 1,058、2,478、1,819 U，合计占本金 7.14%。这些分腿贡献不能替代含 V7 和第三仓的组合净值。

## 退出期间的共同损失

以首次要求清仓的共同日分组，逐分钟合并已成交现金与未平余量，先卖完的一腿冻结结算现金。避免将不同时间的最坏亏损直接相加。普通减仓按新增任务分批追踪，混合组与单独类别不相加。

J01 共 73 个清仓起点日，其中 43 个单币、30 个多币。30 个多币清仓日中，27 个在合并浮亏最深时至少两腿同时亏损。各日合并峰值之和相当于各腿单独峰值之和的 95.44%。237 个多币普通减仓日的对应比例为 91.70%。前段 20 个多币清仓日全部涉及 ETH 与 SOL，后段 10 个中有 7 个同时退出 ETH、SOL、HYPE。

单币清仓最大不利变动占账户的 95 分位为 1.43%，多币为 3.74%。多币前后段分别为 4.26% 和 0.54%。但在同阶段按最接近名义配对时，多币按名义归一的平均不利变动为 1.65%／0.79%，相应单币为 1.98%／0.82%。只有 12／7 个不同单币参照，允许重复匹配。因此不能把所有差异归因于相关性。

最重的多币清仓来自 2025-07-24 的 ETH 与 SOL，约 104,958 U。两腿同时到达最差估值，合计亏约 5,462 U，约占本金 7.28%，最终净损失约 1,279 U。这个指标仅涵盖清仓指令发出到结束的区间。

## 相关性有多早变化

按每 21 个自然日至多取第一次，同一阶段首尾须有足够历史。主口径前后分别 47、12 个可用事件。平均 Pearson 相关系数从危机前 21 日的 0.745／0.753 变为前一日的 0.709／0.718，含当日升到 0.754／0.744。完全移除当日的随后 21 日为 0.764／0.792。事件前相关性比三周前更高的比例仅约 45%／25%。当日抬升可能由同步下跌的定义直接造成。事件窗口相邻时仍可能共享背景行情。

同样的 12 个入篮后事件，事前只算旧三币平均相关约 0.862，加入 HYPE 后约 0.718。HYPE 和其余币平均相关从事前 0.574 到当日 0.610，随后 21 日约 0.683。不能据此给 HYPE 单独定仓。下行同向程度使用负收益向量的余弦，与 Pearson 分开统计。

第 504 期起，每 126 期只用标签已经完全结束的样本训练。原模型包含动量、波动、回撤、超跌宽度和币数，再加入普通相关、下行同向及各自的变化。两类同时加入后，预测下一自然日同步下跌的扩展样本 Brier 由 0.11115 升至 0.11157，AUC 由 0.529 降至 0.518。未来五日 Brier 由 0.24470 升至 0.24565。滚动 504 期与去重五日预测均未提供稳定改善。危机中的相关性上升可以解释共同风险，尚不能稳定提前择时。

## 风险预算机制

全部新模型以 X50-110 原保护为底线，维持原库存义务、分档维持保证金、安全压力上限和加密预留。按拟持仓名义与可用核心权益计算联合风险。用最近 63 根完整日线，正收益对其他币的损失不抵扣。U 将各币自身最差 7 天的平均损失加权相加，J 先合并同一日的损失再取最差 7 天平均。L 与 C 按各腿尾损及 63／21 日相关矩阵估算，D 用 21 日下行同向程度。二次型开根，负相关不给额外信用。它们是估计量，不是亏损保证。

U、J、L、C、D 以 4% 核心权益为目标风险预算，3% 和 5% 为事先冻结的邻档。超额时同比降低目标，每次共同日最多调整 5 个原目标百分点。候选均在订单层检查原持仓与拟新增风险，不给未成交卖单信用。E07、F21 分别按同日尾损与下行同向仅限制新增。V21 仅对近期下行同向风险超过慢速估计的比例追加存量折减。预留是风控空间，不能重复调拨。

## 首轮证据

主成本 D04 的 1.25 倍模拟不足天数从 9 降到 0，超过 15% 的回撤由 11 次降至 8 次，最长水下时间从 173 天降至 137 天。但主、压终值相对 J01 下降 31.41%／28.30%，逐仓匹配平均敞口后仍下降 6.61%／5.68%。J04 主压终值分别下降 34.43%／31.14%。C04 快相关相对 L04 慢相关的主成本终值下降约 1.09%。常态仓位折减过于昂贵。

F21 主压终值相对 J01 为 +0.84%／−0.11%，相对 X 的主成本仅 −0.04%。V21 主压相对 J01 为 −0.64%／−1.45%。两者在高压时期有保护，无法同时保住两档成本收益。实际清仓风险也没有同步降低。2025-07-23，J04 比原目标少约 38%，连续授权比例却升到约 97%，实际新增仍约 12.46 万 U。第二天的最大退出浮亏达本金 8.81%，超过 J01 的 7.28%。

## 后续反证　限制每天新增的风险

G04 在 E07 的条件上直接约束放行后的同日组合尾损减去已有风险，一天最多新增相当于核心权益 4% 的估计损失。N04 采用同样限速并用下行同向风险。未成交部分不预先放行，下次按实际库存重算。原 3%、5% 邻档不变。G、N 是首轮结果之后增加的独立试验，不能追认为首轮样本外证据。4% 的上限约束估计损失增量，不等同于买入名义上限。

G04 将 2025-07-23 新增成交降至约 53,432 U，次日待清仓约 54,486 U，最大浮亏 2,836 U，占本金 3.78%。全期最重的多币清仓转到 2024-03-15，约 4.11%。多币清仓最大浮亏的 95 分位为 3.34%。固定的 94 个同步下跌日平均收盘损失由 2.66% 降到 2.59%，最差日由 11.65% 降至 10.05%，最差日内浮亏从 18.38% 降为 16.36%，日内 95 分位仍约 9.14%。

G04 主压年化 319.22%／287.90%，J01 为 317.57%／286.10%。相对 J01 终值 +2.07%／+2.44%，对 X +1.18%／+2.50%，对 Y +0.23%／+1.52%，对 T95 +0.85%／+1.97%。主压最大回撤 22.29%／23.27%，超过 15% 的次数为 12／13 次，J01 为 11／13 次。超过 20% 的次数两者均为 3。不能据此主张普遍降低组合回撤。

无 HYPE 段 G04 相对 J01 终值 +1.77%／+2.11%，有 HYPE 段 +0.30%／+0.33%。后段主压相对同库存原授权实际都只进一步限制了一天。同期虚拟无 HYPE 篮子约 −0.02%／0.00%。原生 2026-07-29 到 12-10 固定规模相对 J01 +0.07%／+0.09%，与 X 相同。不能拿后段有限变化证明机制跨期有效。

## 极端压力与稳健性

冻结首挂估值与核心权益，按成交更新持仓，原冲击按既有七腿顺序为 −40%、−40%、−40%、−40%、+45%、−45%、−15%。计算冲击损失加 1.05 倍历史分档维持保证金占核心权益比例，1.10 倍冲击下看 85% 预警，1.25 倍看 100% 缺口。不是历史真实强平事件或未来强平概率。G04 的主压缺口 4／3 天，J01 为 9／10 天，X 和 Y 为 5／3 天，T95 为 3／3 天。

G04 匹配平均敞口后相对终值 +5.83%／+6.07%，延迟一个决策后 +9.75%／+10.27%。减仓只成交一半时降到 +0.08%／−0.37%。按各自换仓受阻的收益差为 −10.77%／−4.04%。统一按 J01 的受阻日为 +0.78%／+2.60%，统一按 B50 的受阻日为 −5.89%／−2.06%。受阻日的分布会改变结论，两套日历都属历史压力情景。

G04 的 126 期首尾非重叠窗口，主成本胜 7／10 与 9／10，压力成本均 7／10。252 期各胜 3／5。前三正贡献阶段占 95.61%／94.21%。撤销前三阶段后 −4.43%／−3.83%，撤销前三贡献日后 −0.91%／−0.52%。按 126 期连续块重采样，相对终值为正的比例仅约 24%／22%。

最大的反证来自 2021 年 10 月 25 日起的建仓。G04 首日买入约 43,595 U，J01 买入约 125,193 U，次日两者的实际库存差使随后同步下跌的损失不同。将 10 月 25 至 28 日的信号改回 J01 后连续重放，终值差降至 −3.61%／−3.16%。把最初 21 个决策全部交还 J01 后为 −3.55%／−3.19%。反过来只撤销 2025 年 7 月 23 日至 25 日的保护，终值差升到 +3.28%／+3.31%。改善一次退出期间浮亏并不一定改善账户净收益。

八块 PBO 首轮为 62.86%，首轮与既有路径合并后 84.29%，加入限速反证族后 88.57%。历史搜索未全部重建，完整族 PBO、DSR 仍为证据不足。扩展训练的主压相对终值约 +1.25%／+0.15%，最近 504 期滚动训练约 +1.02%／−0.11%，均为包含四条对照的择优路径。没有独立前瞻。

## 五行与下一步

木看成功修复前五期，主成本 G04 约 2.43%。火看上行捕获约 99.62%。土看水下负担，最长时间同为 173 天。金看极端缺口和深回撤，两者未同时改善。水看同步退出浮亏，控制大额新增比统一折减更直接。按 21／63 周期，G04 在扩张期贡献约 +2.70 个相对对数百分点，转弱期 −1.59 个百分点。势能前 504 期没有估计，不能解释开账初期的主要收益，也不作为指令。

下一步优先积累独立的大额首次建仓和真实退出回执，区分开账、空仓重启与正常连续持有。当前证据不支持继续细调相关性窗口或为单币设置特殊阈值。

## 复核记录

预测初版因特征与结果列重名停止，按原口径重建。限速初版误将新增约束套到 T95，未通过基线复现，整批作废。修复版仅对 G、N 生效，所有旧对照均通过逐日复核。失败协议与记录保留。'''
HTML=r'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>WX13 — WX14 · 多币同步风险</title>
<style>
*{box-sizing:border-box}body{margin:auto;background:#f4f6f5;color:#18373a;font:15px/1.65 system-ui,'Microsoft YaHei';font-variant-numeric:tabular-nums}main{max-width:1280px;margin:auto;padding:0 3vw 4rem}header{background:#123a40;color:#fff;padding:30px 3vw;border-bottom:4px solid #c99845}header div{margin:auto;max-width:1200px}h1{font-size:clamp(23px,4vw,35px);line-height:1.4;margin:6px 0}h2{font-size:20px;margin:24px 0 8px}small,.hint{color:#526c70}header small{color:#a9e3da}button,select{background:#fff;border:1px solid #abc9c9;padding:5px;font:inherit;border-radius:6px;color:inherit}label{margin-right:12px;white-space:nowrap}nav{padding:10px 0;position:sticky;top:0;z-index:1;background:#f4f6f5eF;border-bottom:1px solid #d0dcdb}section{overflow-x:auto;border-radius:9px;margin:8px 0;background:white}table{border-collapse:collapse;min-width:100%;white-space:nowrap;text-align:right;font-size:14px}td,th{padding:7px 10px;border-bottom:1px solid #e0eae9}th{background:#e2eae9}td:first-child,th:first-child{text-align:left}tbody tr:hover{background:#fff2d0}tr.sel{background:#d9f3e9;font-weight:650}tr.base{background:#eef2fc;font-weight:600}svg{width:100%;min-width:650px;display:block}svg text{font:13px system-ui;fill:#476266}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(154px,1fr));gap:8px;margin:12px 0}.cards div{background:white;border-radius:9px;padding:12px}.cards strong{display:block;font-size:22px;color:#02695d}article{max-width:950px}details{margin:14px 0;background:#fff;padding:12px;border-radius:8px}summary{cursor:pointer;font-weight:bold}p{margin:8px 0}b{color:#126b61}
</style>
<header><div><small>J01　／　WX13 + WX14　　 2021-10-06 — 2026-12-10</small>
<h1>多币同时下跌时，分散风险还剩多少？</h1>保留 J01。区分同步下跌、同日清仓和假设性冲击。G04、N04 是看到首轮结果后增加的反证实验。</div></header>
<main><nav><label>成本 <select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select></label>
<label>区间 <select id="phase"><option value="all">完整历史</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select></label>
<label>对照 <select id="ctrl"><option>J01</option><option>X50-110</option><option>Y50-110</option><option>T95</option></select></label>
<label>观察 <select id="key"></select></label>
<label>执行 <select id="scenario"><option value="normal">常态</option><option value="delay">延迟一天</option><option value="thin">薄量</option><option value="half">半成交</option><option value="cross5">穿价 5 基点</option><option value="stuck">换仓受阻</option></select></label></nav>
<div class="cards" id="cards"></div><p id="title"></p>
<h2>01　同日清仓与同步下跌</h2>
<p class="hint">以下两表是常态成交。先用同一批 UTC 20 日初 J01 已持有至少两币的同步下跌日，比较加密仓损益。再按各版本自己的多币清仓信号，按同一分钟合并已成交与剩余部分。所有损失以 75,000 U 执行本金计。日内低点和收盘损失不是全账户回撤。</p>
<section id="crisis"></section><section id="exit"></section>
<details open><summary>观察方案中风险最大的多币清仓</summary><section id="worst"></section></details>
<h2>02　危机发生前后</h2>
<section id="rho"></section><p class="hint">相关性取当时篮子两两日收益 Pearson 的平均。21 日窗口，一组事件取首日。右端的后 21 日完全移除了事件当天。极端事件日可能机械抬高相关，不能用于提前交易。</p>
<section id="prediction"></section><p class="hint">日级扩展训练从第 504 期开始，标签截止早于测试起点。比较预测未来 1 天或 5 天出现同步下跌的能力。Brier 越低越好，AUC 越高越好。此处指标仅与阶段关联。</p>
<h2>03　完整组合回放</h2>
<p class="hint">U 是单币尾损相加，J 为同日组合尾损，L 和 C 使用慢、快相关，D 使用下行同向程度。E 和 F 只限新增，V 仅按下行同向增强比例减仓。G 和 N 限制每天新增的联合风险。后缀分别对应预算点数、窗口或尾部天数，详见方法。</p>
<section id="metrics"></section><section id="chart"></section>
<p class="hint">上图为相对所选对照的累计净值，下图为共同收盘回撤，表中最大回撤按含休市日的日历净值。1.10 倍冲击达到 85% 计预警，1.25 倍达到 100% 计资金不足。这是压力测试，不能作为真实强平概率。</p>
<h2>04　五行、周期与势能</h2><section id="five"></section><section id="phaseview"></section>
<p class="hint">木看成功修复前五期，火看上涨捕获，土看水下负担，金看尾损与压力，水看未卖库存。阶段与势能只作归因，使用常态相对 J01 的对数差，不重复相加。</p>
<h2>05　共同受阻与稳健性</h2>
<section id="calendar"></section><p class="hint">同一来源采用完全相同的卖出受阻日，分别以该日历下的 J01 为对照。两组日历均为事后压力测试。</p>
<section id="audit"></section><section id="native"></section><p class="hint">稳健性表固定全历史，以 J01 为对照，126 期和 252 期有 10 个和 5 个窗口。撤销时重新回放持仓，空白为未测或证据不足。原生重叠为 94 期，虚拟无 HYPE 为入篮后同期。</p>
<details open><summary>完整结论与复核说明</summary><article>%%NOTES%%</article></details></main>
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

$('key').innerHTML=data.main.map(k=>'<option>'+k+'</option>').join('');$('key').value='G04';
function render(){
 const k=$('key').value,c=$('cost').value,h=$('phase').value,s=$('scenario').value,sel=x=>x.cost===c&&x.phase===h,focus=x=>x.key===k&&sel(x);
 const v=data.metrics.filter(t=>sel(t)&&t.case===s),a=v.find(t=>t.key===k),b=v.find(t=>t.key===$('ctrl').value),rel=t=>+t.multiple/+b.multiple-1;
 $('cards').innerHTML=[['相对 '+b.key+' 终值',pct(rel(a))],['日历回撤',pct(a.dd)],['首挂前压力峰值',pct(a.init_peak)],['1.10 倍峰值',pct(a.uplift)],['1.25 倍不足',a.fail+' 天'],['收盘重叠',a.overlap+' 天']].map(r=>'<div>'+r[0]+'<strong>'+r[1]+'</strong></div>').join('');
 $('title').innerHTML='<b>'+data.ids[k]+'</b>　按本金 75,000 U 固定执行规模核算。预警取 1.10 倍压力达到 85%，不足取 1.25 倍压力达到 100%。';

 const risk=data.risk.filter(sel),fmt=x=>Number(x).toFixed(4);
 table('crisis','策略 同步日 加密平均损失 日损失P95 最差日 日内最深 日内最深日期',risk.map(t=>[t.key,t.hit,pct(t.mean),pct(t.p95),pct(t.close_max),pct(t.mae),t.worst]));
 table('exit','策略 多币清仓日 最深浮亏P95 最深浮亏 发生日 同步损失占分腿最差之和',risk.map(t=>[t.key,t.clear_n,pct(t.clear_mae95),pct(t.clear_max),t.clear_day,pct(t.clear_sum_ratio)]));
 table('worst','信号日 持仓 退出金额U 最深浮亏U 占本金 发生小时 退出小时 最终盈亏U',data.days.filter(focus).sort((a,b)=>b.adverse-a.adverse).slice(0,8).map(t=>[t.signal,t.assets,num(t.nominal),num(t.adverse),pct(t.account),num(t.at,2),num(t.hours,2),num(t.cash)]));
 let s0='<svg viewBox="0 0 935 220" role="img" aria-label="危机前后21日平均相关系数">',px=i=>104+162*i,py=y=>180-(y-.6)*410,txt=(x,y,t)=>'<text x="'+x+'" y="'+y+'">'+t+'</text>';
 const stages=['ago21','ago5','before','incl','plus5','after'],caption=['前21日','前5日','前1日','当日','后5日','后21日'];
 for(let v of [.6,.7,.8,.9])s0+='<path d="M74 '+py(v)+'H924" stroke="#ccdada"/>'+txt(21,py(v)+4,v.toFixed(2));
 for(let i=0;i<6;i++)s0+=txt(px(i)-25,203,caption[i]);
 for(let r of data.rho.filter(t=>h==='all'||t.phase===h)){
 let color=r.phase==='pre'?'#bc5d23':'#007461',q=stages.map(t=>Number(r[t+'_rho']));s0+='<polyline stroke="'+color+'" fill="none" stroke-width="3" points="'+q.map((n,i)=>px(i)+','+py(n)).join(' ')+'"/>';
 q.forEach((v,i)=>{s0+='<circle cx="'+px(i)+'" cy="'+py(v)+'" fill="'+color+'" r="4"/>'+txt(px(i)-19,py(v)+(r.phase==='post'?-10:20),v.toFixed(3))})
 }
 $('rho').innerHTML=s0+txt(88,25,'橙色　无 HYPE（47 次）　　绿色　有 HYPE（12 次）')+'</svg>';
 table('prediction','时距 模型 样本 正例数 Brier AUC',data.pred.filter(t=>t.phase===h).map(t=>[t.horizon+' 天',{base:'动量、波动及宽度',pearson:'加入普通相关',down:'加入下行同向',both:'两者都加入'}[t.model],t.n,t.hits,fmt(t.brier),fmt(t.auc)]));
 table('metrics','策略 年化 最大回撤 终值差 平均名义 1.10倍峰值 预警天 1.25倍峰值 不足天 新增先成不足天 Calmar',v.map(t=>[t.key,pct(t.cagr),pct(t.dd),pct(rel(t)),pct(t.gross),pct(t.uplift),t.hot,pct(t.breach),t.fail,t.failnew,num(t.calmar,2)]));
 chart(k,c,h,s);
 table('five','策略 木·修复 火·上行 土·水下均方根 最长水下日 超15%次数 超20%次数 金·尾损 水·最大重叠U 年换手 夏普 Sortino',v.map(t=>[t.key,pct(t.wood),pct(t.capture),pct(t.ulcer),t.under_days,t.n15,t.n20,pct(t.es),num(t.max_both),num(t.turn,1),num(t.sharpe,2),num(t.sortino,2)]));
 table('phaseview','常态分组 期数 卖出及时率 累计余量U 对J01对数贡献 高压力期',data.ph.filter(focus).map(t=>[t.state,t.n,pct(t.rate),num(t.gap),pct(t.rel_log),t.high]));
 table('calendar','策略 受阻日来源 相对终值 最大回撤 1.10倍峰值 1.10倍不足天 1.25倍不足天 重叠U',data.match.filter(sel).map(t=>[t.key,t.anchor,pct(t.relative),pct(t.dd),pct(t.uplift),t.exceed,t.fail,num(t.simultaneous)]));
 table('audit','策略 同敞口终值差 延迟一天 撤前三日 撤前三段 前三占比 126首/尾胜数 252首/尾胜数 结论',data.rob.filter(t=>t.cost===c).map(t=>[t.key,pct(t.matched),pct(t.delay),pct(t.days3),pct(t.omit3),pct(t.top3),t['126-head']+' / '+t['126-tail'],t['252-head']+' / '+t['252-tail'],t.verdict]));
 table('native','策略 账本 区间收益 日历回撤 相对终值',data.nt.filter(t=>t.cost===c&&!t.group.startsWith('basket')).map(t=>[t.key,{two:'同期虚拟双币',fixed:'原生固定',compound:'原生复利'}[t.group],pct(t.total),pct(t.dd),pct(t.rel)]))
}
for(let id of ['cost','phase','key','scenario','ctrl'])$(id).onchange=render;render();</script></html>'''
def run():
    evidence={q.name:verified(q)for q in (out,test,native,final,overlap_dir,challenge,paired,market,predict,diagnostic,combined,add.out,add.test,add.native,add.final,add.challenge,pair2.paired,eventdir)}
    check_paths();add.check_paths()
    join=lambda name:data(final,name)+[r for r in data(add.final,name) if r['key']not in refs]
    ds=read_json(du.signal.sleeves/'ledger.json')['main']['dates']
    codes=ids|add.ids
    selected=main+add.center
    series={}
    for root0 in (final,add.final):
        with np.load(root0/'summary.npz')as z:
            assert z['dates'].tolist()==ds
            for r,v in zip(data(root0,'index'),z['nav'],strict=True):
                if r['key']in selected:
                    key=r['cost']+r['key']+r['case']
                    enc=base64.b64encode(v.astype('<f4').tobytes()).decode()
                    assert key not in series or series[key]==enc
                    series[key]=enc
    assert len(series)==168
    def extract(rows,fields):return [{k:r[k] for k in fields.split()}for r in rows]
    rob=join('robust');gates=join('gates')
    assert len(gates)==30 and all(q['status']=='未通过'for q in gates)
    for r in rob:r['verdict']=next(q['status']for q in gates if q['key']==r['key'])
    notes=NOTES+'\n\n## 配置与编号\n\n所有路径以各自协议为准。研究批次如下。\n\n'
    notes+='、'.join(read_json(R/k/'protocol.json')['strategy_id']+'@'+read_json(R/k/'protocol.json')['strategy_version']for k in evidence)
    notes+='\n\n'+'\n\n'.join(k+'　'+v for k,v in codes.items())
    payload=dict(ds=ds,spans={k:[l,r]for k,l,r in spans},keys=list(codes),v=series,ids=codes,main=selected,
        metrics=extract(join('metrics'),'cost key phase case multiple relative dd init_peak uplift fail overlap cagr gross hot breach failnew calmar wood capture ulcer under_days n15 n20 es max_both turn sharpe sortino'),
        risk=data(combined,'risk'),days=extract([q for q in data(combined,'exit_days')if q['kind']=='clear'],'key cost phase signal assets nominal adverse account at hours cash'),
        rho=[q for q in data(market,'summary') if q['basket']=='actual'and float(q['a'])==1],
        pred=[q for q in data(predict,'scores')if q['basket']=='actual'and q['train']=='0'and q['apart']=='0'],
        match=extract(join('calendar'),'cost key phase anchor relative dd uplift exceed fail simultaneous'),
        ph=extract([q for q in join('phase')if q['key']in selected],'cost key phase state n rate gap rel_log high'),
        nt=[q for q in join('baskets')if not q['group'].startswith('basket')],
        rob=extract(rob,'key cost matched delay days3 omit1 omit3 top3 126-head 126-tail 252-head 252-tail verdict'))
    body=''.join('<h3>'+escape(t.lstrip('# '))+'</h3>'if t.startswith('#')else'<p>'+escape(t)+'</p>' for t in notes.split('\n\n'))
    doc=HTML.replace('%%NOTES%%',body).replace('%%PAYLOAD%%',json.dumps(payload,ensure_ascii=False,separators=(',',':'),allow_nan=False))
    atomic_write(final/'report.md',notes.encode())
    state=dict(goal='检验同步损失与动态相关是否能独立改善风险预算',retain=j1,forward=0,orders_enabled=False,scope='首轮历史研究与事后限速反证',observed='同步日有峰值重合。相关性更像当期响应，预测无稳定增益。G04的收益依赖开账首月。',candidates=codes,protocols=list(evidence),rejected='30个配置未通过完整验收',limits='后段多币清仓只有10个起点日，限速触发稀少。没有真实成交队列与独立前瞻。',next='分开研究首次建仓、空仓后重启和正常持有，收集新事件。')
    atomic_write(final/'state.json',canonical(state))
    dest=cat(final);atomic_write(dest/'WX14.html',doc.encode())
    atomic_write(dest/'WX14.binding.json',canonical(dict(sources=evidence,html=digest(dest/'WX14.html'),state=digest(final/'state.json'),report=digest(final/'report.md'),renderer=digest(Path(__file__)))))
    print(dest/'WX14.html',len(doc.encode()))
if __name__=='__main__':run()
