"""Self-contained Chinese portfolio comparison."""
import json
from html import escape
def dashboard(body,plots,dates,labels):
    def options(k):
        return ''.join('<option value="'+n+'"'+(' selected'if n==k else '')+'>'+escape(t)+'</option>'for n,t in labels.items())
    return """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>MS198 · HYPE 入篮后的加密结构</title>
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
<small>结构诊断　／　MS198　／　2027.01.01</small><h1>四条腿分别给组合带来什么？</h1>
<p>选择两个对照，比较从 HYPE 入篮共同收盘起，相对 MS185EM 的累计终值变化。仅改变加密申请，照常重算三仓持仓、压力与成交。</p>
<aside><label>对照一<select id="a">@@1@@</select></label><label>对照二<select id="b">@@2@@</select></label><label>成本<select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select></label></aside>
<div class="box"><div id="cards"></div><div id="graph"></div><input id="slider" type="range" min="0" max="1" step="1" aria-label="日期"><div id="spot"></div><p class="hint">高于零表示领先正式版。直接移出某币会降低加密申请，承接对照维持三币申请总额。图表反映组合净值，不等于该币自身收益。</p></div>
""".replace('@@1@@',options('K1110')).replace('@@2@@',options('exHYPE')) + ''.join(body)+'<script>const dates='+json.dumps(dates)+',names='+json.dumps(labels,ensure_ascii=False)+',nav='+json.dumps(plots,separators=(',',':'))+';'+"""
const $=k=>document.getElementById(k),colors=['#00756f','#b35723'];const title=k=>names[k];
function fmt(y){return (y>0?'+':'')+(y*100).toFixed(2)+'%'}
function draw(){
const l=0,h=dates.length-1,x=nav[$('cost').value],b=x['K1111'],n=h-l,ks=[$('a').value,$('b').value],
diff=ks.map(k=>x[k].slice(l,h+1).map((v,i)=>v/x[k][l]*b[l]/b[l+i]-1));
const cm=v=>{let y=v.slice(l,h+1),dd=0,m=y[0];for(let a of y){m=Math.max(m,a);dd=Math.max(dd,1-a/m)}
return ((v[h]/v[l])**(365.25/((Date.parse(dates[h])-Date.parse(dates[l]))/86400000))-1)/dd};
$('cards').innerHTML=ks.map((k,j)=>'<div style="border-color:'+colors[j]+'"><b style="color:'+colors[j]+'">'+title(k)+'</b><strong>'+fmt(diff[j][n])+'</strong><em>Calmar　'+cm(x[k]).toFixed(3)+'　对照 '+cm(b).toFixed(3)+'</em></div>').join('');
let lo=Math.min(0,...diff.flat()),hi=Math.max(0,...diff.flat()),gap=Math.max(.005,(hi-lo)*.1);lo-=gap;hi+=gap;
const X=i=>95+888*i/n,Y=y=>20+245*(hi-y)/(hi-lo);
let s='<svg viewBox="0 0 1024 318" aria-label="相对终值差"><g font-size="13" fill="#486577">';
for(let i=0;i<5;i++){let v=lo+(hi-lo)*i/4;s+='<path d="M95 '+Y(v)+' H983" stroke="#dde5e5"/><text x="84" text-anchor="end" y="'+(Y(v)+4)+'">'+fmt(v)+'</text>'}
s+='<path d="M95 '+Y(0)+' H983" stroke="#779093" stroke-width="1.4"/>';
for(let i of [0,Math.floor(n/2),n])s+='<text x="'+X(i)+'" y="300" text-anchor="middle">'+dates[l+i]+'</text>';
for(let [i,t] of [[159,'前后分界']])if(i>l&&i<h)s+='<path d="M'+X(i-l)+' 20 V269" stroke="#9eafad" stroke-dasharray="4 4"/><text x="'+X(i-l)+'" y="15" text-anchor="middle">'+t+'</text>';
diff.forEach((a,j)=>{s+='<polyline stroke="'+colors[j]+'" fill="none" stroke-width="2.2" points="'+a.map((v,i)=>X(i)+','+Y(v)).join(' ')+'"/>'});
$('graph').innerHTML=s+'<line id="mark" y1="20" y2="268" x1="983" x2="983" stroke="#486577"/></g></svg>';
let slider=$('slider');slider.max=n;slider.value=n;slider.oninput=()=>{let i=Number(slider.value);$('spot').innerHTML=dates[l+i]+ks.map((k,j)=>'<b style="color:'+colors[j]+'">'+title(k)+'　'+fmt(diff[j][i])+'</b>').join('');for(let f of ['x1','x2'])$('mark').setAttribute(f,X(i))};slider.oninput();
}
for(let k of ['a','b','cost'])$(k).onchange=draw;draw();</script></html>"""
