"""Offline comparison of five different roles. No unified score."""
import json
def make(body,rows):
    return """<!doctype html><html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>五行优化空间 · MS261—265</title><style>
*{box-sizing:border-box}body{max-width:1220px;margin:auto;background:#f4f5f1;color:#162f38;font:16px/1.7 system-ui,'Microsoft YaHei',sans-serif;padding:2rem 4vw 5rem}small{color:#14675c;font-weight:650;letter-spacing:2px}h1{line-height:1.35;margin:12px 0 8px}h2{font-size:22px;margin-top:2.2rem}p{max-width:88ch}section,article{background:white;border:1px solid #d3dedb;border-radius:14px;padding:18px;margin:16px 0;overflow-x:auto}select{margin-left:6px;padding:8px;border:1px solid #b9cecc;font:inherit;border-radius:7px;color:inherit;background:white}nav{display:flex;flex-wrap:wrap;gap:.6rem}label{font-size:14px}.key{display:flex;flex-wrap:wrap;gap:13px;font-size:14px;color:#54666d;margin:22px 0}i{display:inline-block;width:12px;height:12px;background:#0a766b;margin-right:6px;border-radius:2px}.legend{font-size:14px;color:#536d71}table{font-size:14px;font-variant-numeric:tabular-nums;white-space:nowrap;border-collapse:collapse;width:100%}th,td{text-align:right;padding:8px;border-bottom:1px solid #e2e8e6}th:first-child,td:first-child{position:sticky;left:0;background:white;text-align:left}th{color:#476568}tr:last-child td{border:0}.bar{position:relative;min-width:205px;height:42px}.bar span{height:9px;position:absolute;border-radius:2px}.bar b{position:absolute;top:0;height:42px;width:1px;background:#8daab0}.up{color:#086d5f}.neg{color:#ad512f}strong{color:#0f544f}header{padding:25px 0}article h2{margin:0}#legend{font-weight:bold;font-size:17px;margin-top:1.3rem}td em{font-size:19px;font-style:normal;font-weight:700}a{color:#0f655a}details{margin:8px 0}</style></head><body>
<header><small>三仓研究　/　MS261—265　/　已见历史</small><h1>五行各有多少可改善空间？</h1><p>先看每一行能改变什么，再比较收益代价。图中单位为净年化百分点。完整回放与分段事后选择分列，不同目标的上限不能相加。</p></header>
<article><nav>
<label>基准<select id="b"><option value="185EM">正式 MS185EM</option><option value="254C">研究 MS254C</option></select></label>
<label>窗口<select id="p"><option value="actual">主窗 1,300</option><option value="dual">无 HYPE 982</option><option value="post">有 HYPE 318</option><option value="earlyClean">开发 813</option><option value="late">后段 487</option><option value="native94">原生重叠 94</option></select></label>
<label>倍率<select id="m"><option value="raw">原倍率</option><option value="risk">等风险</option></select></label>
<label>费用<select id="c"><option value="main">主成本</option><option value="stress">压力成本</option></select></label></nav>
<div id="legend"></div>
<div class="key"><label><i></i>63 期事后选档，限制回撤</label><label><i style="background:#487fa4"></i>轻档完整回放</label><label><i style="background:#b77343"></i>边界档完整回放</label></div>
<table><thead><tr><th>职责</th><th>年化变化</th><th>事后上限</th><th>轻档</th><th>边界档</th><th>保收益时回撤最多降</th><th>独立职责上限</th></tr></thead><tbody id="chart"></tbody></table>
<p class="legend">每段从不改、轻档、边界档的已实现净回报中取一条。单独优化全年化、回撤和具体职责。保留跨段高水位，但不重算交接时的库存或换挡成本。短窗年化易放大微小差异。下方明细固定为主／压两档。</p></article>
""" + ''.join(body)+'<script>const data='+json.dumps(rows,ensure_ascii=False,separators=(',',':'))+""";
const $=id=>document.getElementById(id),pp=(v,n=2)=>(100*v).toFixed(n);
function draw(){
let found=data.filter(q=>q.ref===$('b').value&&q.mode===$('m').value&&q.cost===$('c').value&&q.phase===$('p').value);
let w=found[0],mx=Math.max(.0001,...found.flatMap(x=>[x.bound,x.light,x.heavy].map(Math.abs)));
$('legend').textContent='基准净年化 '+pp(w.base)+'%　·　日历最大回撤 '+pp(w.dd)+'%';
let s='';for(let item of found){
let bar='<b style="left:50%"></b>',values=[item.bound,item.light,item.heavy];
values.forEach((v,i)=>{let width=49*Math.abs(v)/mx;
bar+='<span style="width:'+width+'%;left:'+(v<0?50-width:50)+'%;top:'+(i*14+2)+'px;background:'+['#0a766b','#487fa4','#b77343'][i]+'"></span>'});
s+='<tr><td><em>'+item.label+'</em> '+item.title+'</td><td><div class="bar">'+bar+'</div></td>'+values.map(v=>'<td class="'+(v<0?'neg':'up')+'">'+(v>0?'+':'')+pp(v)+'</td>').join('')+'<td>'+pp(item.drop,3)+' 点</td><td>'+item.native+'</td></tr>'}
$('chart').innerHTML=s}
for(let k of ['b','p','c','m'])$(k).onchange=draw;draw();
</script></body></html>"""
