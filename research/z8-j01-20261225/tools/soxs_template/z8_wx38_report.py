"""Offline WX38 / WX39 panel and research standard."""
from .z8_wx38_expansion import *
from html import escape
import json
from tools.data_center.storage import atomic_write,canonical
TEXT=r'''# WX38 与 WX39　实际干预能否支持五行关系和周期决策

## 研究结论

保留正式 J01。最稳定的局部效果是换仓时卖单靠近能提高及时成交率。最清楚的跨职责现象是利润保护同时减少尾部损失，但收益代价很大，且两项保护存在重复。历史最佳的 JV04 加 D25 仍未通过集中度与过拟合检验。按过去最有利阶段来决定下一轮修改的命中率不足。

## 试验设计

样本为 2021-10-06 至 2026-12-10，1,300 个纽约共同收益期，2025-09-05 收盘前后分别为 982 和 318 期。固定执行规模 75,000 U，库存与资金状态连续，按期复合为收益指数。主压分别为单边 10／30 基点及原参与率限制。沿用 J01 的日线时钟、加密已完成 UTC20 日线及原 345 报价。分钟仅用于成交回放。V7 为日损益和目标代理，第三仓为开盘代理。没有真实委托。

五个开关全排列，共 32 种组合。W 为 WX06-D25，加密同时有增减仓时，卖出限价向该阶段首个价格上方的最近一跳靠近 25%，按整跳截断，不更改买价。B 为 J49，跌后限制加密新增缺口，因此测试木时用关闭 B 对比开启 B。F 为 JV04 上行 100，包含资金、加密内部权重和增强额度三个通道。T 为 WX34 全面利润保护，按各组合自身已结算盈利递推。E 为 JD03 多周期背离防守。各风险约束取严，不叠乘。J01 和五个单开均逐日复现原双成本共同及日历净值。

同一改动在其他四开关的 16 种背景下配对。配置不是独立行情，统计推断先按期聚合，再在两段内分别从首端取 7 和 2 个非重叠 126 期窗口。单侧符号检验按五项主责与十项流转共 15 项作 Holm 校正。末端、252 期、5/21 与 42/126 快慢线各自另列。9 个完整窗口的统计力量有限，额外干预和报价敏感性均属事后反证。

## WX38　哪些变化真的发生

水在 16 个背景中全部提高减仓及时率，主压平均提高 1.76／1.73 个百分点。仅对 J01 做 D25，按同日、同币和同类任务较小请求额配平，主成本由 90.45% 升至 92.30%，压力成本由 90.43% 升至 92.21%。这只是退出兑现，不能推断自动获得下一仓收益。延迟一个决策仍改善成交，但单独改报价的终值反而落后 1.49%／1.74%。

木的例子说明先要验证主责。解除 J49 对新增的限制，修复期平均每期贡献在入篮前多 1.06 基点，入篮后反而少 2.93 基点。火也跨段反向，JV04 的扩张期贡献从每期 −0.80 基点变为 +3.97 基点。全期增益不能取代分期证据。

土的干预令金的最差 5% 平均损失降低 0.71／0.70 个百分点。双成本各 9 个主窗口都同向，校正后 p 约 0.029。按平均总名义线性缩放净收益再比较，尾损改善约剩 0.34／0.33 个百分点。该对照不含重新成交。土自身的水下改善在压力成本下仅 8/9，校正后 p 约 0.234，且大幅牺牲终值，不能由此确认完整相生关系。

金的 JD03 在两成本各 9 个窗口都降低尾损，但等名义后全窗平均改善略为负。它在入篮后使修复期平均贡献少约 3.21／3.23 基点。土与金的四格交互在主压下令额外尾损改善比单项相加少约 0.085／0.077 个百分点。十条关系中只有土对金这一项在两档成本均通过主窗口的方向检验，没有足够证据把它当成通用交易规则。

## 收益与反证

TABLE

上表为主成本／压力成本。终值差相对正式 J01，日历回撤和次数按各自前高计算，Calmar 按共同收盘。WF 为全窗事后终值最高，两个时期主成本相对 J01 为 +1.18%、+4.95%，压力成本为 −0.44%、+5.00%。WFE 加上 JD03 后，主成本最大回撤降至 21.78%，压力终值落后 J01 0.95%。全部开关同时启用的主压终值分别少 39.38%、37.28%。

WF 在 126 期首尾胜率为主成本 80%／80%，压力 80%／70%，252 期为 60%／80% 与 80%／60%。但 32 组八块 PBO 为 91.43%，前三正贡献段占 66.34%／73.92%。保留 F 资金结构，仅撤销 W 贡献最大的三个阶段后连续重放，WF 相对 F 的优势由 +2.31%／+1.75% 缩至 +0.087%／−0.166%。若按 WF 相对 J01 的账面差额直接剔除前三段，剩 +0.95%／−0.65%，后者没有重新调拨。WF 延迟时相对 J01 仍正，但相对同样延迟的 F 落后 1.46%／1.76%。不能用上游策略的收益掩盖执行层失效。

## WX39　在哪个阶段改动更值得

按双核心等权对数价格的 21/63 均线，在修复、扩张、转弱、收缩分别对报价、解除新增限制、利润保护、防守进行一次局部改动。每个阶段从原始状态独立重放，计入阶段外损益。J01 与全程 JV04 分别作底座。解除新增限制以同底座 J49 为参照，其他均以未开启该措施的底座为参照。JV04 含跨期资金份额，未把它按天切换。共 32 组、64 条路径。两种成本和两段时期都满足主责改善、终值提高、最大回撤不升、尾损不升和压力不升的方案为 0 组。

以 J01 为底座，仅扩张期开 D25 的主压终值领先 2.09%／1.73%，两段都提高成交与终值。无 HYPE 段最大回撤分别多约 0.00145／0.00139 个百分点，这是严格判据未过，经济差异极小。更重要的是按历史扩张频率均匀放松报价的对照反而领先 2.34%／1.99%。撤销最佳三个阶段重新成交后，扩张版仅剩 +0.047%／−0.092%，迟一天执行则为 −0.65%／−0.91%。均摊仅匹配预期报价强度，未逐笔配平名义。

以金为例。只在转弱期允许新增 JD03 保护，主成本下跌日少亏约 3.20 个相对净对数百分点，上涨日损失 3.21 个点，累计终值略低。若只看转弱期当期结果，会忽略后来解除保护的代价或收益。木也有同类问题，只在修复期解除新增限制，修复阶段相对 J49 多约 0.60 个净对数百分点，其余阶段少 1.21 个点，最终少 0.61%。

## 未来一段的指导能力

从第 252 期后使用此前的历史，将每项全程干预相对同底座的损益按状态分解。选两档都为正且较弱一档贡献最大的阶段，否则不提建议。下一完整 126 期读取该阶段独立连续重放的收益差，不把不同版本拼成可交易组合。主切法在 7 个完整时间段、每段 8 个问题中给出 50 次建议，20 次双成本净增，24 次主责双成本改善，8 次同时符合三类要求。末端对齐为 48、16、25、9 次。56 个问题不代表 56 个独立时间样本。前段 40 次建议中 14 次双成本净增，后段 10 次中 6 次净增。后段仅两个完整窗口。

全部是已见历史。没有新的独立前瞻，未完成全部候选的原生交易核验和完整准入，未授权更改正式策略。下一步最值得观察的是不改变目标的同币同单换仓卖出兑现，分别记录原价、模拟靠近价格、真实成交、未平、滑价和随后新仓风险。在积累新事件前，不继续调整历史报价比例。'''
GUIDE=r'''# 五行评价标准 v0.3　用干预决定哪些改动值得继续

## 用途

只用于研究诊断和否决。每项检查先写明主责、作用环节与可接受代价，再同时看其他四项和 J01 组合净结果。没有经过验证的相生顺序、综合分数或自动换仓指令。正式 J01 的退出义务、保证金和压力上限始终优先。

## 主责与对照

|职责|改善的方向|必做对照|本轮可用意见|
|---|---|---|---|
|水|同类减仓到下一收盘的兑现比例提高|同日同币同任务、成交价格、旧仓、新仓先成|换仓卖单靠近有稳定的成交改善。只列执行观察，不能提高资金配额|
|木|修复阶段参与改善且失败损失可控|首次参与、原有限制、恢复速度和成交分开|解除新增限制不保证木改善，不根据修复期总拖累直接加速|
|火|扩张阶段净贡献增加|等平均名义、跨时期和峰值压力|JV04 在两段表现反向，限制为增长观察|
|土|水下负担下降且盈利留存不受过度侵蚀|等名义的简单缩放、正常上涨损失和恢复代价|利润保护可作为保险量尺，不能默认各阶段持续开启|
|金|最差5%损失、深跌次数与极端压力下降|相同极端日、延迟、旧仓和追加保护的重复程度|JD03 需要先剔除降仓效应。与土同用时只计算额外改善|

## 四种周期的检查顺序

**修复期**　优先查水和木。先记录真实可收回的资金、未平库存和原限制，确认修改究竟能改变哪些订单。再看恢复前三期、五期与失败修复。不能把此前已经发生的损失当作可以挽回的收益。

**扩张期**　优先查火与水。把成交价格让步、卖出成功增加和继续持有收益放在同一账本。若均匀调整能达到相同效果，就不引入按周期切换的复杂度。

**转弱期**　优先查金和土。先测少亏幅度，再测过早退出及恢复代价。保护在该阶段启动，后续损益仍要算到整条路径。已有约束取严，避免重复缩减。

**收缩期**　先查水、金与再入条件。已成交释放额和仍在途的退出义务分开。暂停扩张的收益与错失反弹一起列示。阶段为诊断侧重点，不自动授予操作权限。

## 代价上限与否决规则

在相同上游配置、同一成本及同一时期下，逐期相对净对数收益拆为原版下跌日贡献与上涨日贡献。两者加总至少为零，才符合收益不降目标。能花的上涨代价至多为已验证的下跌日净改善，不能用事后少亏当作下一时点可用现金。执行或增长措施也需用完整路径的净增抵消代价。未获授权，不自行指定可以牺牲多少长期收益。

先看主责是否兑现，再查压力、尾损和峰值回撤是否恶化，最后比较 J01、同底座、简单调整和同等敞口。净收益不低与三项风险不差是本轮严格筛查，另保留原始差值，极小差异不解读为实质风险。两成本和两阶段共四格都须检查，不能用其中一个总分抵消另一个格子的失效。

相生要看到第一项干预确实改善自身，且第二项也有独立增量；相克要看到代价可重复，且不由名义变化或时段选择解释。机制相加与两机制同时运行的额外效果分列。交互为正可能只意味着两种保护限制了同一笔风险，并不等于组合比 J01 好。

可继续研究的最低条件是有可复核的作用路径、跨时段方向与足够独立事件。若只在一段出现，进入观察。若无法优于简单对照，退回复杂改动。正式采用仍需原抗过拟合标准、独立前瞻及用户确认。'''
HTML=r'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>WX38—39 五行干预与周期取舍</title><style>
*{box-sizing:border-box}body{margin:0;background:#f5f5ee;color:#153638;font:15px/1.75 system-ui,"Microsoft YaHei";font-variant-numeric:tabular-nums}header{background:#123c40;color:white;padding:26px max(4vw,calc((100% - 1170px)/2));border-bottom:4px solid #c99848}header small{color:#afdcd0}main{max-width:1200px;padding:15px;margin:auto}nav{position:sticky;top:0;background:#f5f5eef7;padding:8px 0;z-index:2}select{font:inherit;padding:6px;background:white;border:1px solid #9cb2ad;border-radius:5px;color:inherit;margin:4px 10px 4px 0}section,article{margin:10px 0;border-radius:10px;overflow:auto;background:white}article{padding:16px}h1{font-size:clamp(23px,4vw,36px);margin:5px 0}h2{font-size:21px;margin:25px 0 6px}table{min-width:100%;border-collapse:collapse;text-align:right;font-size:14px;white-space:nowrap}td,th{padding:8px 11px;border-bottom:1px solid #e4eae7}th{background:#dfece8}td:first-child,th:first-child{text-align:left}tr:hover{background:#fbf1de}.good{color:#087469}.bad{color:#ab4c24}.cards{display:flex;gap:10px;flex-wrap:wrap;margin:14px 0}.cards div{flex:1;min-width:145px;background:white;padding:12px;border-radius:9px}.cards b{display:block;font-size:22px;color:#067668}.sel{background:#e4f4ea}.hint{color:#527071;font-size:14px}summary{cursor:pointer;font-weight:650;color:#086f65}details{margin-top:15px}.lead{border-left:4px solid #027762;background:#e3efea;padding:12px}label{display:inline-block}svg{width:100%;min-width:660px}input{accent-color:#067667}
</style><header><small>QUANT　 /　 J01　 /　 WX38 — WX39</small><h1>改变一项能力，其他四项怎样变化？</h1>五行评价 v0.3　·　32 种组合　·　两种成本　·　独立前瞻 0</header>
<main><div class="lead">保留 J01。换仓卖单靠近提高了及时成交率，尚不能证明按扩张期调价优于均匀调价。全部开关都能在下方单独检查。</div>
<nav><select id="ph"><option value="all">全部历史</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select><select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="band"><option value="21">21/63</option><option value="5">5/21</option><option value="42">42/126</option></select></nav>
<h2>01　五行干预矩阵</h2><p class="hint">每行一次干预，平均其他四开关的 16 种背景。绿色指该项改善。格内括号为有改善的背景数。水、土、金以百分点计，木、火以阶段内每期净对数基点计，不能直接相加。均线切换只影响本节的阶段定义。</p>
<section id="matrix"></section>
<select id="role"><option value="water">水 · 换仓卖价靠近</option><option value="wood">木 · 解除新增限制</option><option value="fire">火 · 上行配额</option><option value="earth">土 · 利润保护</option><option value="metal">金 · 多周期防守</option></select>
<section id="stage"></section>
<details><summary>展开 16 组逐一对照</summary><section id="pairs"></section></details>
<h2>02　完整组合净值</h2><div id="checks"></div><div id="cards" class="cards"></div>
<section id="graph"></section>
<p class="hint">W 换仓调价，B 限制新增，F 上行配额，T 留存利润，E 多周期防守。B 勾选代表限制，矩阵里的木则是解除限制。曲线为相对 J01 的累计终值变化。主压成本独立。Calmar 按共同收盘，最大回撤按日历。</p>
<details><summary>全部 32 种回放</summary><section id="strategies"></section></details>
<h2>03　只在一个阶段改动，收益能否抵偿代价？</h2>
<select id="anchor"><option value="J">底座 J01</option><option value="F">底座 JV04</option></select><select id="which"><option value="water">水 · 调价</option><option value="wood">木 · 解除限制</option><option value="earth">土 · 增加留存</option><option value="metal">金 · 增加防守</option></select>
<section id="policy"></section><p class="hint">对照为同一底座，木以该底座叠加 J49 作对照。本节按 21/63 决策。下跌日、上涨日为相对净对数百分点，合计再复合为终值差。负的回撤或尾损变化代表风险下降。</p>
<h2>04　正面结果能否重复</h2>
<section id="stress"></section><section id="limits"></section>
<p class="hint">上表是 JV04＋卖价靠近。下表是 J01 只在扩张期调价的追加反证。均摊仅匹配预期日历力度，不能保证同样订单金额。</p>
<details open><summary>研究决定与完整证据</summary><article>NOTES</article></details>
<details><summary>五行评价标准 v0.3</summary><article>GUIDE</article></details></main>
<script>
const D=DATA,$=n=>document.getElementById(n),v=k=>$(k).value,set=(k,x)=>$(k).innerHTML=x,sel=(a,f)=>a.filter(r=>Object.keys(f).every(k=>r[k]===f[k]));
const f=(x,n=2)=>x==null||x===''?'—':(+x).toFixed(n),p=x=>f(100*x)+'%',log=x=>p(Math.expm1(+x)),cell=x=>'<span class="'+(x>0?'good':'bad')+'">'+f(x,3)+'</span>';
const cols=['water','wood','fire','earth','metal'],cn=['水','木','火','土','金'],roles=['调价','解除限制','上行配额','留存','防守'],names={repair:'修复',expand:'扩张',fade:'转弱',shrink:'收缩',always:'全部阶段'},factor='WBFTE';
const tab=(s,a)=>'<table><tr>'+s.split('|').map(x=>'<th>'+x+'</th>').join('')+'</tr>'+a.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table>';
set('checks',roles.map((t,i)=>'<label><input type="checkbox" id="x'+i+'" '+([0,2].includes(i)?'checked':'')+'>'+factor[i]+' '+(i===1?'限制新增':t)+'　</label>').join(''))
function draw(){
let cost=v('cost'),phase=v('ph'),band=v('band'),z={cost,phase,band},s=sel(D.effects,z)
set('matrix',tab('干预|水|木|火|土|金|相对终值几何均值',cols.map((source,i)=>[cn[i]+' · '+roles[i],...cols.map((target,j)=>{let r=sel(s,{source,target})[0];return cell(+r.avg*([1,2].includes(j)?10000:100))+' ('+r.plus+')'}),log(sel(s,{source,target:'net'})[0].avg)])))
set('stage',tab('阶段|共同期|连续组|下跌及平盘日|上涨日|净对数贡献点|正贡献背景数',sel(D.reg,{...z,role:v('role')}).map(q=>[names[q.stage],q.days,q.groups,...[q.down,q.up,q.total].map(t=>cell(100*t)),q.positive+'/16'])))
set('pairs',tab('对照|改动|水|木|火|土|金|终值差',sel(D.pairs,{...z,source:v('role')}).map(r=>[r.base,r.target,...cols.map((k,i)=>cell(+r[k]*([1,2].includes(i)?10000:100))),log(r.net)])))
let key=Array.from(factor).filter((k,i)=>$('x'+i).checked).join('')||'J',a=sel(D.metrics,{cost,phase}),r=a.find(x=>x.key===key);
set('cards',[['组合',key],['年化',p(r.cagr)],['最大回撤',p(r.dd)],['超过15%回撤',r.n15+' 次'],['相对 J01',p(r.relative)]].map(x=>'<div>'+x[0]+'<b>'+x[1]+'</b></div>').join(''))
let [l,h]=phase==='pre'?[0,982]:phase==='post'?[982,1300]:[0,1300],u=D.lines[cost][key].slice(l,h+1),y=u.map(t=>t/u[0]-1),m=Math.max(.005,...y.map(Math.abs));
set('graph','<svg viewBox="0 0 970 230"><path stroke="#99b4ab" d="M100 105H935"/><text x="10" y="25">'+p(m)+'</text><text x="10" y="190">'+p(-m)+'</text><polyline fill="none" stroke="#067868" stroke-width="2" points="'+y.map((q,i)=>(100+835*i/(h-l))+','+(105-80*q/m)).join(' ')+'"/><text x="100" y="216">'+D.ds[l]+'</text><text x="826" y="216">'+D.ds[h]+'</text></svg>')
set('strategies',tab('组合|年化|最大回撤|相对终值|超10%|超15%|超20%|夏普|Calmar',a.map(q=>[q.key,p(q.cagr),p(q.dd),p(q.relative),q.n10,q.n15,q.n20,f(q.sharpe),f(q.calmar)])))
set('policy',tab('阶段|对照|下跌日|上涨日|相对对照|相对 J01|回撤变化点|尾损变化点|通过',sel(D.policy,{cost,phase,anchor:v('anchor'),role:v('which')}).map(r=>[names[r.stage],r.reference,cell(r.down*100),cell(r.up*100),p(r.vsOwn),p(r.vsJ),f(100*r.maxdd,4),f(100*r.es,4),+r.full?'是':'否'])))
let lab={normal:'正常',delay:'推迟一个决策',half:'半成交',stuck:'旧仓受阻',thin:'低量',cross5:'穿价 5 bp'};
set('stress',tab('执行场景|相对 J01|相对 JV04|及时率增量点|最大回撤',sel(D.wf,{cost,phase}).map(r=>{let a=sel(D.paired,{cost,phase,case:r.case})[0];return [lab[r.case],p(r.relative),p(a.relative),f(100*a.delta,3),p(r.dd)]})))
let qn={expand:'只在扩张期',uniform:'均摊力度',lag:'前一期状态',fast:'5/21',slow:'42/126',back:'旧63期状态',omit1:'撤回最佳段',omit3:'撤回前三段'};
set('limits',tab('报价试验|相对 J01|最大回撤|及时率增量点',sel(D.ext,{cost,phase}).map(q=>[qn[q.key],p(q.relative),p(q.dd),f(q.paired*100,3)])))}
for(let k of ['cost','ph','role','band','anchor','which','x0','x1','x2','x3','x4'])$(k).onchange=draw;draw()
</script></html>'''
def sel(a,**kw):return [r for r in a if all(r[k]==str(v)for k,v in kw.items())]
def render(s):
    h=''
    for t in s.split('\n\n'):
        if t.startswith('|'):
            a,_,*rows=t.splitlines()
            h+='<section><table>'+''.join('<tr>'+''.join('<td>'+escape(q)+'</td>'for q in r.strip('|').split('|'))+'</tr>'for r in [a]+rows)+'</table></section>'
        else:h+=('<h3>'+escape(t.lstrip('# '))+'</h3>')if t.startswith('#')else'<p>'+escape(t)+'</p>'
    return h
def run():
    packs=[A,B,C,G,X,Z39];seals={p.name:verified(p)for p in packs}
    E.mkdir(exist_ok=True);p=read_json(G/'protocol.json')
    p.update(strategy_id='Z8.WX38-39-guide',strategy_version='0.3.0',data_visibility=dict(parent=seals.copy(),script=digest(Path(__file__))))
    p['parameters'].update(audit='检查所有开关在预设方向上跨成本、跨阶段的同号与重复性。仅校正方向不推定净收益或准入。形成按阶段的真实干预与代价表。')
    freeze(E,p)
    tests=data(B,'test');eff=data(B,'effects');windows=data(B,'windows')
    links=[]
    for i,j0,s in edges+[(k,k,1)for k in range(5)]:
        x=names[i];y=names[j0];tt=sel(tests,source=x,target=y)
        def same(key):
            a=sel(eff,source=x,target=key,band=21)
            return all(float(q['avg'])*(1 if key==x else s)>1.e-10 for q in a)
        stable=[]
        for anchor in ['head','tail']:
            for c in cost:
                a=sel(windows,source=x,target=y,anchor=anchor,cost=c,width=126)
                stable.append(sum(float(q['avg']or 0)*s>1.e-10 for q in a)/len(a))
        links.append(dict(source=x,target=y,sign=s,own=int(same(x)),desired=int(same(y)),tests=int(all(float(q['adjusted'])<.05 for q in tt)),
            ownTests=int(all(float(q['adjusted'])<.05 for q in sel(tests,source=x,target=x))),worstWindow=min(stable)))
    rowsave(E,'evidence.csv',links)
    trials=data(G,'bounds');assert not any(int(q['all4'])for q in trials)
    finish(E,dict(forward=0,orders=False,new_champions=0));seals[E.name]=verified(E)
    metrics=sel(data(B,'metrics'),case='normal');ds=np.load(study/'clock.npz')['dates'].tolist()
    table='|组合|年化|日历回撤|超过15%次数|相对 J01 终值|\n|---|---:|---:|---:|---:|\n'
    for k in ['J','W','B','F','T','E','WF','WFE','WBFTE']:
        pair=[sel(metrics,phase='all',cost=c,key=k)[0]for c in cost]
        table+='|'+k+'|'+'|'.join('／'.join(q[t]if t=='n15'else format(float(q[t]),'.2%')for q in pair)for t in ['cagr','dd','n15','relative'])+'|\n'
    note=TEXT.replace('TABLE',table.rstrip())
    versions=[read_json(p/'protocol.json')for p in packs+[E]]
    report=note+'\n\n## 编号与复现\n\n基线 '+j1+'。\n\n'+'\n\n'.join(p['strategy_id']+'@'+p['strategy_version']+'　'+'、'.join(str(k)+' = '+v if isinstance(v,str)and v.startswith('Z8.')else k for k,v in p['variants'].items())for p in versions)
    state=dict(goal='验证跨职责作用与周期干预的真实代价',evidence=seals,baseline=j1,completed=list(seals),forward=0,orders_enabled=False,
      result='报价干预改善及时率。利润留存对尾损有保护但损失终值。阶段归因选出的修改没有稳定兑现。',negative='WF过度集中。扩张期干预不优于全期均摊。没有四格全过的阶段改动。',
      limits='已见历史，执行和信用代理，后段仅2个完整126期。',standard='v0.3 研究诊断与否决',watch=['D25同币同单','WF真实增量'],qualified=[],
      next='不改正式报价。先核对新增独立换仓事件，按相同请求记录成交、价格让步、旧仓及新增峰值压力。')
    atomic_write(E/'report.md',report.encode());atomic_write(E/'standard.md',GUIDE.encode());atomic_write(E/'state.json',canonical(state))
    d=dict(effects=eff,pairs=data(B,'pairs'),reg=data(B,'regimes'),metrics=metrics,ds=ds,policy=data(G,'outcomes'),wf=sel(data(X,'summary'),key='WF'),paired=sel(data(X,'water'),key='WF'),ext=sel(data(Z39,'scores'),scenario='normal'),
           lines={c:{label(i):(read(c,i)['nav']/read(c,0)['nav']).round(9).tolist()for i in range(32)}for c in cost})
    doc=HTML.replace('NOTES',render(note)).replace('GUIDE',render(GUIDE)).replace('DATA',json.dumps(d,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    dest0=cat(E);atomic_write(dest0/'WX38-39.html',doc.encode());atomic_write(dest0/'WX38-39.binding.json',canonical(dict(seals=seals,code=digest(Path(__file__)),html=digest(dest0/'WX38-39.html'),report=digest(E/'report.md'),state=digest(E/'state.json'),standard=digest(E/'standard.md'))))
    print(dest0,len(doc))
if __name__=='__main__':run()
