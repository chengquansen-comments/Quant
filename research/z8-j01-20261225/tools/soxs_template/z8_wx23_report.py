"""Offline interactive V7 attribution and model falsification."""
from .z8_wx23_review import *
from html import escape
NOTES=r'''# WX22 与 WX23　V7 的方向、杠杆与利润回吐

## 研究判断

保留正式 J01。风险最集中时，名称不同的四个模块可能都在承担半导体下跌的风险。值得继续记录的状态是组合再创新高，同时 V7 刚积累了一段丰厚的利润。已有数据尚不能证明据此止盈能提高组合净收益风险比。

## 一　回撤从哪里来

复用 2021-10-06 至 2026-12-10 的 1,300 个纽约共同收盘收益期。2025-09-05 收盘切分此前 982 期与此后 318 期。按原固定执行规模 7.5 万 U、10 和 30 基点两档成本、连续复合账本核算。以首次达到 10% 的独立回撤为重大回撤，高水位收复后方计下一轮。5%、15%、20% 逐次列在同一份事件表中，不能相加。主分段按首次过 10% 的收益期归属，同时保存分段重置高水位的结果。

有两本不同的账。按上游 V7 自身已含费的收益独立复合，主成本有 25 轮重大回撤，无 HYPE 段 15 轮、最深 33.75%，有 HYPE 段 10 轮、最深 26.93%。压力成本分别为 15、10 轮，最深 35.22%、27.71%。V7 单独回撤深度不代表 J01 组合下跌幅度。该序列本身不持有 HYPE，入篮仅作日期分界。

按正式 J01 组合净值，主成本有 26 轮，其中无 HYPE 段 15 轮、有 HYPE 段 11 轮。用组合峰值到谷底的累计损益定主损失仓，分别有 6、8 轮由 V7 主导。若改到首次跌至 10% 即停止，分别是 4、8 轮。WX21 的预警覆盖主窗需要额外预热，后段从 2025-10-07 起算，本次全历史额外包含 2025-09-25 首次越线的一轮。旧 J21 的日历日内账本口径也与本次共同收盘不同。

将每轮三仓净损益相对该轮峰值权益表示为百分点，按损失深度汇总。V7 对重大回撤净损失的贡献，无 HYPE 段主压为 38.90%／42.05%，有 HYPE 段为 80.87%／79.50%。两段的差异有市场时期和资金份额等多种解释。剔除后段 V7 拖累最大的三轮，仍有 68.63%／67.93%。后段主成本的 4 轮 15% 回撤全部由 V7 主导。已完成恢复的后段重大回撤，V7 恢复贡献中 51.25% 在谷底后的前三个共同收盘内出现。未恢复事件不参与恢复比例，三期统计到首次收复为止。

## 二　空头模块在承担什么风险

四条信号腿分别是 SOXX、SMH 的空头模块和长线模块。空头模块历史上持有负 SOXS，长线模块会在负 SOXS、正 SOXL、正 SPY、空仓间转换。做空反向工具 SOXS 与做多 SOXL 在行业方向上同向。1,300 期主压目标逐日核对，未见净看空半导体的目标。以每日 3 倍暴露近似，半导体方向倍数为 3 ×（SOXL 有符号目标 − SOXS 有符号目标）除账户执行规模，SPY 另列。它描述单日方向敏感度，未模拟多日跟踪误差和实际短仓融资条件的变化。

主成本下无 HYPE／有 HYPE 段，V7 总名义除以 V7 资本预算的均值为 0.617／0.641 倍；除以组合执行规模为 0.273／0.397 倍；折算行业方向对整个账户为 0.703／1.166 倍，后段峰值 3.492 倍。仓内名义超过自身预算的天数为 232/982 和 95/318。相对账户执行规模超过 100% 的天数为 1 和 17。不能把三个分母和行业折算混用。

按均值连乘逐层拆解上述约 0.463 倍的行业敞口上升。方向工具和仓内原始目标结构解释 50.41%，核心中分给 V7 的资本份额解释 38.59%，扣第三仓预留后可用比例解释 8.33%，增强倍率约 1.96%，上游限制差异约 0.71%，固定 1.05 倍因两段相同贡献为零。分解按预算加权逐层计算，再用对数平均分配变化，含共同变化的影响，不能当作因果试验。

## 三　四条腿与真实损益

无 HYPE 段 15 轮重大组合回撤内，V7 净损失按 SOXX 空头、SMH 空头、SOXX 长线、SMH 长线分解为 29.25%、29.90%、18.97%、17.30%，共享项为 4.58%。有 HYPE 段对应 31.56%、31.54%、19.42%、19.90%，共享项为 −2.41%，负数表示抵消损失。合同与信号腿是不同维度，不能把空头模块的损益直接等同于全部 SOXS 损益。主报告保留未分配项，另附按期初分腿资本分配后的复核口径。

有 HYPE 段 318 期中，152 期的已定目标同时有负 SOXS 和正 SOXL。该状态占后段重大回撤 V7 净损失的 81.02%，发生工具切换的日期合计贡献 5.4%，两者可以重叠。在 V7 主导的 8 轮中，最差 V7 单期有 7 次同时持有两种工具，8 次都没有在该目标日切换工具。原有增强倍率的机械增量只占后段重大回撤中 V7 净损失的 3.08%。撤去倍率会改变后续资金与成交，不能从这项算术归因直接推算策略收益。

典型例子是 2026-05-11 至 05-19。组合跌 19.10%，V7 拖累 18.07 个峰值百分点，其中四腿分别拖累约 4.52、4.52、4.39、4.39 点，共享项约 0.24 点。最差收益日为 05-15，此前目标为 SOXS −50.50%、SOXL +44.39%，合计名义 94.89%，方向约为账户 2.85 倍。这轮 V7 增强倍率的额外净贡献为零。谷底到 05-22 收复期间，V7 又贡献约 19.95 个原峰值百分点。

账本核对发现主压各有 62／60 个收益期，正式目标与上游收益参考名义不同。正式目标直接按原 J01 逐日输出核对，工具按对应分腿名义比例分回；历史损益仍沿用原 J01 记账方式，即上游已含费 V7 单位收益乘有效预算、1.05 和当期增强倍率。未把差额冒充已实现的对冲收益。所有暴露、分腿原始损益加共享项、按资本重分后的损益以及原组合净值分别逐日核回。长窗是模拟目标和日收益代理，不能证明真实逐笔成交表现。

## 四　从火到土，利润能保留多少

火用 V7 对组合近 21 个共同收益期的累计净对数贡献衡量。土用这段正利润还剩多少衡量，金观察已有收缩，水与木分别通过可用预算和新增敞口理解。周期采用已完成日、周、月方向和价格推进。势能分行业方向倍数、四腿目标集中度、收益来源集中度和过去利润四项。集中度采用非负份额的平方和。四腿平均分配仍可能全部暴露于同一个行业。

主成本 14 轮 V7 主导的重大回撤，在组合峰值前 21 期全部有 V7 正贡献。对每一轮，取该正贡献和峰谷 V7 净对数损失中较小者作为可归于前期利润的回吐。汇总后近 21 期利润能覆盖 96.74% 的损失，压力成本为 94.72%。无 HYPE／有 HYPE 段主成本为 98.98%／95.36%。有两轮跌穿了这个窗口的盈利，峰值日分别为 2023-01-17 和 2026-02-25。这是损失中有多少落在此前盈利范围内，绝不是此前利润被吐掉了 96.74%，也不等于持仓浮盈。主成本这 14 轮从峰值到最差单期的中位时间仅 2.5 个共同交易期。最早一轮加密主导的回撤不足 21 期，未进入盈利分析。

事后挑峰容易高估信号。改从当日能看到的全部组合历史新高出发，含次日继续创新高的日期。177 个合格新高中，151 个有 V7 近 21 期正贡献，随后由 V7 主导 10% 回撤的只有 14 个，比例 9.27%。无 HYPE 段是 6/92，有 HYPE 段是 8/59。最近盈利为正本身太普遍。

连续利润金额的事后排序 AUC 为 0.825，主成本两段 0.819／0.797，压力成本两段 0.728／0.793。与同段此前 21 期内没有演化成同类回撤的新高比较，14 个事件各自对照后等权的胜出比例为 83.66%。但有 HYPE 段中，危险高点比此前相邻正常新高赚得更多的占 75%，普通高点的同类比例也有 72.73%。只凭利润比上一个高点更多，区分度很弱。相邻高点有依赖，轮换标签和年度撤回均为事后检验。按 12 项比较校正后，全窗错位检验仍有线索，分段不充分。不能宣称找到了顶部。

## 五　抗过拟合验证

WX23B 为主检验。使用已完成的日线、既有日周月状态和上一完整目标。先看每个共同收盘，次一收盘为观察起点，之后 5 期内 V7 累计净对数贡献的最差值取反为下探，组合下探、上涨和期末单列。第 504 期开始每 126 期向前更新，训练结果必须在测试前完全结束。共 786 个可评估起点，前段 473，后段 313。特征在截断历史上复算。所有误差改善均指均方误差相对下降，负数为恶化，与策略收益率无关。

完整组比直接使用敞口、预算、杠杆、动量、波动、现有回撤和周方向的基准，V7 下探误差增加 5.98%／7.46%，组合下探误差增加 3.36%／3.75%。14、28 期信息窗，0、2 期延后，1、21 期结果，SOXX、SMH 日行情替换及滚动训练共九项反证均未改善主指标。63、126 期时间块的 95% 改善区间都包含零。主成本不重叠 126 期首尾对齐各赢 2/5，252 期只各有 2 块，首尾结论相反。去掉改善最大的三块后误差增加 13.76%／16.42%。单独加入集中度也没有稳定改善。

WX23C 至 F 是看到上述结果后的追加研究。只在组合新高日，用简化敞口模型增加一个近 21 期利润变量。主压各有 143／138 个历史外推观察，五期 V7 下探误差下降 13.28%／11.77%，无 HYPE 段只下降 0.63%／1.22%，有 HYPE 段为 15.16%／13.56%。按当期 63 个共同起点成组，有新高的时间块只有 11 个。主成本前三个正改善块贡献 98.67%，压力成本为 97.97%。撤去这三块，误差反增 2.98%／2.96%。不重叠起点的组合下探预测也分别恶化 1.06%／0.50%。

保持输入、训练起点和评价日期一致，用全部日期训练简化模型后，在新高日增加盈利变量改善 9.07%／8.80%，其他日期则恶化。仅按新高日训练的简化双模型比较，主压为 +13.04%／+11.73%，但两段差异仍在。大部分增量集中在 2025 年 9 月至 2026 年 6 月的少数行情，时段外推不能替代新增独立样本。

## 六　结论边界与下一轮

本轮没有新的交易策略净值。保留原 J01 和既有独立前瞻，不改参数或仓位检阅，不开委托。未对诊断误差套用策略 PBO、DSR、Calmar 或等敞口验收。没有证据表明按盈利金额止盈能保住收益、降低真实回撤。旧 J22 至 J24 已检验同向硬上限和恢复，未通过替换要求。继续给同一层加小阈值的价值有限。

WX23A 首版全期描述表包含 5 个跨入篮界线的 5 期窗口，修订版已排除，初版仅供审计，特征和模型注册保持一致。独立新前瞻为零。下一步应把行业方向上升分解到 V7 资产选择与双核心资本份额的共同变化，观察组合创新高时是否重复放大同一风险，并以相同平均方向敞口的完整账本检验。既要计算少亏，也要计算前三期恢复损失。'''
HTML=r'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>WX22—23 · V7 与利润回吐</title><style>
:root{--ink:#192f35;--muted:#516970;--teal:#007a6a;--line:#d7e0df;--paper:#f5f5ef;--amber:#be5e2a}*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.65 system-ui,"Microsoft YaHei";font-variant-numeric:tabular-nums}header{background:#14383c;color:white;padding:2rem max(4vw,calc((100% - 1200px)/2));border-bottom:4px solid #cc994b}header small{color:#ade0d4;letter-spacing:1px}h1{font:600 clamp(25px,4vw,40px)/1.4 system-ui;margin:.45rem 0}main{max-width:1260px;padding:0 24px 36px;margin:auto}h2{font-size:21px;margin:25px 0 8px}h3{margin:13px 0 6px}p{margin:.4rem 0 1rem}.hint,small{color:var(--muted)}nav{position:sticky;top:0;background:#f5f5eff5;z-index:2;padding:10px 0;border-bottom:1px solid var(--line)}label{display:inline-block;white-space:nowrap;margin:3px 13px 3px 0}select,button{background:white;font:inherit;border:1px solid #a3bdb6;border-radius:6px;padding:5px;color:inherit;max-width:100%;cursor:pointer}button{padding-inline:.7rem}button:hover,select:hover{border-color:#047666}.card,section,details{background:white;border-radius:11px;overflow:auto;margin:10px 0}details{padding:12px}summary{cursor:pointer;font-weight:650}.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin:15px 0}.tiles div{background:white;border-radius:9px;padding:11px}.tiles b{display:block;font-size:22px;color:var(--teal)}.two{display:grid;grid-template-columns:1fr 1fr;gap:15px}.two>div{min-width:0}table{border-collapse:collapse;text-align:right;min-width:100%;white-space:nowrap;font-size:14px}td,th{padding:7px 11px;border-bottom:1px solid #e7ecea}th{background:#e3edeb}td:first-child,th:first-child{text-align:left}tr:hover{background:#faf3db}tr.pick{background:#def3ed}b{color:var(--teal)}svg{width:100%;min-width:720px;display:block}svg text{fill:var(--muted);font:14px system-ui}svg .hl{font-weight:650;fill:var(--ink)}article{max-width:970px}.bar{display:flex;min-width:100%;height:13px;border-radius:9px;overflow:hidden;background:#ddd}.bar div{height:100%}.panel{padding:13px}.chips{display:flex;gap:9px;flex-wrap:wrap}.chips b{border-bottom:3px solid;padding:2px 8px}#selected{max-width:min(620px,100%)}.empty{padding:14px;color:var(--muted)}@media(max-width:780px){main{padding:0 12px 20px}.two{display:block}nav{position:relative}}

.flowbits{display:inline-flex;gap:4px;margin-left:6px}.flowbits i{font-weight:640;font-style:normal;padding:0 4px;border-radius:4px;background:#f0f3f4;color:#a5b0b5}.flowbits i.on{color:white}.cursor{display:grid;grid-template-columns:auto minmax(120px,1fr) auto;gap:12px;align-items:center}.cursor input{accent-color:#08796a;width:100%}tr.sel{background:#d9f0e9;font-weight:600}.lead{padding:14px;background:#e2f1eb;border-left:5px solid #007a6a;margin:15px 0}th{background:#e8eeed}.loss{color:#9f4723}.plus{color:#006157}
#chart svg{min-width:650px}section{margin:12px 0}article{line-height:1.85}#evt{max-width:100%}select{font-size:14px}.line{border-bottom:3px solid;display:inline-block;margin-right:18px}
.segment{display:flex;flex-wrap:wrap;gap:7px;padding:12px}.segment span{display:block;border-radius:4px;min-width:15px;height:24px;flex:1}.segment span:nth-child(10n){margin-right:4px}.sm{font-size:13px}.legend{display:flex;flex-wrap:wrap;gap:16px;margin:5px 12px 12px}.legend span:before{content:'●';color:var(--c);font-size:16px;margin-right:6px}header strong{color:#f5cf92}.panel{min-width:0}.bars{min-width:500px}.row{display:grid;align-items:center;grid-template-columns:135px 1fr 90px;gap:12px;margin:10px}.row i{display:block;height:13px;border-radius:3px}.row span{background:#f3f3ee;border-radius:2px}.row b{text-align:right}h2{margin-top:30px}
#curve{overflow:auto}#curve svg{min-width:760px}header{background:#103638}.tile{background:white}.pill{font-weight:bold;color:#00786e}#evt{min-width:230px}.linebar{background:#e6eeeb;position:relative;height:10px;border-radius:5px;min-width:200px}.linebar i{position:absolute;height:100%;border-radius:4px}.note{color:#99502b}tr.view{cursor:pointer}tr.view:hover{background:#dbf1ee}.contrast{font-weight:700;color:#99502b}summary{font-size:16px}header small{color:#a9dfcd}
</style><header><small>QUANT　 / 　J01　 / 　WX22—WX23　　　　 2026.12.26</small>
<h1>V7 的方向、杠杆与利润回吐</h1><strong>从组合新高追到回撤谷底</strong>　·　双成本日线历史　·　原 J01 无改动</header>
<main><nav>
<label>成本 <select id="cost"><option value="main">主成本 10 bp</option><option value="stress">压力成本 30 bp</option></select></label>
<label>日期 <select id="phase"><option value="all">全部历史</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select></label>
<label>净值 <select id="book"><option value="J01">J01 完整组合</option><option value="V7">V7 独立复合</option></select></label>
<label>回撤至少 <select id="level"><option>10</option><option>15</option><option>20</option><option>5</option></select>%</label></nav>
<div class="lead">做空反向工具 SOXS 和做多 SOXL 都会增加半导体上涨敞口。四条腿可同时出现亏损。组合再创新高时的盈利金额有研究价值，尚不能作为止盈条件。</div>
<div id="tiles" class="tiles"></div>
<h2>01　逐轮拆解</h2>
<p class="hint">日期按首次达到 10% 的共同收益期归属，未达 10% 按首次达到 5% 归属。切换到账本独立复合时，价格轨迹和损益来自上游 V7。仓位卡始终取同日 J01 对 V7 的目标。</p>
<div class="cursor"><button id="prev">上一次</button><select id="evt"></select><button id="next">下一次</button></div>
<section><div id="caption" class="panel"></div><div id="curve"></div><div id="part"></div><div id="worst"></div></section>
<p class="hint">贡献单位为原峰值权益的百分点。四腿保留未分配的共享项。第四列为谷底后最初三期或提前收复时的贡献，计在最后一列内。最后一列为谷底至收复或截止日。</p>
<details open><summary>全部事件，点击任一行查看</summary><div id="table"></div></details>
<h2>02　名义仓位与行业方向</h2><section id="profiles"></section>
<section id="exposure"></section>
<p class="hint">本节使用 J01 每一期的目标，按成本切换。行业方向近似按 3 ×（SOXL − SOXS）计，两种工具均按有符号仓位，SPY 另列。分解展示两段均值之差，不能当作因果贡献。</p>
<h2>03　组合创新高，利润还能留住多少</h2>
<div id="earned" class="tiles"></div>
<section id="returns"></section>
<p class="hint">本节按成本与时期切换，固定在 J01 重大回撤。区间盈利和损失为 V7 对组合的净对数贡献。回吐占损失是以近 21 期正利润为上限的损失比例。窗口起点仍持有的实仓浮盈不在此口径内。</p>
<h2>04　历史外推与反证</h2>
<section id="test"></section><section id="peak"></section><section id="omit"></section>
<p class="hint">绿色为下探预测均方误差下降，红色为误差上升。上表以全部可用日的强基准作对照，下表为事后提出的组合新高日简化模型。误差变化不是年化收益。最后一张表为全期检验的 63 期时间块。</p>
<details><summary>完整研究、失败项和版本</summary><article>%%NOTES%%</article></details>
<p class="hint">固定执行规模 75,000 U　·　2021-10-06 至 2026-12-10　·　独立前瞻 0　·　只读研究</p></main>
<script>
const D=%%DATA%%,$=n=>document.getElementById(n),set=(s,t)=>$(s).innerHTML=t,v=n=>$(n).value,match=(a,f)=>a.filter(r=>Object.keys(f).every(k=>r[k]===f[k]));
const no=x=>x===''||x==null,pct=x=>no(x)?'—':(+x*100).toFixed(2)+'%',pt=x=>no(x)?'—':(+x*100).toFixed(2),mul=x=>no(x)?'—':(+x).toFixed(2)+'×',flag=x=>+x?'是':'否';
const trend=x=>'<b class="'+(+x<0?'contrast':'pill')+'">'+pct(x)+'</b>',tiles=d=>Object.entries(d).map(([n,t])=>'<div>'+n+'<b>'+t+'</b></div>').join('');
const lab={crypto:'加密',semi:'V7',third:'第三仓',pre:'无 HYPE',post:'有 HYPE',all:'全期',capital:'双核心资本份额',available:'扣除预留后可用比例',direction:'原始行业方向结构',fixed:'基础倍率',enhance:'额外增强',protection:'上游目标限制',mean:'均值',base:'风险基准',profit:'加盈利和留存',concentration:'加集中度',cycle:'加周期与推进',joint:'完整组'};
const tab=(cols,rows,sel=false)=>rows.length?'<table><thead><tr>'+cols.split('|').map(s=>'<th>'+s+'</th>').join('')+'</tr></thead><tbody>'+rows.map((r,i)=>'<tr'+(sel?' class="view" onclick="show('+i+')"':'')+'>'+r.map(t=>'<td>'+t+'</td>').join('')+'</tr>').join('')+'</tbody></table>':'<p class="empty">没有符合条件的回撤</p>';
let ev=[],position=0;
function curve(e){
 let p=+e.p,q=+e.q,h=+e.h,a=Math.max(0,p-21),f=D.book[e.cost][e.book],y=f.slice(a,h+1).map(x=>x/f[p]-1),u=Math.min(...y),w=Math.max(.01,...y);
 const x=j=>80+810*(j-a)/(h-a),b=t=>48+196*(w-t)/(w-u);
 let s='<svg viewBox="0 0 960 298" role="img" aria-label="相对峰值的净值轨迹"><rect x="'+x(p)+'" y="42" width="'+(x(q)-x(p))+'" height="208" fill="#f9e6db"/><rect x="'+x(q)+'" y="42" width="'+(x(h)-x(q))+'" height="208" fill="#e2f3ed"/>';
 for(let i=0;i<=4;i++){let t=u+(w-u)*i/4;s+='<path d="M80 '+b(t)+'H890" stroke="#d3e0dd"/><text text-anchor="end" x="72" y="'+(b(t)+5)+'">'+pct(t)+'</text>'}
 s+='<path d="M80 '+b(0)+'H890" stroke="#758b87" stroke-dasharray="5 3"/><polyline fill="none" stroke="#165a58" stroke-width="2.7" points="'+y.map((z,i)=>x(i+a)+','+b(z)).join(' ')+'"/>';
 for(let [t,key]of [[p,'峰值'],[q,'谷底'],[h,+e.recovered?'收复':'截至']]){s+='<circle r="4" cx="'+x(t)+'" cy="'+b(y[t-a])+'" fill="#ac5627"><title>'+key+' '+D.ds[t]+' '+pct(y[t-a])+'</title></circle>'}
 for(let i=0;i<3;i++){let t=[p,q,h][i];s+='<text x="'+(85+i*315)+'" y="27">'+['峰值 ','谷底 ',+e.recovered?'收复 ':'截至 '][i]+D.ds[t]+'　'+pct(y[t-a])+'</text>'}
 s+='<text x="80" y="276">'+D.ds[a]+'</text><text x="485" y="276" text-anchor="middle">橙色为回撤，绿色为修复</text><text x="890" y="276" text-anchor="end">'+D.ds[h]+'</text></svg>';return s
}
function show(i){
 if(!ev.length){for(let t of ['caption','curve','part','worst'])set(t,'');return}
 position=(i+ev.length)%ev.length;let e=ev[position];$('evt').value=String(position);
 set('caption','<b>'+e.peak+' → '+e.trough+'</b>　回撤 '+pct(e.depth)+'　·　'+e.n+' 个共同交易期　·　'+(+e.recovered?'修复 '+e.heal+' 期':'截至期末尚未收复'));
 set('curve',curve(e));
 const tags={shortSOXX:'SOXX 空头模块',shortSMH:'SMH 空头模块',longSOXX:'SOXX 长线模块',longSMH:'SMH 长线模块',other:'共享残差',v7:'V7 合计'};
 if(e.book==='J01')Object.assign(tags,{crypto:'加密',third:'第三仓',total:'J01 合计'});
 set('part',tab('峰值百分点|峰至谷|最差 V7 日|初始修复|全部修复',Object.keys(tags).map(k=>[tags[k],...['loss','worst','back3','back'].map(f=>pt(e[f+'_'+k]))])));
 set('worst',tab('最差 V7 日|此前目标日|SOXS|SOXL|SPY|预算份额|仓内杠杆|行业方向|切换工具',[[e.worst,e.signal,pct(e.soxs),pct(e.soxl),pct(e.spy),pct(e.budget),mul(e.lev),mul(e.sector),flag(e.switchDay)]]));
}
function render(){
 let cost=v('cost'),phase=v('phase'),book=v('book'),level=+v('level');
 ev=match(D.ev,{cost,book}).filter(r=>(phase==='all'||phase===r.phase)&&r.level>=level);
 set('tiles',tiles({'回撤轮数':ev.length,'最深回撤':ev.length?pct(Math.max(...ev.map(r=>+r.depth))):'—','V7 主导':ev.filter(r=>r.primary==='semi').length,'最差日双工具同向':ev.filter(r=>+r.pairDay).length,'已收复':ev.filter(r=>+r.recovered).length}));
 set('evt',ev.map((r,i)=>'<option value="'+i+'">'+r.peak+' 至 '+r.trough+'　'+pct(r.depth)+'</option>').join(''));
 set('table',tab('组合或独立峰值|谷底|回撤|最差 V7 日|V7 贡献点|主损失仓|恢复期',ev.map(r=>[r.peak,r.trough,pct(r.depth),r.worst,pt(r.loss_v7),lab[r.primary],+r.recovered?r.heal:'未收复']),true));
 show(Math.max(0,ev.findIndex(r=>r.peak==='2026-05-11')));
 set('profiles',tab('时期|共同收益期|平均仓内杠杆|名义超预算期数|平均账户名义|平均方向|最高方向',match(D.prof,{cost}).map(r=>[lab[r.phase],r.n,mul(r.lev),r.above,pct(r.gross),mul(r.sector),mul(r.maxSector)])));
 set('exposure',tab('方向变化来源|增量倍数|占变化比例|相对大小',match(D.factors,{cost}).map(r=>[lab[r.factor],(+r.delta).toFixed(4),pct(r.share),'<div class="linebar"><i style="width:'+Math.min(100,100*Math.abs(r.share))+'%;background:#08796a"></i></div>'])));
 const s=match(D.frequency,{cost,phase})[0],b=match(D.support,{cost,phase})[0];
 set('earned',tiles({'合格历史新高日':s.n,'V7 近 21 期盈利':s.gains,'其中 V7 主导重大回撤':s.joint,'占盈利新高日':pct(s.precision),'回吐占 V7 损失':pct(b.fraction)}));
 set('returns',tab('组合峰值|谷底|21 期正利润|V7 损失|利润回吐|超出此前利润|至最差日',match(D.gain,{cost}).filter(r=>phase==='all'||r.phase===phase).map(r=>[r.day,r.trough,...[r.buffer,r.v7loss,r.returned,r.beyond].map(pct),r.daysToWorst])));
 set('test',tab('全日模型|起点|V7 下探改善|组合下探改善|上涨预测改善|期末预测改善',match(D.sc,{cost,phase}).map(r=>[lab[r.model],r.n,...[r.improvement,r.bookBetter,r.upBetter,r.endBetter].map(trend)])));
 set('peak',tab('只看新高日|起点|改善|95% 下限|95% 上限|撤最大 1 块|撤最大 3 块',match(D.fa,{cost,phase}).map(r=>[lab[r.phase],r.n,...[r.loss,r.lo,r.hi,r.drop1,r.drop3].map(trend)])));
 set('omit',tab('新高日所在时间块|起点|误差改善总量 × 10000|占正改善',match(D.blocks,{cost}).map(r=>[r.first+' — '+r.last,r.n,(10000*r.delta).toFixed(2),pct(Math.max(+r.delta,0)/match(D.blocks,{cost}).reduce((x,t)=>x+Math.max(+t.delta,0),0))])));
}
for(let n of ['cost','phase','book','level'])$(n).onchange=render;
$('evt').onchange=()=>show(+v('evt'));$('prev').onclick=()=>show(position-1);$('next').onclick=()=>show(position+1);render()
</script></html>'''
def run():
    seals={q.name:verified(q)for q in [base22,events22,arch23,pre23,test23,origin23,near23,high23,end23]}
    versions=[read_json(R/n/'protocol.json')for n in seals]
    notes=NOTES+'\n\n## 协议与版本\n\n基线 '+j1+'。Z8.WX23A-energy@1.0.0 仅作追溯。\n\n'+'\n\n'.join(p['strategy_id']+'@'+p['strategy_version']+'　'+ '、'.join(p['variants'])for p in versions)
    book={}
    for c in cost:
        z=dict(np.load(base22/(c+'.npz')));ds=z['dates'].tolist()
        book[c]=dict(J01=z['nav'].tolist(),V7=z['standalone'].tolist())
    raw=dict(ds=ds,book=book,ev=[q for q in data(events22,'events')if q['mode']=='continuous'],prof=[q for q in data(base22,'profiles')if q['state']=='all'],factors=data(events22,'exposure'),
        frequency=[q for q in data(origin23,'frequency')if q['cut']=='10'and q['L']=='21'],support=[q for q in data(pre23,'support')if q['driver']=='semi'],gain=[q for q in data(pre23,'events')if q['driver']=='semi'],
        sc=[q for q in data(test23,'scores')if q['q']=='0'and q['apart']=='0'],fa=data(high23,'bands'),blocks=data(end23,'groups'))
    body=''.join('<h3>'+escape(t.lstrip('# '))+'</h3>'if t.startswith('#')else'<p>'+escape(t)+'</p>'for t in notes.split('\n\n'))
    doc=HTML.replace('%%NOTES%%',body).replace('%%DATA%%',json.dumps(raw,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    state=dict(goal='V7行业方向、分腿归因与趋势利润的保护价值',baseline=j1,forward=0,orders_enabled=False,evidence=seals,
      completed=[p['strategy_id']for p in versions],prior=end21.name,superseded=arch23.name,
      verified='双工具同向、四腿和共享项每日核回。行业穿透增加主要伴随原始工具结构及核心资本份额上升。',result='新高日的V7近21期盈利是风险观察项。14轮主导重大回撤全有正利润，但151个盈利新高日中仅14次命中。',negative='全日联合模型不通过。高点简化模型撤前三块后两成本均落后。不能据此止盈。',
      limitations='已看过的历史。V7目标和分腿收益参考有差异。新高事件独立样本稀疏。没有新策略交易或独立前瞻。',hypothesis='相同产业方向在V7内部和双核心资本份额间同时上升是否产生额外尾部损失？',candidates=[],
      next='WX24优先拆分原始工具目标、核心资本份额与同步上升，验证相同平均行业方向敞口下的风险和前三期反弹代价。')
    atomic_write(end23/'state.json',canonical(state));atomic_write(end23/'report.md',notes.encode())
    folder=cat(end23);atomic_write(folder/'WX22-23.html',doc.encode())
    atomic_write(folder/'WX22-23.binding.json',canonical(dict(sources=seals,html=digest(folder/'WX22-23.html'),state=digest(end23/'state.json'),report=digest(end23/'report.md'),renderer=digest(Path(__file__)))))
    print(folder/'WX22-23.html',len(doc.encode()))
if __name__=='__main__':run()
