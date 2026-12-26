"""WX18/19: generate a standalone, read-only Chinese archive without external dependencies."""
from .z8_wx19_context import *
import json
from html import escape
NOTES=r'''# WX18 和 WX19　资金、风险与盈利是否在三仓之间接续

## 研究决定

保留正式 J01。最清晰的联系发生在核心退出与第三仓增加敞口之间。加密完成净减仓后，第三仓接下来五期更容易扩仓，但随后 21 期利润贡献没有同步提高。两大核心的火退也没有稳定引出另一仓的木。观察到仓位接续，并不足以把一个资产的势能自动转给另一个资产。

六个方向均未通过事前冻结的跨期预测验收。本轮只复核既有账本和市场时钟，没有新建资金配置策略、改变正式检阅或执行委托。没有独立前瞻，不把本轮历史外推当作已验证规律。

## WX18　三仓同时运行，各自有自己的周期

复用 2021-10-06 至 2026-12-10 的 1,300 个纽约共同收盘收益。2025-09-05 收盘划分无 HYPE 的 982 期与有 HYPE 的 318 期。7.5 万 U 固定执行规模，状态连续，净收益复合为指数。主压成本分别为 10／30 基点，加密模拟成交量参与上限 1%／0.5%。每日按真实模拟仓位、已到达估值时点的成交、资金费与预留核对。净值与日历路径同上轮逐日相等。

加密外部篮子为当时入篮币等权对数变化，半导体用 SOXX、SMH 几何均价，第三仓用 LLY、GLD、SLV、BNO、SPCX、ANT 中已连续两个收盘有报价者等权对数变化。上市前不补收益。固定三币和固定四种较早资产只替换市场特征，不改变实际账本。第三仓指数只表示外部环境，不等同于其持仓收益。沿用 WX15 确认转折，各级使用当时已完成的日、周、月行情，周与月未收完时保持前值。账户活动按共同收盘后的完整日、周、月核算。两类时钟可有不同截止日。

主成本已具备一期历史的 1,299 个观察日中，日周月方向不一致的比例，加密为 70.90%，V7 对应市场为 57.66%，第三仓对应市场为 54.58%。多周期分歧十分常见。日周月同上并不意味着每个仓都应该扩大风险，仓位许可与盈利来源仍各自独立。

水看近期净退出是否兑现以及未平负担，木看本期净增名义，火看近期对数收益贡献为正，土看近期正峰值利润保留至少一半，金看本期净减仓要求。水、火的记忆分别按最近五日、一周、一个月，土用 21 日、四周、三个月。多项可以同时出现，也可以全部不出现。对数贡献按当期子仓净损益比例分配组合对数变化，可逐期加回组合净值，未假设各仓拥有独立可复投本金。

加密由逐笔成交确认；长窗 V7 只能看三腿绝对目标的变化，含价格漂移和授权倍率；第三仓用次日开盘代理及净回收上限。V7 长窗 1,279 个日级观察中有 1,267 次满足水的布尔条件，59 个完整月度观察中全部满足，区分力很低。主预测保留净收缩金额，另按去除份额与增强倍率的名义比例做敏感性。原生合约重叠只有 2026-07-29 至 12-10 的 94 期，主成本加密、V7、第三仓的下一共同收盘前减仓兑现率分别为 86.97%、93.87%、98.89%。模拟无法复原真实排队和跨场所到账。

## 本金真的去了哪里

上游本金账本先按各自净收益计算份额的自然漂移，再对照原规则的调拨记录。主压只有五个主动调拨生效日。2023-07-05、2026-01-05、2026-07-02 调向加密；2024-01-03、2025-09-03 调向 V7。两次调拨后，接收仓在随后五期没有净扩仓。2026-01-05 加密份额由约 13.19% 升至 44.28%，随后五期净新增仍为零。份额是核心内部口径，不能直接当作全账户名义目标。2025-09-03 的后续表现跨越 HYPE 入篮事件，不单独归入前段。

第三仓主成本平均预留为总本金的 17.06%，实际名义占用平均 12.56%。285 次出现旧占用高于当期目标，按模型可确认净回收约为累计需求的 99.48%。只有 163 个时点的回收和下一次核心预算扩大同时出现，按较小金额配对约 85.19 万 U。再按当时两核心份额分配并对照各自下一期净新增，最多约 27.44 万与 20.86 万 U 有金额重叠。这些是跨期累计的对应上限，同一笔本金可以多次循环。没有证据将其认定为真实转账。原账本同次结算回投为零，旧仓及在途不能重复占用。

## WX19　火衰之后，谁来接续

对来源仓上期有火的日子，比较本期火退与仍有火；对减仓则比较来源仓期初有持仓且完成净退出与没有对应退出。接收仓按当期是否持仓、周方向与火的状态分层。每层按两组中较小的样本量加权。以随后的五个共同期是否净增仓、21 期是否赚钱及对组合的净对数贡献为目标。出发时钟另列周、月；不同时间跨度的结果不能重复计票。

主成本加密火退的 106 个有效日后，V7 五期净增仓率 39.62%，可比对照 44.93%，相差 −5.31 个百分点。V7 火退的 141 个有效日后，加密为 33.33% 和 33.82%，相差 −0.49 个百分点。两项 126 期块区间都跨零。

V7 火退后加密 21 期净对数贡献增加约 2.13 个对数百分点，压力成本增加 1.73 个。主成本 126 期块区间约为 +0.42 至 +4.21。但同一现象在无 HYPE 与有 HYPE 段分别为 +2.09 与 −0.18 个对数百分点，压力成本为 +1.32 与 −0.21。只用不重叠事件或换到月级，结果也不稳定。月级仅 12 个火退起点。没有据此把 V7 收缩当成加密加仓指令。

## 额度接续最清楚的地方

加密净退出兑现后，第三仓未来五期净增仓概率从 30.26% 到 39.85%，主压差分别 +9.59 与 +7.97 个百分点。主成本 126 期时间块的 95% 区间约 +2.78 至 +15.20；无 HYPE 和有 HYPE 段分别 +7.28 与 +13.80。删去任一已覆盖年份方向仍为正。原生短窗也出现同方向，未经分层的 42 个净退出日后为 52.38%，其他为 29.79%，但该短窗与长窗有重叠。

把第三仓当时是否有承接空间加入匹配，主成本五期差距缩至 +5.85 个百分点；再比较当时是否已经计划扩仓，缩至 +3.75 个点，区间为 −4.30 至 +10.75。首期差由 +15.05 降至 +0.32 个点。该对照包含可能的传导渠道，只用于分解。第三仓随后 21 期净对数贡献差主压约为 0.00 与 −0.01 个对数百分点，未显示更好的投资机会。

第三仓净退出后 V7 五期名义增加概率高约 7.44 个百分点，但按 V7 自身本金和倍率归一后差约 −1.12 个点。两者的起点覆盖略有不同。V7 在之前五期已经有增加倾向，不能仅依先后顺序判断资金直接流动。

## 两核心同火与同金

第 126 期后保留当时已知且后续不跨段的 1,134 个主成本日级起点。两核心近期都对账户有正贡献时，平均总名义为 93.06%；只有一仓有火时为 77.81%。随后 21 期平均日历最大回撤为 10.43% 与 9.83%。原始差异伴随仓位差异。按期初总名义、合成周方向和第三仓有无库存匹配后，回撤为 10.44% 与 10.74%，差异的时间块区间跨零。换成名义与压力分位匹配，结果同样不稳。双火时压力值得观察，不能从现有数据推出必须统一减仓。

两核心同时出现净减仓要求后，第三仓五期增加概率为 38.70%，仅一个核心净减仓时为 40.36%。无 HYPE 段两组相差 −7.56 个百分点，有 HYPE 段相差 +14.55 个点，方向反转。按同预留现金归因，未来 21 期第三仓的对数增量分别约 +0.26 与 +0.45 个对数百分点，组间差的区间跨零。既没有可靠证据支持双金就扩大第三仓，也没有可靠证据支持同步清空。

第三仓整体表现与双金择时是两个问题。固定主压两档各自已实现的核心损益、全部预留与缩放成本，仅将第三仓资产交易净损益置零。实际账本相对同预留现金的全期累计终值差为 +53.44%／+43.50%，不含释放给核心重新使用的机会成本。主成本 57 段完整持有中 31 段相对同预留现金为正，中位持有 6 期。后段只有 14 个完整持有段，6 段为正；前三大正贡献占其正贡献合计的约 99%，去掉后净值归因转负。不能把长期历史贡献直接外推到新增调拨。

## 上轮流转完成后的放缓

复现 WX17 的 59 个双核心确认转强起点，先观察 21 期，再看后 21 期。旧混合定义下完成与未完成组的组合平均收益差为 −12.33 个百分点，对数差为 −10.64 个点，其中 V7 为 −8.77。按两组事后平均名义和单位名义对数贡献拆分，V7 这一项约 −1.15 来自敞口差，−7.63 来自单位名义表现差。只是会计分解，不是因果归因。

同样的 59 个起点，改成加密、V7、第三仓独立活动，分别有 25、48、32 次走完。随后组合简单收益差分别为 −2.73、+0.10、−2.66 个百分点。换成固定日期网格，V7 的差又变成 −11.73 个点。入篮后 V7 样本 16 个，只有一例未完成，且长窗水的代理接近恒真。旧现象不能推出某个核心自身势能耗尽。

## 能否在当时看出来

从第 504 期开始，每 126 期更新，扩展训练和最近 504 期滚动训练并列。所有训练标签在测试首日之前已经结束。比较接收仓自身市场和账户、共同压力及预留信息，再加来源仓市场、账户或两者。对未来五期净增、未来 21 期盈利方向、贡献大小与双向市场空间分别报告误差。主窗口 756 个起点，另列 37 个不重叠观察、前后段及固定篮子敏感性。

主成本扩展训练下，六个方向加入全部跨仓信息后，五期净增仓方向误差与 21 期盈利方向误差都没有下降。改用只看条件分组的简化预测时，加密退出对于第三仓扩仓预测误差有约 0.46% 的相对改善，但盈利方向误差反而增加约 3.37%。无法证明可以提前利用跨资产势能转移。窗口重复、市场状态和原规则的机械约束，都是限制。

## 下一步与权限

五行在各仓承担不同任务。水是否可用、木能否形成、火能否持续、土能否留住收益、金能否收回风险，应分别检查。WX20 若继续，应以旧义务优先、确认流动性与独立机会为前提，将“可承接额度”和“是否值得承接”分开。先验证条件价值，再谈改变配额。没有依据把同日退守直接转换成另一仓加仓。

本次按研究测量立项，未生成新的交易策略，故不报告新策略的 PBO 或 DSR。原生退出首版核对发现第三仓原收盘和开盘计价不能直接相减，统一到开盘价格后恢复，长窗两档原始文件逐项一致。V7 退出在原生短窗按锚价，第三仓按开盘价，各仓内部看比例。无真实账户划款、当日仓位检阅或委托。'''
HTML=r'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>WX18—19 · 三仓五行与跨资产接续</title><style>
:root{--ink:#192f35;--muted:#516970;--teal:#007a6a;--line:#d7e0df;--paper:#f5f5ef;--amber:#be5e2a}*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.65 system-ui,"Microsoft YaHei";font-variant-numeric:tabular-nums}header{background:#14383c;color:white;padding:2rem max(4vw,calc((100% - 1200px)/2));border-bottom:4px solid #cc994b}header small{color:#ade0d4;letter-spacing:1px}h1{font:600 clamp(25px,4vw,40px)/1.4 system-ui;margin:.45rem 0}main{max-width:1260px;padding:0 24px 36px;margin:auto}h2{font-size:21px;margin:25px 0 8px}h3{margin:13px 0 6px}p{margin:.4rem 0 1rem}.hint,small{color:var(--muted)}nav{position:sticky;top:0;background:#f5f5eff5;z-index:2;padding:10px 0;border-bottom:1px solid var(--line)}label{display:inline-block;white-space:nowrap;margin:3px 13px 3px 0}select,button{background:white;font:inherit;border:1px solid #a3bdb6;border-radius:6px;padding:5px;color:inherit;max-width:100%;cursor:pointer}button{padding-inline:.7rem}button:hover,select:hover{border-color:#047666}.card,section,details{background:white;border-radius:11px;overflow:auto;margin:10px 0}details{padding:12px}summary{cursor:pointer;font-weight:650}.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin:15px 0}.tiles div{background:white;border-radius:9px;padding:11px}.tiles b{display:block;font-size:22px;color:var(--teal)}.two{display:grid;grid-template-columns:1fr 1fr;gap:15px}.two>div{min-width:0}table{border-collapse:collapse;text-align:right;min-width:100%;white-space:nowrap;font-size:14px}td,th{padding:7px 11px;border-bottom:1px solid #e7ecea}th{background:#e3edeb}td:first-child,th:first-child{text-align:left}tr:hover{background:#faf3db}tr.pick{background:#def3ed}b{color:var(--teal)}svg{width:100%;min-width:720px;display:block}svg text{fill:var(--muted);font:14px system-ui}svg .hl{font-weight:650;fill:var(--ink)}article{max-width:970px}.bar{display:flex;min-width:100%;height:13px;border-radius:9px;overflow:hidden;background:#ddd}.bar div{height:100%}.panel{padding:13px}.chips{display:flex;gap:9px;flex-wrap:wrap}.chips b{border-bottom:3px solid;padding:2px 8px}#selected{max-width:min(620px,100%)}.empty{padding:14px;color:var(--muted)}@media(max-width:780px){main{padding:0 12px 20px}.two{display:block}nav{position:relative}}

.flowbits{display:inline-flex;gap:4px;margin-left:6px}.flowbits i{font-weight:640;font-style:normal;padding:0 4px;border-radius:4px;background:#f0f3f4;color:#a5b0b5}.flowbits i.on{color:white}.cursor{display:grid;grid-template-columns:auto minmax(120px,1fr) auto;gap:12px;align-items:center}.cursor input{accent-color:#08796a;width:100%}tr.sel{background:#d9f0e9;font-weight:600}.lead{padding:14px;background:#e2f1eb;border-left:5px solid #007a6a;margin:15px 0}th{background:#e8eeed}.loss{color:#9f4723}.plus{color:#006157}
</style>
<header><small>QUANT　 /　J01　 /　WX18 — WX19　　 2021-10-06 — 2026-12-10</small>
<h1>一仓退守，另一仓能接住什么？</h1>调拨、名义变化与盈利贡献分开记录。三仓各自有周期，五种活动可以并存。</header>
<main><nav>
<label>成本 <select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select></label>
<label>区间 <select id="phase"><option value="all">全部历史</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select></label>
<label>时钟 <select id="tf"><option value="D">日</option><option value="W">周</option><option value="M">月</option></select></label>
<label>起点 <select id="cause"><option value="fade">火退</option><option value="metal">金 · 净减仓</option><option value="release">金水 · 净退出兑现</option></select></label>
<label>方向 <select id="pair"></select></label></nav>
<div class="lead" id="tip"></div><div id="tiles" class="tiles"></div>
<h2>01　三仓各自的状态</h2>
<label>历史日期 <select id="jump"></select></label><span id="asof"></span>
<div class="cursor"><button id="prev">前一期</button><input id="time" type="range" step="1"><button id="next">后一期</button></div>
<section id="state"></section><section id="lines"></section>
<p class="hint">箭头为各自市场方向，色块为截至该收盘的账户活动。水看近期净退出与剩余义务，木看净新增，火看近期盈利，土看留存，金看净减仓要求。灰色表示未出现，缺为预热不足。金额为名义占本金比例，允许超过 100%。</p>
<details><summary>哪些周期一致，哪些背离？</summary><section id="reg"></section><section id="cross"></section></details>
<h2>02　能接到敞口，能接到利润吗？</h2>
<section id="pairs"></section><p class="hint">每一行是在接收仓已持有与否、周级方向和火的状态相同时，与未发生该事件的对照相比。下列五期和二十一期均指共同交易日。增仓概率差用百分点，贡献差用组合净对数百分点。周、月只算结账起点。V7 的长窗加减仓为目标代理。</p>
<section id="routes"></section><section id="statepairs"></section>
<p class="hint">上表保留三个区间的可比结果。下表固定日级，仅火退和净退出按接收仓周月组合及当期是否有木再拆分，条件有交集。样本少时只看覆盖。</p>
<h2>03　两核心同火与同金</h2><section id="joint"></section><section id="risk"></section>
<p class="hint">第一表从第 126 期后比较两个核心同时出现与只有一个出现。先按组合总名义、双核心周级方向和第三仓有无占用分层。现金差在相同预留、相同核心交易与费用下，单独量出第三仓交易贡献。第二表限定日级，按此前名义与压力分位再复核，区间为 126 期连续块重抽。</p>
<h2>04　沿资金账本核对</h2><section id="capital"></section><section id="bridge"></section>
<p class="hint">前表是上游份额发生主动调拨的五次历史记录，前后为加密份额。名义增加与本金划转分开计。下一张表分列第三仓归还和核心新需求的重叠上限，不能解释为真实转款。</p>
<section id="third"></section><section id="native"></section>
<p class="hint">原生仅 2026-07-29 至 12-10，固定显示两档成本中所选一档。成交按下一共同收盘前的模拟数量计算。第三仓收回在常规开盘代理下观察，未给同日新增提前放行。</p>
<h2>05　重新检验上一轮的流转</h2>
<label>观察起点 <select id="anchor"><option value="mix">双核心转强</option><option value="own">各自转强</option><option value="grid">独立日期网格</option></select></label>
<label>样本 <select id="apart"><option value="0">全部</option><option value="1">前后 42 期不重叠</option></select></label>
<section id="seq"></section>
<p class="hint">前 21 期判定是否按水木火土金水走完，后 21 期计算两组差。各分仓为净对数贡献差，能相加。WX17 旧定义混合了加密仓与组合状态，不使用各自转强起点。V7 的水高度饱和，需谨慎解释。</p>
<h2>06　跨仓信息能否提前识别势能？</h2>
<label>历史训练 <select id="train"><option value="0">扩展</option><option value="504">最近 504 期</option></select></label>
<section id="oos"></section><p class="hint">日级模型同时加入来源仓的市场周期和账户活动，相对只有接收仓及共同信息时的误差改善。正值为改善，负值为恶化。双向空间为接收市场未来高低点相对起点的幅度，收益贡献来自原 J01；二者不能混用。</p>
<details open><summary>判断、数据口径与失败记录</summary><article>%%NOTES%%</article></details></main>
<script>const D=%%DATA%%;
const $=id=>document.getElementById(id),ok=x=>x!==undefined&&x!==null&&x!=='',num=(x,d=2)=>ok(x)?(+x).toFixed(d):'—',p=x=>ok(x)?num(+x*100)+'%':'—',pt=x=>ok(x)?num(+x*100):'—',money=x=>ok(x)?Math.round(x).toLocaleString('zh-CN'):'—',N={crypto:'加密',v7:'V7',third:'第三仓',WX17:'WX17 混合'},syms=['crypto','v7','third'],role='水木火土金',colors=['#307ca8','#188569','#cc532a','#a47d20','#58648a'],idpair=q=>q.source+'-'+q.receiver,caption=q=>N[q.source]+' → '+N[q.receiver],test=q=>q.cost===$('cost').value&&q.phase===$('phase').value;
const empty='<div class="empty">当前条件下没有可用观察。</div>';
function table(id,head,rows){$(id).innerHTML=rows.length?'<table><thead><tr>'+head.split(' ').map(v=>'<th>'+v+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr class="'+(r[0]===caption(D.pairs.find(q=>idpair(q)===$('pair').value))?'sel':'')+'">'+r.map(v=>'<td>'+(ok(v)?v:'—')+'</td>').join('')+'</tr>').join('')+'</tbody></table>':empty}
function bits(code){if(code<0)return '缺';return '<span class="flowbits">'+Array.from(role).map((s,i)=>(code&(1<<i))?'<i class="on" style="background:'+colors[i]+'">'+s+'</i>':'<i>'+s+'</i>').join('')+'</span>'}
function settings(){const s=D.spans[$('phase').value];return [Math.max(21,s[0]),s[1]-($('phase').value==='pre'?1:0)]}
const arrow=n=>n>0?'↑':n<0?'↓':'·',sg=(n,d=2)=>ok(n)?'<span class="'+(+n>=0?'plus':'loss')+'">'+(+n>0?'+':'')+num(+n*100,d)+'</span>':'—';
function portrait(){
 const c=$('cost').value,i=+$('time').value,data=D.trace[c],tf=$('tf').value,d=D.ds,[l,h]=settings();
 $('asof').innerHTML='<b>'+d[i]+'</b>　原账本历史收盘';
 table('state','仓位 日 周 月 名义 近5期贡献 近21期贡献',syms.map((s,j)=>[N[s],...['D','W','M'].map(q=>arrow(D.sides[q][i][j])+bits(data.flags[q][i][j])),p(data.gross[i][j]),sg(data.cum[i][j]-data.cum[i-5][j]),sg(data.cum[i][j]-data.cum[i-21][j])]));
 let left=Math.max(l,Math.min(i-63,h-126)),right=Math.min(h,left+126);
 let x=t=>125+898*(t-left)/Math.max(1,right-left),w=x(left+1)-125,s='<svg viewBox="0 0 1070 325" aria-label="各仓市场方向和五行活动">';
 const txt=(u,v,t)=>'<text x="'+u+'" y="'+v+'">'+t+'</text>',rect=(x,y,w,h,c)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'"/>';
 for(let j=0;j<3;j++){
  let y=21+91*j;s+=txt(10,y+28,N[syms[j]])+txt(10,y+49,'方向 / 五行');
  for(let t=left;t<=right;t++){
    let a=data.flags[tf][t][j],dir=D.sides[tf][t][j];
    s+=rect(x(t),y,w,14,dir>0?'#a1d8c8':dir<0?'#f2c4a9':'#dedede');
    for(let n=0;n<5;n++)s+=rect(x(t),y+18+n*11,w-.18,9,a<0?'#d2d7d9':a&(1<<n)?colors[n]:'#f0f2f2')
  }
 }
 s+='<line x1="'+x(i)+'" x2="'+x(i)+'" y1="10" y2="285" stroke="#172f30" stroke-width="1.4"/>'+txt(120,307,d[left])+txt(378,307,'绿底向上，浅橙向下　五行按水木火土金依次排列')+txt(938,307,d[right])+'</svg>';
 $('lines').innerHTML=s
}
function render(){
 let c=$('cost').value,h=$('phase').value,t=$('tf').value,ev=$('cause').value,pair=$('pair').value,[l,r]=settings();
 const select=q=>test(q)&&q.clock===t&&q.cause===ev;
 let row=D.pairs.find(q=>select(q)&&idpair(q)===pair);
 $('tip').innerHTML='<b>'+caption(row)+'</b>　'+({fade:'来源仓由火转为无火，对照为仍有火。',metal:'来源仓计划净收缩，与此前有持仓但本期未收缩的日期比较。',release:'来源仓净收缩、已退出且无卖单缺口。对照为此前有持仓但未出现同类退出。'}[ev])+'　所有变化均为历史组间差。';
 $('tiles').innerHTML=[['起点数',row.treated],['匹配量',row.common],['5 期净增仓差 · 点',sg(row.increase_delta)],['21 期盈利概率差 · 点',sg(row.profit_delta)],['21 期对数贡献差 · 点',sg(row.credit_delta)]].map(([a,b])=>'<div>'+a+'<b>'+b+'</b></div>').join('');
 $('time').min=l;$('time').max=r;if(+$('time').value<l||+$('time').value>r)$('time').value=r;
 $('jump').innerHTML='<option value="'+r+'">区间末</option>'+D.money.filter(q=>q.cost===c&&+q.i>=l&&+q.i<=r).map(q=>'<option value="'+q.i+'">'+q.day+' 调拨</option>').join('');
 $('jump').value=String(+$('time').value);portrait();
 table('reg','仓位 期数 水 木 火 土 金 两种及以上',D.cover.filter(q=>test(q)&&q.clock===t).map(q=>[N[q.sleeve],q.n,q.water,q.wood,q.fire,q.earth,q.metal,q.concurrent]));
 table('cross','市场 日周月状态 共同期 连续段 平均名义 日均对数贡献',D.cross.filter(test).map(q=>[N[q.sleeve],{up:'同上',down:'同下',conflict:'分歧'}[q.context],q.n,q.runs,p(q.nominal),p(q.daily)]));
 table('pairs','路径 起点 对照 匹配 增仓率 对照率 增仓差 盈利概率差 对数贡献差',D.pairs.filter(select).map(q=>[caption(q),q.treated,q.base,q.common,p(q.increase_yes),p(q.increase_no),sg(q.increase_delta),sg(q.profit_delta),sg(q.credit_delta)]));
 table('routes','区间 起点 增仓差 贡献差 市场收益差',D.pairs.filter(q=>q.cost===c&&q.clock===t&&q.cause===ev&&idpair(q)===pair).map(q=>[{all:'全部',pre:'无 HYPE',post:'有 HYPE'}[q.phase],q.treated,sg(q.increase_delta),sg(q.credit_delta),sg(q.asset_delta)]));
 table('statepairs','接收仓 日级起点 匹配 增仓差 贡献差 上行空间差 下行空间差',D.states.filter(q=>test(q)&&idpair(q)===pair&&q.cause===ev).map(q=>[{rising:'周月双强',falling:'周月双弱',split:'周月分歧',sprout:'已有木',without:'暂无木'}[q.state],q.treated,q.common,sg(q.grow_delta),sg(q.credit_delta),sg(q.upside_delta),sg(q.downside_delta)]));
 table('joint','事件 起点 对照 未来回撤 对照回撤 压力峰值 对照峰值 第三仓增仓 现金差',D.joint.filter(q=>test(q)&&q.clock===t).map(q=>[q.case==='fire'?'双火':'双金',q.treated,q.base,p(q.dd_yes),p(q.dd_no),p(q.peak_yes),p(q.peak_no),p(q.gain_yes),p(q.netcash_yes)]));
 table('risk','日级复核 指标 两仓 单仓 差值 95%区间',D.risk.filter(q=>test(q)&&['dd','peak','ultra','netcash'].includes(q.metric)).map(q=>[q.case==='fire'?'双火':'双金',{dd:'后21期回撤',peak:'压力峰值',ultra:'触及预警概率',netcash:'第三仓相对现金'}[q.metric],p(q.yes),p(q.no),sg(q.diff),pt(q.lo)+' 至 '+pt(q.hi)]));
 table('capital','调拨生效日 加密原份额 加密新份额 接收仓 后5期净增名义U 后21期贡献 跨入篮',D.money.filter(q=>q.cost===c&&+q.i>=l&&+q.i<=r).map(q=>[q.day,p(q.before),p(q.after),N[q.receiver],money(q.change5),sg(q.gain21),+q.cross?'是':'否']));
 table('bridge','归还与重算 可重叠日 名义需求同日发生 可对应预算U 重叠上界U 占比',D.upper.filter(test).map(q=>[N[q.receiver],q.opportunities,q.same,money(q.scheduled),money(q.overlap),p(q.used)]));
 table('third','账本 完整持有段 正贡献段 中位期 同预留累计差 前三占比 去前三剩余对数差',D.attr.filter(test).map(q=>['第三仓',q.n,q.won,q.med,p(Math.expm1(+q.log)),p(q.share),sg(q.omit3)]));
 table('native','原生回放 卖出请求日 有缺口日 卖出兑现 买入兑现',D.native.filter(q=>q.cost===c).map(q=>[N[q.sleeve],q.sell_days,q.sell_gap,p(q.sell),p(q.buy)]));
 table('seq','活动定义 起点 完成 后续收益差 加密差 V7差 第三仓差',D.seq.filter(q=>test(q)&&q.anchor===$('anchor').value&&q.apart===$('apart').value).map(q=>[N[q.source],q.n,q.done,sg(q.simple),sg(q.crypto),sg(q.v7),sg(q.third)]));
 table('oos','来源与接收 样本 净增仓方向 贡献方向 贡献大小 双向空间',D.oos.filter(q=>test(q)&&q.train===$('train').value).map(q=>[caption(q),q.n,sg(q.growth_skill),sg(q.earn_skill),sg(q.credit_skill),sg(q.space_skill)]))
}
$('pair').innerHTML=D.pairs.filter(q=>q.cost==='main'&&q.phase==='all'&&q.clock==='D'&&q.cause==='fade').map(q=>'<option value="'+idpair(q)+'">'+caption(q)+'</option>').join('');
$('pair').value='crypto-third';$('time').value=1300;
for(let n of ['cost','phase','tf','cause','pair','apart','train','anchor'])$(n).onchange=render;
$('time').oninput=portrait;$('jump').onchange=()=>{$('time').value=$('jump').value;portrait()};
for(let name of ['prev','next'])$(name).onclick=()=>{let [l,h]=settings();$('time').value=Math.max(l,Math.min(h,+$('time').value+(name==='prev'?-1:1)));portrait()};
render();</script></html>'''
def run():
    seals={v.name:verified(v)for v in [panel,rolesdir,relay,forecast,review,sequences,channels,snapshot]}
    Z,a,b=inputs('main');ds=Z['ds'].tolist();trace={}
    for c in cost:
        z=dict(np.load(rolesdir/(c+'.npz')))
        flags={t:np.where(z[t][:,:,0]<0,-1,(z[t]@np.array([1,2,4,8,16]))).tolist()for t in periods}
        trace[c]=dict(flags=flags,cum=z['power'].round(9).tolist(),gross=z['gross'].round(7).tolist())
    def only(d,n,keys):
        return [{k:q[k]for k in keys.split()}for q in data(d,n)]
    sides={t:np.stack([market(Z,j,t)for j in range(3)],1).tolist()for t in periods}
    raw=dict(ds=ds,spans={tag:[l,h]for tag,l,h in spans},trace=trace,sides=sides,
        pairs=only(relay,'pairs','cost phase clock cause source receiver treated base common increase_yes increase_no increase_delta profit_delta credit_delta asset_delta'),
        states=only(snapshot,'conditional','cost phase source receiver state cause treated common grow_delta credit_delta upside_delta downside_delta'),
        joint=only(relay,'core','cost phase clock case treated base dd_yes dd_no peak_yes peak_no gain_yes netcash_yes'),
        risk=[q for q in data(channels,'risk')if q['block']=='126'],money=data(review,'transfers'),
        upper=data(review,'upper'),attr=data(review,'attribution'),native=data(rolesdir,'native'),
        reg=data(rolesdir,'triple'),cover=data(rolesdir,'coverage'),cross=data(rolesdir,'resonance'),
        seq=data(sequences,'sequence'),oos=[q for q in data(forecast,'scores')if q['model']=='all' and q['apart']=='0' and q['alt']=='0'])
    notes=NOTES+'\n\n## 研究编号\n\n'+ '、'.join(read_json(R/n/'protocol.json')['strategy_id']+'@'+read_json(R/n/'protocol.json')['strategy_version']for n in seals)+'。正式基线为 '+j1+'。'
    body=''.join('<h3>'+escape(t.lstrip('# '))+'</h3>'if t.startswith('#')else'<p>'+escape(t)+'</p>'for t in notes.split('\n\n'))
    doc=HTML.replace('%%NOTES%%',body).replace('%%DATA%%',json.dumps(raw,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    assert all(int(r['passed'])==0 for r in data(forecast,'verdict'))
    state=dict(goal='三仓周期共存与势能接续',baseline=j1,forward=0,orders_enabled=False,evidence=seals,
          result='加密退出与第三仓后续增仓相关，加入既有计划后效应减弱。跨仓利润未通过外推。',limitations='长窗V7目标代理，独立危机、实际跨账户释放及原生短窗不足。五次上游调拨。',
          negative='火退不是自动移仓条件，双金和双火没有独立可靠优势。',candidates=[],next='将额度可用与独立机会分开，检验接收资产自身的前瞻价值，再决定是否研究WX20。')
    atomic_write(snapshot/'state.json',canonical(state));atomic_write(snapshot/'report.md',notes.encode())
    dest=cat(snapshot);atomic_write(dest/'WX18.html',doc.encode())
    atomic_write(dest/'WX18.binding.json',canonical(dict(sources=seals,html=digest(dest/'WX18.html'),state=digest(snapshot/'state.json'),report=digest(snapshot/'report.md'),renderer=digest(Path(__file__)))))
    print(dest/'WX18.html',len(doc.encode()))
if __name__=='__main__':run()
