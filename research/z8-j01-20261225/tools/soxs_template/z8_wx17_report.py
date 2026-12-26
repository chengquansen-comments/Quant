"""Read-only cycle explorer from five immutable measurement batches and the order falsification."""
from .z8_wx17_order import *
from html import escape
NOTES=r'''# WX15—WX17　五行流转、周期与势能

## 研究决定

保留 J01 原规则。五行继续作为相互制约、可以同时发生的五种投资功能。市场周期描述状态和确认滞后。势能需要分别估计上行空间、下行空间以及兑现效率。三者目前都不足以直接调拨资金。未新建交易候选、未改仓位或触发委托。

最有价值的现象是，账户五种活动走完一次后，本轮已兑现收益较高，后段增量反而较弱。这个信号含有既得收益信息，而且后段差异大部分来自 V7。控制时间、改变观察起点、合并检验其他顺序后，不能据此宣告趋势见顶或主动减仓。

## WX15　从可见转折重建周期

继续使用 2021-10-06 至 2026-12-10 的 1,300 个共同收益。加密篮子按当时 BTC、ETH、SOL 等权对数变化，HYPE 在 2025-09-05 收盘后纳入。半导体用 SOXX 和 SMH 的几何均价。合成市场为两条价格序列对数变化各半，独立于 J01 净值。另建同期始终不含 HYPE 的三币市场对照。第三仓仅在组合归因中出现。

日级依据共同收盘时已完成的价格。周、月级依据各自的完整周、月；合成周月要等双方同一周月都完成。每次更新极值时，以当时过去 63 日、13 周或 6 月的对数收益标准差冻结转向幅度，主口径两倍，1.5 与 2.5 倍作尺度敏感性。每次从最低点反弹达到该幅度才确认转强，反向同理。新极值出现前不移动已冻结门槛。三种尺度描述不同节奏，不按收益选择。

一个完整周期自确认转强开始，经历确认转弱，至下一次确认转强。事后峰谷用于量幅，不能回填到当时做决策。跨入篮边界的完整周期只计整体。左端用早期历史预热，尚未走完的右端另存。周月样本少，保留缺数。每轮统计中的中位数分别计算，不相加。

双核心合成的日、周、月级完整周期分别为 63、11、3 轮，中位长度分别为 17、81、210 个共同交易期。对应事后上行波幅中位数 11.03%、34.41%、70.20%。从确认转强到确认转弱，外部市场收益中位数分别为 −3.95%、−4.59%、+12.85%。这是确认滞后的测量，不能反过来当作做空结论。

在 63 个日级周期中，外部市场只有 23 个确认上行段实际收涨。确认低点和确认高点各滞后约三期。1.5 倍与 2.5 倍下分别为 32／87 和 16／40，短周期的确认代价仍然存在。加密篮子与半导体自身的日级周期中位长度均为 18 期，但谷峰涨幅中位数分别为 18.27% 与 9.69%。

反过来，周级 11 段从合成市场确认转弱到下一次确认转强，J01 全部盈利。拆开后，从转弱到该段市场最低点，J01 仅 5 段盈利、5 段亏损、1 段同日起止。低点至再次确认的反弹部分 11 段均盈利。按下次反弹确认结束，会把这一段反弹计进下行区间。不能将 11／11 当成持续下跌中的盈利能力。

## WX16　势能的四个部分

势能存量用前 63／126 期区间上下距离和短长波动压缩来近似。动能用已实现的 5／21／63 期净变化。转化效率用净推进除以绝对路径长度，辅以上下行均方根差异与变化。剩余势能用未来 5／21／63 期最大顺向与逆向空间分别评价。价格代理没有涵盖订单簿、投资者成本与实际资金供给，不能把距过去高点的空间等同于未来上涨潜力。

比较历史均值、趋势与波动、加入周期、加入势能代理、两者联合。前 126 期做特征预热。2023-10-09 即第 504 期起开始按时间外推，每 126 期只用在该折开始前已经走完的标签更新。主看扩展历史，另看最近 504 期。所有市场用相同标准化与固定岭惩罚。预测未来最高价、最低价时起点纳入，结束于入篮后而发起于入篮前的标签剔除。价格与账户完全分离。这仍是已见历史上的时间外推，没有独立前瞻。

合成市场 756 个可检验的 21 期起点中，只有 37 个从最早可用日期起计的不重叠窗口。实际平均上行空间 9.56%，下行空间 6.67%。联合模型估计 7.14% 与 9.35%，双向均方误差之和比趋势基准增加 49.15%，Brier 由 0.2608 上升到 0.3641。两段相对误差分别增加 63.31% 与 9.87%。加密和半导体的联合误差也分别增加 32.86% 和 40.95%。简单历史均值在合成市场反而比趋势基准少约 10.62% 的双向均方误差。

对日级确认修复且能完整评分的 35 个外推起点，联合模型把 22 个归为上涨概率超过一半，实际 10 个上涨；其余 13 个中有 5 个上涨。全期周月都向上的日级修复，较早样本 5／5 收涨，外推部分仅 4／9。样本过少，不能把共振直接当成确认条件。

拆开量级和方向后，过去 63 期波动高于训练中位数的组，未来 21 期总空间在加密为 22.40%，低波动组为 24.98%；半导体则是 16.65% 与 12.91%。合成市场为 16.02% 与 16.43%。126 期成块复抽后，两市场的组间差异区间均跨零。大空间与有利方向需要各自验证。

## WX17　怎样观察五行

本轮将流转定义为可同时发生的账户活动，不把每天强行分为五类。水观察加密市场相对成交量、减仓到账缺口与第三仓回收压力；木观察已成交的净买入；火观察加密对组合最近五期的正贡献；土观察 J01 最近 21 期正峰值对数利润是否保留至少一半；金观察净减仓请求。水不能从现金余额直接推出。火和土包含已兑现的表现，因此在观察期内收益更高并不意外。

为了避免使用没有逐笔数据的仓位冒充成交，水、木、金主要使用加密的市场和委托证据，火取加密净贡献，土使用整本账户。水要求篮子相对名义量中位数至少为一、上次减仓没有估值时未完成余量、第三仓旧库存没有超过当时可承接空间。市场量为日线近似名义量，并不等同于盘口深度。V7 与第三仓另做已实现组合贡献归因。所有口径都是本轮可推翻的研究定义。

十条相生相克关系按既有加密日、周方向和有无持仓分层，比较有无起点活动时后续活动发生率。水看下一收盘，木、火、金看随后五期，土看随后 21 期。水克火用流动性不足，土克水用第三仓净回收需求。各层按两组中较小的样本量加权，未同时覆盖的层不参加。没有一条关系同时满足跨阶段、双成本和两种时间块区间的预设要求。土生金、金生水、金克木的方向在两段双成本一致，但不确定性区间仍跨零。

## 一轮走完，代表下一轮更强吗

主成本在 63 个完整日级周期中，按水、木、火、土、金、再回到水的顺序，能依次推进到各步的周期数为 61、46、41、31、26、26。实际走完 26 个，其中 21 个盈利。其他 37 个中有 24 个盈利。最显眼的中断在水到木和火到土。每一步使用不同的收盘，允许穿插其他活动。8 个周期短于六期，天然无法走完。24 种固定水首尾的排列中有 5 种比标准顺序更常走完；周级与月级因为观察时间长，24 种排列全部走完。这一检验无法支持固定次序的必然性。

走完组周期收益中位数 16.17%，未走完组 2.25%，但中位长度分别是 28.5 期与 11 期。将观察时间固定为日级确认转强后的 21 期，再单独观察随后 21 期。59 个有效起点的 32 次走完组，在观察期内平均收益为 18.15%，未走完组 4.26%。后续平均收益反而为 11.26% 与 23.59%，中位数为 0.37% 与 13.37%。压力成本后续均值为 10.72% 与 22.46%。这些是有重叠的每段收益，不能复合或当作年化。

主成本改为前后 42 期整体不重叠，只剩 21 个起点。走完组与未走完组后续均值为 6.50% 与 22.56%，中位数变为 10.92% 与 13.56%。后段只有 5 个不重叠起点，平均差改为正约 1.51 个百分点。若从固定日期网格起算，原先 12.33 个百分点的差距缩为 1.86 个百分点。

按后续平均对数收益差拆分，主成本合计约 −10.64 个对数百分点，其中加密 −0.80，V7 −8.77，第三仓 −1.07。主差异来自 V7，而五行指标中有四项主要读加密。不能把这个现象直接解释为加密涨势耗尽。剔除对负差影响最大的三次观察后，后续简单收益均值差缩至 −4.91 个百分点。按两段分别循环错位收益，单看这条顺序时，绝对差不小于观察值的频率约 2.43%；同时考虑 24 种排列后为 21.46%。这只是事后安慰剂对照，不构成反向择时理由。

## 真正值得追踪的流转

按合成市场日级完整周期观察，正式 J01 主压均 45／63 轮盈利。主成本有 18 轮两个核心均提供正贡献；22 轮至少一个核心为负但整体盈利，其中 4 轮双核心合计为负，由第三仓补至正。52 对相邻且有明确正贡献领先仓的周期中，30 对更换了领先仓。这说明分仓接续值得记录，不能据此宣称有可提前交易的轮动顺序。

以每日子仓净收益乘组合对数收益与简单收益之比，使三仓贡献精确加回净值。无 HYPE 44 个完整日级周期，加密、V7、第三仓对数贡献份额约 61.92%、30.74%、7.34%；有 HYPE 18 轮约 18.82%、79.29%、1.88%。另 1 个跨界周期只计整体。去掉各段盈利最大的一个周期，前段加密仍占 53.39%，后段 V7 仍占 71.11%。这反映两个时段的贡献结构，不是配置权重，也不是 HYPE 导致变化的因果证据。

2025-01-21 至 04-28 的完整周级周期，外部合成市场下跌 27.75%，J01 增长 14.84%，第三仓贡献最高。2026-04-13 至 06-22 则由 V7 主导。反例是 2024-05-28 至 09-30，第三仓虽正贡献，仍未覆盖两核心损失，账户下跌 3.54%。每个周期都能在交互图中核对。

## 边界和后续

J01 为 Z8.J01-vote-style25@0.1.0。复用已冻结的 7.5 万 U 固定执行规模与复合指数，主压为 10／30 基点、加密模拟容量 1%／0.5%。长窗 V7 用日级代理，第三仓按历史开盘代理。账户每期保留库存与成本，净收益复合。未加入新交易决策、仓位、报价或候选，故没有新策略 PBO、DSR 或晋升结论。WX17 首次汇总出现峰值日期与组合盈利峰值字段重名，已拆分重建，失败记录保留。

下一轮最有价值的问题是，在价格和账户已经实现相近涨幅时，一个核心的资金回收能力与另一个核心的趋势是否仍有独立延续价值。先在两仓分别构造可见的水、木、火、土、金，再用与转折无关的时间起点和新数据复核，继续把功能评价和交易权限分开。'''
HTML=r'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>WX15—17 · 五行流转，周期与势能</title><style>
:root{--ink:#192f35;--muted:#516970;--teal:#007a6a;--line:#d7e0df;--paper:#f5f5ef;--amber:#be5e2a}*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.65 system-ui,"Microsoft YaHei";font-variant-numeric:tabular-nums}header{background:#14383c;color:white;padding:2rem max(4vw,calc((100% - 1200px)/2));border-bottom:4px solid #cc994b}header small{color:#ade0d4;letter-spacing:1px}h1{font:600 clamp(25px,4vw,40px)/1.4 system-ui;margin:.45rem 0}main{max-width:1260px;padding:0 24px 36px;margin:auto}h2{font-size:21px;margin:25px 0 8px}h3{margin:13px 0 6px}p{margin:.4rem 0 1rem}.hint,small{color:var(--muted)}nav{position:sticky;top:0;background:#f5f5eff5;z-index:2;padding:10px 0;border-bottom:1px solid var(--line)}label{display:inline-block;white-space:nowrap;margin:3px 13px 3px 0}select,button{background:white;font:inherit;border:1px solid #a3bdb6;border-radius:6px;padding:5px;color:inherit;max-width:100%;cursor:pointer}button{padding-inline:.7rem}button:hover,select:hover{border-color:#047666}.card,section,details{background:white;border-radius:11px;overflow:auto;margin:10px 0}details{padding:12px}summary{cursor:pointer;font-weight:650}.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin:15px 0}.tiles div{background:white;border-radius:9px;padding:11px}.tiles b{display:block;font-size:22px;color:var(--teal)}.two{display:grid;grid-template-columns:1fr 1fr;gap:15px}.two>div{min-width:0}table{border-collapse:collapse;text-align:right;min-width:100%;white-space:nowrap;font-size:14px}td,th{padding:7px 11px;border-bottom:1px solid #e7ecea}th{background:#e3edeb}td:first-child,th:first-child{text-align:left}tr:hover{background:#faf3db}tr.pick{background:#def3ed}b{color:var(--teal)}svg{width:100%;min-width:720px;display:block}svg text{fill:var(--muted);font:14px system-ui}svg .hl{font-weight:650;fill:var(--ink)}article{max-width:970px}.bar{display:flex;min-width:100%;height:13px;border-radius:9px;overflow:hidden;background:#ddd}.bar div{height:100%}.panel{padding:13px}.chips{display:flex;gap:9px;flex-wrap:wrap}.chips b{border-bottom:3px solid;padding:2px 8px}#selected{max-width:min(620px,100%)}.empty{padding:14px;color:var(--muted)}@media(max-width:780px){main{padding:0 12px 20px}.two{display:block}nav{position:relative}}
</style>
<header><small>QUANT　/　J01　/　WX15 — WX17　　2021.10.06 — 2026.12.10</small><h1>五行流转，周期与势能</h1>一次修复能走多远？当一轮流转已经完成，下一段收益来自哪里？</header>
<main><nav>
<label>市场 <select id="market"><option value="mix">双核心合成</option><option value="crypto">加密篮子</option><option value="semi">半导体</option></select></label>
<label>级别 <select id="freq"><option value="D">日</option><option value="W">周</option><option value="M">月</option></select></label>
<label>区间 <select id="phase"><option value="all">全部</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select></label>
<label>成本 <select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select></label></nav>
<h2>01　事后峰谷与当时可见的周期</h2><div id="cards" class="tiles"></div>
<section id="path"></section>
<div class="hint">市场和 J01 按区间起点归一，分图对数尺度。底色为确认后的方向。圈点是当时已经可以识别的转折，末端未走完部分不计为完整周期。</div>
<p><button id="prev">上一轮</button> <select id="selected"></select> <button id="next">下一轮</button></p>
<section id="single"></section><div id="mini" class="tiles"></div>
<p class="hint">局部图按确认转强、转弱、再次转强切分。下方五条色带为 J01 各项活动，可在同一天并存。表中事后波幅只作测量。选择不同市场仅改变划分方式，不改变 J01 持仓。</p>
<details><summary>列出本组全部周期</summary><section id="history"></section></details>
<h2>02　双向势能与修复的后续路径</h2>
<label>检验跨度 <select id="h"><option value="5">5 期</option><option selected value="21">21 期</option><option value="63">63 期</option></select></label>
<label>训练方式 <select id="train"><option value="0">历史扩展</option><option value="504">滚动 504 期</option></select></label>
<label>取样 <select id="apart"><option value="0">全部起点</option><option value="1">不重叠起点</option></select></label>
<section id="models"></section><section id="repair"></section>
<p class="hint">固定日级起点，随市场、区间和本节筛选。先用已完成的历史估计未来最大上行、下行与期末方向。误差改善相对趋势和波动基准，负值表示更差。Brier 越小越好，AUC 越大越好。修复表只用确认转强的时点，成功表示期末高于起点。</p>
<h2>03　五行是一条固定次序吗？</h2><div class="chips" id="legend"></div>
<section id="sequence" class="panel"></section><section id="adj"></section>
<p class="hint">流转检验用双核心合成周期，随日周月、成本和阶段变化。各活动在不同收盘依次出现才计完成，允许中间穿插其他活动。比较固定水开头和结尾的 24 种排列。长周期更易完成各种排列。</p>
<div class="two"><div><h3>固定观察 21 期，随后再看 21 期</h3><section id="forward"></section></div><div><h3>对照时间与顺序</h3><section id="counter"></section></div></div>
<p class="hint">双核心日级转强后计时，前后不共用收益。不同起点可能重叠，第二行从最早事件开始、每 42 期最多取一次。循环平移检验以已见收益为参考，频率来自 3,000 次时序错位，不能解释为前瞻成功率。</p>
<h2>04　相生与相克</h2><section id="edges"></section>
<p class="hint">按同一加密日级、周级方向及有无持仓分层。橙色和绿色表示出现率差的正负，不是策略收益。水克火用流动性不足作起点，土克水用第三仓有净回收需求作起点。区间按 126 期整块重抽。每个关系的真实作用、相反证据与局限见文末。</p>
<h2>05　收益由谁接续</h2><section id="attr"></section><section id="pairs"></section>
<p class="hint">固定双核心合成周期。各仓对数贡献逐日相加，除以净对数收益得到份额；若某仓负贡献，正贡献份额可以超过 100%。移除最大周期只作事后归因。方向对照表按当时已确认的方向分组，不使用未来峰谷。</p>
<details open><summary>研究判断、证据与局限</summary><article>%%NOTES%%</article></details>
</main>
<script>const D=%%DATA%%;
const $=id=>document.getElementById(id),has=x=>x!==undefined&&x!==null&&x!=='',n=(x,d=2)=>has(x)?(+x).toFixed(d):'—',p=x=>has(x)?n(100*x)+'%':'—',str=x=>has(x)?x:'—',colors=['#2481af','#23885b','#d45a35','#ad8225','#636a91'],role=['水 · 流动','木 · 参与','火 · 增值','土 · 保留','金 · 收缩'];
const t=(x,y,a,cls='')=>'<text class="'+cls+'" x="'+x+'" y="'+y+'">'+a+'</text>',line=(v,f,g,c)=>'<polyline points="'+v.map((a,i)=>f(i).toFixed(2)+','+g(a).toFixed(2)).join(' ')+'" stroke="'+c+'" stroke-width="2" fill="none"/>',box=(x,y,w,h,c)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'"/>',empty='<div class="empty">本组没有完整样本，保留缺数。</div>';
function table(id,head,rows){$(id).innerHTML=rows.length?'<table><thead><tr>'+head.split(' ').map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+rows.map(a=>'<tr class="'+(a[0]==='水木火土金水'?'pick':'')+'">'+a.map(u=>'<td>'+str(u)+'</td>').join('')+'</tr>').join('')+'</tbody></table>':empty}
function card(id,items){$(id).innerHTML=items.map(([a,b])=>'<div><small>'+a+'</small><b>'+b+'</b></div>').join('')}
function graph(id,l,h,close,nav,dir,marks,detail=false){
 let s='<svg viewBox="0 0 1070 '+(detail?418:275)+'" role="img" aria-label="周期方向、市场与组合净值">',x=i=>115+920*i/Math.max(1,h-l);
 const m=close.slice(l,h+1).map(v=>v-close[l]),b=nav.slice(l,h+1).map(v=>v-nav[l]);
 for(let i=l;i<h;){let j=i+1;while(j<h&&dir[j]===dir[i])j++;s+=box(x(i-l),24,x(j-l)-x(i-l),207,dir[i]>0?'#e3f2ed':dir[i]<0?'#faede3':'#edf0f0');i=j}
 function draw(v,y,label,c){let lo=Math.min(...v),hi=Math.max(...v),Y=a=>y+76*(hi-a)/Math.max(1e-9,hi-lo);
 s+=t(9,y+18,label,'hl')+t(9,y+40,'最高 '+n(Math.exp(hi))+'×')+t(9,y+62,'最低 '+n(Math.exp(lo))+'×')+line(v,x,Y,c);
 if(label==='市场')for(let i=l+1;i<=h;i++)if(dir[i]!==dir[i-1])s+='<circle r="3.5" cx="'+x(i-l)+'" cy="'+Y(v[i-l])+'" fill="'+(dir[i]>0?'#08735d':'#c15d27')+'"><title>'+D.ds[i]+'</title></circle>'}
 draw(m,37,'市场','#137768');draw(b,139,'J01','#374f78');s+=t(115,17,'绿色　确认上行　　浅橙　确认下行　　当期收盘可见')+t(115,253,D.ds[l])+t(941,253,D.ds[h]);
 if(detail){let mid=dir.findIndex((d,i)=>i>l&&i<h&&d<0);if(mid>=0)s+=t(Math.max(250,Math.min(790,x(mid-l)-35)),253,D.ds[mid]+' 转弱');
 for(let a=0;a<5;a++){s+=t(9,285+a*26,role[a]);for(let i=l;i<h;i++)s+=box(x(i-l),271+a*26,Math.max(1,x(i-l+1)-x(i-l)-.6),18,marks[i][a]?colors[a]:'#edf0f0')}
 s+=t(115,411,'色带从每个观测收盘延展到下一次收盘，留白表示该项当日不活跃。')}
 $(id).innerHTML=s+'</svg>'
}
let pool=[];
function selection(){
 let c=$('cost').value,m=$('market').value,f=$('freq').value,z=pool[+$('selected').value||0];
 if(!z){$('single').innerHTML=empty;$('mini').innerHTML='';return}
 graph('single',+z.l,+z.s,D.market[m],D.nav[c],D.clock[m+f],D.flags[c],true);
 card('mini',[['确认上行段 · J01',p(z.book_up)],['确认下行段 · J01',p(z.book_down)],['整轮 J01',p(z.book_return)],['日历最大回撤',p(z.book_dd)],['加密对数贡献',n(z.crypto,3)],['V7 对数贡献',n(z.semi,3)],['第三仓对数贡献',n(z.third,3)]])
}
function render(){
 const c=$('cost').value,m=$('market').value,f=$('freq').value,h=$('phase').value,H=$('h').value,l=$('train').value,a=$('apart').value;
 const same=r=>r.cost===c&&r.phase===h,sc=r=>same(r)&&r.freq===f,full=r=>r.cost===c&&r.freq===f&&r.market===m&&(h==='all'||h===r.phase);
 const sel=r=>r.market===m&&r.phase===h&&r.h===H&&r.train===l&&r.apart===a;
 const x=D.summary.find(r=>r.market===m&&r.freq===f&&r.phase===h),s=D.spans[h];
 pool=D.book.filter(full);let win=pool.filter(r=>+r.book_return>0).length;
 card('cards',[['完整周期',x.n+' 轮'],['典型长度',has(x.length)?n(x.length,1)+' 期':'—'],['事后谷至峰',p(x.actual_up)],['确认上行段',p(x.confirmed_up)],['确认下行段',p(x.confirmed_down)],['J01 盈利轮数',pool.length?win+' / '+pool.length:'—']]);
 graph('path',s[0],s[1],D.market[m],D.nav[c],D.clock[m+f],D.flags[c]);
 $('selected').innerHTML=pool.map((q,i)=>'<option value="'+i+'">'+q.start+'　→　'+q.end+'　J01 '+p(q.book_return)+'</option>').join('');$('selected').value=pool.length?String(pool.length-1):'';selection();
 table('history','转强 转弱 再转强 共同期数 事后涨幅 事后跌幅 市场整轮 J01整轮 回撤',pool.map(q=>[q.start,q.top,q.end,q.length,p(q.actual_up),p(q.actual_down),p(q.ret),p(q.book_return),p(q.book_dd)]));
 const mdl={mean:'历史均值',trend:'趋势与波动',cycle:'加入周期',potential:'加入势能',full:'周期与势能联合'};
 table('models','外推模型 起点 上行估计 实际上行 下行估计 实际下行 双向误差改善 Brier AUC',D.scores.filter(q=>sel(q)&&q.scope==='every').map(q=>[mdl[q.model],q.n,p(q.up_est),p(q.up_obs),p(q.down_est),p(q.down_obs),p(q.combined),n(q.brier,4),n(q.auc,3)]));
 table('repair','修复事件 模型 起点 上涨次数 实际上涨率 方向概率估计 期末均值 Brier',D.scores.filter(q=>sel(q)&&q.scope==='repair').map(q=>['转强后 '+H+' 期',mdl[q.model],q.n,q.nup,p(q.positive),p(q.prob_est),p(q.actual),n(q.brier,4)]));
 const g=D.seq.filter(sc).sort((a,b)=>b.complete-a.complete),v=g.find(q=>q.seq==='水木火土金水');
 $('sequence').innerHTML=!v?empty:'<b>按顺序推进的周期数</b>　起点 '+v.n+' 轮，至少有六个收盘的 '+v.can_fit+' 轮'+[1,2,3,4,5,6].map((j,i)=>'<div style="display:flex;align-items:center;gap:12px;margin:5px 0"><span style="width:90px">'+role[i%5]+'</span><i style="display:block;height:13px;background:'+colors[i%5]+';width:'+72*v['at'+j]/v.n+'%"></i><b>'+v['at'+j]+'</b></div>').join('');
 table('adj','顺序 完成数 完成率 平均通过步数',g.filter((q,i)=>i<4||q.seq==='水木火土金水').map(q=>[q.seq,q.complete,p(q.complete/q.n),n(q.mean)]))
 table('forward','观察 起点 走完 未走完 后续均值差',D.after.filter(same).map(q=>[q.apart==='0'?'全样本':'不重叠',q.n,p(q.after_a),p(q.after_b),p(q.diff)]));
 table('counter','随后 组间对数差 排名 单项频率 24项频率',D.rot.filter(same).map(q=>[q.h+' 期',p(q.delta),q.rank+' / 24',p(q.one),p(q.family)]))
 table('edges','关系 暴露天数 同层匹配量 有该活动 无该活动 后续差值 跨块区间',D.edges.filter(same).map(t=>[t.edge[0]+(t.expected==='1'?'生':'克')+t.edge[1],t.exposed,t.common,p(t.with_rate),p(t.without_rate),'<b style="color:'+(+t.lift>0?'#007669':'#a54c27')+'">'+p(t.lift)+'</b>',p(t.lo)+' 至 '+p(t.hi)]));
 table('attr','样本 周期 加密贡献份额 V7贡献份额 第三仓份额',D.attr.filter(sc).map(t=>[+t.removed?'去最大 '+t.removed+' 轮':'完整周期',t.n,p(t.crypto_share),p(t.semi_share),p(t.third_share)]));
 let arr=q=>+q>0?'上行':'下行';
 table('pairs','加密 / 半导体 共同期 加密对数贡献 V7对数贡献 第三仓对数贡献 平均总名义 峰值压力',D.regimes.filter(sc).map(t=>[arr(t.crypto_dir)+' / '+arr(t.semi_dir),t.n,n(t.crypto,3),n(t.semi,3),n(t.third,3),p(t.gross),p(t.risk)]))
}
$('legend').innerHTML=role.map((v,i)=>'<b style="border-color:'+colors[i]+';color:'+colors[i]+'">'+v+'</b>').join('');
for(let n of ['market','phase','freq','cost','h','train','apart'])$(n).onchange=render;
$('selected').onchange=selection;
for(let n of ['prev','next'])$(n).onclick=()=>{if(!pool.length)return;$('selected').value=String((+$('selected').value+(n==='prev'?-1:1)+pool.length)%pool.length);selection()};
render();</script></html>'''
def run():
    groups=(cycle,power,broad,flowdir,evidence,checks)
    seals={w.name:verified(w)for w in groups}
    Z=dict(np.load(cycle/'states.npz'));ds=Z['ds'].tolist()
    central=lambda rows:[q for q in rows if q['k']=='2.0'and q['market']!='three']
    extract=lambda rows,fields:[{n:q[n]for n in fields.split()}for q in rows]
    nav={};flags={};daily=data(flowdir,'daily')
    for c in cost:
        a,v=account(c)
        nav[c]=np.log(a['nav']).tolist()
        flags[c]=[[0]*5]+[[int(q[n])for n in ('water','wood','fire','earth','metal')]for q in daily if q['cost']==c]
        assert len(flags[c])==len(ds)
    conf={(r['edge'],r['cost'],r['phase']):r for r in data(flowdir,'confidence')if r['block']=='126'}
    link=[r|conf[r['edge'],r['cost'],r['phase']]for r in data(flowdir,'relationships')]
    payload=dict(ds=ds,nav=nav,flags=flags,spans={t:[l,h]for t,l,h in spans},market={m:Z[m+'D'].tolist()for m in targets[:3]},
        clock={m+t:Z[m+t+'2.0'][:,0].astype(int).tolist()for m,t in product(targets[:3],periods)},
        summary=central(data(cycle,'summary')),
        book=extract(central(data(flowdir,'cycle_book')),'market freq cost phase start top end length l r s actual_up actual_down ret book_up book_down book_return book_dd crypto semi third'),
        scores=extract(central(data(power,'metrics')),'market phase train apart h model scope n nup up_est up_obs down_est down_obs combined brier auc positive prob_est actual'),
        seq=data(flowdir,'sequences'),after=[q for q in data(evidence,'follow')if q['seq']=='水木火土金水'and q['k']=='2.0' and q['h']=='21'],
        rot=data(checks,'rotation'),edges=link,attr=data(evidence,'contributions'),regimes=data(flowdir,'regimes'))
    notes=NOTES+'\n\n## 研究编号\n\n'+'、'.join(read_json(w/'protocol.json')['strategy_id']+'@'+read_json(w/'protocol.json')['strategy_version'] for w in groups)+'。各市场、尺度、模型和关系的版本及协议分目录保存。'
    body=''.join('<h3>'+escape(t.lstrip('# '))+'</h3>' if t.startswith('#')else'<p>'+escape(t)+'</p>' for t in notes.split('\n\n'))
    doc=HTML.replace('%%NOTES%%',body).replace('%%DATA%%',json.dumps(payload,ensure_ascii=False,separators=(',',':'),allow_nan=False))
    atomic_write(checks/'report.md',notes.encode())
    state=dict(goal='研究周期、双向势能和五行关系，保持正式账户规则',baseline=j1,orders_enabled=False,forward=0,
        proof=seals,confirmed='周期确认滞后，组合贡献来源分阶段不同。',open='同等价格与盈利条件下，跨核心接续是否提前可见。',rejected='五行顺序不唯一，联合空间估计误差未改善。后续收益放缓未过多重比较。',
        candidates=[],limits='月级样本少，已见历史，五行活动偏加密，V7代理。',next='独立检验两核心各自的五行和周期，以新行情检验跨仓接续。')
    atomic_write(checks/'state.json',canonical(state))
    dest=cat(checks);atomic_write(dest/'WX15.html',doc.encode())
    atomic_write(dest/'WX15.binding.json',canonical(dict(sources=seals,html=digest(dest/'WX15.html'),state=digest(checks/'state.json'),report=digest(checks/'report.md'),renderer=digest(Path(__file__)))))
    print(dest/'WX15.html',len(doc.encode()))
if __name__=='__main__':run()
