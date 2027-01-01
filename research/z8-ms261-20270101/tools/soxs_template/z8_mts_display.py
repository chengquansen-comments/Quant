"""One-file dashboard. All values are drawn from the sealed full portfolio."""
import json
def dashboard(content,rows,points,chosen):
    return """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>MS184–187 · 有条件地释放增强额度</title>
<style>
body{margin:auto;max-width:1150px;padding:34px 4vw 70px;background:#f5f6f1;color:#183743;font:16px/1.75 system-ui,'Microsoft Yahei',sans-serif}
h1{font-size:clamp(27px,4vw,43px);line-height:1.35;margin:10px 0 20px}small{color:#03715a;letter-spacing:.1em}h2{font-size:22px;margin:38px 0 8px}
section{padding:14px 18px;background:white;border:1px solid #d7ded9;border-radius:10px;overflow:auto;margin:18px 0}
select{background:#fff;color:#193847;padding:5px 10px;font:inherit;border:1px solid #bec9c5;border-radius:6px;margin-left:4px}
aside{display:flex;gap:12px;flex-wrap:wrap;align-items:center}
table{width:100%;border-collapse:collapse}th,td{border-bottom:1px solid #e1e6e2;text-align:right;white-space:nowrap;font-size:14px;padding:7px 10px;font-variant-numeric:tabular-nums}
td:first-child,th:first-child{text-align:left;position:sticky;left:0;background:white;color:#066456}
th{color:#506777}#graph{min-width:650px}svg{width:100%;max-height:570px}
#cards{display:flex;flex-wrap:wrap;gap:10px;margin:18px 0}#cards div{min-width:190px;flex:1;background:#edf4f0;padding:10px 14px;border-radius:6px;font-size:14px}strong{font-size:24px;display:block}
.note{font-size:14px;color:#516974}.bad{color:#aa4229}tr.chosen td{background:#ebf7f1;font-weight:600}
</style><small>Z8　｜　三仓研究　·　MS184 – MS187</small>
<h1>还有多少风险额度可以交给趋势？</h1>
<aside><label>窗口<select id="phase"><option value="full">全窗</option><option value="design">开发</option><option value="late">后487期</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select></label>
<label>倍率<select id="mode"><option value="risk">训练期等风险</option><option value="raw">原倍率</option></select></label>
<label>成本<select id="cost"><option value="low">两档取较差</option><option value="main">主成本</option><option value="stress">压力成本</option></select></label>
<label>指标<select id="metric"><option value="calmar">Calmar</option><option value="sortino">索提诺</option><option value="cagr">净年化</option><option value="dd">日历最大回撤</option></select></label></aside>
<div id="cards"></div><section><div id="graph"></div><div class="note">横轴是相对 MS177C 的指标变化，向右均代表改善。最大回撤以减少量表示。红色标记表示该倍率在完整执行段的常规 1.3 倍压力检查触线，颜色不会随分段改变。各成本的实际值可以切换查看。双档取较差时各指标分别取值。</div></section>
""" + ''.join(content) + '<script>const selected='+json.dumps(chosen)+',stats='+json.dumps(rows,separators=(',',':'))+',warn='+json.dumps(points,separators=(',',':'))+';'+"""
const $=i=>document.getElementById(i);
function draw(){
const [ph,m,c,j]=['phase','mode','cost','metric'].map(k=>$(k).value),pct=['dd','cagr'].includes(j),rev=j=='dd',s=pct?100:1,format=v=>(v*s).toFixed(pct?2:4)+(pct?'%':'');
let all=Object.keys(stats).map(k=>{let a=stats[k][m][ph][j];let y=c=='low'?(rev?Math.max(...a):Math.min(...a)):a[c=='main'?0:1];return {k,y}});
let val=k=>all.find(p=>p.k==k).y,ref=val('177C');
$('cards').innerHTML=['157T','177C',selected,'180C-30'].map(k=>'<div>MS'+k+'<strong>'+format(val(k))+'</strong></div>').join('');
all.forEach(q=>q.x=(q.y-ref)*(rev?-1:1));
let mx=Math.max(.0001,...all.map(q=>Math.abs(q.x))),h=all.length*31+32;
let o='<svg role="img" aria-label="各方案相对母版变化" viewBox="0 0 980 '+h+'"><path d="M500 0 V'+h+'" stroke="#b0bfc4"/>';
all.forEach(({k,x,y},i)=>{let a=24+31*i,d=x/mx*308,color=x>=0?'#13816f':'#bd693d',tag=warn[k][m]?' ⚠':'',diff=(x>0?'+':'')+(x*s).toFixed(pct?2:4)+(pct?' 点':'');
if(k==selected)o+='<rect x="0" y="'+(a-21)+'" width="980" height="30" fill="#e3f2ed"/>';
o+='<text x="12" y="'+a+'" font-size="15" fill="'+(tag?'#ad3922':'#123b46')+'">MS'+k+tag+'</text><rect x="'+(500+Math.min(d,0))+'" y="'+(a-14)+'" width="'+Math.abs(d)+'" height="14" rx="3" fill="'+color+'"><title>'+diff+'</title></rect><text x="966" y="'+a+'" text-anchor="end" font-size="15" fill="#173743">'+format(y)+'</text>'});
$('graph').innerHTML=o+'</svg>'}
for(const k of ['phase','mode','cost','metric'])$(k).onchange=draw;draw();</script></html>"""
