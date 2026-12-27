"""WX35. Decision guidance cards and offline Chinese validation report."""
from .z8_wx35_challenge import *
from html import escape
guide=r'''# 五行评价标准 v0.1　研究诊断与决策验证

**适用范围**　以正式 J01 为基线，评价候选、确定下一轮实验、决定是否停止一条研究方向。本版通过了指标与账本复算，尚未证明能在未来选择更好的策略。不得据此调拨、下单或晋级。

## 一　每次评价必须回答什么

1. 先写明要解决的具体损失、主要职责、比较机制和可能牺牲的另一项能力。先定标准再看结果。没有明确任务就不排冠军。
2. 每个维度同时给出相对基线的变化、样本覆盖、代价及一个可推翻解释的对照。相对差小到无法覆盖新增费用，或无法区分随机波动时，只记观察。
3. 每条意见要写清楚发生阶段、应当保留的能力、拟改变的唯一环节、用什么对照，以及什么结果会推翻建议。没有对照或数据时输出待核和所缺证据。
4. 给出明确处置。可以保留研究假设、安排单项复验、退回当前修改，或维持基线。通过诊断不能直接换策略。

## 二　五个问题和对应动作

### 水　真正能收回多少流动性

主指标按相同决策日、相同任务类型，取候选与 J01 请求名义的较小值作为共同权重，比较加密减仓及清仓在下一共同收盘前的名义成交率。另核清仓、零目标旧仓、回收时长、第三仓预留与可用现金。缺少同类请求不能当满分。现有历史只配对到任务类别，不能从中声称同币同单的盘口改善。

若成交率升而未平库存也升，先把少发订单、改价和实际退出分开。下一项实验固定目标、币种、订单和时钟，只改变执行方式。未平卖单不得提前当成现金。强平、现金义务或退出能力越界时停止新增风险实验，先解决约束。

### 木　修复初期是否能重新参与

按外部双核心指数处于修复状态的所有日期，衡量下一共同期相对净对数贡献。另看独立修复起点后 5 期和 21 期，失败修复也要保留。禁止只选最后上涨的反弹做入场依据。

若金改善而木退步，先冻结减仓规则，只改变回补时机或首步。若木增加却在失败修复中损失更多，单独测首次试仓与二次确认。修复损失缩小但最大回撤、尾损或压力扩大，退回本次修改。

### 火　扩张期能否让盈利延续

在双核心扩张状态下，比较随后一期的净对数贡献，并核对整段累计增量、上涨捕获、敞口、换手与集中度。

若火退步而土、金改善，先分开比较只在扩张期放松限制、均匀放松同等预期力度及原规则。只调一个环节。若火改善集中于单一时期、主要来自额外敞口或伴随更高压力，不能据此增加配额。

### 土　赚到的收益能否留下

主指标为按日历计算的水下回撤均方根下降量。辅指标为连续未收复天数、深跌天数，以及不重叠 21 期窗口中期末正利润之和除以窗内正峰值利润之和。后者从各窗口起点归零，扣除损失超过窗口利润的影响后只量留存，超额损失交由金评价。无正峰值时不评分。

若土改善但盈利留存不升，优先检查是否只是少承担了风险。用分仓等名义和同预留对照，再比较保护期之外的增长代价。若只有减仓本身有效，优先比较简单恒定降仓，暂停复杂的利润锁定设计。

### 金　风险扩大时能少亏多少

主指标为各自最差 5% 共同期平均损失之差，另核相同 J01 极端日期、最差 10%、最大回撤、超过 10%／15%／20% 的独立回撤次数、尾部压力和退出时点。每轮收复前高才结束，各档嵌套，不相加。

若金改善，先问同一敞口下是否仍改善，再看初三期反弹与全部恢复代价。只有频率跨过某条线而深度、持续时间和相邻阈值都没改善，只能记为口径敏感。多数损失在决策前已发生时，应回查此前风险扩张和持仓集中。

## 三　周期、势能和相生相克

周期决定在哪些日期比较。外部尺为加密与 SOXX、SMH 合成市场的等权对数指数。价格高于快线且快线仍未超过慢线为修复；两者均强为扩张；价格不高于快线且快线仍强为转弱；两者均弱为收缩。主尺度 21/63，反证 5/21 和 42/126。状态在收盘已知，只对随后收益负责。

势能决定收益机会和风险还剩多少。要分别报告决策前已损失、决策后到谷底的剩余损失、随后可参与的反弹、未平余量和实际可部署的预算。历史峰谷只能用于归因。既有证据没有验证稳定的循环先后关系，不能用“火旺必衰”或“金生水”直接产生交易点。

相生关系按后续是否兑现核对。水生木要求已回收额转化为合格的新增，木生火要求修复参与延续到扩张，火生土要求盈利转化为可留利润，土生金要求留存改善后仍能抵抗冲击，金生水要求计划减仓真正成交。未兑现要标出在哪一步中断。

相克关系按代价核对。木克土检查试仓侵蚀留存，土克水检查锁定资金妨碍退出，水克火检查流动性限制错失上涨，火克金检查追涨妨碍防守，金克木检查过度减仓妨碍恢复。这些是可被反证的检查问题，不能预设因果。

## 四　先决定用途，再验收

**诊断**　五项分别列示，不加权相抵。四个市场阶段的相对对数贡献应严格加总到全期对数终值差。阶段损失最大只能提出修改假设，不能直接证明是该阶段的交易造成了全部代价。

**试验**　冻结一项修改，和原机制、简单对照及 J01 同窗复算，保留相同成本和库存。只有相对原机制产生稳定净增，且风险代价在事前允许范围内，才继续。如果没有明确风险交换授权，沿用收益不降、风险不恶化的目标。某项保险可以保留单独研究价值，但不能挤占正式策略位置。

**选择**　主、压双成本和 HYPE 两阶段分开看。以此前历史给出意见，再对后续非重叠 126／252 期打分。达成某项功能、保住组合收益、没有突破风险约束分别记账。只采用能抵抗切窗、等敞口、成本和多重检验的选择结论。无证据时维持 J01。

**准入**　正式策略仍须完成既有 z2-robustness@1.0.0、分仓匹配、执行压力、真实独立前瞻与人工确认。研究标准不改变生产权限。

## 五　固定记录格式

每条研究意见保存基线与候选版本、职责、指标变化、共同样本、周期、已失与剩余损益、干预动作、简单对照、撤销条件、历史验证、独立前瞻及处置。建议先填“如果哪项证据出现，我会放弃这个建议”，再运行实验。'''
notes=r'''# WX35　五行标准能否指导决策

**先用于诊断和反证，暂不用于选策略或调整仓位。** 用相同 7.5 万 U 执行规模的 51 个版本检验后，五个单项都没有通过预设的跨期选择门槛。标准在三个已知机制中都能找出可挽回的收益，但仍不足以证明修改后值得采用。维持正式 J01。

## 如何验证一条建议

样本为 2021-10-06 至 2026-12-10 的 1,300 个共同收益期。WX01 共 59 个版本，按此前统一规则排除 8 个单币特例，余下包含 J01 和 50 个候选。7.5 万 U 固定执行规模、库存连续，按净收益复合，成本为 10／30 基点及原成交条件。V7 为历史日收益与目标代理，第三仓为开盘模拟。没有实单或新前瞻。

第 252 期起，每次仅取过去的指标，使用两档成本中较小的改善选一项；没有正值就留在 J01。下一段两档都比 J01 做得更好才记一次功能命中。主窗为不跨 2025-09-05 的 126 期完整区间，入篮前 5 段、入篮后 2 段。末端反推为敏感性，不能视作另 7 个独立样本。252 期只有 3 个完整区间。候选间相关且历史已反复研究，结果仅用于否定过强的说法。

|历史首位的职责|前端对齐命中|末端对齐命中|前端选择后双成本收益也领先的次数¹|
|---|---:|---:|---:|
|水　减仓兑现|2/7|2/7|2/7|
|木　修复参与|2/7|3/7|3/7|
|火　扩张盈利|3/7|2/7|2/7|
|土　回撤负担|5/7|3/7|3/7|
|金　极端损失|4/7|5/7|2/7|

¹ 最后一列单独统计收益，不要求当期功能也命中。下一阶段功能能否改善、组合收益能否保住，是两个问题。主检验要求首尾至少 60%、两段各有多数命中，且显著优于按过去净收益挑选。按功能选与按收益选的同段差值做单侧符号检验，平局不计，五项 Holm 校正。没有通过项。严格要求全部五项、收益及峰值压力都不差于 J01 时，前端 7 次仅两次建议更换，两次都没在下一段满足全部条件。

## 哪项有一定用途

金最适合继续作为保险筛查。要求过去全窗和最近两个 126 期都在双成本下减轻尾损，再按最弱的一段排序，后续首尾命中提高至 6/7 和 7/7。但按后续实际平均总名义匹配 J01 后，两种对齐都只剩 2/7 同时改善；仅用此前名义比例也是各 2/7。按比例缩放净收益只是排查，不含新成交与分仓再平衡。不能把降低仓位产生的效果当作择时能力。

直接用无 HYPE 段选出的金方向是 JD05。有 HYPE 段的双成本较差尾损仍改善约 0.248 个百分点，但较差终值落后 14.83%。同一切点按土选出的 JV10 在后段水下均方根反而恶化约 0.551 个百分点，较差终值落后 26.10%。时段差异不能推断为 HYPE 的因果效应。

## 是否真的能指出修改位置

把 WX34 的全面保护 T、只限新增 N、同步扩张才限新增 G 当成三个已知问题案例。前 252 期原样，此后每 126 期用截至该时点的历史，找出相对 J01 在两档成本下都拖累最明显的阶段。只在这一阶段将利润留存率从 50% 调至既有的 25%，其他约束和步幅不变。对照包含原机制、按训练期出现频率均摊同等预期放松力度的版本，以及分别只修改四个阶段。三个机制、七种处理、两档成本共 42 条完整路径。均摊对照不是精确等敞口。最后一个决策块不足 126 期，保留在整体回放，不计入前面七个主验证窗。

|机制|相对原机制终值|相对均摊放松终值|测试段相对 J01 终值|最差 5% 损失增加点数|
|---|---:|---:|---:|---:|
|T|+11.31%／+10.50%|+4.25%／+3.76%|−32.39%／−32.81%|0.176／0.170|
|N|+6.40%／+6.52%|+2.81%／+2.77%|−20.76%／−21.32%|0.110／0.110|
|G|+3.52%／+5.12%|+1.83%／+2.86%|−11.40%／−10.48%|0.105／0.095|

测试段从 2022-10-06 开始。三个机制的最后六次建议都指向扩张期。三者按阶段修改都优于原机制和均摊对照，低于事后固定只修改扩张期的版本。与均摊对照比较，剔除改善最大的三个决策块后，两档优势全部逆转。剔除仅为收益贡献归因，未把删块当作重新成交。这项检验发生在看到过历史之后，不能用于宣称选对了可交易规则。

因此，本轮标准给出的处置具体到两个步骤。先把 WX34 的扩张期保护成本列为重点核对项，停止对所有时期同步修改留存率。再否决本次放松方案，因为它增加了两档尾损，且测试段终值仍明显落后 J01。三组均不登记为候选。

## 用在已有候选上

JD03 的土、金在两段都有改善，修复期贡献则两段均落后。有 HYPE 段主成本相对净对数终值少 3.02 个百分点，其中修复期少 2.05 个点。下一项可证伪实验是保留原减仓，只拆回补时机，比较初三期、五期和失败修复的净代价。若尾损或压力扩大，退回修改。

JV04 上行版主成本全窗在扩张期多 1.83 个相对净对数百分点，但入篮前为 −2.76，入篮后为 +4.58。主成本峰值压力从 88.65% 上升到 89.72%。保留为增长观察，不增加风险额度。J51 则在主成本扩张期多 3.06 个点，在收缩期少 7.68 个点，应优先查弱市残余敞口。各阶段贡献可相加，不能把单项数字当年化。

## 使用限制

本版评价结果约束研究决策。对下一次正式仓位检阅没有新增操作权限。没有新增独立前瞻。五行相生相克仍为提问框架，未被证实存在固定的先后规律。完整验收仍遵循原规则，任何单项或综合分都不能绕过生存、成本与稳健性门槛。'''
template=r'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>五行评价标准 · WX35</title><style>
*{box-sizing:border-box}body{margin:0;background:#f5f5f0;color:#183538;font:15px/1.7 system-ui;font-variant-numeric:tabular-nums}main{max-width:1150px;margin:auto;padding:14px}header{background:#123b3e;padding:28px max(4vw,calc((100% - 1120px)/2));color:white;border-bottom:4px solid #c99546}h1{font-size:clamp(23px,4vw,36px);margin:5px 0}h2{font-size:21px;margin:24px 0 7px}section,article{padding:10px;background:white;border-radius:9px;margin:10px 0;overflow:auto}article{padding:20px}th,td{white-space:nowrap;text-align:right;padding:8px 12px;border-bottom:1px solid #dee5e2}th{background:#e3eeeb}td:first-child,th:first-child{text-align:left}table{border-collapse:collapse;min-width:100%;font-size:14px}select{max-width:100%;font:inherit;padding:6px;margin:3px 9px 3px 0;border:1px solid #9cb2ae;border-radius:6px;color:inherit}.lead{background:#dfece6;border-left:5px solid #00776c;padding:14px;margin:10px 0}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:9px}.cards div{background:white;border-top:4px solid;border-radius:7px;padding:12px}.cards b{display:block;font-size:21px}.neg{color:#a34d28}.pos{color:#007466}.note{font-size:14px;color:#547174}tr:hover{background:#f6ebdb}summary{cursor:pointer;font-weight:650;color:#087268}label{display:inline-block}button{padding:5px 12px;font:inherit;color:#16494d;background:#fff;border-radius:6px;border:1px solid #b3c9c7;margin:3px;cursor:pointer}
</style><header>QUANT　/　WX35　·　研究诊断 v0.1<h1>五行能指导下一步改什么吗？</h1>51 个历史版本　·　双成本　·　原 J01 保持不变</header>
<main><div class="lead">先明确要改善的能力，再检查代价。五个单项均不足以直接选出下一期更好的策略。下方的修改建议仅用于安排对照试验。</div>
<h2>01　候选诊断</h2>
<select id="k"></select><select id="ph"><option value="all">完整历史</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select>
<div id="quick"></div><p class="note">卡片取两档成本各自与 J01 的差值中较差者。正值表示改善。水、土、金单位为百分点，木和火为该阶段平均每期的净对数基点，不能相加。</p>
<div class="cards" id="cards"></div><div class="lead" id="advice"></div>
<section id="costs"></section><section id="regime"></section><p class="note">后表按当时已知状态归因。四阶段净对数差可加总，终值差按指数换算。压力为历史模拟的冲击压力峰值，不是强平概率。</p>
<h2>02　只看过去，下一段兑现了吗？</h2>
<label>训练方式 <select id="style"><option value="past">扩展历史</option><option value="recent">最近252期</option><option value="both">另需两段确认</option></select></label>
<select id="align"><option value="head">前端对齐</option><option value="tail">末端对齐</option><option value="seam">入篮前选，后段验证</option></select>
<section id="wins"></section>
<select id="role"><option value="metal">金 · 尾损</option><option value="earth">土 · 水下负担</option><option value="fire">火 · 扩张</option><option value="wood">木 · 修复</option><option value="water">水 · 退出</option></select>
<section id="steps"></section><p class="note">功能命中须两档都优于 J01。净收益领先单独统计，风险代理只用于诊断。无候选时基线不计为成功。首尾切法共享行情。</p>
<h2>03　诊断提出的改动，放进账本后如何？</h2>
<select id="plan"><option value="T">T 全面保护</option><option value="N">N 仅限新增</option><option value="G">G 同步扩张</option></select>
<select id="part"><option value="test">全部验证期</option><option value="pre">无 HYPE 验证期</option><option value="post">有 HYPE 验证期</option></select>
<section id="trial"></section><section id="suggest"></section><p class="note">留存率由 50% 降到 25%，仅改变当时选定的环节。回撤、尾损和峰值压力相对原机制的变化均以增加为正。均摊版按过去出现频率控制放松幅度。</p>
<details open><summary>评价标准与行动清单</summary><article>GUIDE</article></details>
<details><summary>研究方法和完整结论</summary><article>NOTES</article></details>
</main><script>
const d=PACK,$=k=>document.getElementById(k),v=k=>$(k).value,set=(k,t)=>$(k).innerHTML=t,sel=(a,q)=>a.filter(r=>Object.keys(q).every(k=>r[k]===q[k]));
const na=x=>x==null||x==='',p=x=>na(x)?'—':(x*100).toFixed(2)+'%',val=(x,f=100)=>na(x)?'—':(+x*f).toFixed(3),short=k=>k.split('@')[0].slice(3),nm=['水 · 退出','木 · 修复','火 · 扩张','土 · 留存','金 · 尾损'],units=['百分点','基点','基点','百分点','百分点'],role=['water','wood','fire','earth','metal'],names=['修复','扩张','转弱','收缩'],colors=['#286ea4','#398555','#bb4e39','#a78042','#737784'];
const tab=(s,a)=>'<table><tr>'+s.split('|').map(q=>'<th>'+q+'</th>').join('')+'</tr>'+a.map(r=>'<tr>'+r.map(q=>'<td>'+q+'</td>').join('')+'</tr>').join('')+'</table>';
const keys=[...new Set(d.m.map(q=>q.key))];set('k',keys.map(k=>'<option value="'+k+'">'+short(k)+'</option>').join(''));
set('quick',['JD03-','JD05-','JV04-up','J51-','JV11-','J01-'].map(k=>'<button onclick="pick(this.value)" value="'+k+'">'+k.slice(0,-1)+'</button>').join(''));
function pick(s){$('k').value=keys.find(q=>short(q).startsWith(s));render()}
function render(){
 let phase=v('ph'),key=v('k');let a=sel(d.m,{phase,key}),ref=sel(d.m,{phase,key:keys[0]});
 let values=role.map(t=>Math.min(...a.map(r=>+r[t])));
 set('cards',values.map((z,i)=>'<div style="border-color:'+colors[i]+'">'+nm[i]+'<b class="'+(z<0?'neg':'pos')+'">'+val(z,i===1||i===2?10000:100)+'</b>'+units[i]+'</div>').join(''));
 set('advice',sel(d.cards,{phase,key})[0].advice);
 set('costs',tab('情景|相对终值|最大回撤|超过15%|最长水下天数|峰值压力|平均名义|21期利润留存',ref.concat(a).map(r=>[(r.key===keys[0]?'J01':short(r.key))+' · '+(r.cost==='main'?'主':'压'),p(Math.expm1(+r.net)),p(r.maxdd),r.n15,r.duration,p(r.peak),p(r.gross),p(r.keep)])));
 set('regime',tab('相对对数百分点|修复|扩张|转弱|收缩|合计',a.map(r=>[r.cost==='main'?'主成本':'压力成本',...['woodLog','fireLog','weakenLog','declineLog','net'].map(k=>val(r[k]))])));
 let q={align:v('align'),style:v('style'),band:'21',width:v('align')==='seam'?'318':'126'};
 set('wins',tab('职责|可评价推荐|功能命中|净收益领先|相对按收益选胜出／非平局|校正 p',sel(d.s,q).map(r=>[nm[role.indexOf(r.role)],r.n+'/'+r.folds,r.hit,r.netWin,r.vsGrowth+'/'+r.pairs,val(r.adjusted,1)])));
 set('steps',tab('开始|结束|过去首位|功能命中|双成本较差终值差|风险峰未恶化',sel(d.c,{...q,role:v('role')}).map(r=>[r.start,r.end,short(r.chosen),+r.valid?(+r.hit?'是':'否'):'—',p(r.relative),+r.pressure>=-1e-10?'是':'否'])));
 let tags={original:'原机制',prescribed:'按诊断调整',flat:'均摊调整',wood:'仅修复',fire:'仅扩张',weak:'仅转弱',cool:'仅收缩'};
 set('trial',tab('改动|相对原版|相对J01|回撤变化|尾损变化|压力变化',sel(d.tr,{key:v('plan'),phase:v('part')}).map(r=>[tags[r.case]+' · '+(r.cost==='main'?'主':'压'),p(r.vsOwn),p(r.vsJ),val(r.ddChange),val(r.tailChange),val(r.riskChange)])));
 set('suggest',tab('判断日|到期|选择的环节|历史占比',sel(d.plan,{key:v('plan')}).map(r=>[r.start,r.end,names[+r.choice]||'不调整',p(r.trainingFraction)])))
}
for(let k of ['k','ph','style','align','role','plan','part'])$(k).onchange=render;pick('JD03-')</script></html>'''
def readset(v,**kw):return [q for q in v if all(q[k]==str(s)for k,s in kw.items())]
def html(s):
    out=''
    for t in s.split('\n\n'):
        if t.startswith('|'):
            h,*x=t.splitlines();out+='<table>'+''.join('<tr>'+''.join('<td>'+escape(c)+'</td>'for c in r.strip('|').split('|'))+'</tr>'for r in [h]+x[1:])+'</table>'
        else:out+=('<h3>'+escape(t.lstrip('# '))+'</h3>')if t.startswith('#')else '<p>'+escape(t)+'</p>'
    return out
def run():
    C.mkdir(exist_ok=True)
    seals={q.name:verified(q)for q in [A,B,X,Y]}
    proto=read_json(X/'protocol.json')
    proto.update(strategy_id='Z8.WX35E-guidance',strategy_version='0.1.0',data_visibility=dict(sources=seals.copy(),renderer=digest(Path(__file__))))
    proto['parameters'].update(cards='已见历史用于下一项实验诊断。按共同成本下最差的阶段优先提出反证，输出对应职责、延续与停止意见。水与压力缺口单列。撤去最大增益时间块仅用于归因，对照非重新成交。')
    freeze(C,proto)
    m=data(A,'roles');s=data(B,'scores');c=data(B,'choices');trial=data(X,'summary');blocks0=data(X,'blocks')
    cards=[];keys=list(dict.fromkeys(r['key']for r in m))
    labels=['修复','扩张','转弱','收缩']
    action=['保留退出条件，只拆首次回补和失败再入，核对反弹参与及失败成本。','比较扩张期单独放松与均匀放松，核对尾损与压力。','检查风险转弱到退出成交之间的实际敞口，分开检验信号迟到和未平余量。','固定入场规则，检查收缩期旧仓拖累及过早再入损失。']
    for ph,l,h in periods:
        for k in keys:
            p=readset(m,phase=ph,key=k);z=readset(m,phase=ph,key=j1)
            stable=[labels[j]for j,n in enumerate(['woodLog','fireLog','weakenLog','declineLog'])if min(float(r[n])for r in p)>1.e-10]
            values=[max(float(r[n])for r in p)for n in ['woodLog','fireLog','weakenLog','declineLog']]
            worst=int(np.argmin(values));peak=max(float(r['peak'])-float(b['peak'])for r,b in zip(p,z))
            tail=min(float(r['metal']) for r in p);worse=min(float(r['water'])for r in p)
            risk='压力峰值至少一档高于基线，先检查风险上限，不增加额度。'if peak>1.e-10 else ''
            risk+='同类卖出及时率有落后，先核对任务构成和未平余量。'if worse< -1.e-10 else ''
            keep='双成本均有正贡献的阶段为'+'、'.join(stable)+'。'if stable else ''
            if tail>1.e-10:keep+='保留尾损改善作为下一次修改的约束。'
            test=labels[worst]+'期双成本均有拖累。'+action[worst]if values[worst]<-1.e-10 else '没有两档一致的拖累阶段。先按时期、成本和等敞口复核，不直接增加额度。'
            advice='正式基线。独立评价各项职责，下一项改动必须保留现有收益与风险约束。'if k==j1 else risk+keep+test+' 若收益或风险代价不通过，退回修改。'
            cards.append(dict(key=k,phase=ph,peakDelta=peak,commonLoss=labels[worst]if values[worst]<-1.e-10 else None,keep='、'.join(stable),advice=advice))
    compare=[]
    for k in 'TNG':
        for cc in cost:
            a=readset(blocks0,key=k,cost=cc,case='prescribed');b=readset(blocks0,key=k,cost=cc,case='flat')
            diff=np.array([float(r['log'])-float(t['log'])for r,t in zip(a,b)])
            t=readset(trial,key=k,cost=cc,case='prescribed',phase='test')[0]
            direct=readset(trial,key=k,cost=cc,case='flat',phase='test')[0]
            np.testing.assert_allclose(np.exp(diff.sum()),(1+float(t['vsOwn']))/(1+float(direct['vsOwn'])))
            compare.append(dict(key=k,cost=cc,n=len(diff),wins=(diff>eps).sum(),overUniform=np.expm1(diff.sum()),omit1=np.expm1(np.sort(diff)[:-1].sum()),omit3=np.expm1(np.sort(diff)[:-3].sum()),tailCost=t['tailChange'],vsJ=t['vsJ']))
    rowsave(C,'cards.csv',cards);rowsave(C,'refutation.csv',compare)
    finish(C,dict(passed=0,orders=False,forward=0));seals[C.name]=verified(C)
    versions=[read_json(q/'protocol.json')for q in [A,B,X,Y,C]]
    report=notes+'\n\n## 版本追溯\n\n正式基线 '+j1+'。\n\n'+'\n\n'.join(p['strategy_id']+'@'+p['strategy_version']+'　'+'、'.join(p['variants'])for p in versions)+'\n\n## 纳入的历史版本\n\n'+'、'.join(keys)
    state=dict(goal='检验五行能否提供事前研究建议并在下一段兑现',baseline=j1,standard='WX35 v0.1',usage='只作诊断、对照试验设计及否决，不能直接选策略或调整仓位。',
       result='按诊断调整三个已知机制都挽回部分收益，仍输J01且扩大尾损。',negative='五个单项均未通过首尾滚动选择检验。金的改善多受总名义下降影响。',
       next='先累计新的独立机会，预留JD03修复期单项归因和失败代价验证，不增加防守或授信。',limits='历史选择偏差、后段仅两个完整126期、配对非同币同单、名义匹配代理。',candidates=[],forward=0,orders_enabled=False,evidence=seals)
    for name,txt in [('report.md',report),('standard.md',guide)]:atomic_write(C/name,txt.encode())
    atomic_write(C/'state.json',canonical(state))
    doc=template.replace('GUIDE',html(guide)).replace('NOTES',html(notes)).replace('PACK',json.dumps(dict(m=m,s=s,c=c,tr=trial,plan=data(X,'plan'),cards=cards),ensure_ascii=False,separators=(',',':')))
    dest0=cat(C);atomic_write(dest0/'WX35.html',doc.encode())
    atomic_write(dest0/'WX35.binding.json',canonical(dict(seals=seals,code=digest(Path(__file__)),html=digest(dest0/'WX35.html'),report=digest(C/'report.md'),standard=digest(C/'standard.md'),state=digest(C/'state.json'))))
    print(dest0,len(doc))
if __name__=='__main__':run()
