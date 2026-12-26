"""Render the five SW02 controls as a portable offline report."""
import csv
import json
from pathlib import Path

KEYS = {
    "Z8.SW02-joint@0.1.0": "联合版",
    "Z8.J01-vote-style25@0.1.0": "J01",
    "Z8.SW02-return@0.1.0": "全部归还",
    "Z8.SW02-cash-joint@0.1.0": "联合版同预留现金",
    "Z8.SW02-cash-J01@0.1.0": "J01 同预留现金",
}
SCENARIOS = {
    "normal":"10 万复利",
    "fixed":"7.5 万固定规模",
    "native":"7.5 万原生合约",
    "delay":"延迟一个决策日",
    "half":"减仓半成交",
    "stuck":"轮换卖出受阻",
    "thin":"成交量减半",
    "cross5":"穿价 5 基点",
    "thirdhalf":"第三仓减半卖出",
    "overlap":"新旧仓重叠",
}


def _read(run, name, columns):
    with (run / (name + ".csv")).open(encoding="utf-8-sig", newline="") as source:
        rows = csv.DictReader(source)
        return [{k: row[k] for k in columns.split()} for row in rows
                if row["key"] in KEYS and row["scenario"] in SCENARIOS
                and row["cost"] in ("main", "stress")]


def render(run, dest):
    """Write one standalone report using only the supplied public metrics."""
    run, dest = Path(run), Path(dest)
    metrics = _read(run, "metrics", "cost key scenario cagr dd multiple calmar es turn reserve crypto v7 third gas fee3 resize pressure")
    recovery = _read(run, "recovery", "cost key scenario leg slice n target_gap actual_gap worse_J01 worse_return model")
    index = {(r["cost"],r["key"],r["scenario"]) for r in metrics}
    if len(index) != len(metrics):
        raise ValueError("Duplicate SW02 control metrics")
    available = {k:v for k,v in SCENARIOS.items() if all(
        (cost,key,k) in index for cost in ("main","stress") for key in KEYS)}
    if "normal" not in available:
        raise ValueError("Missing main or stress normal comparison")
    data = dict(labels=KEYS, scenarios=available, metrics=metrics, recovery=recovery)
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<",r"\u003c")
    lines = "".join(f'<path d="M0 {i+58} Q85 {i+140} 195 {i+50} T415 {i+24}"/>'
                    for i in range(-80, 121, 9))
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(HTML.replace("__LINES__", lines).replace("__DATA__", payload).encode("utf-8"))


HTML = r"""<!doctype html>
<html lang="zh-CN"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Z8.SW02-joint@0.1.0 · 储备与培育的联合检验</title>
<style>
*{box-sizing:border-box}
:root{--navy:#103936;--sea:#087773;--sand:#ac632c;--rust:#ad4539;--line:#dbe3df;--soft:#526d6b}
body{margin:0;background:#f4f5ef;color:var(--navy);font:15px/1.65 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
main,header>div,nav>div{max-width:1140px;margin:auto;padding:0 28px}
header{background:#0b3736;color:#fffef8}
header>div{padding-block:30px 34px;position:relative;isolation:isolate;overflow:hidden}
header svg{position:absolute;right:-40px;top:0;width:430px;height:100%;z-index:-1}
header p{color:#c4dfd6;margin:0}
h1,h2,h3{margin:0;line-height:1.35;letter-spacing:-.02em}
h1{font-size:clamp(26px,4vw,43px);margin:10px 0}
h2{font-size:23px}h3{font-size:17px}
small,.note,footer{font-size:13px;color:var(--soft)}
.kicker{font-size:12px;letter-spacing:.13em;font-weight:700;color:#abd8c7}
nav{background:white;border-bottom:1px solid var(--line)}
nav>div,.flex,.tabs{display:flex;align-items:center;gap:14px;flex-wrap:wrap;justify-content:space-between}
nav>div{padding-block:15px}
.tabs{gap:3px;background:#edf1ed;border-radius:10px;padding:4px;justify-content:flex-start}
button{color:var(--soft);font:inherit;font-weight:600;border-radius:7px;cursor:pointer;background:none;border:0;padding:6px 14px;font-size:14px}
button:hover{background:#dce9e4}button[aria-pressed=true]{background:var(--navy);color:white}
button:focus-visible,summary:focus-visible{outline:3px solid #ecaa42}
section{margin:26px auto;border-radius:18px;background:white;border:1px solid var(--line);padding:26px 28px}
.eyebrow{font-size:12px;letter-spacing:.12em;color:var(--sea);font-weight:700;margin-bottom:6px}
.flex{gap:12px}
p{margin:.65em 0 0}
#period{font-size:13px;color:var(--soft)}
.grid{display:grid;grid-template-columns:1.25fr 1fr;gap:25px;margin:20px 0}
.big{font-size:42px;letter-spacing:-.035em;font-weight:650;color:var(--sea);line-height:1.4}
.mini{display:grid;grid-template-columns:1fr 1fr;background:#eef5f1;border-radius:15px;padding:16px 20px;gap:15px;align-content:center}
.mini b{display:block;font-size:22px}
.line{display:grid;grid-template-columns:78px auto 70px;align-items:center;gap:10px;margin:10px 0;font-size:14px}
.line b{text-align:right}.track{height:13px;background:#eff2ed;border-radius:3px;overflow:hidden}
.fill{display:block;height:100%;background:var(--sea);border-radius:3px}
.amber{background:#da964f}
.foot{border-top:1px solid var(--line);padding-top:14px;margin-top:14px}
summary{cursor:pointer;color:var(--sea);font-size:14px;font-weight:bold}
details{margin-top:16px}
.scroller{overflow-x:auto;margin:16px 0 8px}
table{width:100%;border-collapse:collapse;white-space:nowrap;text-align:right;font-size:14px}
th,td{padding:10px 14px;border-bottom:1px solid #edf0ed}
th{font-size:13px;font-weight:500;color:#43645e;background:#f2f6f4}
th:first-child,td:first-child{text-align:left;position:sticky;left:0;font-weight:700}
td:first-child{background:white}tr:last-child td{border:0}
.neg{color:var(--rust)}.pos{color:#006e62}
.call{border-left:3px solid #d6924a;padding:12px 15px;background:#fbf6ea;margin-top:16px;font-size:14px}
.roles{display:grid;grid-template-columns:repeat(3,1fr);gap:20px;margin-top:18px}
.roles div{border-top:2px solid #98c2b6;padding-top:12px}
.roles p{font-size:14px;color:var(--soft)}
.heat td:not(:first-child){border:3px solid white;text-align:center;font-weight:700;padding:13px 8px}
.heat th{text-align:center}.heat small{display:block;font-weight:400}
footer{padding:0 3px 32px}
@media(max-width:770px){
main,header>div,nav>div{padding-inline:14px}
header svg{opacity:.2}header p{font-size:14px}
.grid,.roles{grid-template-columns:1fr;gap:14px}
section{margin:16px auto;padding:18px 15px;border-radius:13px}
button{padding:5px 9px;font-size:13px}
h2{font-size:20px}th,td{padding:9px 10px}
.mini{padding:15px;gap:12px}.mini b{font-size:19px}
#period{width:100%}
}
@media print{body{background:white}section{break-inside:avoid}header{print-color-adjust:exact}.scroller{overflow:visible}th,td{padding:5px}button[aria-pressed=false]{display:none}}


select{min-width:190px;max-width:100%;font:inherit;font-size:14px;color:var(--navy);padding:8px 10px;background:white;border:1px solid #b8cac2;border-radius:8px}
.summary{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;padding-top:23px}
.summary div{background:#e7f2ed;padding:14px 17px;border-radius:12px}
.summary b{font-size:clamp(19px,2.3vw,28px);display:block;margin:3px 0;line-height:1.4}
.summary small{display:block}
tr:first-child td{background:#f2f7f5;font-weight:650}
tr:first-child td:first-child{color:var(--sea)}
.band{display:grid;grid-template-columns:minmax(110px,1fr) 1.3fr 1.3fr;gap:20px;align-items:center;margin:14px 0}
.band b{display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:14px}
.band .track{flex:1;height:10px;min-width:24px}
.band span{width:86px;text-align:right}
.band label{font-size:14px}
.band small{text-align:right}
.alert{background:#fbf6ea;padding:14px 16px;border-radius:10px;color:#74461f;margin-top:17px}
@media(max-width:760px){
.summary{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.summary div{padding:11px}
.band{grid-template-columns:1fr 1fr 1fr;gap:7px}.band b{flex-direction:column-reverse;align-items:flex-end;gap:4px}
.band .track{flex:none;width:100%}.band label{font-size:12px}.band span{width:auto}
}
</style></head>
<body>
<header><div>
<svg viewBox="0 0 400 180" aria-hidden="true" fill="none" stroke="#72baab" opacity=".46">__LINES__</svg>
<div class="kicker">Z8.SW02-joint@0.1.0　 /　 历史研究 · 只读</div>
<h1>储备与培育的联合检验</h1>
<p>第三仓保留多少机会，双核心恢复时又能否及时收回额度？</p>
</div></header>
<nav><div>
<div class="tabs" id="cost" role="group" aria-label="成本"><button value="main">主成本</button><button value="stress">压力成本</button></div>
<label>账本与情景　<select id="scenario"></select></label><span id="period"></span>
</div></nav>
<main>
<section>
<div class="eyebrow">01　复利与风险　 /　 联合版</div>
<h2>相对 J01，收益和回撤如何变化？</h2>
<div class="summary" id="cards" aria-live="polite"></div>
<div id="scope" class="note foot"></div>
<div id="bands"></div>
<p class="note">两列分别以本情景五个版本的绝对最大值为满格。年化越高越好，最大日历回撤越小越好。负年化用橙色表示。</p>
<div class="scroller" id="metrics"></div>
<p class="note">年化差与回撤差均为联合版减去对应行。终值差为联合版终值倍数除以对照倍数再减一。表内“尾损”按研究账本的尾部损失口径列示。</p>
<details><summary>四个对照分别检验什么</summary>
<p>J01 代表原组合。全部归还版取消第三仓预留与持仓，检验保留第三仓的总机会成本。两组现金版分别沿用联合版与 J01 的预留和增强申请，重新核验保证金和缩放，保留调拨成本。</p>
<p id="pairs"></p><p class="note">同预留配对能隔离一部分资金约束影响，但核心成交与权益路径仍可能不同，不能直接视为单个资产的因果贡献。</p></details>
</section>
<section>
<div class="flex"><div><div class="eyebrow">02　水　 /　 恢复能力</div><h2>双核心需要额度时，谁留下了缺口？</h2></div>
<div class="tabs" id="slice" role="group" aria-label="恢复样本"><button value="all">各自回升</button><button value="both">同时回升</button></div></div>
<p class="note">以扣减预留前的各核心总名义上升日为恢复样本。分母为全部归还版逐腿同方向新增需求，缺口逐腿截于该需求再合计。缺口越小越好。</p>
<div id="warning" class="alert" aria-live="polite"></div>
<div id="recovery"></div>
<p class="note">恶化天数按期末模拟持仓缺口比较，长窗 V7 只能使用目标。严格无影响还要检查每个日期、两类缺口和两档成本，不能只依据本页汇总判定通过。空值用“—”表示。</p>
</section>
<section>
<div class="eyebrow">03　木　 /　 来源与代价</div>
<h2>天然气在第三仓中贡献了多少？</h2>
<div id="gas" class="summary"></div>
<div id="legs" class="scroller"></div>
<p class="note">各项为每期金额除以期初权益再逐期相加，不能与复利年化直接比较。天然气已包含在第三仓内，费用另列用于核查，不能重复加减。分项损益不能替代撤去该标的后的整账重放。</p>
<p class="call">天然气从 2026-07-29 起允许进入观察，此前数据只用于预热。七项名单来自已见历史。一次扩池无法证明具备普遍发现和培育新标的的能力。</p>
</section>
<section><div class="eyebrow">04　可执行边界</div><h2>哪些条件会推翻研究假设？</h2>
<div class="roles"><div><h3>本金归属</h3><p>核心恢复优先。未卖旧仓继续占用本金，预留和主账户可用保证金分开。第三仓没有固定本金权利。</p></div><div><h3>风险穿透</h3><p>双核心峰值压力只反映已有冲击口径。缺全账户极端情景和所有在途义务时，无法据此估计强平概率。</p></div><div><h3>证据强度</h3><p>若增量只靠少数事件、在成本或成交扰动下消失，或核心恢复受损，则不支持替换。仍需完整审计与独立前瞻。</p></div></div>
<details><summary>联合版如何试验水与木</summary>
<p>水将原可贷上限乘以 75%，再扣除两核心许可名义的正增量，被动预留保留原额度的四分之一。木按月选 21 期风险归一后正分第一，初次试探至多 1 个账户百分点。5 日与 10 日确认结合中长周期后分级成长，转弱时分步退出。跨标的先退旧仓。</p>
</details></section>
<footer>基线 Z8.J01-vote-style25@0.1.0　·　共同日线旧时钟，未回填新时钟。主 / 压为 10 / 30 基点，加密参与率 1% / 0.5%。一分钟数据只用于模拟执行。历史模拟无委托权，不自动晋级。</footer>
</main>
<script>
const D=__DATA__, keys=Object.keys(D.labels), $=id=>document.getElementById(id);
const state={cost:"main",scenario:"normal",slice:"all"};
const valid=x=>x!==null&&x!==undefined&&x!==""&&Number.isFinite(Number(x));
const num=(x,d=2)=>valid(x)?Number(x).toLocaleString("zh-CN",{minimumFractionDigits:d,maximumFractionDigits:d}):"—";
const pct=x=>valid(x)?num(100*x)+"%":"—";
const signed=(x,s)=>valid(x)?(x>0?"+":"")+num(x*100)+s:"—";
const diff=(a,b)=>valid(a)&&valid(b)?a-b:null;
const relative=(a,b)=>valid(a)&&valid(b)&&+b>0?a/b-1:null;
const delta=(a,b,invert=false)=>{const d=diff(a,b);return '<span class="'+(d===null||d===0?'':(invert?d<0:d>0)?'pos':'neg')+'">'+signed(d,' 点')+'</span>'};
const label=r=>D.labels[r.key];
function table(head,rows){
 return '<div class="scroller"><table><thead><tr>'+head.map(t=>'<th scope="col">'+t+'</th>').join('')+'</tr></thead><tbody>'+
 rows.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
}
function cards(items){return items.map(([name,val,sub])=>'<div><small>'+name+'</small><b>'+val+'</b><small>'+sub+'</small></div>').join('')}
function plot(rows){
 const max=k=>Math.max(1e-12,...rows.map(r=>valid(r[k])?Math.abs(+r[k]):0));
 function line(k,r){
  const x=r[k],size=valid(x)?Math.abs(x)/max(k)*100:0;
  return '<b><i class="track"><i class="fill '+(x<0||k==='dd'?'amber':'')+'" style="width:'+size+'%"></i></i><span>'+pct(x)+'</span></b>';
 }
 return '<div class="band"><small></small><small>年化收益</small><small>最大回撤</small></div>'+
 rows.map(r=>'<div class="band"><label>'+label(r)+'</label>'+line('cagr',r)+line('dd',r)+'</div>').join('');
}
function showRecovery(native){
 const data=D.recovery.filter(r=>r.cost===state.cost&&r.scenario===state.scenario&&r.slice===state.slice);
 const joint=data.filter(r=>r.key===keys[0]&&Number(r.n)>0);
 const bad=joint.filter(r=>Number(r.worse_J01)>0||Number(r.worse_return)>0);
 $('warning').textContent=!joint.length?'当前样本未提供恢复事件，不能判定是否影响核心。':
 bad.length?'联合版在部分恢复日落后于至少一种基准。平均缺口较小也不能抵消个别日期的恶化。':'本表只展示当前样本的恢复情况。仍须逐事件核验目标、成交和旧仓释放。';
 $('recovery').innerHTML=['crypto','V7'].map(leg=>{
   const proxy=leg==='V7'&&!native;
   const rows=keys.map(k=>data.find(r=>r.key===k&&r.leg===leg)).filter(Boolean);
   const head='<h3 style="margin-top:20px">'+(leg==='crypto'?'加密':'V7')+'　<small>'+(proxy?'目标代理':'期末持仓模拟')+'</small></h3>';
   return head+(rows.length?table(['版本','样本日','目标缺口','持仓缺口','较 J01 恶化天数','较归还版恶化天数'],
      rows.map(r=>[label(r),num(r.n,0),pct(r.target_gap),proxy?'—':pct(r.actual_gap),num(r.worse_J01,0),num(r.worse_return,0)])):'<p class="note">该情景无分项记录。</p>');
 }).join('');
}
function refresh(){
 for(const k of ['cost','slice'])for(const el of $(k).children)el.setAttribute("aria-pressed",String(el.value===state[k]));
 const rows=keys.map(k=>D.metrics.find(r=>r.key===k&&r.cost===state.cost&&r.scenario===state.scenario));
 const [a,b,no,ac,bc]=rows, native=state.scenario==='native',fixed=state.scenario==='fixed';
 $('period').textContent=native?'2026-07-29 至 2026-12-10 · 94 期':'2021-10-06 至 2026-12-10 · 1,300 期';
 $('cards').innerHTML=cards([['净年化',pct(a.cagr),'较 J01 '+delta(a.cagr,b.cagr)],['最大日历回撤',pct(a.dd),'较 J01 '+delta(a.dd,b.dd,true)],['终值倍数',num(a.multiple),'较 J01 '+signed(relative(a.multiple,b.multiple),'%')],['双核心峰值压力',pct(a.pressure),'较 J01 '+delta(a.pressure,b.pressure,true)]]);
 $('scope').textContent=native?'三仓使用原生合约历史模拟，固定规模归位。94 期年化受短窗口影响，应优先核对终值和回撤。':
 (fixed?'固定 7.5 万 U，每期归位并保留库存。终值为复合净收益指数倍数。':'10 万 U 起统一账户复利。')+' V7 使用日级净序列，第三仓使用次开盘代理，未计入原生第三仓资金费。';
 $('bands').innerHTML=plot(rows);
 $('metrics').innerHTML=table(['版本','Calmar','尾损','平均预留','年化差','回撤差','终值差'],
 rows.map(r=>[label(r),num(r.calmar),pct(r.es),pct(r.reserve),...((r===a)?['—','—','—']:[delta(a.cagr,r.cagr),delta(a.dd,r.dd,true),signed(relative(a.multiple,r.multiple),'%')])]));
 $('pairs').textContent='相对各自同预留现金版，联合版的终值差为 '+signed(relative(a.multiple,ac.multiple),'%')+'，J01 的终值差为 '+signed(relative(b.multiple,bc.multiple),'%')+'。';
 showRecovery(native);
 $('gas').innerHTML=cards([['天然气贡献',pct(a.gas),'已含在第三仓'],['第三仓净贡献',pct(a.third),'已扣调拨成本'],['第三仓手续费',pct(a.fee3),'费用单列'],['调拨成本',pct(a.resize),'费用单列']]);
 $('legs').innerHTML=table(['版本','加密贡献','V7 贡献','第三仓贡献','其中天然气','双核心峰值压力'],
 rows.map(r=>[label(r),pct(r.crypto),pct(r.v7),pct(r.third),pct(r.gas),pct(r.pressure)]));
}
for(const [key,text] of Object.entries(D.scenarios))$('scenario').add(new Option(text,key));
$('scenario').onchange=()=>{state.scenario=$('scenario').value;refresh()};
for(const k of ['cost','slice'])for(const b of $(k).children)b.onclick=()=>{state[k]=b.value;refresh()};
refresh();
</script></body></html>
"""

