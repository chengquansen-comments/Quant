"""Render WX06 from sealed artifacts. Run after water, check, native_r2, isolation, eval, rotation and dates."""
from .z8_wx06_dates import *
from .z8_wx06_rotation import more
from html import escape
NOTES=r'''# WX06　J01 卖出成交、旧仓积压与第三仓资金回收

## 结论

保留 Z8.J01-vote-style25@0.1.0 和正式 345 报价。16 个执行变体均未通过。D25 仅是事后关注的邻档。它解决了部分换仓时旧卖单与新仓并存的问题，未解决最高保证金压力，也没有可靠证据证明能持续增加收益。

## 回放口径

2021-10-06 至 2026-12-10，1,300 个纽约共同收盘收益。2025-09-05 收盘切分无 HYPE 的 982 期与实际纳入后的 318 期，交界库存连续保留。7.5 万 U 固定执行规模，为核算流动性每期以外部现金调回原规模，净收益复合成指数。净值倍数和年化属于复合指数。主成本与压力成本依次为 10 与 30 基点，加密成交参与率分别为 1% 与 0.5%，资金费按库存计。所有数字来自已见历史。长窗加密以分钟成交估算，V7 为日级损益，第三仓为开盘代理。原生合约短窗另列。

只改变已有加密减多委托的限价。四币统一。共同日级别决策，北京时间 08 时首挂，沿用原有美股开盘余量时段，无新买卖点。先得出 J01 价格，再向阶段起始价上方首个有效跳动价靠近约定比例，向原价截整跳。严格穿价与方向成交量限制不能模拟真实排队。无直接盘口卖一记录。及时成交以信号锚价加权，截止下一共同收盘。到期最长 24 小时，跨周末时到期可能早于下一共同收盘。两种口径分别保存。

主账维持全部原始 J01 目标生成、限制和资金优先级，实际库存差异可能影响后续获批金额。另逐日锁定 J01 七腿最终目标、第三仓预留及损益、V7，逐元素核验目标，独立重算订单。第三项把原 J01 的卖单逐笔原量重报，专门分离成交价差和新增成交。单笔差额以当期收盘估值，不能当作复利终值增量。

## 水与金　兑现能力及生存边界

主成本 J01 普通减仓及时率 84.87%，清仓 97.13%，合并 90.46%。D25 分别为 88.18%、97.20%、92.30%。卖单未及时完成的决策日从 145 降到 119，新仓已买但旧仓未卖完从 83 降到 57，合并等待从 4.19 小时降至 3.78 小时。相同币种、日期与卖单类别按共同请求量比较，覆盖基准 99.29%，合并及时率改善 1.85 个百分点。同币连续未卖完两期及以上的区间从 17 降到 13，最长仍为四期。事件按连续缺口计，不推定是同一笔旧单。

C50 的普通减仓及时率达到 94.15%，清仓 97.63%，重叠天数减至 38，主压期末净值相对 J01 为 −3.83%／−4.15%。C100 合并及时率 99.39%，重叠仅 6 天，主压期末净值低 11.59%／12.00%。仅清仓的 E50 主成本同量让价损失约 1,326 U，多卖部分净避损约 193 U，资金费差约 2 U。单笔合计约 −1,131 U。

原始 J01 主成本清仓未及时完成仅 3 次。2025-07-25 估值的 SOL 之后在原期限内补成，C50 只提前卖出约 8,051 U。2026-06-02 估值的 BTC 即便 C100 也未及时成交。2026-11-16 估值的 HYPE 由 D25 提前卖出约 2,078 U，D50 可卖完。仅此三次不能支持另设清仓阈值。

压力模拟使用历史冻结的维持保证金分档及 1.05 倍维持保证金缓冲。标准冲击按 BTC、ETH、SOL、HYPE、V7 三腿原顺序分别取 −40%、−40%、−40%、−40%、+45%、−45%、−15%，另整体乘 1.10。首挂时固定价格和核心权益，按实际模拟成交时序逐次重算，V7 沿用该日目标。旧仓未退出继续占用，另测所有实际新增先完成而卖单未成。该模拟只衡量核心仓面临离散冲击的损失与维持保证金之和，无法推断真实统一账户强平概率。

主成本强冲击峰值 96.98%，压力成本 94.80%，J01、D25、D50 一致。主压分别有 14／16 个决策日达到 85% 预警水平，其中各 10 天首挂前已达预警。最高点发生在 2025-07-11 对应的首挂前。D25 未减少警戒天数，模拟中也没有从超出 100% 降到安全区间的案例。主成本日终标准压力峰值仍为 88.65%。只改挂单不能消除首挂前既有风险。

## 五行、周期与势能

木方面，合成市场成功修复后前五期的平均组合收益，J01 和 D25 主成本均约 2.39%。火方面，净年化由 317.57%／286.10% 到 319.35%／287.36%。土方面，主成本最长水下期同为 173 天。金方面，主压日历最大回撤由 22.31%／23.27% 到 22.33%／23.00%，超过 15% 的回撤次数由 11／13 降到 10／13，超过 20% 的次数都为 3。水改善没有稳定转化成金的改善。

无 HYPE 段 D25 的主压相对终值为 +1.51%／+1.09%，主成本合并及时率由 91.08% 到 92.79%，最大回撤由 22.31% 到 22.33%。有 HYPE 段相对终值为 +0.70%／+0.61%，主成本合并及时率从 87.14% 到 89.66%，最大回撤从 19.45% 到 19.39%。同期虚拟双币再跑，相对终值变为 −0.06%／−0.07%。这说明结果依赖当时的篮子和换仓路径，不能据此单独归因 HYPE。第三仓五种替换均保留 D25 的微弱终值优势。

按 21／63 共同收盘均线分层，主成本 D25 相对 J01 的对数增量中，扩张贡献 +2.12 个百分点，转弱贡献 −0.21 个百分点。修复和收缩合计约 +0.29 个百分点。过去相似路径估计的上低下高组在可估阶段贡献约 +1.46 个百分点，前轮校准未通过，仅作描述。周期和势能之间不合并计功。金生水得到部分支持，水支持安全的效果仍缺乏证据，水克火的让价成本十分明确。

## 反证与可靠性

D25 只在同次提交存在新增和减仓时，将已有减仓限价离近端的剩余距离缩短四分之一。D50 是同类事先冻结的中心版本，主压相对终值仅 +0.23%／−0.05%。D25 原始结果 +2.23%／+1.71%，锁定获批目标后约 +2.23%／+1.71%，事后逐仓匹配平均名义后 +3.08%／+2.46%。后者按各仓平均名义较小值等比缩减含成本收益，不用作可执行净值。半数成交压力下 D25 仍为 +1.23%／+1.02%，薄量为 +2.07%／+2.00%，换仓减仓完全受阻时两档均为零。延迟一共同日后 −1.49%／−1.74%。

固定原卖单的主成本 D25 合计改善 1,564 U，其中 SOL 约 1,473 U。按任一整年切回原报价均保持正增量，但 2023-12-27、2024-11-25、2026-08-27 三个信号日同时改回 J01 后从头连续重放，终值差为 −0.08%／−0.38%。三天均来自 SOL，四币均按原规则撤销。此为事后反证。按事先冻结的 13 个大阶段，前三正贡献份额 73.83%／74.71%，联合撤回后 +0.06%／−0.15%。不能把跨年份和跨市场阶段视为独立重复验证。

126 期非重叠 Calmar 窗首端起算 D25 主压胜 7／10、6／10，末端起算 5／10、4／10。252 期首端 4／5、4／5，末端 3／5、2／5。有 HYPE 仅 318 期，无法单独支撑四个长窗。预先冻结的中心规格和 J01 扩展训练择优后相对终值 −0.32%／−0.40%，504 期滚动为 −0.22%／−0.32%。D25 不在该选择集内。

局部 17 路八块 PBO 为 4.29%，拼入同窗 58 个其他历史版本后升至 77.14%，均为选择族诊断。扩充搜索仍未覆盖所有历史试验，完整族 PBO 和 DSR 保留证据不足。已知集合的 DSR 较高无法替代相对 J01 的增量验证。无独立前瞻。保留所有失败项，不追认新冠军。

## 第三仓与后续

原生重叠仅 2026-07-29 至 2026-12-10。固定 7.5 万主成本下，D25 组合收益 50.35%，J01 为 49.46%，日历回撤 13.94% 与 14.37%。复利本金账本的同期相对终值优势仅约 0.19%。94 期重叠不能覆盖无 HYPE 时期，也不是独立样本外。

固定其他执行为 J01，主成本常态 21 个有净回收需求的交易日合计 53,820 U。第三仓卖方参与率假设从 5% 提高到 10%，仍受原深度上限约束。开盘 5／15／30／60 分钟可确认比例由 39.45%／69.12%／88.67%／95.93% 到 41.68%／73.73%／88.68%／95.95%。15 分钟累计多确认约 2,479 U，主要来自 4 天。30 分钟仅多约 7 U。主成本区间收益由 49.457% 到 49.475%，回撤约 14.37%。压力成本净回收 19 天，15 分钟由 71.51% 到 76.18%。尚无更高参与率可以实际实现的独立证据，也未核实跨账户到账，模型不提前释放或重复使用资金。

下一步优先记录真实部分成交、撤销回执、盘口深度与可用保证金变动。研究上把首挂前存量风险与新旧仓重叠风险分开。前者需要独立的风险预算研究，后者可先对照资金确认后再放行原计划新增的代价。本轮未改策略、检阅默认、委托权限或实际账户。'''
HTML=r'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>WX06 · J01 的流动性与风险</title>
<style>
*{box-sizing:border-box}body{margin:auto;background:#f4f6f5;color:#18373a;font:15px/1.65 system-ui,'Microsoft YaHei';font-variant-numeric:tabular-nums}main{max-width:1280px;margin:auto;padding:0 3vw 4rem}header{background:#123a40;color:#fff;padding:30px 3vw;border-bottom:4px solid #c99845}header div{margin:auto;max-width:1200px}h1{font-size:clamp(23px,4vw,35px);line-height:1.4;margin:6px 0}h2{font-size:20px;margin:24px 0 8px}small,.hint{color:#526c70}header small{color:#a9e3da}button,select{background:#fff;border:1px solid #abc9c9;padding:5px;font:inherit;border-radius:6px;color:inherit}label{margin-right:12px;white-space:nowrap}nav{padding:10px 0;position:sticky;top:0;z-index:1;background:#f4f6f5eF;border-bottom:1px solid #d0dcdb}section{overflow-x:auto;border-radius:9px;margin:8px 0;background:white}table{border-collapse:collapse;min-width:100%;white-space:nowrap;text-align:right;font-size:14px}td,th{padding:7px 10px;border-bottom:1px solid #e0eae9}th{background:#e2eae9}td:first-child,th:first-child{text-align:left}tbody tr:hover{background:#fff2d0}tr.sel{background:#d9f3e9;font-weight:650}tr.base{background:#eef2fc;font-weight:600}svg{width:100%;min-width:650px;display:block}svg text{font:13px system-ui;fill:#476266}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(154px,1fr));gap:8px;margin:12px 0}.cards div{background:white;border-radius:9px;padding:12px}.cards strong{display:block;font-size:22px;color:#02695d}article{max-width:950px}details{margin:14px 0;background:#fff;padding:12px;border-radius:8px}summary{cursor:pointer;font-weight:bold}p{margin:8px 0}b{color:#126b61}
</style>
<header><div><small>J01　/　WX06　·　水与金　　2021-10-06 — 2026-12-10</small>
<h1>更快卖出，能否让组合更安全？</h1>保留 J01。同步换仓小幅让价减少了积压，最危险时刻的压力仍在。全部结果来自已见历史。</div></header>
<main><nav><label>成本 <select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select></label>
<label>时段 <select id="phase"><option value="all">完整历史</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select></label>
<label>观察 <select id="key"></select></label></nav>
<div class="cards" id="cards"></div><p id="title"></p>
<h2>01　退出速度与组合代价</h2><section id="metrics"></section>
<p class="hint">A 只改普通减仓首挂，B 只改开盘卖单余量，C 两段全部卖单，D 同时有新增与卖出请求才改两段卖单，E 只改清仓两段。数字为从原报价到当时近端价的距离缩短百分比。D25 是回看后关注的邻档。未卖完按日计，重叠指新仓已成交但旧卖单尚有余额。等待时长上限为 24 小时。</p>
<section id="chart"></section><p class="hint">上图为相对 J01 的累计净值变化，同段从零开始。下方两条线为分段重置高点的共同收盘回撤，表中最大回撤按含休市日的日历净值计算。</p>
<h2>02　五个目标的得失</h2><section id="five"></section>
<p class="hint">木观察成功修复后前 5 期收益，成功标签仅事后归因。火看上行捕获，土看回撤与水下时间，金看尾损和压力，水看减仓与旧仓。压力以首挂时估值冻结，逐次成交后重算核心持仓并取峰值，冲击放大至 1.1 倍。新仓先成取先买完、旧仓仍在的极端顺序。均为情景值。</p>
<h2>03　同一批卖单，收益来自哪里</h2><section id="orders"></section><section id="exit"></section>
<p class="hint">固定 J01 委托，按信号锚价折算请求金额，卖出价差按双方都成交的部分计算。多卖部分与下一共同收盘价比较，已扣模拟费用。未继续追踪这些单笔带来的后续调拨，不能与完整净值相加。其中清仓明细只列 J01 未及时清仓的原始请求。</p>
<h2>04　周期与势能</h2><section id="phaseview"></section>
<p class="hint">21/63 共同收盘均线四阶段。势能按过去相似行情估计相对上行和下行空间，前 504 期没有标记。两套分组相互重叠，不能相加。势能预测未通过前轮校准，不作信号。</p>
<h2>05　第三仓收回资金的速度</h2>
<label>原生账本 <select id="ledger"><option value="fixed">固定执行</option><option value="compound">复利本金</option></select></label><label>成交容量 <select id="mode"><option value="liquid">常态</option><option value="thin">薄量</option></select></label>
<section id="native"></section>
<p class="hint">单列 2026-07-29 至 12-10 的 94 期原生重叠样本，仅有 HYPE 段有数据。上表固定加密 J01，仅动第三仓卖方容量假设。净回收扣掉买方义务、费用及已知正资金费，且不超过回收需求。跨场所到账时间未知。禁止把未成交或未确认金额计入当日新增。</p>
<h2>06　抗过拟合与反证</h2><section id="audit"></section><section id="drop"></section>
<p class="hint">以上为完整历史。126 期有 10 窗，252 期有 5 窗，首尾两种对齐分别计。撤销时从原始库存重放，单段取逐一撤销后最差值，前三取两档最佳组合交叉撤销后最差值。最后一表按三天逐一或联合改回 J01。空白为未测或不足。</p>
<details open><summary>完整结论、限制与复核方法</summary><article>%%NOTES%%</article></details></main>
<script>const data=%%PAYLOAD%%;
const $=id=>document.getElementById(id),pct=n=>n==null||n===''?'—':(100*n).toFixed(2)+'%',num=(x,d=0)=>x==null||x===''?'—':Number(x).toLocaleString('zh-CN',{minimumFractionDigits:d,maximumFractionDigits:d}),keys=['J01','D25','D50','C50','C100','A50','B50','E50','A25','A75','B25','B75','C25','C75','D75','E25','E75'];
function table(id,labels,rr){$(id).innerHTML='<table><thead><tr>'+labels.split(' ').map(s=>'<th>'+s+'</th>').join('')+'</tr></thead><tbody>'+rr.map(r=>'<tr class="'+(r[0]===$('key').value?'sel':r[0]==='J01'?'base':'')+'">'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table>'}
function chart(k,c,ph){
 let [l,r]=data.spans[ph],path=n=>data.v[c+n].slice(l,r+1),a=path(k),b=path('J01'),z=a.map((x,i)=>x/a[0]*b[0]/b[i]-1),lo=Math.min(0,...z),hi=Math.max(0,...z),diff=Math.max(.0001,hi-lo);
 let x=i=>95+823*i/(r-l),y=v=>30+120*(hi-v)/diff,dd=v=>{let h=v[0];return v.map(w=>1-w/(h=Math.max(h,w)))},p=dd(a),q=dd(b),max=Math.max(.01,...p,...q);
 let s='<svg viewBox="0 0 965 332" role="img" aria-label="相对净值和回撤路径">',txt=(i,j,t)=>'<text x="'+i+'" y="'+j+'">'+t+'</text>',line=(v,f,col)=>'<polyline stroke="'+col+'" fill="none" stroke-width="1.7" points="'+v.map((n,i)=>x(i).toFixed(1)+','+f(n).toFixed(1)).join(' ')+'"/>';
 s+=txt(15,19,'相对净值　'+k+' / J01')+txt(14,40,pct(hi))+txt(14,150,pct(lo))+txt(14,190,'共同收盘回撤　绿色 '+k+'　灰色 J01')+txt(14,212,'0%')+txt(14,299,pct(-max))+txt(95,323,data.ds[l])+txt(842,323,data.ds[r]);
 for(let t of [y(0),207,299])s+='<path d="M95 '+t+'H918" stroke="#becaca"/>';
 s+=line(z,y,'#087867')+line(q,v=>207+92*v/max,'#8997af')+line(p,v=>207+92*v/max,'#027763');$('chart').innerHTML=s+'</svg>'
}
$('key').innerHTML=keys.map(k=>'<option>'+k+'</option>').join('');$('key').value='D25';
function render(){
 const k=$('key').value,c=$('cost').value,h=$('phase').value,sel=x=>x.cost===c&&x.phase===h,focus=x=>x.key===k&&sel(x);
 const get=n=>data.metrics.find(x=>x.key===n&&sel(x)),a=get(k),b=get('J01');
 $('cards').innerHTML=[['期末净值相对 J01',pct(a.relative)],['普通减仓及时',pct(a.sell_timely)],['清仓及时',pct(a.exit_timely)],['旧卖单未完',a.missed+' 天'],['日历最大回撤',pct(a.dd)],['冲击压力峰值',pct(a.uplift)]].map(r=>'<div>'+r[0]+'<strong>'+r[1]+'</strong></div>').join('');
 $('title').innerHTML='<b>'+k+'</b>　'+data.ids[k]+'　·　累计未及时卖出 '+num(a.miss_sum)+' U，J01 为 '+num(b.miss_sum)+' U。委托按锚价汇总，跨日可能重复计入同一库存。';
 table('metrics','策略 年化 最大回撤 终值差 普通减仓 清仓 合并及时率 未卖完天 重叠天 残仓天 等待小时',keys.map(get).map(v=>[v.key,pct(v.cagr),pct(v.dd),pct(v.relative),pct(v.sell_timely),pct(v.exit_timely),pct(v.reduce_timely),v.missed,v.overlap,v.open_exit,num(v.reduce_hours,2)]));chart(k,c,h);
 table('five','策略 木·修复 火·上行 土·水下均方根 最长水下日 超15%次数 超20%次数 尾损 强压力 新仓先成 年换手 平均名义 Calmar 夏普 Sortino',keys.map(get).map(v=>[v.key,pct(v.wood),pct(v.capture),pct(v.ulcer),v.under_days,v.n15,v.n20,pct(v.es),pct(v.uplift),pct(v.newfirst),num(v.turn,1),pct(v.gross),num(v.calmar,2),num(v.sharpe,2),num(v.sortino,2)]));
 table('orders','类别 请求U 原及时率 新及时率 同量价差U 提前避损U 提前踏空U 资金费差U 合计U',data.same.filter(focus).map(t=>[['普通减仓','清仓','合计'][+t.flag],num(t.requested),pct(t.before/t.requested),pct(t.after/t.requested),num(t.price),num(t.gain),num(t.loss),num(t.saved_fee),num(t.net)]));
 table('exit','信号日 估值日 标的 请求U 原及时成交U 新及时成交U 净差U',data.rare.filter(x=>x.key===k&&x.cost===c&&+x.i>=data.spans[h][0]&&+x.i<data.spans[h][1]).map(t=>[t.signal,t.close,t.coin,num(t.requested),num(t.before),num(t.after),num(t.net,2)]));
 table('phaseview','状态 期数 卖出及时率 累计余量U 相对对数贡献 高压力期',data.ph.filter(focus).map(t=>[t.state,t.n,pct(t.rate),num(t.gap),pct(t.rel_log),t.high]));
 table('native','容量 回收日 需求U 5分钟 15分钟 30分钟 60分钟 收盘 组合收益 最大回撤',data.nt.filter(x=>x.mode===$('mode').value&&x.ledger===$('ledger').value&&x.cost===c).map(t=>[t.factor+' 倍',t.recall_days,num(t.need),...['back5','back15','back30','back60','backend'].map(n=>pct(t[n]/t.need)),pct(t.total),pct(t.dd)]));
 table('audit','版本 同目标终值差 同敞口终值差 延迟一天 撤单段 撤前三段 头三段占比 126首/尾胜数 252首/尾胜数 结论',keys.slice(1).map(n=>data.rob.find(t=>t.key===n&&t.cost===c)).map(t=>[t.key,pct(t.locked),pct(t.matched),pct(t.delay),pct(t.omit1),pct(t.omit3),pct(t.top3),t['126-head']+' / '+t['126-tail'],t['252-head']+' / '+t['252-tail'],'未通过']));
 table('drop','版本 撤销的信号日 相对终值 最大回撤 Calmar差',data.days.filter(t=>t.cost===c).map(t=>[t.key,t.omit,pct(t.rel),pct(t.dd),num(t.dcal,3)]))
}
for(let id of ['cost','phase','key','mode','ledger'])$(id).onchange=render;render();</script></html>'''
def run():
    sources={q.name:verified(q)for q in [out,test,native,xdir,final,more,ablate]}
    check_paths()
    z=np.load(final/'summary.npz');ds=z['dates'].tolist()
    meta=data(final,'index')
    nav={r['cost']+r['key']:z['nav'][int(r['i'])].tolist()for r in meta if r['case']=='normal'}
    assert len(nav)==34
    notes=NOTES+'\n\n## 冻结版本和执行边界\n\n'
    notes+='模块 Z8.WX06-water、Z8.WX06-check、Z8.WX06-T-r2、Z8.WX06-isolation、Z8.WX06-eval、Z8.WX06-rotation、Z8.WX06-dates 均为 @0.1.0。Z8.WX06-T 首次核验时误以复利结果比固定规模而中止，原始失败记录与两套重放分别保留。T 仅为资金回收核对与容量情景，未改变正式策略。\n\n'
    notes+='  共有一个正式对照与 16 个执行变体。J01 为原策略，A 仅普通减仓首挂，B 仅卖单开盘余量，C 所有卖单两段，D 仅同步换仓的卖单两段，E 仅清仓两段。其余数字表示缩短原挂价至近端的剩余距离比例。\n\n'
    notes+='\n\n'.join([f'{n}　{ids[n]}'for n in names])+'\n\n第三仓容量与确认观察项定义如下。\n\n'+'、'.join('Z8.WX06-T'+str(h)+'-'+str(b)+'@0.1.0' for h,b in product([1,1.5,2],[5,15,30,60,'close']))+'。'
    payload=dict(ds=ds,spans={k:[l,r]for k,l,r in spans},v=nav,ids=ids,
        metrics=[q for q in data(final,'metrics')if q['case']=='normal'],ph=data(final,'phase'),nt=[q for q in data(native,'native')if q['key']=='J01'],
        rare=data(xdir,'exit'),same=data(final,'same'),rob=data(final,'robust'),days=data(ablate,'days'))
    body=''.join('<h3>'+escape(t.lstrip('# '))+'</h3>' if t.startswith('#')else'<p>'+escape(t)+'</p>'for t in notes.split('\n\n'))
    doc=HTML.replace('%%NOTES%%',body).replace('%%PAYLOAD%%',json.dumps(payload,ensure_ascii=False,separators=(',',':'),allow_nan=False))
    atomic_write(final/'report.md',notes.encode())
    state=dict(goal='固定正式J01目标，仅改善退出与净回收',retain=j1,forward=0,orders_enabled=False,scope='历史研究，独立前瞻未完成',results='16个候选未过。D25减少重叠、未改善峰值，三天联合撤回后不保留收益。第三仓提速增量集中在开盘后15分钟。',candidates=ids,tests=list(sources),limits='原生94期，实际排队、到款、盘前保证金变化未知。',next='分离首挂前库存与新旧仓重叠，记录真实订单和款项确认，保持正式报价。')
    atomic_write(final/'state.json',canonical(state))
    dest=cat(final);atomic_write(dest/'WX06.html',doc.encode())
    atomic_write(dest/'WX06.binding.json',canonical(dict(sources=sources,html=digest(dest/'WX06.html'),report=digest(final/'report.md'),state=digest(final/'state.json'),renderer=digest(Path(__file__)))))
    print(dest/'WX06.html')
if __name__=='__main__':run()
