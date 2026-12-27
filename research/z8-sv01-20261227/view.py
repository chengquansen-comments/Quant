"""Build the offline SV01 report from published, aggregate CSV files only."""
import csv
import json
from pathlib import Path

FOCUS = "Z8.SV01-failure@0.1.0"
BASE = "Z8.J01-vote-style25@0.1.0"
CASES = {
    "normal": "10 万 U · 复利",
    "fixed": "7.5 万 U · 固定规模",
    "native": "7.5 万 U · 原生合约",
    "delay": "历史延迟",
    "lag1": "单次移位延迟",
    "vlag": "仅 V7 调整延迟",
    "vhalf": "V7 每期调整一半",
    "vstale": "V7 减额滞留",
    "half": "减仓半成交",
    "stuck": "轮换卖出受阻",
    "overlap": "新旧仓重叠",
    "thin": "成交量减半",
    "cross5": "穿价 5 基点",
}


def _read(run, name, fields):
    path = run / (name + ".csv")
    columns = ["cost", "key"] + fields.split()
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(f)
        return [{k: (r.get(k) or "").strip() for k in columns}
                for r in rows if r["cost"] in ("main", "stress") and
                ("scenario" not in columns or r["scenario"] in CASES)]


def build(run, dest):
    """Write a single UTF-8 file. The browser needs no server or other files."""
    run, dest = Path(run), Path(dest)
    metrics = _read(run, "metrics", "scenario start end n cagr dd multiple calmar es turn "
                    "capture underwater d15 d20 gross pressure")
    sv = _read(run, "sv", "scenario days episodes sector wood fire earth metal water "
               "cut_fee recovery3 v7log crypto_log third_log")
    solo = _read(run, "standalone", "cagr dd multiple turn")
    for rows in (metrics, sv, solo):
        if len({(r["key"], r["cost"], r.get("scenario")) for r in rows}) != len(rows):
            raise ValueError("Duplicate comparison row")
    data = dict(base=BASE, focus=FOCUS, cases=CASES, metrics=metrics, sv=sv, solo=solo)
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(PAGE.replace("__DATA__", payload).encode("utf-8"))


PAGE = r"""<!doctype html>
<html lang="zh-CN"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SV01 · 半导体仓五行检验</title>
<style>
*{box-sizing:border-box}
:root{--ink:#163839;--sub:#526969;--green:#056e65;--rust:#a64d28;--bg:#f2f5f0;--rule:#dce5df}
body{margin:0;background:var(--bg);font:15px/1.68 system-ui,"Microsoft YaHei",sans-serif;color:var(--ink);font-variant-numeric:tabular-nums}
header{background:#0e3739;color:#fffefa}
main,nav>div,header>div{max-width:1160px;margin:auto;padding:0 26px}
header>div{padding-block:30px;display:flex;justify-content:space-between;gap:32px;align-items:center}
header p{color:#cae3de}
header svg{width:216px;flex-shrink:0}
h1,h2,h3{line-height:1.36;margin:0;letter-spacing:-.02em}
h1{font-size:clamp(26px,4vw,44px);margin:6px 0 0}
h2{font-size:23px}h3{font-size:17px}p{margin:8px 0 0}
sup{font-size:12px}
.kicker{font-size:12px;letter-spacing:.14em;font-weight:650;color:var(--green);margin-bottom:6px}
header .kicker{color:#9ed8c6}
small,.note,footer{font-size:13px;color:var(--sub)}
nav{background:white;border-bottom:1px solid var(--rule)}
nav>div,.row,.tabs{display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap}
nav>div{padding-block:16px}
.tabs{background:#edf2ed;gap:3px;padding:4px;border-radius:10px}
button,select{font:inherit;font-weight:600;cursor:pointer;padding:6px 12px;border:0;border-radius:7px;font-size:14px;background:none;color:var(--ink);min-width:0}
button:hover{background:#dde8e4}
button[aria-pressed=true]{background:#133e3e;color:white}
button:disabled{opacity:.5;cursor:auto}
select{border:1px solid #bbcdc5;background:white;max-width:100%}
label{display:flex;align-items:center;gap:10px;font-size:14px;min-width:0}
label span{white-space:nowrap}
#version{max-width:min(396px,66vw)}
section{margin:24px 0;background:white;border-radius:16px;padding:24px 26px;border:1px solid var(--rule)}
#key{word-break:break-word}
.grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:18px 0 12px}
.grid div{background:#edf5f1;border-radius:11px;padding:12px 16px}
.grid b{display:block;font-size:clamp(20px,2.25vw,28px);line-height:1.43;margin:3px 0}
.grid small{display:block}
.sheet{overflow:auto;margin:14px 0 10px;scrollbar-width:thin}
table{border-collapse:collapse;font-size:14px;text-align:right;width:100%;white-space:nowrap}
th,td{padding:10px 11px;border-bottom:1px solid #e9efeb}
th{font-size:13px;font-weight:600;color:#405e59;background:#f2f6f4}
td:first-child,th:first-child{text-align:left}
td:first-child{font-weight:650}
tr.picked td{background:#e6f2ed;color:#006357}
tr.base td{background:#f8f7f1}
tr:last-child td{border-bottom:0}
.pos{color:var(--green)}.neg{color:var(--rust)}
.call{border-left:3px solid #ce9953;background:#faf6ea;padding:11px 16px;margin:15px 0 0;font-size:14px}
details{margin-top:14px}
summary{cursor:pointer;font-weight:600;color:#126960;font-size:14px}
.elements{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px;margin:18px 0 12px}
.elements article{border-top:3px solid var(--tone);padding:14px 2px}
.elements small{display:block}
.elements h3{display:flex;align-items:center;gap:8px;font-size:16px;margin-bottom:12px}
.glyph{font-style:normal;background:var(--tone);color:white;border-radius:50%;width:32px;height:32px;line-height:32px;text-align:center;font-weight:650;flex-shrink:0}
.val{font-size:clamp(22px,2.25vw,28px);font-weight:650;line-height:1.55}
.subhead{border-top:1px solid var(--rule);margin-top:19px;padding-top:19px}
#logs{display:grid;gap:10px;padding:18px 0 12px}
.logrow{display:grid;align-items:center;grid-template-columns:104px 1fr 100px;gap:15px;font-size:14px}
.logrow b{text-align:right}
.rail{display:grid;grid-template-columns:1fr 1fr;background:#f0f4f0;border-radius:4px;overflow:hidden}
.rail span{height:14px;display:flex;justify-content:flex-end}
.rail span+span{justify-content:flex-start;border-left:1px solid #79958c}
.rail i{display:block;background:#bb693d}.rail span+span i{background:#0c8378}
footer{padding:0 2px 30px}
@media(max-width:950px){
.elements{grid-template-columns:repeat(3,minmax(0,1fr))}
}
@media(max-width:740px){
main,nav>div,header>div{padding-inline:14px}
header svg{display:none}
section{padding:18px 14px;margin:15px 0}
h2{font-size:20px}header p{font-size:14px}
button,select,label{font-size:13px}button,select{padding:6px 9px}
nav>div{justify-content:flex-start;gap:8px 16px}
.grid,.elements{grid-template-columns:repeat(2,minmax(0,1fr));gap:9px}
.grid div{padding:10px}.elements article{padding:11px 0}
.val{font-size:21px}.elements h3{font-size:15px}
.logrow{grid-template-columns:70px 1fr 85px;gap:8px}
td,th{padding:9px}
}
@media print{header{print-color-adjust:exact}section{break-inside:avoid}.sheet{overflow:visible}th,td{padding:5px;font-size:11px}button[aria-pressed=false]{display:none}}
</style></head>
<body>
<header><div><div>
<div class="kicker">Z8.SV01-failure@0.1.0　 /　 只读研究</div>
<h1>半导体仓 · 五行检验</h1>
<p>对照原 J01，分别看修复参与、持盈、账户承载、尾部保护与退出兑现。</p>
</div>
<svg viewBox="0 0 220 118" aria-hidden="true">
<g fill="none" stroke="#73a9a4" stroke-width="1.4">
<path d="M0 19h55l23 23h91m-169-9h46l24 24h149M0 48h38l24 24h122l17 17h19M0 62h31l24 24h118l18 18h29M0 77h24l24 24h94"/>
<path d="M219 27h-88l-20-20H75m145 6h-38m-69 103H42L17 91H0" stroke="#b4cfae"/>
</g><g fill="#e2b475"><circle cx="169" cy="42" r="4"/><circle cx="142" cy="101" r="4"/><circle cx="75" cy="7" r="4"/></g>
</svg></div></header>
<nav><div>
<div class="tabs" id="cost" role="group" aria-label="成本"><button value="main">主成本</button><button value="stress">压力成本</button></div>
<label><span>账本与情景</span><select id="scenario"></select></label>
<label><span>候选版本</span><select id="version"></select></label>
</div></nav>
<main>
<section>
<div class="row"><div><div class="kicker">01　完整组合</div><h2>净复利与回撤</h2></div><small id="period"></small></div>
<p class="note" id="key"></p>
<div id="cards" class="grid" aria-live="polite"></div>
<p id="scope" class="note"></p>
<div id="compare"></div>
<p class="note">差值均为候选减原 J01，终值相对差用候选终值倍数除以 J01 倍数再减一。回撤按日历净值计算，Calmar 采用共同收盘。上涨捕获以原组合正收益日为样本。</p>
</section>
<section>
<div class="kicker">02　五行职责</div><h2>半导体仓的机会与组合代价</h2>
<div id="elements" class="elements" aria-live="polite"></div>
<p class="note">木、火、水按 V7 计，土、金按组合计。木的修复成功需要事后确认，只用于评价。火以原 V7 贡献为正的时期为分母，土看日历回撤均方根，金看尾部平均损失。水仅能在原生合约窗按请求锚价统计。</p>
<div id="extra"></div>
<p class="note">行业方向按 3 ×（SOXL 有符号目标 − SOXS 有符号目标）近似，SPY 单列于此口径之外。减额连续段会受恢复期影响。调拨费差逐期按权益归一后相加。谷后三期为原 V7 重大回撤谷底后 3 期的平均贡献差，属于事后诊断。</p>
</section>
<section>
<div class="kicker">03　三仓归因</div><h2>哪些仓位改变了终值？</h2>
<p class="note">图示候选与原 J01 的累计净对数贡献之差。左侧为负，右侧为正，共用本图最大绝对值刻度。</p>
<div id="logs" aria-live="polite"></div>
<div id="identity" class="call"></div>
<p class="note">三仓共用权益、额度及执行约束。归因差额包含资金与成交路径变化，不代表单独撤销某仓后的收益。</p>
</section>
<section>
<div class="kicker">04　原始分组</div><h2>同窗版本对照</h2>
<div id="variants"></div>
<p class="note">高亮为当前候选。只列已保存的同成本、同情景版本，按档案顺序排列。压力为双核心模拟冲击峰值，不能据此推断统一账户的强平风险。</p>
<div class="subhead"><h3>V7 归一单仓 · 全窗日收益代理</h3>
<p class="note">此表只随成本切换，固定采用原全窗。归一口径不代表独立实盘，不能与组合复利、固定规模或原生子窗直接拼接。</p><div id="solo"></div></div>
</section>
<footer>基准 Z8.J01-vote-style25@0.1.0　·　历史共同日线时钟。仅保留已完成日线的决策，小时及分钟资料不生成新交易点。缺少口径或分母无定义时显示“—”。各项职责单列，不合成总分。已见历史不构成独立前瞻，研究结果无自动晋升及委托权限。</footer>
</main>
<script>
const D=__DATA__, $=id=>document.getElementById(id);
const state={cost:'main',scenario:'normal',key:D.focus};
const ok=x=>x!==null&&x!==undefined&&x!==''&&Number.isFinite(Number(x));
const fmt=(x,d=2)=>ok(x)?Number(x).toLocaleString('zh-CN',{minimumFractionDigits:d,maximumFractionDigits:d}):'—';
const pct=x=>ok(x)?fmt(x*100)+'%':'—';
const integer=x=>fmt(x,0);
const diff=(x,b)=>ok(x)&&ok(b)?x-b:null;
const rel=(x,b)=>ok(x)&&ok(b)&&+b>0?x/b-1:null;
const signed=(x,f=1,d=2,u='')=>ok(x)?(x>0?'+':'')+fmt(x*f,d)+u:'—';
const esc=s=>String(s||'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const title=k=>k===D.base?'J01 原版':k===D.focus?'SV01 主版':esc(k);
const lift=(v,sign=1,unit=' 点')=>'<span class="'+(!ok(v)||v===0?'':v*sign>0?'pos':'neg')+'">'+signed(v,100,2,unit)+'</span>';
const blank=s=>'<p class="call">—　'+s+'</p>';
const labels=Object.entries(D.cases);
const list=rows=>rows.filter(r=>r.cost===state.cost&&r.scenario===state.scenario);
const get=(rows,key)=>rows.find(r=>r.key===key)||{};
function options(id,choices,current,preferred){
 const el=$(id);
 el.replaceChildren();
 for(const [id,label] of choices)el.add(new Option(label,id));
 const allowed=choices.map(x=>x[0]);
 el.value=allowed.includes(current)?current:allowed.includes(preferred)?preferred:allowed[0]||'';
 el.disabled=!allowed.length;
 return el.value;
}
function table(head,rows,cells){
 if(!rows.length)return blank('没有该口径的归档数据。');
 return '<div class="sheet"><table><thead><tr>'+head.map(t=>'<th scope="col">'+t+'</th>').join('')+'</tr></thead><tbody>'+
 rows.map(r=>'<tr class="'+(r.key===state.key?'picked':r.key===D.base?'base':'')+'"><td>'+title(r.key)+'</td>'+cells(r).map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
}
function summary(a,b,m){
 $('period').textContent=a.start&&a.end?a.start+' 至 '+a.end+' · '+integer(a.n)+' 期':'—';
 $('key').textContent=state.key+'　对照　'+D.base;
 $('cards').innerHTML=[
  ['净年化',pct(a.cagr),'较 J01 '+lift(diff(a.cagr,b.cagr))],
  ['最大日历回撤',pct(a.dd),'较 J01 '+lift(diff(a.dd,b.dd),-1)],
  ['终值倍数',fmt(a.multiple),'相对差 '+lift(rel(a.multiple,b.multiple),1,'%')],
  ['尾部平均损失',pct(a.es),'较 J01 '+lift(diff(a.es,b.es),-1)]
 ].map(([k,v,n])=>'<div><small>'+k+'</small><b>'+v+'</b><small>'+n+'</small></div>').join('');
 const c=state.scenario;
 $('scope').textContent=c==='native'?'7.5 万 U 原生合约模拟，样本期较短。年化可能放大短期变化，应同时核对终值和回撤。':
 (c==='fixed'?'7.5 万 U 固定规模。':'10 万 U 起统一账户复利。')+' 长窗 V7 使用日级代理，无法据此确认真实订单的成交率。'+
 ({delay:'保留历史延迟口径。',lag1:'消除报价分类与波动的二次移位。',vlag:'仅延迟 V7 调整倍率一日。',vhalf:'每期只完成所需倍率调整的一半。',vstale:'倍率下调时最多滞留两期。'}[c]||'');
 $('compare').innerHTML=table(['版本','Calmar','上涨捕获','最长水下天数','超 15% 次数','超 20% 次数','年换手倍数'],
 m.filter(r=>r.key===state.key||r.key===D.base),r=>[fmt(r.calmar),pct(r.capture),integer(r.underwater),integer(r.d15),integer(r.d20),fmt(r.turn)]);
}
function elements(a,b,s){
 const measures=[
  ['木','修复初段','wood','V7 · 前 5 期贡献','#41773c'],
  ['火','正向捕获','fire','V7 · 正贡献期','#b84b38'],
  ['土','承载负担','earth','组合 · 回撤均方根','#97672d'],
  ['金','下行保护','metal','组合 · 尾部平均损失','#677478'],
  ['水','名义兑现','water','V7 · 原生请求','#2e6893']
 ];
 $('elements').innerHTML=measures.map(([g,t,k,n,color])=>{
  const absent=k==='water'&&state.scenario!=='native';
  return '<article style="--tone:'+color+'"><h3><i class="glyph">'+g+'</i>'+t+'</h3><small>'+n+'</small><div class="val">'+pct(absent?null:a[k])+'</div><small>'+(absent?'仅原生窗可核':'J01　'+pct(b[k]))+'</small></article>';
 }).join('');
 $('extra').innerHTML=table(['版本','减额期数','连续段数','平均行业方向','调拨费差','谷后三期贡献差'],
 s.filter(r=>r.key===state.key||r.key===D.base),r=>[integer(r.days),integer(r.episodes),pct(r.sector),signed(r.cut_fee,10000,2,' 基点'),signed(r.recovery3,100,3,' 点')]);
}
function attribution(a,b,ma,mb){
 const fields=[['V7','v7log'],['加密','crypto_log'],['第三仓','third_log']];
 const delta=fields.map(([label,key])=>[label,diff(a[key],b[key])]);
 const max=Math.max(1e-12,...delta.map(d=>Math.abs(d[1]||0)));
 $('logs').innerHTML=delta.map(([name,v])=>{
   const size=ok(v)?100*Math.abs(v)/max:0;
   return '<div class="logrow"><span>'+name+'</span><div class="rail"><span><i style="width:'+(v<0?size:0)+'%"></i></span><span><i style="width:'+(v>0?size:0)+'%"></i></span></div><b>'+signed(v,1,5)+'</b></div>';
 }).join('');
 const sum=delta.every(d=>ok(d[1]))?delta.reduce((z,d)=>z+d[1],0):null;
 $('identity').textContent=ok(sum)?'三仓对数差合计 '+signed(sum,1,5)+'。换算后相对终值差为 '+signed(Math.expm1(sum),100,2,'%')+'，组合账本为 '+signed(rel(ma.multiple,mb.multiple),100,2,'%')+'。':'—　此情景缺少成对的三仓贡献记录。';
}
function refresh(){
 const available=new Set(D.metrics.filter(r=>r.key!==D.base).map(r=>r.cost));
 if(!available.has(state.cost))state.cost=available.values().next().value;
 for(const el of $('cost').children){
  el.disabled=!available.has(el.value);
  el.setAttribute('aria-pressed',String(state.cost===el.value));
 }
 const data=D.metrics.filter(r=>r.cost===state.cost);
 const choices=labels.filter(([c])=>data.some(r=>r.scenario===c&&r.key===D.base)&&data.some(r=>r.scenario===c&&r.key!==D.base));
 state.scenario=options('scenario',choices,state.scenario,'normal');
 const m=list(D.metrics), s=list(D.sv);
 const versions=m.filter(r=>r.key!==D.base).map(r=>[r.key,r.key]);
 state.key=options('version',versions,state.key,D.focus);
 const a=get(m,state.key),b=get(m,D.base),svA=get(s,state.key),svB=get(s,D.base);
 summary(a,b,m);elements(svA,svB,s);attribution(svA,svB,a,b);
 $('variants').innerHTML=table(['版本','净年化','最大回撤','终值倍数','Calmar','尾损','平均总名义','峰值压力'],
 m,r=>[pct(r.cagr),pct(r.dd),fmt(r.multiple),fmt(r.calmar),pct(r.es),pct(r.gross),pct(r.pressure)]);
 $('solo').innerHTML=table(['单仓版本','净年化','最大回撤','终值倍数','年换手倍数'],D.solo.filter(r=>r.cost===state.cost),
 r=>[pct(r.cagr),pct(r.dd),fmt(r.multiple),fmt(r.turn)]);
}
for(const b of $('cost').children)b.onclick=()=>{state.cost=b.value;refresh()};
$('scenario').onchange=()=>{state.scenario=$('scenario').value;refresh()};
$('version').onchange=()=>{state.key=$('version').value;refresh()};
refresh();
</script></body></html>
"""

