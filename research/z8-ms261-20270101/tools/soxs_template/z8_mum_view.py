"""Self-contained Chinese portfolio comparison."""
import json
def dashboard(body,plots,dates,periods):
    return """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>MS257–260 · 加密下行风险与趋势增强</title>
<style>
body{font:16px/1.76 system-ui,"Microsoft YaHei",sans-serif;max-width:1190px;margin:auto;padding:32px 4vw 85px;background:#f1f4f2;color:#1a3644}
small{color:#006c66;letter-spacing:.12em}h1{font-size:clamp(26px,4vw,42px);line-height:1.3;margin:10px 0}h2{font-size:23px;margin:36px 0 12px}
.box,section{background:white;border:1px solid #d6e0df;border-radius:12px;margin:17px 0;overflow:auto;padding:16px 20px}
section{padding:10px 14px}select{background:white;border:1px solid #91aca8;border-radius:6px;margin-left:8px;padding:7px;font:inherit;color:inherit}
aside{display:flex;flex-wrap:wrap;gap:14px;align-items:center}label{font-size:14px}table{font-size:14px;width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
td,th{border-bottom:1px solid #e3eae9;white-space:nowrap;text-align:right;padding:7px 9px}td:first-child,th:first-child{text-align:left;position:sticky;left:0;background:white;color:#066c67}
th{color:#506671}tr:last-child td{border-bottom:none}#cards{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:19px 0}
#cards div{border-left:5px solid;border-radius:5px;background:#f5f8f7;padding:12px 18px}strong{font-size:25px;margin-left:10px}em{display:block;font-style:normal;font-size:14px}
svg{width:100%;min-width:590px;display:block}#graph{overflow:auto}#note,p.hint{color:#637680;font-size:14px}#spot{font-variant-numeric:tabular-nums}
input{width:100%;accent-color:#14766f}#spot b{margin:0 9px}@media(max-width:670px){#cards{grid-template-columns:1fr}.box{padding:14px}}
</style>
<small>三仓组合　／　三轮优化与一轮精简　／　MS257–260</small><h1>把增强额度移向低风险趋势期，能否保住收益？</h1><p>以 MS254C 为母版。MS257V 在风险高时收敛，MS258R 在风险低时补充，MS259J 联用两者，MS260L 以一条比例规则精简。切换候选和基准，拖动滑块看逐期差异。</p><p>曲线表示相对所选基准的累计终值差，区间独立归一。卡片列出净年化与共同收盘 Calmar，日历回撤包含周末。</p><div class="box"><aside><label>基准<select id="against"><option value="185EM" selected>MS185EM</option><option value="254C">MS254C</option><option value="253P">MS253P</option><option value="246S">MS246S</option><option value="251B">MS251B</option><option value="252L">MS252L</option></select></label>
<label>区间<select id="ph"><option value="late">后 487 期</option><option value="actual" selected>去代理 1,300 期</option><option value="full">全窗</option><option value="pre">无 HYPE</option><option value="dual">无 HYPE 去代理</option><option value="lateTwo">后段入篮前</option><option value="post">有 HYPE</option><option value="native94">原生 94 期</option></select></label>
<label>方案<select id="pick"><option value="246S">MS246S</option><option value="251B">MS251B</option><option value="252L">MS252L</option><option value="253P">MS253P</option><option value="254C">MS254C</option><option value="257V">MS257V</option><option value="258R">MS258R</option><option value="259J" selected>MS259J</option><option value="260L">MS260L</option></select></label>
<label>另选<select id="base"><option value="246S">MS246S</option><option value="251B">MS251B</option><option value="252L">MS252L</option><option value="253P">MS253P</option><option value="254C" selected>MS254C</option><option value="257V">MS257V</option><option value="258R">MS258R</option><option value="259J">MS259J</option><option value="260L">MS260L</option></select></label>
<label>口径<select id="m"><option value="risk">等风险</option><option value="raw" selected>原倍率</option></select></label>
<label>成本<select id="c"><option value="stress">压力成本</option><option value="main" selected>主成本</option></select></label></aside>
<div id="cards"></div><div id="graph"></div><input id="slider" type="range" min="0" max="1" step="1" aria-label="沿收盘日期查看相对收益"><div id="spot"></div><div id="note"></div></div>
""" + ''.join(body)+'<script>const dates='+json.dumps(dates)+',phases='+json.dumps(periods)+',nav='+json.dumps(plots,separators=(',',':'))+';'+"""
const $=k=>document.getElementById(k),colors=['#00756f','#b35723'],labels={D06:'MS188D',R010:'MS189R'};const title=k=>labels[k]||'MS'+k;
function fmt(y){return (y>0?'+':'')+(y*100).toFixed(2)+'%'}
function draw(){
const [l,h]=phases[$('ph').value],mode=$('m').value,anchor=$('against').value,x=nav[mode][$('c').value],b=x[anchor],n=h-l,first=$('pick').value,ks=[first,$('base').value],
diff=ks.map(k=>x[k].slice(l,h+1).map((v,i)=>v/x[k][l]*b[l]/b[l+i]-1));
const cm=v=>{let y=v.slice(l,h+1),dd=0,m=y[0];for(let a of y){m=Math.max(m,a);dd=Math.max(dd,1-a/m)}
return ((v[h]/v[l])**(365.25/((Date.parse(dates[h])-Date.parse(dates[l]))/86400000))-1)/dd};
const ann=t=>((t[h]/t[l])**(365.25/((Date.parse(dates[h])-Date.parse(dates[l]))/86400000))-1);
$('cards').innerHTML=ks.map((k,j)=>'<div style="border-color:'+colors[j]+'"><b style="color:'+colors[j]+'">'+title(k)+'</b><strong>'+fmt(diff[j][n])+'</strong><em>净年化 '+fmt(ann(x[k]))+'　基准 '+fmt(ann(b))+'　Calmar '+cm(x[k]).toFixed(3)+'</em></div>').join('');
let lo=Math.min(0,...diff.flat()),hi=Math.max(0,...diff.flat()),gap=Math.max(.005,(hi-lo)*.1);lo-=gap;hi+=gap;
const X=i=>95+888*i/n,Y=y=>20+245*(hi-y)/(hi-lo);
let s='<svg viewBox="0 0 1024 318" aria-label="相对终值差"><g font-size="13" fill="#486577">';
for(let i=0;i<5;i++){let v=lo+(hi-lo)*i/4;s+='<path d="M95 '+Y(v)+' H983" stroke="#dde5e5"/><text x="84" text-anchor="end" y="'+(Y(v)+4)+'">'+fmt(v)+'</text>'}
s+='<path d="M95 '+Y(0)+' H983" stroke="#779093" stroke-width="1.4"/>';
for(let i of [0,Math.floor(n/2),n])s+='<text x="'+X(i)+'" y="300" text-anchor="middle">'+dates[l+i]+'</text>';
for(let [i,t] of [[109,'代理结束'],[922,'锁定后段'],[1091,'HYPE 入篮']])if(i>l&&i<h)s+='<path d="M'+X(i-l)+' 20 V269" stroke="#9eafad" stroke-dasharray="4 4"/><text x="'+X(i-l)+'" y="15" text-anchor="middle">'+t+'</text>';
diff.forEach((a,j)=>{s+='<polyline stroke="'+colors[j]+'" fill="none" stroke-width="2.2" points="'+a.map((v,i)=>X(i)+','+Y(v)).join(' ')+'"/>'});
$('graph').innerHTML=s+'<line id="mark" y1="20" y2="268" x1="983" x2="983" stroke="#486577"/></g></svg>';
let slider=$('slider');slider.max=n;slider.value=n;slider.oninput=()=>{let i=Number(slider.value);$('spot').innerHTML=dates[l+i]+ks.map((k,j)=>'<b style="color:'+colors[j]+'">'+title(k)+'　'+fmt(diff[j][i])+'</b>').join('');for(let f of ['x1','x2'])$('mark').setAttribute(f,X(i))};slider.oninput();
$('note').textContent='调整滑杆查看各日累计相对终值。Calmar 按共同收盘计算。等风险仅调整加密基础倍率，半导体仍为 1.075。只用前 813 个执行收益期校准。含代理区段仅作补充展示。'}
for(let k of ['m','c','ph','pick','base','against'])$(k).onchange=draw;draw();</script></html>"""
