"""WX21. Chinese, self-contained review with event selectors."""
from .z8_wx21_watch import *
from html import escape
NOTES=r'''# WX21　日线转弱后，风险何时会扩散到组合

## 结论

维持正式 J01。周月趋势仍强时，日线首次转弱的确提供了一个判断后续演化的起点。但预警最容易确认的时候，价格可能已经下跌，仓位也可能已经缩小。现有证据不足以把它升级成减仓、加回或跨仓调拨规则。

首先要分开三件事。能否预判哪个周期先转向，能否提前看见账户还会损失多少，能否及时覆盖造成深度回撤的交易日。前一项的改善无法替代后两项。

## 一　从回撤倒查预警有没有来得及

J01 在 2021-10-06 至 2026-12-10 的 1,300 个共同收益期中，主成本分别有 41、26、10、3 轮回撤触及 5%、10%、15%、20%。压力成本为 39、27、11、3 轮。净值回到前高才算上一轮结束，每轮对同一深度只记首次，四档互相嵌套。原账本不在分界日重置。

主检验需要预热和完整的预警观察窗。无 HYPE 的回撤越线日取 2023-11-08 至 2025-09-05，有 HYPE 取 2025-10-07 至 2026-12-10。日线刚从向上转为向下、已经结束的原生周线和月线仍向上，记一次首报。预测从首报后的下一共同收盘开始，观察 21 期。若在首次越线日前 2 到 22 期已有首报，才计为有效覆盖。越线当天或前一共同日才报列为太晚。无法据此认定全部跌幅都能避开。

即使接受任意一仓的预警，不设分数门槛，双核心合并观察窗也已经覆盖 65.92% 的评价日。主成本 27 次跨过 5% 的回撤覆盖 18 次，15 次跨过 10% 的覆盖 7 次，7 次跨过 15% 的覆盖 6 次。最差 5% 的 38 个单期收益只覆盖 24 个。10% 档有 6 次在峰值日或更早已报、1 次在回撤途中才报、5 次太晚、3 次完全漏掉。15% 档虽然覆盖 6 次，只有 2 次不晚于峰值，4 次已经在跌。压力成本 10% 档覆盖 9/17。这个上限已经计入每个可能有效的首报，实际筛选只会减少覆盖。

另将预热和边界日接回原连续账本，从第 22 期开始全程核对。首 22 期之前有一轮越过 5% 和 10%，没有足够前史，所以只有 25 次 10% 回撤可评估覆盖，双核心命中 10 次。三次跨过 20% 全都早于主检验期。2021-11-26 首次越线，整轮最深 22.00%，加密为主要来源，跌途中才出现覆盖。2022-12-27 首次越线，最深 21.89%，V7 主导，未提前覆盖。2023-04-25 首次越线，最深 20.21%，V7 主导，也是跌途中才覆盖。三轮在穿过 15% 时均无有效提前覆盖。

## 二　最大的风险来源已经变化

以每轮净值高点到首次越线日的三仓累计净对数贡献分解，最负者为主要损失来源。主检验 15 次 10% 回撤中，主要损失仓平均占三仓负贡献绝对值之和的 89.11%，收益为正的仓不放入该分母。这 15 次从峰值到首次跌到 10% 的中位时间只有 4 个共同交易期。

无 HYPE 段的 5 次主损失均来自加密，有 HYPE 段的 10 次中 8 次由 V7 主导，另 2 次由加密主导。有 HYPE 段的 4 次 15% 回撤全部由 V7 主导。压力成本下 10% 档对应为入篮前 6 次加密、1 次 V7，入篮后 2 次加密、8 次 V7。日期划分只是市场分期。资产构成、行情、持仓与成本同时变化，不据此认定是 HYPE 导致。

从五行看，金的作用取决于风险还有多少尚未兑现，水取决于退出是否成交；木、火、土分别体现新增、盈利和保留利润的能力。若一仓处于趋势内部的短暂回落，而另一仓集中承担回撤，全组合同时收缩会牺牲仍在延续的趋势。下一步要先研究主损失仓的方向和风险来源。

## 三　用距离和收线时钟研究势能

延用 WX15 原方向状态。日、周、月分别按 63 日、13 周、6 月对数波动估计反转距离，在极值产生时冻结 2 倍波动边界。起点 t 的日线向下，周月仍向上。测量价格向上还需走多远才能确认日线修复，向下还需走多远才能在周末或月末确认趋势转弱。加密周线在星期日 UTC20 收线，月线按月末 UTC20，美股按纽约实际交易周月末。未完成的周月不能确认反转。仅日线共同收盘观察，不用小时行情。

比较五组方法。用已成熟的同市场预警估计历史频率。中性时钟仅用日历和典型波动宽度。距离比只看当前两边剩余距离。每日确认反证假定周月也能每天确认。联合模型用实际边界和各自收线时刻。后三种中涉及模拟的方法与中性时钟采用相同的 4,096 条对称零漂移高斯路径，按首报当时已知的波动计算，不再用之后的实际波动。分数是统一假设下的风险排序，不能视作校准后的真实概率。路径数不增加真实行情样本。

在 t 后 22 期内，周或月严格早于日线修复转弱计为风险先扩散。同日、先修复、未决分列，同日按风险另作反证。首报与市场收益的对照从次一共同收盘到第 22 期。评价概率误差用 Brier 分数，越小越好。排序 AUC 衡量随机取一个正例和一个负例时，模型把正例排得更高的概率，0.5 表示无区分。在极少正例下很容易大幅波动。

## 四　首报、等待和真实损失

主窗加密 15 次首报中，周月先弱 5 次，日线先修复 9 次，同日 1 次。按起点至少相隔 21 期去重得到 9 次，把所有相交窗口连通合并只有 7 组。联合模型的首报 Brier 为 0.2045，历史频率为 0.2354，中性时钟为 0.2504。相对中性时钟改善 0.0459，成组抽样的 95% 区间为 −0.0308 至 +0.1405，双侧符号翻转 p 为 0.297。撤回贡献最大的三组后改善为 −0.0201。改为 1.5 倍亦未优于中性时钟，2.5 倍只有 4 次。固定三币对照相对更好，仍是同一批历史。

加密首报排序 AUC 从无 HYPE 段的 0.762 降至有 HYPE 段的 0.333，全窗只有 0.560。V7 和第三仓各为 0.853 和 0.777，判断原分仓随后是否亏损则降至 0.391 和 0.230。这里 V7 的外部市场是 SOXX、SMH 的等权对数价格，原组合另有多空和杠杆方向。外部指数转弱不必然造成持仓亏损。

到第 5 期尚未决出的加密样本剩 9 次、5 组。固定这 9 次，首报的排序 AUC 为 0.40，使用第五期新信息后为 0.90。更新的 Brier 改善为 0.1079，双侧符号翻转 p 为 0.0625。这些事件中有 3 次在下一收盘前后就已分出结果。对第六收盘到原第 22 期的市场亏损、加密分仓负贡献，更新得分的 AUC 却都为 0.20。不能倒过来把它用作买点。两档成本结论相同。

以 2024-04-05 首报为例。等到第五期再判断，扩散得分约 74.93%。从首报后的下一收盘到更新后的下一收盘，市场已经跌了 17.25%，余下窗口市场反弹 2.46%，加密对组合的净对数贡献约 +0.70%。这说明判对一次周期转弱，并不能保证等确认后还有可避免的损失。

## 五　把原仓位和流动性放回去

上述 9 次未决事件，J01 加密名义相对固定执行规模平均从 37.22% 降至 26.22%，有 6 次主动净减，2 次第五期已空仓。15 次首报中 5 次有上一窗口的减仓未及时成交。2026-06-02 尚余 0.159 BTC，按申请锚价约 11,379.79 U，按原账本收盘估值约 10,698.59 U。两者是同一仓位的两种计价，不能相加。下一共同收盘时原加密已无名义敞口。所有这些是历史模拟，非真实账户记录。

五种功能沿用 WX18 日级定义。水为近期兑现净退出且最后一期无未完成退出，木为当期净增，火为近五期净对数贡献为正，土为保住近 21 期正峰值至少一半，金为当期计划净收缩。状态允许并存。V7 长窗用名义目标作代理，不能据此估计真实成交或授信。主压成本 10 和 30 基点，固定执行规模 7.5 万 U。三仓对数贡献之和逐日核回连续复合净值，重叠窗口不累加。

加密首报分数判断组合最终是否亏损的 AUC 为 0.82，但 15 次里仅 5 次组合亏损，入篮后仅 1 次。逐组去掉后区间为 0.741 到 0.900。两档相邻方向倍数的 AUC 只有 0.567 和 0.667。按时期整体错开起点的 10,000 次检验中，有 9,810 次同时存在正例和负例，约 8.7% 能达到原值。它是事后发现，多项比较校正后不支持晋级。用分仓贡献相减只是归因，未重做反事实调拨。

## 六　审计和后续

WX21A 到 C 保留历史复核，D 到 F 是观察前轮结果后的追加反证。WX21E 首版把有 HYPE 段第 22 期误当成预热期，导致漏记 2025-10-07 的有效覆盖。修订版已从每个首报向前逐日重建，并与从越线日倒查的结果逐日相等。主成本双核心 5% 档由 17 次修正至 18 次，尾部由 23 次修正至 24 次，10% 和 15% 档不变。原版只留审计，不参与结论。

加密价格在 12 月 10 日后只延伸到 2026-12-24，补接 10 个共同日，无新首报。12 月 24 日按登记等到当日 UTC20，日线向上、周月向下。原 J01 实盘登记仅有锚点，不能用登记目标拼接模拟损益。WX21G 已冻结后续只读记录口径，下一个共同日是 2026-12-28。未安排自动运行，独立前瞻为零。

本轮没有新仓位规则和可交易净值，不会声称年化、回撤或强平改善。策略 PBO、DSR 与等敞口候选验收尚无新对象。下一轮优先拆解 V7 主导的回撤。先看损失来自原方向延续、反向工具、换向还是集中暴露，以及高周期结构被破坏之前，风险已经累积到了哪一步。加密继续观察新的独立预警。'''
HTML=r'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>WX21 · 从回撤倒查周期预警</title><style>
:root{--ink:#192f35;--muted:#516970;--teal:#007a6a;--line:#d7e0df;--paper:#f5f5ef;--amber:#be5e2a}*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.65 system-ui,"Microsoft YaHei";font-variant-numeric:tabular-nums}header{background:#14383c;color:white;padding:2rem max(4vw,calc((100% - 1200px)/2));border-bottom:4px solid #cc994b}header small{color:#ade0d4;letter-spacing:1px}h1{font:600 clamp(25px,4vw,40px)/1.4 system-ui;margin:.45rem 0}main{max-width:1260px;padding:0 24px 36px;margin:auto}h2{font-size:21px;margin:25px 0 8px}h3{margin:13px 0 6px}p{margin:.4rem 0 1rem}.hint,small{color:var(--muted)}nav{position:sticky;top:0;background:#f5f5eff5;z-index:2;padding:10px 0;border-bottom:1px solid var(--line)}label{display:inline-block;white-space:nowrap;margin:3px 13px 3px 0}select,button{background:white;font:inherit;border:1px solid #a3bdb6;border-radius:6px;padding:5px;color:inherit;max-width:100%;cursor:pointer}button{padding-inline:.7rem}button:hover,select:hover{border-color:#047666}.card,section,details{background:white;border-radius:11px;overflow:auto;margin:10px 0}details{padding:12px}summary{cursor:pointer;font-weight:650}.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin:15px 0}.tiles div{background:white;border-radius:9px;padding:11px}.tiles b{display:block;font-size:22px;color:var(--teal)}.two{display:grid;grid-template-columns:1fr 1fr;gap:15px}.two>div{min-width:0}table{border-collapse:collapse;text-align:right;min-width:100%;white-space:nowrap;font-size:14px}td,th{padding:7px 11px;border-bottom:1px solid #e7ecea}th{background:#e3edeb}td:first-child,th:first-child{text-align:left}tr:hover{background:#faf3db}tr.pick{background:#def3ed}b{color:var(--teal)}svg{width:100%;min-width:720px;display:block}svg text{fill:var(--muted);font:14px system-ui}svg .hl{font-weight:650;fill:var(--ink)}article{max-width:970px}.bar{display:flex;min-width:100%;height:13px;border-radius:9px;overflow:hidden;background:#ddd}.bar div{height:100%}.panel{padding:13px}.chips{display:flex;gap:9px;flex-wrap:wrap}.chips b{border-bottom:3px solid;padding:2px 8px}#selected{max-width:min(620px,100%)}.empty{padding:14px;color:var(--muted)}@media(max-width:780px){main{padding:0 12px 20px}.two{display:block}nav{position:relative}}

.flowbits{display:inline-flex;gap:4px;margin-left:6px}.flowbits i{font-weight:640;font-style:normal;padding:0 4px;border-radius:4px;background:#f0f3f4;color:#a5b0b5}.flowbits i.on{color:white}.cursor{display:grid;grid-template-columns:auto minmax(120px,1fr) auto;gap:12px;align-items:center}.cursor input{accent-color:#08796a;width:100%}tr.sel{background:#d9f0e9;font-weight:600}.lead{padding:14px;background:#e2f1eb;border-left:5px solid #007a6a;margin:15px 0}th{background:#e8eeed}.loss{color:#9f4723}.plus{color:#006157}
#chart svg{min-width:650px}section{margin:12px 0}article{line-height:1.85}#evt{max-width:100%}select{font-size:14px}.line{border-bottom:3px solid;display:inline-block;margin-right:18px}
.segment{display:flex;flex-wrap:wrap;gap:7px;padding:12px}.segment span{display:block;border-radius:4px;min-width:15px;height:24px;flex:1}.segment span:nth-child(10n){margin-right:4px}.sm{font-size:13px}.legend{display:flex;flex-wrap:wrap;gap:16px;margin:5px 12px 12px}.legend span:before{content:'●';color:var(--c);font-size:16px;margin-right:6px}header strong{color:#f5cf92}.panel{min-width:0}.bars{min-width:500px}.row{display:grid;align-items:center;grid-template-columns:135px 1fr 90px;gap:12px;margin:10px}.row i{display:block;height:13px;border-radius:3px}.row span{background:#f3f3ee;border-radius:2px}.row b{text-align:right}h2{margin-top:30px}
</style><header><small>J01　/　WX21　　2026.12.26　·　已见历史研究</small><h1>周期转弱，能提前看到组合的大跌吗？</h1><strong>判断先后</strong>　与　<strong>判断剩余损失</strong>　分开检验。保留原 J01。</header>
<main><nav><label>成本 <select id="cost"><option value="main">主成本 10 bp</option><option value="stress">压力 30 bp</option></select></label>
<label>主检验期 <select id="ph"><option value="all">合计</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select></label>
<label>回撤线 <select id="lv"><option>10</option><option>5</option><option>15</option><option>20</option></select> %</label></nav>
<div class="lead">从组合净值高点向后找第一次越线。峰值到越线日亏损最多的仓位是本轮主损失来源。日期在有效预警窗内，只表示存在反应时间。</div>
<div class="tiles" id="tiles"></div>
<h2>01　先问预警是否及时</h2><p class="hint">每个色块代表一轮回撤，按首次越线日排列。双核心有一个发出首报就计入。有效观察日为首报后第 2 至第 22 个共同日。</p>
<section id="strip"></section><section id="table"></section><section id="analysis"></section>
<p class="hint">主检验的越线日为 2023-11-08 至 2025-09-05、2025-10-07 至 2026-12-10。连续账本未在入篮日重置。阶段之间的空档用于积累同一阶段 22 期历史。</p>
<details><summary>全历史的三次 20% 回撤（只随成本变化）</summary><div id="deep"></div></details>
<h2>02　五行流转与主损失来源</h2><section id="damage"></section>
<p class="hint">损失来源按首次越线时确定。五行取越线前一个收盘的状态，水为流动性已兑现、木为净增、火为盈利、土为利润留存、金为计划收缩。V7 使用名义目标代理。各仓贡献按连续账户净对数收益分解。</p>
<h2>03　日线修复和周月转弱，哪一个先来？</h2>
<label>市场 <select id="name"><option value="crypto">加密</option><option value="semi">V7 半导体</option><option value="third">第三仓</option></select></label>
<label>观察日 <select id="lag"><option value="0">首报当天</option><option value="1">一天后仍未决</option><option value="5">五天后仍未决</option></select></label>
<label>确认倍数 <select id="k"><option>2.0</option><option>1.5</option><option>2.5</option></select></label>
<section id="score"></section><section id="metrics"></section>
<p class="hint">AUC 接近 0.5 表示无法区分，缺少正例或负例用横线。Brier 越低越好。先后顺序、市场亏损、分仓亏损三列的目标不同。期限统一为首报后第 22 期。</p>
<h2>04　逐次查看剩余风险</h2>
<div class="cursor"><button id="prev">上一次</button><select id="evt"></select><button id="next">下一次</button></div>
<section id="detail"></section><section id="all"></section>
<p class="hint">上方分数来自模拟路径，不能理解为真实发生概率。原仓位和未平卖出属于同一库存，估值时点不同，不能相加。所有开关只改变展示。无真实交易权限。</p>
<details><summary>阅读全文、反证和复算口径</summary><article>%%NOTES%%</article></details>
<p>价格桥接至 2026-12-24　·　独立前瞻 0　·　模拟账本至 2026-12-10</p></main>
<script>
const D=%%DATA%%,$=s=>document.getElementById(s),v=s=>$(s).value,set=(s,x)=>$(s).innerHTML=x;
const match=(a,f)=>a.filter(r=>Object.keys(f).every(k=>r[k]===f[k])),pct=x=>x==null||x===''?'—':(+x*100).toFixed(2)+'%',n=x=>x==null||x===''?'—':(+x).toFixed(3),fmt=r=>Object.entries(r).map(([k,z])=>'<div>'+k+'<b>'+z+'</b></div>').join('');
const lab={crypto:'加密',semi:'V7',third:'第三仓',either:'任一核心',both:'双核心同窗',any:'任一仓',prior:'峰值前或当日',inside:'回撤中',late:'太晚',miss:'漏掉',repair:'日线修复',spread:'周月先弱',open:'未决',tie:'同日',race:'距离和时钟',clock:'中性时钟',space:'只看距离',daily:'每日确认',score0:'原首报分数'};
const colors={prior:'#00786e',inside:'#83b5a9',late:'#d29540',miss:'#ab4e36'};
const tab=(head,rows)=>rows.length?'<table><thead><tr>'+head.split('|').map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table>':'<p class="empty">此组没有对应事件</p>';
const draw=rs=>tab('高点|首次越线|最深回撤|谷底|恢复|主损失仓|预警|领先期数',rs.map(r=>[r.peak,r.day,pct(r.deep),r.trough,r.recovery||'未恢复',lab[r.driver],lab[r.when],r.lead||'—']));
let arr=[],pos=0;
function detail(i){
 if(!arr.length){set('detail','');return}
 pos=(i+arr.length)%arr.length;$('evt').value=String(pos);const r=arr[pos];
 const lines=[['市场已走过',r.beforeMarket],['市场余下收益',r.ret],['分仓此前贡献',r.earlyLog],['分仓余下贡献',r.leg],['组合余下对数收益',r.portfolio]];
 const w=Math.max(.01,...lines.map(a=>Math.abs(+a[1])));
 set('detail','<div class="panel"><b>'+r.day+'</b>　至 '+r.end+'　·　'+lab[r.label]+'　·　下方两段以观察后的下一收盘为界<div class="bars">'+lines.map(([t,x])=>'<div class="row">'+t+'<span><i style="width:'+Math.abs(50*x/w)+'%;margin-left:'+(x<0?50+50*x/w:50)+'%;background:'+(x<0?'#ae5931':'#00786e')+'"></i></span><b>'+pct(x)+'</b></div>').join('')+'</div></div>'+tab('观察日|首报名义|当下名义|未及时卖出|修复距离|周线余量|月线余量|距周收线|距月收线',[[r.observed,pct(r.oldNotional),pct(r.now),pct(r.due),n(r.repairRoom),n(r.weekRoom),n(r.monthRoom),r.waitW||'窗外',r.waitM||'窗外']])+'<p class="panel hint sm">距离单位为观察时已知的日波动，负值表示已在防线外但尚未收线。名义相对固定执行规模计。收线等待以共同日计。</p>');
}
function render(){
 const cost=v('cost'),phase=v('ph'),level=v('lv'),lag=v('lag'),name=v('name'),k=v('k');
 const rows=match(D.dr,{cost,level}).filter(r=>phase==='all'?['pre','post'].includes(r.phase):r.phase===phase);
 const cov=match(D.cv,{cost,phase,level}),hit=cov.find(r=>r.scope==='either');
 set('tiles',fmt({'越线次数':rows.length,'有效覆盖':hit.hits+' / '+hit.n,'预警窗占评价日':pct(hit.base),'加密主导':rows.filter(r=>r.driver==='crypto').length,'V7 主导':rows.filter(r=>r.driver==='semi').length}));
 set('strip','<div class="segment">'+rows.map(r=>'<span title="'+r.day+' '+lab[r.when]+'" style="background:'+colors[r.when]+'"></span>').join('')+'</div><div class="legend">'+Object.keys(colors).map(x=>'<span style="--c:'+colors[x]+'">'+lab[x]+' '+rows.filter(r=>r.when===x).length+'</span>').join('')+'</div>');
 set('table',draw(rows));set('deep',draw(match(D.dr,{cost,level:'20'})));
 set('analysis',tab('首报范围|日历覆盖|越线覆盖|峰值前或当日|回撤中|太晚|漏掉',cov.map(r=>[lab[r.scope],pct(r.base),pct(r.share),r.prior,r.inside,r.late,r.miss])));
 set('damage',tab('越线日|距峰值期数|前一日回撤|本期收益|加密贡献|V7 贡献|第三仓贡献|主损失仓前一日',rows.map(r=>[r.day,r.duration,...[r.previous,r.lastReturn,r.crypto,r.semi,r.third].map(pct),['Water','Wood','Fire','Earth','Metal'].map((w,i)=>+r['prior'+w]?'水木火土金'[i]:'').join('')||'—'])));
 const filters={name,cost,lag,k};arr=match(D.ev,filters).filter(r=>phase==='all'||r.phase===phase);
 set('score',tab('方法|样本|按时间合并|先扩散数|分数均值|Brier|先后 AUC',match(D.sc,{name,k,phase,lag}).map(r=>[r.model==='prior'?'已成熟历史':lab[r.model],r.n,r.groups,r.positive,pct(r.forecast),n(r.brier),n(r.auc)])));
 set('metrics',tab('同批事件|先后 AUC|市场亏损 AUC|分仓亏损 AUC|组合亏损 AUC|分仓最低值排序一致率',match(D.acc,{...filters,phase}).map(r=>[lab[r.score],n(r.auc),n(r.marketLoss),n(r.accountLoss),n(r.navLoss),pct(r.pathBook)])));
 set('evt',arr.map((r,i)=>'<option value="'+i+'">'+r.day+'　'+lab[r.label]+'</option>').join(''));detail(0);
 set('all',tab('首报日|先后|原首报分数|观察日分数|期内最低市场收益|市场余下收益|分仓余下贡献|组合余下对数收益',arr.map(r=>[r.day,lab[r.label],...[r.score0,r.race,r.marketLow,r.ret,r.leg,r.portfolio].map(pct)])));
}
for(const f of ['ph','cost','lv','name','k','lag'])$(f).onchange=render;
$('evt').onchange=()=>detail(+v('evt'));$('prev').onclick=()=>detail(pos-1);$('next').onclick=()=>detail(pos+1);render()
</script></html>'''
def run():
    seals={v.name:verified(v)for v in [tape21,risk21,book21,audit21,invalid21,coverage21,drivers21,end21]}
    versions=[read_json(R/n/'protocol.json')for n in seals]
    notes=NOTES+'\n\n## 协议与版本\n\n基线 '+j1+'。Z8.WX21E-coverage@1.0.0 仅保留审计。\n\n'+'\n\n'.join(p['strategy_id']+'@'+p['strategy_version']+'　'+ '、'.join(p['variants'])for p in versions)
    raw=dict(dr=data(drivers21,'drivers'),cv=[r for r in data(coverage21,'coverage')if r['k']=='2.0'and r['level']!='tail'],
        sc=[r for r in data(risk21,'scores')if r['apart']=='0'and r['ties']=='0'and r['name']in names21[:3]],
        ev=data(book21,'exposure'),acc=[r for r in data(book21,'accuracy')if r['apart']=='0'and r['score']in ['race','score0']])
    z=dict(np.load(tape21/'clock.npz'))
    for r in raw['dr']:r['priorWood']=int(z[r['cost']+'Roles'][int(r['i'])-1,names21.index(r['driver']),1])
    body=''.join('<h3>'+escape(t.lstrip('# '))+'</h3>'if t.startswith('#')else'<p>'+escape(t)+'</p>'for t in notes.split('\n\n'))
    doc=HTML.replace('%%NOTES%%',body).replace('%%DATA%%',json.dumps(raw,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    state=dict(goal='识别风险从日线到慢周期再到组合损失的先后与覆盖',baseline=j1,forward=0,orders_enabled=False,evidence=seals,
      completed=[p['strategy_id']for p in versions],prior=prev21.final.name,superseded=invalid21.name,
      result='15次10%主窗越线中仅7次在双核心观察窗。后段10次中8次V7为最大损失来源。',negative='首报预测改善区间跨零。等待5期能更好预测先后，却不能识别余下分仓亏损。未达到增加防守资格。',
      limitations='相交窗口独立性不足，已见样本。V7和第三仓有代理成分。不可把分期变化归因于HYPE。组合账本至12月10日。',hypothesis='主损失仓在顶部和反转前的集中方向与多空换向，能否解释大部分首次快速跨档。',candidates=[],
      watch=dict(module='z8_wx21_watch',until='2026-12-24',next='2026-12-28',automatic=False),
      next='WX22优先拆解V7的方向、杠杆、换向和分腿贡献。先解释10%与15%越线，随后才判断是否值得建立新控制。')
    atomic_write(end21/'state.json',canonical(state));atomic_write(end21/'report.md',notes.encode())
    folder=cat(end21);atomic_write(folder/'WX21.html',doc.encode())
    atomic_write(folder/'WX21.binding.json',canonical(dict(sources=seals,html=digest(folder/'WX21.html'),state=digest(end21/'state.json'),report=digest(end21/'report.md'),renderer=digest(Path(__file__)))))
    print(folder/'WX21.html',len(doc.encode()))
if __name__=='__main__':run()
