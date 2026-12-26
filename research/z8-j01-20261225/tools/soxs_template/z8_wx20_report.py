"""WX20 report, bilingual identifiers and offline path explorer."""
from .z8_wx20_research import *
from html import escape
NOTES=r'''# WX20　周月趋势仍强，日线转弱之后还有多少势能

## 研究决定

维持 Z8.J01-vote-style25@0.1.0。三市场机会模型没有通过预先规定的预测检验，暂不增加跨仓调拨，也不把日线转弱直接写成卖出条件。最值得保留的是一项可证伪的风险观察。当加密周月趋势仍向上而日线转弱时，要同时看风险是否继续扩散、已有防守是否已把仓位降下来，以及日线恢复之前已经错过多少上涨。

## 一　水能流到哪里，和哪里还有上涨空间，是两个问题

WX18、WX19 已确认核心仓净退出后，第三仓更容易获得增仓机会，但这部分联系受既有计划影响。本轮先把三种市场的未来价格路径从资金调度中拿出来，用相同风险尺度判断上涨是否先兑现。再把排序放回原 J01 的已知资金限制和真实历史模拟路径中核对。第三仓只用两核心暂时释放的可用额度。持仓未平不当成已回收，额度大于库存也不等于已发生成交。

研究账本为 2021-10-06 至 2026-12-10 的 1,300 个纽约共同收益期。2025-09-05 收盘划分 HYPE 入篮前后。仅用当时已完成的日线和周月线，周末无独立买卖点，完成的加密日线按原历史时钟对齐。使用四币统一规则，不补入篮前价格。第三仓以当时有相邻报价的原六种代理组成，V7 外部市场为 SOXX、SMH。三组外部市场都是等权对数价格路径，不能当作 J01 实际可交易回报。以固定三币、四种老资产及逐腿结果复核。

正式 J01 最近的五种功能沿用 WX18。水指已经兑现的退出流动性，窗口内有净退出且最近一期没有未平卖单。木指当期净增名义，火指近窗净贡献为正，土指保住至少半数阶段正峰值，金指当期计划净收缩。它们可以同时发生。V7 长窗用名义目标代理，不能据此声称已经释放现金。第三仓另用当时上限与旧库存比较。主压成本分别为 10 和 30 基点，固定执行规模 7.5 万 U，损益沿用连续复合账本。按金额计算的名义变化单列，避免把涨跌估值当成主动加减仓。

## 二　先看机会能否提前识别

主观察从第 t 期发出判断，下一共同收盘作为路径起点，再看 21 期。以截至判断日的 63 期对数波动乘以 21 的平方根为一单位。上行先触界且期末仍为正计为有效上涨。下行先触界、上行先触界后回落至不盈利、两边都没触及三类另列，所有路径都进入分母。只看收盘，不假定触界成交。收益均指对应窗口累计值。5、63 期，0.75 与 1.25 倍边界、晚一期另算。

每个序列需有 252 个连续收益。第 504 个共同收盘起每 126 期重训。训练标签结束日早于测试起点，不跨入篮界线。主检验起点为 2023-10-09 至 2026-11-09，结果看到 2026-12-10。入篮前后各有 457 和 297 个可用起点，三仓同日不能算三个独立样本。按 21 期去重，合计 37 段。HYPE 有 319 次共同报价，单独只能评价 45 个起点、3 段不重叠路径。SPCX 与 ANT 各有 125 和 14 次报价，不能进入逐腿长窗。这些都是已看过的行情，历史时间外推与全新前瞻分开。

短模型只用 5、21 期动量和 21、63 期波动。再分别加入长期趋势、价格压缩、推进效率、风险释放后的修复和新趋势形成信号。完整模型同时纳入五组。预测误差采用概率与实际结果之差的平方均值，即 Brier 分数，越小越好。市场与日期各自等权。模型完全复用预定强度的岭回归。5、21、63 期的完整组均未降低有效上涨误差。主窗训练均值、短模型、完整模型依次为 0.2246、0.2311、0.2494。完整组对短模型的改善为 −0.0182，按 63 期成块抽样的 95% 区间为 −0.0476 至 −0.0020，126 期也落在零以下。先下行误差为 0.1808、0.1830、0.1839。完整组对风险单位终值的误差也更大。仅做分段、留出市场、缩短训练窗、改变边界或延后观察不能挽救主假设。

量价只在可核对成交额与主动买量的加密腿检验，不用后补美股成交量。加入成交额、主动买卖差与价格响应后，先跌误差由 0.1939 降至 0.1916，上涨误差由 0.2201 升至 0.2245。先跌改善集中于 ETH、SOL，BTC、HYPE 方向相反，入篮后 63 期抽样区间也跨零。不能用此为某个币另定阈值。多组分解皆属探索，未作多重比较校正。

## 三　不能从能增仓推导出值得增仓

用有效上涨概率减先跌概率排名。把第一名实际有效上涨占比减去先跌占比，再与短模型第一名作差，计量单位是百分点，不是利润。完整组入篮前多 10.07 个百分点，入篮后少 18.18 个，全窗少 1.06 个。去重后少 5.41 个，撤掉三个最有利段后少 14.71 个。相对等权多 3.40 个，但 63 期块区间为 −10.57 至 +12.78 个。短模型有 79.31% 的时间把第三仓排首，单看第一名好于平均，容易把长期偏爱误当择时能力。

主成本下，第三仓有空间且被完整模型排第一的 174 个起点，随后五期净增仓占 55.75%，未排第一的 214 个起点为 50.00%。先跌占比却为 24.71% 与 24.30%，后续 21 期第三仓平均净对数贡献为 +0.43% 与 +1.55%。入篮前两组先跌占比分别为 14.56% 与 30.53%，入篮后为 39.44% 与 14.46%。这只是按当时条件切片，没有在两组之间转移资金，不能当成调拨的因果效应。

## 四　日线先弱，会传到周月吗

事后发现加密周月方向都向上时，日线同向的 143 个起点先跌占 25.17%，日线向下的 95 个起点为 53.68%。方向沿用 WX15 的波动归一反转确认，各用 63 日、13 周、6 月历史波动，门槛为极值时点的两倍波动。日线由上转下且此时周月都向上，才算一次首报。其余持续状态与切入该状态时日线已弱的日期不重复报。15 次首报中 7 次先跌，9 个不重叠起点中 4 次先跌。V7 对应 26 次首报仅 6 次先跌，第三仓 23 次仅 3 次。这个关系没有跨市场共性。

加密入篮前 10 次首报，先跌 4 次，21 期市场均值 +0.30%。入篮后 5 次，先跌 3 次，均值 −5.68%。全部均值 −1.69%，去掉最差一次 2025-01-27 后为 +0.29%，去最差三次为 +2.89%。方向确认门槛改为 1.5 倍和 2.5 倍，先跌占比分别为 19.05% 和 25.00%，市场均值分别为 +3.85% 和 +2.52%。改用 252 期估算风险边界，主设定先跌占比从 46.67% 降至 33.33%。首报的风险不能由 95 个重叠日直接推断。

加入周期状态后，加密先跌误差从 0.2010 降到 0.1960，但改善的 63 期块区间包含零，上涨误差反而增加。周月强而日弱时，近五期仍有正贡献的 21 个起点，全窗有 57.14% 有效上涨，其中入篮前 16 个有 75.00% 有效上涨，入篮后 5 个全部先跌。过去有火无法保证未来还有上涨空间。不能把这五个重叠日期解释为五次独立失败。

## 五　原有的金和水已经做了多少

15 次首报当天 J01 加密已有 3 次空仓，其余 12 次中 10 次在接下来五期净减。主成本名义相对账户规模平均从 46.25% 到下一收盘 37.74%，第五收盘为 36.04%。入篮后的 5 次全部在下一期出现净减，均值从 46.30% 到 30.85%。对于最差市场路径 2025-01-27，首报时和其后第五期加密都没有仓位。后续仍可再入，不能把持有整个篮子的跌幅计作可规避亏损。

15 次中日线先修复 9 次，周或月先转弱 5 次，同日 1 次。按实际先后分组，原加密后续 21 期主成本平均净对数贡献分别为 +5.98%、−1.31%、+3.13%。在能看到日线修复的 13 次里，从下一收盘起至确认修复时，价格从期间最低收盘反弹的中位数为 8.90%。最低点事后才知道，这个数字只描述等确认时的价格变化。不能把它当作可追回的利润，也不能提前知道哪一组会先发生。

主压成本下加密这 15 个窗口的平均净对数贡献为 +3.36% 和 +3.11%，主成本其中 8 个为负。路径有重叠，按仓分解的贡献不能当作子仓独立收益或组合年化。2026-06-02 的首报主成本名义约 14.26%，下一收盘已为零，随后日线修复和更大周期转弱同日发生。现有机制下该段仍有 +3.13% 净对数贡献。

## 六　证据边界与下一步

本轮是机会判别和 J01 既有账本的事件复核。没有产生新策略净值序列或新配置。没有新增年化、回撤、强平改善的证据，不适用策略候选的 PBO、DSR 及敞口匹配晋级结论。未开委托，未变更正式版本。保留所有失败组、初始冻结与事后分解。独立前瞻为零。

停止在这批历史里调整破位倍数或拼接指标。下一步记录新的独立周期，在首次预警时冻结已有敞口、未平余量、近期利润留存和日周月方向，分别观察风险是否扩散、修复后能否保住利润。只有新增样本中仍有可提前识别的剩余风险，且既有防守未覆盖，才值得进入分步控制与同敞口完整组合回放。'''
HTML=r'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>WX20 · 日线转弱之后</title><style>
:root{--ink:#192f35;--muted:#516970;--teal:#007a6a;--line:#d7e0df;--paper:#f5f5ef;--amber:#be5e2a}*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.65 system-ui,"Microsoft YaHei";font-variant-numeric:tabular-nums}header{background:#14383c;color:white;padding:2rem max(4vw,calc((100% - 1200px)/2));border-bottom:4px solid #cc994b}header small{color:#ade0d4;letter-spacing:1px}h1{font:600 clamp(25px,4vw,40px)/1.4 system-ui;margin:.45rem 0}main{max-width:1260px;padding:0 24px 36px;margin:auto}h2{font-size:21px;margin:25px 0 8px}h3{margin:13px 0 6px}p{margin:.4rem 0 1rem}.hint,small{color:var(--muted)}nav{position:sticky;top:0;background:#f5f5eff5;z-index:2;padding:10px 0;border-bottom:1px solid var(--line)}label{display:inline-block;white-space:nowrap;margin:3px 13px 3px 0}select,button{background:white;font:inherit;border:1px solid #a3bdb6;border-radius:6px;padding:5px;color:inherit;max-width:100%;cursor:pointer}button{padding-inline:.7rem}button:hover,select:hover{border-color:#047666}.card,section,details{background:white;border-radius:11px;overflow:auto;margin:10px 0}details{padding:12px}summary{cursor:pointer;font-weight:650}.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin:15px 0}.tiles div{background:white;border-radius:9px;padding:11px}.tiles b{display:block;font-size:22px;color:var(--teal)}.two{display:grid;grid-template-columns:1fr 1fr;gap:15px}.two>div{min-width:0}table{border-collapse:collapse;text-align:right;min-width:100%;white-space:nowrap;font-size:14px}td,th{padding:7px 11px;border-bottom:1px solid #e7ecea}th{background:#e3edeb}td:first-child,th:first-child{text-align:left}tr:hover{background:#faf3db}tr.pick{background:#def3ed}b{color:var(--teal)}svg{width:100%;min-width:720px;display:block}svg text{fill:var(--muted);font:14px system-ui}svg .hl{font-weight:650;fill:var(--ink)}article{max-width:970px}.bar{display:flex;min-width:100%;height:13px;border-radius:9px;overflow:hidden;background:#ddd}.bar div{height:100%}.panel{padding:13px}.chips{display:flex;gap:9px;flex-wrap:wrap}.chips b{border-bottom:3px solid;padding:2px 8px}#selected{max-width:min(620px,100%)}.empty{padding:14px;color:var(--muted)}@media(max-width:780px){main{padding:0 12px 20px}.two{display:block}nav{position:relative}}

.flowbits{display:inline-flex;gap:4px;margin-left:6px}.flowbits i{font-weight:640;font-style:normal;padding:0 4px;border-radius:4px;background:#f0f3f4;color:#a5b0b5}.flowbits i.on{color:white}.cursor{display:grid;grid-template-columns:auto minmax(120px,1fr) auto;gap:12px;align-items:center}.cursor input{accent-color:#08796a;width:100%}tr.sel{background:#d9f0e9;font-weight:600}.lead{padding:14px;background:#e2f1eb;border-left:5px solid #007a6a;margin:15px 0}th{background:#e8eeed}.loss{color:#9f4723}.plus{color:#006157}
#chart svg{min-width:650px}section{margin:12px 0}article{line-height:1.85}#evt{max-width:100%}select{font-size:14px}.line{border-bottom:3px solid;display:inline-block;margin-right:18px}
</style>
<header><small>QUANT　/　J01　/　WX20 A—E　　　2026.12.26</small><h1>周月趋势仍强，日线转弱之后</h1>先看下跌风险是否扩散，再看组合还在承担多少风险。<br>历史模拟至 2026-12-10　·　不改正式策略　·　独立前瞻 0</header>
<main><nav><label>时期 <select id="ph"><option value="all">全窗</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select></label>
<label>市场 <select id="asset"><option value="crypto">加密</option><option value="v7">V7 半导体</option><option value="third">第三仓</option></select></label>
<label>原 J01 <select id="fee"><option value="main">主成本</option><option value="stress">压力成本</option></select></label>
<label>方向确认 <select id="k"><option value="2.0">2 倍</option><option value="1.5">1.5 倍</option><option value="2.5">2.5 倍</option></select></label>
</nav><div class="lead">完整机会模型未通过验证。日线预警有时发生在 J01 已经退出之后。以下用原组合的实际模拟持仓核对这段时间还剩多少风险。</div>
<h2>01　日线先转弱，周月仍向上</h2>
<div class="tiles" id="tiles"></div>
<p class="hint">首报要求日线从上转下。观察从次一共同收盘开始，持续 21 期。先下跌指先越过下方风险边界。进入同一状态的多个日期可能处于同一轮行情。</p>
<section id="warn"></section><h3>逐次查看首报和修复</h3>
<div class="cursor"><button id="prev">上一次</button><select id="evt"></select><button id="next">下一次</button></div>
<section class="panel"><div id="cap"></div><div id="chart"></div><div id="pair"></div></section>
<p class="hint">曲线从次日共同收盘归零，名义敞口按 7.5 万 U 固定执行规模折算。分仓净对数贡献按账户计算。高周期转弱和日线修复都在事后标注，首报时不可知。V7 长窗为名义目标代理。</p>
<details><summary>全部首报与原仓位</summary><div id="log"></div></details>
<h2>02　水、木、火、土、金能否预示后续价格</h2>
<label>功能周期 <select id="tf"><option value="D">日</option><option value="W">完整周</option><option value="M">完整月</option></select></label>
<section id="roles"></section><p class="hint">同一日期可有多种功能。先比较有无该功能时的市场风险，再看原组合的净对数贡献。状态组只描述相关性。此处不随方向确认倍数改变。</p>
<h2>03　识别剩余上涨空间</h2>
<label>验证对象 <select id="part"><option value="markets">三大市场</option><option value="stable">固定成分市场</option><option value="legs">所有可用分腿</option><option value="coin">加密四币</option><option value="chip">半导体两腿</option><option value="sat">第三仓分腿</option></select></label>
<label>间隔 <select id="ap"><option value="0">逐日</option><option value="1">不重叠</option></select></label>
<section id="models"></section><p class="hint">概率误差与终值均方误差越小越好。AUC 衡量排序能力。分腿的概率误差先按日期及市场等权，AUC 按可用观察计算。市场路径与成本无关，组合持仓不会因预测改变。</p>
<h2>04　第三仓有额度时，机会是否更好</h2>
<section id="cash"></section><p class="hint">三市场按完整模型的有效上行概率减先下行概率排序。上限超过旧库存视为有空间。仅随时期、成本变化。</p>
<details><summary>完整报告、反证、样本与结论</summary><article>%%NOTES%%</article></details>
<p class="hint">WX20　·　独立离线文件　·　所有选择仅改变展示　·　无交易授权</p></main>
<script>
const d=%%DATA%%, $=s=>document.getElementById(s),val=s=>$(s).value,set=(s,x)=>$(s).innerHTML=x;
const pct=x=>x==null||x===''?'—':(+x*100).toFixed(2)+'%',num=x=>x==null||x===''?'—':(+x).toFixed(4),nm={base:'短趋势和波动',mean:'训练均值',long:'加长期趋势',squeeze:'加压缩',effort:'加推进效率',repair:'加修复',birth:'加新趋势',full:'完整价格组',volume:'短模型加量价',flow:'完整组加量价',repairFirst:'日线先修复',spread:'周月先转弱',tie:'同日',open:'未决',UUU:'日周月均向上',DUU:'日弱周月强',break:'其中首次转弱',again:'其中日线持续弱',otherBreak:'其余背景首次转弱',water:'水 · 流动性',wood:'木 · 新增',fire:'火 · 盈利',earth:'土 · 留存',metal:'金 · 收缩'};
const tab=(head,rows)=>rows.length?'<table><thead><tr>'+head.split('|').map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table>':'<p class="empty">此组没有合格样本</p>';
const order=r=>r.first==='repair'?nm.repairFirst:nm[r.first],where=(a,f)=>a.filter(r=>Object.keys(f).every(k=>r[k]===f[k]));
let cases=[],pos=0;
function detail(i){
 if(!cases.length){set('chart','此组无首报');set('cap','');set('pair','');return}
 pos=(i+cases.length)%cases.length;$('evt').value=String(pos);
 const r=cases[pos],v=d.path[r.cost+r.asset+r.i],A=v[0],B=v[1],lo=Math.min(0,...A,...B),hi=Math.max(.001,...A,...B);
 const x=j=>76+j*38,y=t=>242-205*(t-lo)/(hi-lo);
 let h='<svg viewBox="0 0 920 300" role="img" aria-label="外部市场回报与原仓位对组合的净贡献">';
 for(let k=0;k<5;k++){let v=lo+(hi-lo)*k/4;h+='<path d="M76 '+y(v)+'H874" stroke="#e1e5e5"/><text x="70" text-anchor="end" y="'+(y(v)+5)+'">'+pct(v)+'</text>'}
 h+='<path d="M76 '+y(0)+'H874" stroke="#70847f"/>';
 for(let j=0;j<=21;j+=3)h+='<text x="'+x(j)+'" y="268" text-anchor="middle">+'+(j+1)+'</text>';
 for(let [data,col]of [[A,'#ad562c'],[B,'#007a6a']])h+='<polyline points="'+data.map((z,j)=>x(j)+','+y(z)).join(' ')+'" stroke="'+col+'" stroke-width="3" fill="none"/>';
 for(let [u,c]of [[r.fix,'#007a6a'],[r.spread,'#ad562c']])if(u)h+='<path d="M'+x(u-1)+' 30V242" stroke="'+c+'" stroke-dasharray="4 3"/>';
 set('chart',h+'<text x="480" y="294" text-anchor="middle">距首报的共同交易期数</text></svg>');
 set('cap','<span class="line" style="color:#ad562c">外部市场收益</span><span class="line" style="color:#007a6a">原 J01 分仓贡献</span>虚线标注日线修复（绿）和周月转弱（橙）');
 set('pair',tab('首报判断日|先后顺序|日线修复|周月转弱|修复前已反弹|市场最低收益|分仓最低贡献',[[r.day,order(r),r.fix?'+'+r.fix:'—',r.spread?'+'+r.spread:'—',pct(r.rebound),pct(r.pathLow),pct(r.legLow)]])+tab('首报时名义|次日名义|第五日名义|五期主动净变化|21期市场|21期分仓贡献',[[r.now,r.one,r.five,r.net5,r.ret,r.leg].map(pct)]));
}
function render(){
 const phase=val('ph'),asset=val('asset'),cost=val('fee'),k=val('k'),f={phase,asset,cost},u=where(d.warn,{phase,asset,k,apart:'0',q:'1'}).filter(r=>nm[r.event]);
 cases=where(d.tim,{asset,cost,k}).filter(r=>phase==='all'||phase===r.phase);
 const m=where(d.dec,{...f,k,kind:'all'})[0],w=u.find(r=>r.event==='break');
 set('tiles',[['首次转弱',cases.length],['不重叠',cases.filter(r=>r.non==='1').length],['首报先跌占比',pct(w?.lower)],['五期净减占比',pct(m?.cut5)],['修复前反弹中位数',pct(m?.typical)]].map(a=>'<div>'+a[0]+'<b>'+a[1]+'</b></div>').join(''));
 set('warn',tab('市场状态|起点数|先涨且保住|先跌|平均期末收益|平均最低收益',u.map(r=>[nm[r.event],r.n,pct(r.success),pct(r.lower),pct(r.ret),pct(-r.down)])));
 set('evt',cases.map((r,i)=>'<option value="'+i+'">'+r.day+'　'+order(r)+'</option>').join(''));detail(0);
 set('log',tab('首报|先后次序|首报名义|次日|第五日|21期市场|21期分仓贡献',cases.map(r=>[r.day,order(r),...[r.now,r.one,r.five,r.ret,r.leg].map(pct)])));
 set('roles',tab('功能|当期出现|起点|不重叠|先涨且保住|先跌|21期市场|原分仓贡献',where(d.el,{...f,clock:val('tf')}).map(r=>[nm[r.role],+r.on?'有':'无',r.n,r.non,...[r.success,r.lower,r.ret,r.logGain].map(pct)])));
 set('models',tab('模型|起点数|上涨误差|下跌误差|上涨 AUC|下跌 AUC|终值误差',where(d.sc,{phase,part:val('part'),apart:val('ap')}).map(r=>[nm[r.model],r.days,...[r.brier,r.lower,r.auc,r.aucDown,r.end].map(num)])));
 set('cash',tab('有空间|排第一|起点|五期净增|先涨且保住|先跌|21期市场|第三仓贡献',where(d.liq,{cost,phase}).map(r=>[+r.allow?'有':'无',+r.first?'是':'否',r.n,...[r.more,r.success,r.lower,r.ret,r.logGain].map(pct)])));
}
for(let n of ['ph','asset','fee','k','ap','part','tf'])$(n).onchange=render;
$('evt').onchange=()=>detail(+val('evt'));$('prev').onclick=()=>detail(pos-1);$('next').onclick=()=>detail(pos+1);render()
</script></html>'''
def run():
    seals={v.name:verified(v)for v in [source,test,cases20,turns20,final]}
    tx=data(final,'timing');O=dict(np.load(source/'features.npz'));paths={}
    for c in cost:
        a=dict(np.load(rolesdir/(c+'.npz')))
        for r in tx:
            if r['cost']!=c:continue
            key=c+r['asset']+r['i'];j=universe.index(r['asset']);t=int(r['i'])+1
            x=O['px'][t:t+22,j];b=a['power'][t:t+22,j]
            pa=np.expm1(x-x[0]);pb=b-b[0]
            assert np.isclose(pa[-1],float(r['ret'])) and np.isclose(pb[-1],float(r['leg']))
            paths[key]=[pa.round(9).tolist(),pb.round(9).tolist()]
    raw=dict(path=paths,tim=tx,dec=data(final,'decomposition'),warn=data(turns20,'states'),el=data(cases20,'elements'),
        sc=[r for r in data(test,'scores')if r['q']=='1'and r['mode']=='exp'and r['target']=='pool'],
        liq=[r for r in data(cases20,'liquidity')if r['model']=='full'and r['gate']=='room'])
    versions=[read_json(R/n/'protocol.json')for n in seals]
    notes=NOTES+'\n\n## 协议与版本\n\n'+'\n\n'.join(p['strategy_id']+'@'+p['strategy_version']+'　'+ '、'.join(p['variants'])for p in versions)
    body=''.join('<h3>'+escape(t.lstrip('# '))+'</h3>'if t.startswith('#')else'<p>'+escape(t)+'</p>'for t in notes.split('\n\n'))
    doc=HTML.replace('%%NOTES%%',body).replace('%%DATA%%',json.dumps(raw,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    state=dict(goal='五行流转、周期与势能。独立验证接收市场机会、风险传导和原组合剩余额度。',baseline=j1,forward=0,orders_enabled=False,evidence=seals,
      completed=[p['strategy_id']for p in versions],prior=previous.snapshot.name,negative='完整机会预测对短模型的改善为负。排序相对优势跨阶段变号，方向确认依赖少数事件。',result='原加密15次首报中3次已空，其余12次中10次随后五期净减。不能据此增加防守或调拨。',limitations='行情重用。HYPE单腿仅3个非重叠窗口，首报仅9段。V7长窗成交代理。没有独立前瞻。',hypothesis='首报后仍有较高实仓时，是否能事前识别会传至周月的风险，且不妨碍修复。',candidates=[],next='WX21只对新出现的首次预警做独立记录，保留仓位、未平余量、净贡献及后续日线修复与周月扩散顺序。冻结后新样本足以挑战已有结论时再评估。')
    atomic_write(final/'state.json',canonical(state));atomic_write(final/'report.md',notes.encode())
    folder=cat(final);atomic_write(folder/'WX20.html',doc.encode())
    atomic_write(folder/'WX20.binding.json',canonical(dict(sources=seals,html=digest(folder/'WX20.html'),state=digest(final/'state.json'),report=digest(final/'report.md'),renderer=digest(Path(__file__)))))
    print(folder/'WX20.html',len(doc.encode()))
if __name__=='__main__':run()
