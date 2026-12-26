"""Build WX11/12 Chinese comparison and evidence bindings."""
from .z8_wx12_eval import *
from .z8_wx12_increment import paired
from .z8_wx12_strict import strict
from .z8_wx11_calibration import validation
from .z8_wx11_velocity import measure
from .z8_wx12_native_exits import short
import base64,json
from html import escape
NOTES=r'''# WX11 与 WX12　从减仓信号到卖完，会经历多少损失

## 研究决定

保留正式 J01。历史上，普通减仓比清仓更容易拖延。下行速度对普通减仓预测有些帮助，等待时间对清仓有些帮助，但组合模型没有可靠的独立改善。21 个新增配置均未过完整验收。T95 只列为事后研究观察，K95 是更简单的关键对照。没有独立前瞻，也未改变正式检阅、挂价或委托。

## 先把三种时间分清

长窗按加密每币每批净卖出需求追踪。计时从纽约共同日的信号估值开始，包含到北京时间 08 时首挂的等待。原限价单最长 24 小时，未完成的任务可以跨周末和后续交易日。继续减同一币时先核销旧批，最新目标不再要求卖出的数量记为撤回。时间按墙上时钟计算。模拟使用实际历史分钟成交量、穿价和参与率约束，无法识别真实排队、拒单和人工延迟。

主成本 J01 普通减仓 863 个新增批次，原量全部卖完 808 批，部分撤回 26 批，全部撤回 29 批。严格原量完成者的中位数 5.23 小时，95 分位 40.00 小时，最长 147.03 小时。主报告以此为准。初版按调整后剩余目标卖完计 834 批，95 分位 50.94 小时，保留作口径核对。压力成本 861 批中 803 批严格完成，95 分位 40.10 小时。

从目标首次归零到实际清零，J01 主成本 110 次全部完成，107 次在信号后 24 小时内完成。中位时间 4.15 小时，90 分位 8.13 小时，95 分位 16.11 小时，最长 78.62 小时。压力成本中位 4.20、95 分位 18.28 小时。清仓使用原 345 优先报价。普通减仓和清仓任务类型不同，不能将全部时间差归因于报价。

从首次减仓到该币真正清零，主成本中位 231.73 小时，约 9.66 天，95 分位约 94.47 天。这段时间包含继续持有与重新增加目标的主动决策。不能把整段都算作交易摩擦，也不能将同一库存的三种口径相加。

## 退出期间的风险

从初始名义计价，逐分钟按已成交价格、已收付资金费、手续费和剩余持仓市值更新损益。不同币按同一时点合并，已完成的腿保留已实现现金。初始卖出量以首挂实仓确定，收盘至首挂包含在估值期。单批最大不利变动计入成交前最后估价，按小时曲线和同时点组合用该分钟成交后标记。风险分位包括未完成任务已观察到的路径。损失以正数列示，净结果保留正负号。

主成本普通减仓与清仓的 95 分位不利变动占各批初始名义的比例，1 小时约 1.87% 与 1.78%，4 小时 3.53% 与 2.95%，8 小时 4.89% 与 4.10%，24 小时 7.26% 与 4.30%。整个任务期间分别约 8.62% 与 4.30%。已完成者保留结算结果，不从后续分母剔除。这是不同任务的时间截面，不是同一事件的预测路径。假设每次仅能成交一半时，尾部小于交易步长，整币可能无法清零，未完成样本不虚构完成时间。

J01 的 110 次清仓由 73 个共同日发起。按同日发起的清仓腿合并，期间最大浮亏的 95 分位为 7.5 万本金的 2.95%。无 HYPE 的 51 个日期为 3.38%，有 HYPE 的 22 个日期约 0.89%。后段名义不同，不能据此判断某个币更安全。这里只衡量清仓腿，不等于包含其他持仓对冲的全账户回撤。

最重的一次是 2025-07-24 信号后的 ETH 和 SOL，共约 104,958 U。7 小时 34 分后浮亏约 5,462 U，占本金 7.28%，25.35 小时全部退出，最终净损失 1,279 U。若把两个币各自最差时刻相加就会高估风险。另有 2022-11-07 的 SOL，清仓名义仅约 7,300 U，但首挂前最大不利变动已达该腿 12.27%，全程 21.92%。2026-11-13 的 HYPE 用时 78.62 小时，最大不利变动 17.16%。这些单例用于压力检验，不生成单币门槛。

## 如何事先估计

只用决策前已经结束且发起时间早于七个自然日前的 J01 影子模拟。至少有 20 个不同起点日才启用相应类型的经验分位。普通减仓首批可评分样本始于 2021-11-23，全平始于 2023-08-18。主压各自学习，四币统一。盘后分钟只用于成交回放和事后测量。下行速度取当时已完成的 5 日与 21 日负对数收益平方均值的等权平均再开根，不用未来实际退出时间。

预计时间取近 252 个共同期内、同类且同样有无开盘改单机会的历史任务。耗时上限 72 小时，未完成按上限，先验相当于十个 24 小时观察。K 只用扩展历史损失分位，S 用速度，T 用预计时间的平方根，D 组合两个尺度。先将历史最大不利率除以当时可见尺度，取历史分位，再乘当前尺度。普通减仓与清仓有足够历史的类型取较高预测。数字 85、90、95 表示损失分位，不是仓位比例。两类均未预热时沿用 X 或 Y 原授权。

主成本按同日等权评估。90 分位损失函数相对 K，S 在普通减仓改善 4.21%，但对清仓恶化 4.38%。T 在清仓改善 4.47%，普通减仓恶化 0.53%。D 在普通减仓改善 3.99%，与单独速度相比反而略差。对清仓，D 也弱于 T。两项主要正结果以 63 或 126 个共同日成块复抽后，90% 区间都跨过零。T95 对清仓预测改善约 2.08%，普通减仓恶化 1.65%。时间可以用于安排风险核对，独立预测能力仍有不确定性。

## 风险额度如何分配

沿用 WX09 的跨日旧仓与 WX10 连续授权。按未平库存与将要放行的新增数量计算四币名义乘对应损失率之和，作为预计需要承受的退出损失。定义剩余核心权益为原核心权益减估计损失。要求原严重冲击损失和 1.05 倍分档维持保证金之和不超过剩余核心权益的 85%，求最大允许新增。风险空间不能作为现金再次调拨，也不假设卖单已成交。

K、S、T、D 在订单层用上述预算替换 X 的额外 1.10 倍冲击条件，保留原风险上限。R、Y 分别保留 X、Y 原约束并与 D 取严。P 另按估计损失占核心权益的比例分步折减已有加密目标，每日最多减或回五个目标百分点。全部沿用原共同日决策、原 345 限价与美股开盘余量时段，未增加盘中时点。

2025-07-23 的新增原分档放行约 50%，X 为 60.77%，T95 为 57.23%，D90 为 61.77%。次日清仓时 T95 的估计等待时间约 11.03 小时，预计占用约为当时核心权益的 13.70%。真实回放等待 25.35 小时。T95 需退出的名义约 120,128 U，最深浮亏约 6,252 U，占本金 8.34%，低于 X 和 Y 的 8.85%，高于 J01 的 7.28%。四者在这次承担的每单位名义损失约 5.20%，差异主要来自入场时批准的数量。不能将降低模拟资金缺口次数当作已降低最坏退出损失。

## 组合结果与对照

2021-10-06 至 2026-12-10，1,300 个共同收益，7.5 万 U 固定执行尺度，订单、未成交和库存连续，现金调回执行规模，净收益复合成指数。主压成本 10／30 基点，流量参与率 1%／0.5%，计费和资金费。年化按日历跨度，最大回撤含休市日，Calmar 窗口按共同收盘。V7 长窗为日级代理，第三仓为开盘代理。所有证据均来自已见历史。

主成本 J01、X50-110、Y50-110 的年化分别为 317.57%、318.27%、319.03%，最大回撤 22.31%、22.29%、22.35%。T95 年化约 318.54%，回撤 22.29%，压力成本年化 286.44%，回撤 23.27%。T95 主压相对 J01 终值 +1.21%／+0.46%，相对 X +0.33%／+0.53%，相对 Y −0.61%／−0.44%。超过 15% 与 20% 回撤依然为主成本 11 和 3 次、压力成本 13 和 3 次。未实现深回撤频率改善。

单独速度 S90、时间 T90、联合 D90 主压相对终值分别为 +1.34%／+0.48%、+1.11%／+0.19%、+1.38%／+0.55%。D90 的 1.10 倍压力峰值主成本升至 94.03%，弱于 X 的 91.34%。R90 和 Y90 的净值路径与 X 和 Y 各自重合。P90 的主成本回撤降至 22.17%，超过 15% 和 20% 的回撤降至 9 和 2 次，但主压终值损失 10.15%／10.03%，不保留。

强平压力模拟用历史分档，冻结首挂估值与核心权益，按逐笔数量重算。对 BTC、ETH、SOL、HYPE 以及 V7 三腿的原冲击顺序分别为 −40%、−40%、−40%、−40%、+45%、−45%、−15%。1.10 倍看 85% 预警，1.25 倍看 100% 模拟不足。它们是离散假设压力，不是实际强平或真实概率。T95 主压不足日 3／3，J01 为 9／10，X 为 5／3，Y 为 5／3。T95 剩余的三天全部在 2021-11-09 开始的同一连续风险段，处于首次预测预热之前。K95 不用时间信息也得到 3／3。按 B50 的故障日固定阻断卖出，主成本 J01、X、Y、T95 为 30、9、5、6 天，T95 相对 J01 终值 −4.64%；换用 J01 故障日则相对 +1.54%。

## 分段与原生样本

2025-09-05 收盘前无 HYPE 982 期，此后实际入篮 318 期。T95 在前段主压终值 +1.01%／+0.24%，后段 +0.20%／+0.22%。后段 T95 没有改变过 X 的放行数量，后段收益与 X 相同。同期虚拟无 HYPE 完整重建后，T95 相对 J01 仅 +0.05%／+0.06%。五个第三仓替换篮子全期相对终值均为正，但不能补充独立极端样本。

2026-07-29 至 12-10 共 94 期三仓原生重叠，T95 固定规模主压相对 J01 +0.07%／+0.09%，复利本金 +0.07%／+0.08%，与 X 一致。原生 J01 主成本 V7 的 55 个减仓请求中 47 个在本窗口全部完成，完成时间中位 4.65、95 分位 39.31 小时。第三仓普通减仓 19 笔中 18 笔完成，中位 17.67、95 分位 65.80 小时。清仓仅两笔。第三仓按开盘后五分钟段末确认，缺少连续可用的盘中盯市路径，因此不给出模拟最大浮亏。不同仓的请求完成口径不能拼接为同一退出分布。

## 五行、周期、势能与反证

木看修复前五期，T95 约 2.40%。火看正收益捕获，约 99.97%。土看水下期，最长 173 天未缩短。金看极端不足次数，T95 改善，但真实历史路径上的最坏清仓浮亏扩大。水看成交时间，风险预算控制了进入时的数量，没有提高挂单成交速度。T95 主成本在 21／63 扩张期贡献约 +1.46 个相对对数百分点，转弱期约 −0.34 个百分点。双低势能组约 +0.86 个百分点。势能校准未通过，仍为描述。

T95 与 K95 为事后追加验证的已冻结邻档。T95 相对 K95 的主压终值仅 +0.12%／+0.05%，前三正贡献阶段占全部正贡献。与 X 比较，126 期首尾对齐主压分别只胜 2／10 和 3／10。以 J01 对照，T95 在平均敞口匹配后主压 +2.10%／+1.46%，延迟一天 +1.36%／+1.54%，半成交 +0.94%／−0.55%。撤销前三贡献阶段后 −0.39%／−0.92%，撤销前三日 −0.18%／−0.65%。126 期成块重采样，主压 90% 区间分别约为 −0.60% 至 +3.34%、−1.91% 至 +2.59%。

原先冻结的中心规格与三条对照按双成本较低 Calmar 选择，扩展训练走步主压相对终值 +1.25%／+0.15%，滚动 504 期 +1.11%／约 −0.004%。T95、K95 不在初始选择集内。八块 PBO 局部 77.14%，并入可复核旧路径 82.86%。既有路径有重合，累计历史并不完整，PBO、DSR 只作诊断。没有通过独立前瞻。

首轮预测按调整后任务是否结束处理等待。另将任何部分撤回按 72 小时保守重估，T95 主压相对 J01 为 +1.21%／+0.41%，不足天数仍为 3／3。正式耗时统计不把部分撤回算作原量全部成交。速度模型初版写表时列名重复，改名后按原协议重建，失败记录可追溯。

下一步可补充真实首挂拒单、成交回执、改价后剩余数量及高压力时盘口数据。核心问题是大名义与多币同日退出时的共同损失。现有高压样本不足以区分相近预算参数，应保留强基线与已见负面结果。'''
HTML=r'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>WX11 — WX12 · 风险恶化速度与退出耗时</title>
<style>
*{box-sizing:border-box}body{margin:auto;background:#f4f6f5;color:#18373a;font:15px/1.65 system-ui,'Microsoft YaHei';font-variant-numeric:tabular-nums}main{max-width:1280px;margin:auto;padding:0 3vw 4rem}header{background:#123a40;color:#fff;padding:30px 3vw;border-bottom:4px solid #c99845}header div{margin:auto;max-width:1200px}h1{font-size:clamp(23px,4vw,35px);line-height:1.4;margin:6px 0}h2{font-size:20px;margin:24px 0 8px}small,.hint{color:#526c70}header small{color:#a9e3da}button,select{background:#fff;border:1px solid #abc9c9;padding:5px;font:inherit;border-radius:6px;color:inherit}label{margin-right:12px;white-space:nowrap}nav{padding:10px 0;position:sticky;top:0;z-index:1;background:#f4f6f5eF;border-bottom:1px solid #d0dcdb}section{overflow-x:auto;border-radius:9px;margin:8px 0;background:white}table{border-collapse:collapse;min-width:100%;white-space:nowrap;text-align:right;font-size:14px}td,th{padding:7px 10px;border-bottom:1px solid #e0eae9}th{background:#e2eae9}td:first-child,th:first-child{text-align:left}tbody tr:hover{background:#fff2d0}tr.sel{background:#d9f3e9;font-weight:650}tr.base{background:#eef2fc;font-weight:600}svg{width:100%;min-width:650px;display:block}svg text{font:13px system-ui;fill:#476266}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(154px,1fr));gap:8px;margin:12px 0}.cards div{background:white;border-radius:9px;padding:12px}.cards strong{display:block;font-size:22px;color:#02695d}article{max-width:950px}details{margin:14px 0;background:#fff;padding:12px;border-radius:8px}summary{cursor:pointer;font-weight:bold}p{margin:8px 0}b{color:#126b61}
</style>
<header><div><small>J01　／　WX11 + WX12　　 2021-10-06 — 2026-12-10</small>
<h1>等卖单成交时，还可能亏多少？</h1>保留正式 J01。普通减仓与清仓分开估计。比较四种预留算法，并追溯等待期间的损失。</div></header>
<main><nav><label>成本 <select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select></label>
<label>区间 <select id="phase"><option value="all">完整历史</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select></label>
<label>对照 <select id="ctrl"><option>J01</option><option>X50-110</option><option>Y50-110</option></select></label>
<label>观察 <select id="key"></select></label>
<label>情景 <select id="scenario"><option value="normal">原成交条件</option><option value="delay">延迟一天</option><option value="thin">薄量</option><option value="half">半成交</option><option value="cross5">多穿价 5 基点</option><option value="stuck">自身换仓日卖出受阻</option></select></label></nav>
<div class="cards" id="cards"></div><p id="title"></p>
<h2>01　从减仓到退出</h2>
<p class="hint">以下为 J01 常态，跟随成本与区间。计时从共同收盘开始。时间分位只含完成样本，风险分位按初始名义和所有可观测路径计算。包含主动持有的整段只展示时间，不将其全部损益解释为执行成本。</p>
<section id="exit"></section><section id="speed"></section>
<p class="hint">两条线表示截至各时点的最大不利变动 95 分位。已经完成的样本固定最终结果，不剔除快单。横轴按所列时间点等距排列。此图在成交分钟以成交后市值计算。</p>
<details><summary>同日清仓期间最深的十次浮亏</summary><section id="days"></section></details>
<h2>02　收益与安全</h2>
<p class="hint">K 为历史分位，S 加入速度，T 加入等待时间，D 同时加入两者。R 与 Y 保留各自原硬约束，P 另对存量分步减仓。数字表示预测的损失分位。T95 与 K95 的扩展检验属于事后补测。</p>
<section id="metrics"></section><section id="chart"></section><p class="hint">相对净值按所选时段归零。上图展示共同收盘回撤，比较表按日历回撤。1.10 倍和 1.25 倍均为对既有严重冲击的放大倍数。压力为核心权益的占比，100% 为模拟缺口，无法据此推断真实强平概率。</p>
<h2>03　动态风险预留</h2><section id="aged"></section><p class="hint">预计占用以本期获批的原加密目标为基础，相对核心权益计。它是压力测试中的安全空间，不是额外转给其他仓的现金。放宽、收紧均按同库存下 X 或 Y 原授权额度测算。</p>
<details><summary>逐日核对关键授权及压力事件（常态）</summary><section id="decisions"></section></details>
<section id="overlap"></section><section id="real"></section>
<p class="hint">重叠天数按下一共同收盘计算。下表在首挂至原窗口截止或下一共同收盘之间，以已买与未卖的较小名义逐笔累计。金额乘时间表示持续暴露。预设主规格与对照在常态、半成交及自身换仓受阻时有逐笔时长复核。</p>
<h2>04　五行、周期与势能</h2><section id="five"></section><section id="phaseview"></section>
<p class="hint">木用外部市场成功修复前五期收益，火用正收益捕获，土用水下负担，金用尾损与资金压力，水用重叠。周期与势能下表固定常态。势能前 504 期缺失，上一轮未通过预测校准，保留为归因。</p>
<h2>05　如果所有版本都在相同日期卖不出去</h2>
<section id="calendar"></section><p class="hint">受阻日来源分 J01 与 B50 两套。每组都用自己的 J01 比较。日期依据已见路径事后确定，不能推断未来出现频率。</p>
<h2>06　反证与验证</h2>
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

$('key').innerHTML=data.main.map(k=>'<option>'+k+'</option>').join('');$('key').value='T95';
function render(){
 const k=$('key').value,c=$('cost').value,h=$('phase').value,s=$('scenario').value,sel=x=>x.cost===c&&x.phase===h,focus=x=>x.key===k&&sel(x);
 const v=data.metrics.filter(t=>sel(t)&&t.case===s),a=v.find(t=>t.key===k),b=v.find(t=>t.key===$('ctrl').value),rel=t=>+t.multiple/+b.multiple-1;
 $('cards').innerHTML=[['相对 '+b.key+' 终值',pct(rel(a))],['日历回撤',pct(a.dd)],['首挂前压力峰值',pct(a.init_peak)],['1.10 倍峰值',pct(a.uplift)],['1.25 倍不足',a.fail+' 天'],['收盘重叠',a.overlap+' 天']].map(r=>'<div>'+r[0]+'<strong>'+r[1]+'</strong></div>').join('');
 $('title').innerHTML='<b>'+data.ids[k]+'</b>　按本金 75,000 U 固定执行规模核算。预警取 1.10 倍压力达到 85%，不足取 1.25 倍压力达到 100%。';
 table('metrics','策略 年化 最大回撤 终值差 平均名义 1.10倍峰值 预警天 1.25倍峰值 不足天 新增先成不足天 Calmar',v.map(t=>[t.key,pct(t.cagr),pct(t.dd),pct(rel(t)),pct(t.gross),pct(t.uplift),t.hot,pct(t.breach),t.fail,t.failnew,num(t.calmar,2)]));
 chart(k,c,h,s);
 table('exit','J01任务 数量 完成 撤回 截尾 中位小时 95分位小时 24小时内完成 风险中位 风险95分位',data.exit.filter(sel).filter(x=>x.kind!=='flat_lot').map(t=>[{clear:'清仓至清零',cut_lot:'普通减仓批次',inventory:'首次减仓至清零'}[t.kind],t.count,t.complete,t.revised,t.censored,num(t.p50,2),num(t.p95,2),t.days24,t.kind==='inventory'?'—':pct(t.adverse50),t.kind==='inventory'?'—':pct(t.adverse95)]));
 table('days','信号日 币种 清仓名义U 退出耗时 最深时点 浮亏U 占账户 最终净额U',data.days.filter(sel).sort((a,b)=>b.adverse-a.adverse).slice(0,10).map(t=>[t.signal,t.assets,num(t.nominal),num(t.hours,2)+'h',num(t.at,2)+'h',num(t.adverse),pct(t.account),num(t.cash)]));
 const series=data.speed.filter(sel),arr=k=>series.filter(t=>t.kind===k),hi=Math.max(...series.map(t=>+t.p95)) *1.1,x=i=>75+113*i,y=v=>212-175*v/hi;
 let svg='<svg viewBox="0 0 950 247" role="img" aria-label="不同等待时间的风险分布">',tx=(i,j,t)=>'<text x="'+i+'" y="'+j+'">'+t+'</text>';
 for(let i=0;i<=4;i++){const v=hi*i/4;svg+='<path d="M72 '+y(v)+'H890" stroke="#d9e7e4"/>'+tx(10,y(v)+4,pct(v))}
 for(let [kind,color] of [['cut_lot','#be5d26'],['clear','#007967']]){
 const q=arr(kind);svg+='<polyline stroke="'+color+'" fill="none" stroke-width="2.7" points="'+q.map((t,i)=>x(i)+','+y(t.p95)).join(' ')+'"/>';
 q.forEach((t,i)=>{svg+='<circle r="4" cx="'+x(i)+'" cy="'+y(t.p95)+'" fill="'+color+'"><title>'+t.hour+'h　'+pct(t.p95)+'</title></circle>';if(kind==='clear')svg+=tx(x(i)-10,235,t.hour+'h')})
 }
 $('speed').innerHTML=svg+tx(72,21,'橙色　普通减仓　　绿色　清仓　　单位为初始退出名义的比例')+'</svg>';
 table('aged','策略 平均预计占用 最高预计占用 放宽天 收紧天 少放行U 存量折减天 最大折减',v.map(t=>[t.key,...(data.main.slice(0,3).includes(t.key)?Array(7).fill('—'):[pct(t.mean_loss),pct(t.max_loss),t.days_expand,t.days_tighten,num(t.frozen_buy),t.stock_days,pct(t.stock_max)])]));
 table('decisions','信号日 预计占用 预计小时 原分档 放行 申请买U 成交买U 1.10倍峰值 1.25倍峰值',data.detail.filter(t=>t.key===k&&t.cost===c&&t.day>=data.ds[data.spans[h][0]]&&t.day<data.ds[data.spans[h][1]]).map(t=>[t.day,pct(t.risk),num(t.hours,1),pct(t.ord0),pct(t.ord),num(t.order),num(t.filled),pct(t.peak),pct(t.heavy)]));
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
    evidence={q.name:verified(q)for q in (out,test,native,final,overlap_dir,challenge,paired,addendum,strict,exitroot,estimate,validation,short,measure)}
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
    assert len(gates)==21 and all(q['status']=='未通过'for q in gates)
    for r in rob:r['verdict']=next(q['status']for q in gates if q['key']==r['key'])
    notes=NOTES+'\n\n## 版本清单\n\n'
    notes+='Z8.WX11-exits、Z8.WX11-speed-r2、Z8.WX11-calibration、Z8.WX11-velocity、Z8.WX11-12、Z8.WX12-check、Z8.WX12-baskets、Z8.WX12-calendar、Z8.WX12-overlap、Z8.WX12-neighbors、Z8.WX12-increment、Z8.WX12-native-exits、Z8.WX12-strict、Z8.WX12-eval 均为 @0.1.0。严格撤回敏感性为单独的事后反证，见其协议。\\n\\n'.replace('\\n','\n')
    notes+='\n\n'.join(k+'　'+v for k,v in ids.items())
    payload=dict(ds=ds,spans={k:[l,r]for k,l,r in spans},keys=names,v=series,ids=ids,main=extended,
        metrics=extract(metrics,'cost key phase case multiple relative dd init_peak uplift fail overlap cagr gross hot breach failnew calmar cut_days scheduled unlocked deferred buy_timely reduce_timely simultaneous wood capture ulcer under_days n15 n20 es max_both turn sharpe sortino old_days old_added multi oldest extra_lock increase decrease boost_change mean_loss max_loss days_expand days_tighten frozen_buy stock_days stock_max'),
        exit=[t for t in data(strict,'summary')if t['key']=='J01'],days=[t for t in data(measure,'day')if t['kind']=='clear'],speed=data(measure,'speed'),
        over=extract(data(overlap_dir,'stats'),'cost key phase case count both peak hours usd_hours no_stage no_sale'),
        match=extract(data(final,'calendar'),'cost key phase anchor relative dd uplift exceed fail simultaneous'),
        detail=extract([q for q in data(final,'decision')if q['key']in extended],'day cost key stale lock risk hours ord0 ord order filled peak heavy'),
        ph=extract([q for q in data(final,'phase')if q['key']in extended],'cost key phase state n rate gap rel_log high'),
        nt=[q for q in data(final,'baskets')if not q['group'].startswith('basket')],
        rob=extract(rob,'key cost matched delay days3 omit1 omit3 top3 126-head 126-tail 252-head 252-tail verdict'))
    body=''.join('<h3>'+escape(t.lstrip('# '))+'</h3>'if t.startswith('#')else'<p>'+escape(t)+'</p>' for t in notes.split('\n\n'))
    doc=HTML.replace('%%NOTES%%',body).replace('%%PAYLOAD%%',json.dumps(payload,ensure_ascii=False,separators=(',',':'),allow_nan=False))
    atomic_write(final/'report.md',notes.encode())
    state=dict(goal='用退出耗时与下行速度估计损失并验证预留风险空间',retain=j1,forward=0,orders_enabled=False,scope='已见历史，K95和T95为补测邻档',observed='普通减仓和清仓速度不同，联合预留没有稳定增量。T95对比K95仅有很小改善，实际最大清仓浮亏仍高于J01。',candidates=ids,protocols=list(evidence),rejected='21个新配置均未通过完整量化验收',limits='有HYPE段未触发新增变化。长窗V7和第三仓无原生退出记录。',next='收集未见真实盘口和回执，验证多币同日整体退出损失。')
    atomic_write(final/'state.json',canonical(state))
    dest=cat(final);atomic_write(dest/'WX12.html',doc.encode())
    atomic_write(dest/'WX12.binding.json',canonical(dict(sources=evidence,html=digest(dest/'WX12.html'),state=digest(final/'state.json'),report=digest(final/'report.md'),renderer=digest(Path(__file__)))))
    print(dest/'WX12.html',len(doc.encode()))
if __name__=='__main__':run()
