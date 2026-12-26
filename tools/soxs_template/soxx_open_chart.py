"""Standalone, offline SOXX comparison chart. Inputs are already net of costs."""
import json
import math
from datetime import date


_SERIES = ("leaders", "unlevered", "sector", "passive", "v7", "j01", "replaced", "cash")


def render(days, paths, split):
    """Render close marks. The last ETF close also anchors the contract return segment."""
    dates = [date.fromisoformat(day).isoformat() for day in days]
    boundary = dates.index(split)
    if dates != sorted(set(dates)) or not 0 < boundary < len(dates) - 1:
        raise ValueError("Need increasing dates and at least one return in each window")
    series = {}
    for cost in ("main", "stress"):
        series[cost] = {}
        for name in _SERIES:
            values = [float(x) for x in paths[cost][name]]
            if len(values) != len(dates) or not all(math.isfinite(v) and v > 0 for v in values):
                raise ValueError(f"Invalid {cost}/{name} close marks")
            series[cost][name] = values
    # Only canonical ISO dates and finite numbers enter the inline data.
    payload = json.dumps(dict(days=dates, split=boundary, paths=series),
                         allow_nan=False, separators=(",", ":"))
    return _HTML.replace("__PAYLOAD__", payload)


_HTML = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SOXX 选强与杠杆 · 净值及回撤</title>
<style>
:root{color-scheme:light;--ink:#122f40;--muted:#4f6975;--accent:#006e61;--rule:#d6e1e3}
*{box-sizing:border-box}
body{background:#f1f5f5;color:var(--ink);margin:0;font:15px/1.6 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1160px;margin:auto;padding:30px 24px 26px}
h1{font-size:clamp(24px,4vw,36px);line-height:1.25;letter-spacing:-.04em;margin:4px 0 14px}
header,.line,.controls,.segment,.legend,.track{display:flex;align-items:center;flex-wrap:wrap;gap:8px}
header,.line{justify-content:space-between}
small,.hint,footer{font-size:13px;color:var(--muted)}
.warning{background:#ffefd4;color:#844003;padding:4px 9px;border-radius:5px;font-size:13px;font-weight:650}
.controls{gap:10px 14px;margin-bottom:12px}
.segment{padding:3px;background:#dde7e9;border-radius:8px;gap:1px}
button{background:transparent;border:none;cursor:pointer;color:#385465;padding:6px 11px;font:inherit;font-weight:550;font-size:14px;border-radius:6px}
button[aria-pressed=true]{background:var(--ink);color:white}
button:hover{box-shadow:inset 0 0 0 1px var(--accent)}
button:focus-visible,input:focus-visible{outline:3px solid #239cce;outline-offset:3px}
.panel{background:white;border:1px solid var(--rule);border-radius:13px;padding:19px 20px 13px}
#window{font-size:16px;font-weight:700}
#method{font-size:14px;color:var(--muted);margin:4px 0 8px}
.legend{gap:6px 18px;margin:10px 0 6px}
label{display:inline-flex;align-items:center;white-space:nowrap;gap:5px;cursor:pointer;font-size:14px}
input[type=checkbox]{margin:0;width:15px;height:15px}
label:has(:not(:checked)[type=checkbox]){color:#82939c}
#chart{position:relative;touch-action:pan-y;cursor:crosshair;user-select:none}
svg{display:block;width:100%;overflow:visible}
svg text{font:12px system-ui,"Microsoft YaHei",sans-serif;fill:var(--muted)}
svg .title{font-weight:700;fill:var(--ink);font-size:14px}
.track{margin:2px 0 8px;border-top:1px solid var(--rule);padding-top:11px}
#date{color:var(--accent);font-weight:750;min-width:91px}
input[type=range]{flex:1;min-width:70px;accent-color:var(--accent);margin:0}
.scroll{overflow:auto}
table{border-collapse:collapse;width:100%;text-align:right;font-size:14px;white-space:nowrap}
td,th{padding:7px 9px;border-bottom:1px solid #e5ebed}
th{color:var(--muted);font-weight:550;font-size:13px}
td:first-child,th:first-child{text-align:left;padding-left:0}
td:first-child{font-weight:650}
td:nth-child(3),td:last-child{color:#973e26}
tr:last-child td{border-bottom:none}
td i{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:8px}
footer{margin:13px 4px 0}
footer p{margin:4px 0}
@media(max-width:680px){main{padding:15px 9px}.panel{padding:12px 10px}.controls{gap:6px}
button{font-size:13px;padding:6px 9px}.legend{gap:3px 11px}label{font-size:13px}.track .hint{display:none}
td,th{padding:6px 5px;font-size:12px}.scroll td:first-child,.scroll th:first-child{position:sticky;left:0;background:white}}
@media print{body{background:white}main{padding:0}.controls button[aria-pressed=false],.track input{display:none}.panel{break-inside:avoid}}
</style>
</head>
<body>
<main>
<header><small>半导体研究　/　纽约共同收盘</small><span class="warning">已见历史　·　未通过验收</span></header>
<h1>SOXX 选强与杠杆 <small>v0.1.0</small></h1>
<p>每周在当时已披露的成分里选出近 63 日上涨且跑赢 SOXX 的前六只。行业转强时逐周加至 1.5 倍，转弱时逐周减仓。取消勾选 V7 可单独比较选股效果。</p>
<div class="controls">
<div role="group" class="segment" aria-label="比较范围" data-group="group">
<button data-v="semi">半导体仓</button><button data-v="portfolio">组合归因</button></div>
<div role="group" class="segment" aria-label="成本" data-group="cost">
<button data-v="main">主成本</button><button data-v="stress">压力成本</button></div>
<div role="group" class="segment" aria-label="观察窗口" data-group="period">
<button data-v="primary">主窗</button><button data-v="all">完整历史</button><button data-v="contract">合约段</button></div>
</div>
<noscript>请在浏览器中允许此文件运行内联脚本，以查看图表。</noscript>
<section class="panel" aria-label="净值和回撤曲线">
<div class="line"><div id="window" aria-live="polite"></div><span class="warning" id="scope"></span></div>
<div id="method"></div>
<div id="legend" class="legend"></div>
<div id="chart"><svg id="plot" role="img" aria-label="按所选期间起点归一的净值与回撤"></svg></div>
<div class="track"><output id="date" for="cursor"></output>
<input type="range" id="cursor" min="0" aria-label="查看指定收盘日">
<span class="hint">移动指针或用方向键逐日查看</span></div>
<div class="scroll"><table>
<thead><tr><th>路径</th><th>当日净值</th><th>当日回撤</th><th>区间净收益</th><th>区间最大回撤</th></tr></thead>
<tbody id="rows"></tbody></table></div>
</section>
<footer>
<p>每个窗口从首个收盘开始，净值重置为 1，回撤按窗内净值相对此前最高点计算。区间指标覆盖所选窗口全段。</p>
<p>主成本单边 10 基点、借款年利率 3%。压力成本单边 30 基点、借款年利率 8%。V7 沿用原封存成本与成交口径。SOXX 及个股按拆股调整价计，不含股息。</p>
<p>组合归因固定 J01 的本金份额、预留比例、增强倍率和其他仓已实现收益率，按各路径的半导体名义重算外层调拨费。未重算跨仓联动、保证金与逐笔成交。</p>
<p>仅供历史研究，不构成下单指令。</p>
</footer>
</main>
<script>
"use strict";
const data=__PAYLOAD__;
const byId=id=>document.getElementById(id);
const names={leaders:"选强1.5倍",unlevered:"选强1倍",sector:"同规则SOXX",passive:"SOXX一倍",v7:"V7降频",
    j01:"J01原组合",replaced:"替换半导体",cash:"半导体留现"};
const colors={leaders:"#006e61",unlevered:"#2275b5",sector:"#7656b9",passive:"#677985",v7:"#bc451f",
    j01:"#bc451f",replaced:"#006e61",cash:"#677985"};
const dashed={unlevered:"6 3",passive:"2 3",cash:"3 3"};
const groups={semi:["leaders","unlevered","sector","passive","v7"],portfolio:["j01","replaced","cash"]};
const state={group:"semi",cost:"main",period:"primary"};
const hidden=new Set(), series={}, slider=byId("cursor"), plot=byId("plot");
const pct=x=>(100*x).toFixed(2)+"%";
let first,last,active,x,yn,yd,left,right,width;
function select(){
    for(const button of document.querySelectorAll("button[data-v]")){
        const group=button.parentNode.dataset.group;
        button.setAttribute("aria-pressed",String(state[group]===button.dataset.v));
    }
    first=state.period==="contract"?data.split:0;
    last=state.period==="primary"?data.split:data.days.length-1;
    const n=last-first, list=groups[state.group];
    active=list.filter(k=>!hidden.has(k));
    byId("window").textContent=data.days[first]+" 至 "+data.days[last]+"　·　"+n+" 个日收益";
    byId("scope").textContent=state.period==="primary"?"V7 采用 ETF 代理":
        "V7 自 "+data.days[data.split+1]+" 起采用合约行情，仍为模拟成交";
    const basis=state.group==="semi"?"半导体仓独立复利":"同预留冻结归因，未重算跨仓联动";
    byId("method").textContent=basis+"　·　"+(state.cost==="main"?"单边 10 基点，借款年利率 3%":"单边 30 基点，借款年利率 8%");
    byId("legend").innerHTML=list.map(k=>'<label><input type="checkbox" data-key="'+k+'" style="accent-color:'+colors[k]+'" '+(hidden.has(k)?'':'checked')+'>'+names[k]+'</label>').join("");
    for(const k of active){
        const source=data.paths[state.cost][k];
        const nav=source.slice(first,last+1).map(v=>v/source[first]);
        let peak=1;
        const dd=nav.map(v=>{peak=Math.max(peak,v);return v/peak-1});
        series[k]={nav,dd};
    }
    byId("rows").innerHTML=active.map(k=>'<tr><td><i style="background:'+colors[k]+'"></i>'+names[k]+'</td><td id="'+k+'Nav"></td><td id="'+k+'Dd"></td><td>'+pct(series[k].nav[n]-1)+'</td><td>'+pct(Math.min(...series[k].dd))+'</td></tr>').join("");
    slider.max=n;
    slider.value=n;
    draw();
}
function draw(){
    width=Math.max(268,plot.getBoundingClientRect().width);
    const tight=width<570,navTop=30,navBottom=tight?197:224,ddTop=navBottom+38,ddBottom=ddTop+(tight?112:126),h=ddBottom+30;
    left=tight?49:64;
    right=width-12;
    x=i=>left+(right-left)*i/(last-first);
    const min=Math.min(...active.map(k=>Math.min(...series[k].nav)));
    const max=Math.max(...active.map(k=>Math.max(...series[k].nav)));
    const pad=Math.max(.03,.04*Math.log(max/min));
    const lower=Math.log(min)-pad,upper=Math.log(max)+pad;
    const floor=Math.max(.05,Math.ceil(-20*Math.min(...active.map(k=>Math.min(...series[k].dd))))/20);
    yn=v=>navTop+(upper-Math.log(v))/(upper-lower)*(navBottom-navTop);
    yd=v=>ddTop-v/floor*(ddBottom-ddTop);
    plot.setAttribute("viewBox","0 0 "+width+" "+h);
    plot.setAttribute("height",h);
    let parts=[];
    function label(px,py,txt,anchor="start",cls=""){
        parts.push('<text x="'+px+'" y="'+py+'" text-anchor="'+anchor+'" class="'+cls+'">'+txt+'</text>');
    }
    function line(x0,y0,x1,y1,color,dash=""){
        parts.push('<line x1="'+x0+'" y1="'+y0+'" x2="'+x1+'" y2="'+y1+'" stroke="'+color+'" stroke-dasharray="'+dash+'"/>');
    }
    label(0,17,"净值（倍，对数轴）","start","title");
    label(0,ddTop-12,"回撤","start","title");
    for(let i=0;i<=4;i++){
        const value=Math.exp(lower+(upper-lower)*i/4),y=yn(value);
        label(left-8,y+4,value.toFixed(value>99?0:value>9?1:2),"end");
        line(left,y,right,y,"#dfe8eb");
    }
    for(let i=0;i<=2;i++){
        const value=-floor*i/2,y=yd(value);
        label(left-8,y+4,(100*value).toFixed((floor*100*i/2)%1===0?0:1)+"%","end");
        line(left,y,right,y,"#dfe8eb");
    }
    line(left,yn(1),right,yn(1),"#91a7b0","4 4");
    const count=Math.min(last-first,tight?2:Math.floor((right-left)/114));
    for(let j=0;j<=count;j++){
        const i=Math.round((last-first)*j/count),px=x(i);
        line(px,navTop,px,navBottom,"#eef2f4");
        line(px,ddTop,px,ddBottom,"#eef2f4");
        const d=data.days[first+i];
        label(px,h-8,tight && last-first>120?d.slice(0,7):d,j===0?"start":j===count?"end":"middle");
    }
    if(state.period==="all"){
        const cut=x(data.split);
        line(cut,navTop,cut,ddBottom,"#b68c51","3 4");
        label(cut-4,17,"V7 切换","end");
    }
    for(const k of active.slice().reverse()){
        for(const [field,y] of [["nav",yn],["dd",yd]]){
            const points=series[k][field].map((v,i)=>x(i).toFixed(2)+","+y(v).toFixed(2)).join(" ");
            const weight=k==="leaders"||k==="replaced"?2.3:1.7;
            parts.push('<polyline points="'+points+'" stroke="'+colors[k]+'" fill="none" stroke-width="'+weight+'" stroke-linejoin="round" stroke-dasharray="'+(dashed[k]||"")+'"/>');
        }
    }
    parts.push('<g id="locator"></g>');
    plot.innerHTML=parts.join("");
    locate(+slider.value);
}
function locate(i){
    const px=x(i), day=data.days[first+i];
    slider.value=i;
    slider.setAttribute("aria-valuetext",day);
    byId("date").textContent=day;
    let marks='<line x1="'+px+'" y1="26" x2="'+px+'" y2="'+yd(0)+'" stroke="#738f9a" stroke-dasharray="2 3"/>';
    for(const k of active){
        const n=series[k].nav[i],d=series[k].dd[i];
        byId(k+"Nav").textContent=n.toFixed(3);
        byId(k+"Dd").textContent=pct(d);
        for(const py of [yn(n),yd(d)]){
            marks+='<circle cx="'+px+'" cy="'+py+'" r="3.4" stroke="white" stroke-width="1.2" fill="'+colors[k]+'"/>';
        }
    }
    byId("locator").innerHTML=marks;
}
for(const group of document.querySelectorAll("[data-group]")){
    group.addEventListener("click",e=>{
        if(!e.target.dataset.v)return;
        state[group.dataset.group]=e.target.dataset.v;
        select();
    });
}
byId("legend").addEventListener("change",e=>{
    const k=e.target.dataset.key;
    if(!e.target.checked&&active.length===1){e.target.checked=true;return}
    if(e.target.checked)hidden.delete(k);else hidden.add(k);
    const pos=+slider.value;
    select();
    locate(pos);
});
slider.addEventListener("input",()=>locate(+slider.value));
function point(e){
    const box=plot.getBoundingClientRect();
    const px=(e.clientX-box.left)*width/box.width;
    locate(Math.round((last-first)*Math.min(1,Math.max(0,(px-left)/(right-left)))));
}
plot.addEventListener("pointermove",point);
plot.addEventListener("pointerdown",point);
window.addEventListener("resize",draw);
select();
</script>
</body>
</html>"""
