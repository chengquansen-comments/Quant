"""WX36, WX37. Offline standard, evidence and review tool."""
from .z8_wx36_coverage import *
from html import escape
import json
REPORT=r'''# WX36 与 WX37　五行指标提供了多少独立信息

## 研究决定

保留正式 J01。五行适合作为五个独立提问的入口，不能把五项改善计成五份独立支持。三项结果会改变研究方式。土和金须先扣除共有的敞口影响；木和火须分别报告市场周期；每条修改意见必须列出实际能改变仓位的日期，不能拿一整个阶段的损失当作预计收益。

## WX36　样本、时钟与独立性

使用 2021-10-06 至 2026-12-10 同一套 7.5 万 U 执行规模、1,300 个共同收益期的连续历史模拟。主压分别为 10 和 30 基点及既有执行条件。2025-09-05 收盘分为 982 和 318 期。沿用 WX35 的 51 个统一规则版本，J01 作参照，其余 50 个按 8 个研究系列等权。加密的水按同一日期、同类卖出名义配平，并不保证同币同单。V7 长窗为名义目标和已含费日收益代理。分段只是时间划分，无法据此认定 HYPE 导致差异。

外部基准为加密与半导体两核心等权对数指数。价格在快线上、快线不高于慢线为修复，价格在快线上且快线较高为扩张，其余按快线位置分成转弱与收缩。收盘状态配下一期损益。木和火以修复和扩张期的平均相对净对数贡献计，土用日历回撤均方根改善，金用最差 5% 共同期平均损失改善。五项都以正为较好。

50 项在无 HYPE 段有部分路径重复，另做训练输入去重敏感性。全窗主成本的五项排名有效维数为 3.32，压力成本为 2.84。这里使用相关矩阵特征值之和的平方除平方和，是共线性描述，不能解释成确切存在三个经济因子。两段主成本为 3.34 和 3.84。

土和金的家族等权秩相关，无 HYPE 段为 0.70，有 HYPE 段为 0.51。逐次排除一个系列仍为正。控制加密、V7、第三仓平均名义和换手后降至 0.25、0.14，压力成本为 0.31、0.13。仅用上述四个控制量跨系列重建金的排名，主成本两段的 R² 为 0.607、0.528。不能把降敞口改善土和金重复记功。扣除共性后仍要分别报告两项，因为水下持续与突发损失可能互相背离。

木与火全窗主成本相关约 0.60，分段却只有 0.29、−0.13。修复最好的版本未必最会延续上涨。水由其余四行跨系列重建的两段 R² 均低于零，表示不如训练均值。这支持将退出单列，不能据此证明它能预测未来。相关和残差均是历史描述，不代表因果或统计独立。

## 跨阶段排名与周期稳定性

|职责|入篮前后排名相关，主／压|5/21 对 21/63，前／后段主成本|42/126 对 21/63，前／后段主成本|
|---|---|---|---|
|水|−0.17／−0.01|定义不变|定义不变|
|木|+0.13／约 0|0.35／0.40|0.46／−0.02|
|火|−0.30／−0.41|0.88／0.41|0.97／0.35|
|土|+0.28／+0.18|定义不变|定义不变|
|金|+0.41／+0.37|定义不变|定义不变|

金的跨阶段排序相对最稳，但仍弱于可靠选择所需的证据。火在前段对均线改变不敏感，换到后段则明显减弱。把水、土、金在不同均线下的相同数值当作稳定性证据，会重复计数。主成本前段相邻 126 期排名相关的中位值，土约 0.42，金约 0.47。后段仅两段完整窗口，只有一次相邻比较；252 期仅一段，没有后段相邻比较。

## WX37A　时间和策略系列同时留出

先按上一窗口的敞口、分仓名义、换手、净收益和压力建立对照。再加入五行指标，另做逐项删除。预测一个系列时，回归拟合不使用该系列的历史结果。均使用截至当时可见的候选横截面中秩，历史标签到切点收盘为止，未来从该收盘后开始。过去数据按窗口和系列等权，采用固定 0.2 岭惩罚。每个日期块只给一票。结果对比为平均 Brier 误差相对下降，负值代表误差增大，和投资收益率无关。

|预测下一段能否双成本胜过 J01|无 HYPE 5 段|有 HYPE 2 段|主窗 7 段|末端对齐 7 段|
|---|---:|---:|---:|---:|
|水|+4.46%|−17.71%|+0.24%|−2.99%|
|木|−1.53%|+1.00%|−0.75%|−2.19%|
|火|−2.83%|+1.64%|−1.71%|−4.65%|
|土|−1.48%|−0.22%|−1.06%|+1.03%|
|金|−0.11%|−2.71%|−0.93%|+3.83%|
|终值|−4.27%|−3.21%|−4.08%|−2.86%|
|终值领先且土金不差|−4.27%|−2.95%|−4.09%|+0.68%|

主窗为 126 期、21/63 均线，从第 252 期开始；末端反推的历史与前端重叠，不能简单合计。不同于 WX35 直接按历史首位挑选，这里检验新增五行是否比已有控制量多提供信息。对 5 个同名删项检验做单侧配对符号检验与 Holm 校正，均未通过。验证需要两段分别至少 4 个独立 126 期窗口。即便暂不考虑样本不足，首尾结果也不一致。剔除重复输入、缩短或拉长均线后，主窗终值预测仍落后。63 期两种切法下，五个功能预测都未胜过基准。252 期时间外推只剩 2 个合格测试块。

如果只有预测概率超过一半才推荐主项首位，主窗五行模型按土、金推荐分别命中 6/7、5/7，而不含五行的对照为 7/7、6/7。若目标同时要求终值领先、土金不差，五行模型建议更换 2 次，2 次都没有兑现。这里没有拼接为交易净值；它只检验当时给出的意见有没有实现原目标。

## WX37B—D　直接检验 JD03 修复期建议

WX35 指出 JD03 的土、金有改善，木拖累明显。本次只改持有折扣期间的恢复，原 JD03 新减、再警报和原回补优先，限制率不突破当日原 J01 许可。前 252 期保持原样。若处于修复且折扣不变、没有警报、已更新日线，提前恢复允许目标的 2.5 个百分点，直到原折扣变化或新的警报为止。另有均匀放松、等累计目标增量、其他阶段放松和参数反证。原历史成交、旧仓和第三仓全程延续，未做实单。

主方案相对 JD03 累计终值改善 0.084%／0.075%，两档相对 J01 仍少 4.88%／4.73%。主成本前后两段增量为 0.052% 和 0.033%。实际改变 15 个目标日，共 5 轮，后段仅 1 轮。主成本等累计目标增量的对照相对 JD03 少 0.048%，但用平均总名义比例匹配后，主方案较 JD03 约落后 0.061%。后者只是净收益缩放诊断。切换 5/21 或 42/126 的主成本改善分别转为 −0.171% 和 −0.058%。撤回贡献最大的三轮重放，两档转为 −0.014%／−0.017%。

11 条初始配置的八块 PBO 为 61.43%，六块 55%。对 JD03 的 126 期首尾 Calmar 胜率，主成本均为 40%，压力为 40%／30%。DSR 的绝对水平受 J01 原始收益影响。诊断命中了阶段，但修复策略没有通过替换门槛。

## 为什么诊断正确仍然改不好

入篮后有 55 个修复日，JD03 相对 J01 共少约 2.048 个净对数百分点。原限制保持的 5 天少 0.199 点，正在回补的 2 天少 1.658 点，其余 48 天少 0.191 点。那两天对应 2026-08-18、08-19 的决策，约占修复期净拖累的 81%。提前回补的主试验恰好没有覆盖这两次。不能把 55 天的账面差距视为 5 天操作能挽回的收益。

事后另测确认后加快半步。主压终值相对 JD03 多 0.554%／0.526%，但无 HYPE 段少 0.010%／0.020%。去掉 2026 年 8 月或该轮完整受限期，改善消失。这个结果只用于否决依赖单次事件的修改，不参与初始 PBO 或候选排序。

## 处置

发布五行评价标准 v0.2 研究版。保留五项职责，水单列为可执行性检查，木火分期，土金要先看共同敞口。将“原规则正在做什么、修改能影响哪些日期、撤去最大事件后还剩什么”设为每条研究建议的必要证据。JD03 保持原恢复规则。当前不再针对这轮反弹微调，等待新独立事件。所有历史属于已见开发样本，前瞻为零。'''
STANDARD=r'''# 五行评价标准 v0.2　先验证问题，再决定改动

## 适用结论

本版用于 J01 研究诊断、设计对照和否决不可靠改动。WX36、WX37 没有验证出能直接选择候选或调节仓位的五行指标。以下是根据检验结果更新的研究流程，其自身仍待新行情前瞻。沿用正式 J01，不改变原生产和仓位检阅规则。

## 第一步　定义职责和独立对照

|职责|主要证据|必须增加的对照|能给出的指导|
|---|---|---|---|
|水·退出能力|配平同日同类减仓在下一收盘前的成交比例|同币同单、单独清仓、未平库存、第三仓已回收现金|先查执行受阻的环节；没有证据就不改报价或放行新增|
|木·重新参与|修复期下一共同期相对净对数贡献|原限制是否有效、是否已开始回补、原单是否成交、失败修复代价|把启动时间、确认后速度、成交落差分开试验|
|火·趋势延续|扩张期下一共同期相对净对数贡献|同名义、同方向风险、同预留及相邻周期|只在趋势参与受损的环节做对照，不凭强势提高杠杆|
|土·盈利承载|日历回撤均方根下降|峰值留存、深跌天数、恢复时间及平均敞口|检查盈利是否留下、回撤是否更短|
|金·限制极端损失|各自最差5%共同期损失下降|同一批极端日、最差10%、等敞口、最深回撤与保证金压力|检查实际可避免的损失；不把少持仓自动解释为择时能力|

水和已有义务是可行性约束。木、火使用同一外部市场时钟，各自独立记账。土和金分别回答拖了多久和极端时损失多大。共同的敞口变化只能归因一次，禁用五项多数票和简单加总。

## 第二步　把损失分到实际能改的日期

每个阶段分别列出该阶段全部日期、原规则受限日、拟修改能改变目标的日期、实际改变库存的日期。区分新减、保持、回补、已解除四类。按共同期复合相对收益做加法归因，单列正贡献与负贡献。若同一事件跨多个状态，只算一轮，另列触发后延续损益。

用过去已完成的行情定义状态。主线为21/63期，敏感性为5/21与42/126期。势能按当时仍可承担的压力、仍有约束的仓位和恢复时机衡量。不能以未来谷底或成功反弹定义可操作日期。机会覆盖只说明改动可能影响何处；只有实际反事实重放才能测出能挽回多少。

## 第三步　先写反证，再回测

先冻结基线、待检验机制、唯一修改、共同观察时钟、主要指标、不可牺牲的能力和停止条件。每项建议至少要和原规则、不择时的同等调整、同仓位或同预算对照、原 J01 比较。先固定其他环节，避免同时改变入场、减仓、恢复。用主压成本对齐重放，记录未成交库存、费用、尾损、峰值压力和机会成本。

将历史相近版本归为同一研究系列。完整保留系列作为检验组，训练不含该系列结果。分开报告无 HYPE 和有 HYPE 两段、首尾对齐、63/126/252期、相邻市场周期、逐年和关键事件撤回。缺少该类信号的窗口标为不可评价。独立证据按行情段计，重复窗口和同系列配置不能增加票数。

## 第四步　分级处置

**定位问题**　明确哪一行、哪一阶段、多少损益、哪些日期受影响。指标不稳定时只能停留在这一层。

**允许单项复验**　相同问题在两档成本或多个机制中可复现，且有当时可见的操作空间。给出对照和否决条件。若只能在一轮行情上改变结果，改为前瞻记录，不再微调历史阈值。

**退回修改**　只在单一尺度、单一行情或时段有效，去掉主要事件后反转，或收益增加依赖更大名义、压力、回撤等不可接受的代价。保留诊断和失败证据。

**维持正式基线**　没有通过跨期与跨系列验证时，不按五行排名换策略。正式准入仍须满足 z2-robustness@1.0.0、具体策略门槛、独立前瞻和用户确认。

## 本次操作示例

JD03 的修复期拖累集中在原规则已经回补的两次决策。提前启动只覆盖其中很少的损失。确认后加速虽然在全窗改善更多，撤掉 2026 年 8 月整轮后优势消失。处置为保留原规则，把首次恢复时间与确认后恢复速度分列观察。每次记录信号时间、当时许可比例、持仓及未平、下一收盘变化、前三期与五期效果、失败再入和压力变化。'''
HTML=r'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>WX36—37　五行评价的独立性与决策检验</title>
<style>*{box-sizing:border-box}body{margin:auto;background:#f5f5ef;color:#12363d;font:15px/1.72 system-ui,"Microsoft YaHei";font-variant-numeric:tabular-nums}header{background:#103b40;border-bottom:4px solid #ce9c4a;color:white;padding:24px max(3vw,calc((100% - 1170px)/2))}header small{color:#addecd}h1{font-size:clamp(23px,4vw,36px);margin:6px 0}h2{font-size:21px;margin:26px 0 4px}main{max-width:1200px;margin:auto;padding:16px}section,article{overflow:auto;background:white;border-radius:10px;margin:9px 0}article{padding:20px}nav{position:sticky;top:0;z-index:2;padding:6px 0;background:#f5f5eff5}select{font:inherit;color:inherit;background:white;padding:6px;margin:4px 8px 4px 0;border-radius:6px;border:1px solid #92b0a7}.hint{color:#4b686b;font-size:14px}.lead{background:#deece7;border-left:4px solid #007665;padding:12px}table{min-width:100%;white-space:nowrap;border-collapse:collapse;font-size:14px;text-align:right}th,td{padding:8px 12px;border-bottom:1px solid #e5edeb}th{background:#deebe7}th:first-child,td:first-child{text-align:left}tr:hover{background:#fbf4e4}.matrix td{text-align:center;padding:10px}.matrix th{text-align:center}.grid{display:grid;grid-template-columns:1fr 1fr;gap:14px}.grid>*{min-width:0}.cards{display:flex;gap:10px;flex-wrap:wrap;margin:12px 0}.cards div{padding:12px;flex:1;min-width:140px;background:white;border-radius:9px}.cards b{display:block;color:#007568;font-size:22px}.pos{color:#007461}.neg{color:#a04c20}summary{font-weight:bold;cursor:pointer;color:#075f58}details{margin:18px 0}svg{display:block;min-width:640px;width:100%}label{display:inline-block}@media(max-width:820px){.grid{display:block}nav{position:relative}}</style>
<header><small>QUANT　/　WX36 — WX37　/　评价标准 v0.2</small><h1>五项职责，多少独立信息？</h1>J01 历史诊断与实际干预　·　2021-10-06 至 2026-12-10</header>
<main><div class="lead">维持 J01。五行可用于提出检查问题。没有一项通过直接选择下一期候选的全部门槛。修复期收益差距中，只有一部分发生在干预能改变目标的日期。</div>
<nav><select id="ph"><option value="all">全期</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select><select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="band"><option value="21">21 / 63</option><option value="5">5 / 21</option><option value="42">42 / 126</option></select></nav>
<div id="cards" class="cards"></div>
<h2>01　指标重叠</h2>
<div class="grid"><div>家族等权的候选排名相关<section class="matrix" id="a"></section></div><div>控制各仓名义与换手后<section class="matrix" id="b"></section></div></div>
<p class="hint">绿色表示同向，橙色表示反向。比较相对 J01 的改善值。关联程度不能单独证明因果或未来有效性。</p>
<section id="rebuild"></section>
<p class="hint">上表的 R² 采用整组留出。负数表示重建该项排名不如训练组平均值。跨段排名始终比较入篮前后。调整均线只改变木、火定义。</p>
<h2>02　下一段是否兑现</h2>
<label>完整区间 <select id="width"><option>126</option><option>63</option><option>252</option></select></label><select id="align"><option value="head">前端对齐</option><option value="tail">末端对齐</option></select>
<section id="performance"></section>
<p class="hint">本节固定双成本、21/63 和整系列留出。正改善表示 Brier 误差下降。删项对照比较加入该行的增量。功能命中按预测超过 50% 才推荐，未推荐单列。土金均不恶化且终值更高才记为联合达标。</p>
<select id="task"><option value="metal">金 · 尾损</option><option value="earth">土 · 水下负担</option><option value="fire">火 · 扩张</option><option value="wood">木 · 修复</option><option value="water">水 · 退出</option><option value="net">终值</option><option value="joint">联合</option></select>
<section id="recommend"></section>
<h2>03　JD03 的修复期损失在哪一步</h2><section id="coverage"></section>
<p class="hint">仅按页面顶部的时期和成本筛选。新增减仓、维持、回补中与已解除四类互斥。下方“可改”行是重叠子集。损益贡献单位为净对数百分点，可改日期不代表能挽回所有差额。</p>
<section id="detail"></section>
<h2>04　实际改一次，结果如何</h2><section id="action"></section><section id="counter"></section>
<p class="hint">主方案只提前恢复 2.5 个百分点。加速版是后验检查。8 月撤回保留该月原始 JD03，收益差为相对 JD03 的累计值。去前三轮表固定全期，只随成本变化。</p>
<details open><summary>使用标准 v0.2</summary><article>GUIDE</article></details>
<details><summary>完整方法、结果与局限</summary><article>NOTES</article></details></main>
<script>
const D=PACK,$=k=>document.getElementById(k),val=k=>$(k).value,set=(k,x)=>$(k).innerHTML=x,filter=(a,q)=>a.filter(r=>Object.keys(q).every(k=>q[k]===r[k]));
const labels={water:'水',wood:'木',fire:'火',earth:'土',metal:'金',net:'终值',joint:'联合'},roles=Object.keys(labels).slice(0,5);
const empty=x=>x==null||x==='',f=(x,n=3)=>empty(x)?'—':(+x).toFixed(n),pct=x=>empty(x)?'—':f(100*x,3)+'%',pt=x=>empty(x)?'—':f(100*x,4),gain=x=>empty(x)?'—':'<b class="'+(x>0?'pos':'neg')+'">'+pct(x)+'</b>';
const tab=(s,a)=>a.length?'<table><tr>'+s.split('|').map(q=>'<th>'+q+'</th>').join('')+'</tr>'+a.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table>':'<p>没有合格记录</p>';
function heat(group){
 return tab('职责|水|木|火|土|金',roles.map(a=>[labels[a],...roles.map(b=>{
 let v=a===b?1:+group.find(r=>(r.left===a&&r.right===b)||(r.left===b&&r.right===a)).rho
 return '<div style="padding:5px;border-radius:4px;background:rgba('+(v>0?'5,141,110,':'201,95,35,')+(.06+Math.abs(v)*.43)+')">'+f(v,2)+'</div>'})]))}
function draw(){
 const phase=val('ph'),cost=val('cost'),band=val('band'),width=val('width'),align=val('align'),x={phase,cost,band},z=filter(D.corr,x),raw=filter(z,{mode:'rank'}),p=filter(D.sc,{phase,width,align}),a=filter(D.lost,{phase,cost})
 set('cards',[['对照候选','50'],['研究系列','8'],['有效维数',f(raw[0].dimensions,2)],['终值验证段',p.find(q=>q.role==='net')?.n||'—'],['入选职责','0 / 5']].map(v=>'<div>'+v[0]+'<b>'+v[1]+'</b></div>').join(''))
 set('a',heat(raw));set('b',heat(filter(z,{mode:'partial'})));
 set('rebuild',tab('职责|仅名义与换手|仅另四行|两组联合|21/63跨段排名相关',filter(D.rebuild,x).map(q=>[labels[q.role],f(q.exposure),f(q.others),f(q.combined),f(filter(D.seam,{cost,role:q.role})[0].rho)])))
 let pick=filter(D.choices,{width,align}).filter(r=>phase==='all'||r.phase===phase);
 function count(key,method){let u=filter(pick,{role:key,policy:method}).filter(r=>+r.active);return u.length?u.filter(r=>+r.hit).length+' / '+u.length:'未推荐'}
 set('performance',tab('目标|可测段|相对控制的改善|相对删项的改善|全模型命中/推荐|控制组命中/推荐',p.map(r=>[labels[r.role],r.n,gain(r.vsBase),gain(r[r.role]),count(r.role,'full'),count(r.role,'control')])))
 set('recommend',tab('起点|终点|全模型推荐|功能实现|双成本较差终值差|联合达标',filter(pick,{role:val('task'),policy:'full'}).map(r=>[r.start,r.end,+r.active?r.choice.split('@')[0]:'保留 J01',+r.active?(+r.hit?'是':'否'):'—',+r.active?pct(r.net):'—',+r.active?(+r.safe?'是':'否'):'—'])))
 const stage={total:'全部修复',cut:'新增减仓',hold:'保持折扣',restore:'回补中',free:'已解除',early:'提前启动可改',speed:'确认后加速可改',august:'2026年8月'};
 set('coverage',tab('阶段|日期数|相对J01净贡献|负贡献绝对值|正贡献',a.map(r=>[stage[r.stage],r.n,pt(r.loss),pt(r.absLoss),pt(r.grossPos)])))
 set('detail',tab('决策日|结账日|原许可比例|提前版|加速版|原净贡献差',filter(D.days,{phase,cost}).map(q=>[q.day,q.end,pct(q.limit),pct(q.early),pct(q.speed),pt(q.log)])))
 let names={speed:'确认后加速',before:'提前半步',unconditional:'各阶段均加速',mix:'提前与加速',noAugust:'加速去8月',noEvent:'加速去整轮',short:'加速短周期',long:'加速长周期',earlyExclude:'提前去8月'};
 set('action',tab('检查项|受影响日|轮次|相对 JD03|相对 J01|年化|日历回撤|超过15%次数',filter(D.speeds,{phase,cost}).map(r=>[names[r.model],r.n,r.groups,gain(r.vsD),gain(r.relative),pct(r.cagr),pct(r.dd),r.n15])))
 set('counter',tab('提前版敏感性|相对 JD03|相对 J01|最大回撤',filter(D.compare,{cost}).map(r=>[r.name,gain(r.vsD),gain(r.relative),pct(r.dd)])))
}
for(let k of ['cost','ph','band','width','align','task'])$(k).onchange=draw;draw()</script></html>'''
def sel(rows,**kw):return [r for r in rows if all(r[k]==str(v)for k,v in kw.items())]
def render(s):
    out=''
    for t in s.split('\n\n'):
        if t.startswith('|'):
            h,*x=t.splitlines();out+='<table>'+''.join('<tr>'+''.join('<td>'+escape(c)+'</td>'for c in r.strip('|').split('|'))+'</tr>'for r in [h]+x[1:])+'</table>'
        else:out+=('<h3>'+escape(t.lstrip('# '))+'</h3>')if t.startswith('#')else'<p>'+escape(t)+'</p>'
    return out
def run():
    report36.mkdir(exist_ok=True)
    d=[A36,B37,trial,extra,last37]
    seals={q.name:verified(q)for q in d}
    p=read_json(A36/'protocol.json')
    p.update(strategy_id='Z8.WX36-37-guidance',strategy_version='0.2.0',data_visibility=dict(source=seals.copy(),renderer=digest(Path(__file__))))
    p['parameters'].update(summary='依据已见历史更新标准用途，记录相邻排序中位数、各期覆盖与代表性反证，禁止从诊断值自动推导交易操作。')
    freeze(report36,p);stats=[]
    for key,rows0 in grouped36(data(A36,'stability'),['cost','phase','kind','span','anchor','role']).items():
        v=np.array([float(r['rho'])for r in rows0])
        stats.append(dict(**dict(zip(['cost','phase','kind','span','anchor','role'],key)),points=len(v),median=np.median(v),minimum=v.min(),maximum=v.max()))
    rowsave(report36,'stability.csv',stats)
    tests=sel(data(extra,'metrics'),phase='all',scenario='normal')
    compare=[]
    for k,label in [('D','原 JD03'),('wood','提前半步'),('flat','均摊'),('dose','等目标增量'),('short','5/21'),('long','42/126')]:
        compare.extend([dict(q,name=label)for q in sel(tests,key=k)])
    compare.extend([dict(q,name='撤前三轮')for q in sel(data(extra,'omit'),what='top3')])
    rowsave(report36,'comparison.csv',compare)
    finish(report36,dict(guidance=0,production=False,forward=0));seals[report36.name]=verified(report36)
    source0=[read_json(p/'protocol.json')for p in d+[report36]]
    notes=REPORT+'\n\n## 版本\n\n基线 '+j1+'，原机制 '+ref+'。\n\n'+'\n\n'.join(q['strategy_id']+'@'+q['strategy_version']+'　'+'、'.join(q['variants'])for q in source0)
    cards=sel(data(B37,'choices'),band=21,family='leave',cost='dual')
    score=sel(data(B37,'scores'),band=21,family='leave',cost='dual')
    views=data(last37,'days')
    data0=dict(corr=sel(data(A36,'correlation'),span=0),rebuild=data(A36,'recover'),seam=sel(data(A36,'stability'),kind='seam'),sc=score,choices=cards,lost=data(last37,'attribution'),
      days=views+[dict(q,phase='all')for q in views],speeds=data(last37,'summary'),compare=compare)
    state=dict(goal='验证五项职责的独立性、跨周期可重复性与可操作性',baseline=j1,standard='WX36-37 v0.2',usage='定位问题、安排单项复验与否决。五项都不具备独立选策略证据。',completed=list(seals),evidence=seals,
      result='土金共同变化部分可由敞口和换手解释。木与火的跨期排名弱。JD03提前回补未覆盖主要损失。',negative='五项均未通过。确认后加速去掉8月后失效。',limitations='历史选择偏差、后段126期验证只有2段、干预稀少、V7成交代理。',hypothesis='新增独立修复事件中，是否还有足够受限仓位，且确认后回补慢导致损失。',next='记录新独立事件的启动、恢复速度、实际成交与失败成本。无既有证据支持修改JD03或J01。',candidates=[],orders_enabled=False,forward=0)
    for name,text in [('report.md',notes),('standard.md',STANDARD)]:atomic_write(report36/name,text.encode())
    atomic_write(report36/'state.json',canonical(state))
    doc=HTML.replace('GUIDE',render(STANDARD)).replace('NOTES',render(REPORT)).replace('PACK',json.dumps(data0,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    path=cat(report36)
    atomic_write(path/'WX36-37.html',doc.encode());atomic_write(path/'WX36-37.binding.json',canonical(dict(seals=seals,html=digest(path/'WX36-37.html'),state=digest(report36/'state.json'),standard=digest(report36/'standard.md'),report=digest(report36/'report.md'),code=digest(Path(__file__)))))
    print(path,len(doc))
def grouped36(a,fields):
    groups={}
    for row in a:groups.setdefault(tuple(row[t]for t in fields),[]).append(row)
    return groups
if __name__=='__main__':run()
