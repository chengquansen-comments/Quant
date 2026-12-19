from verify import *
from itertools import permutations
data=read(L/'explain.json')
names={'O0':'正式 Z3','O1':'取消目标上下限','O3':'取消调仓偏离带','O7':'改为每天检查','F':'两类固定各半','H':'按腿数分本金','E':'统一每腿资金单位','I1':'加密内部倒波动','I3':'V7 内部倒波动','I7':'八腿决定两类总额'}
model={}
for c,q in data.items():
    model[c]={k:[u['metrics'][m] for m in ['cagr','calendar_dd','calmar','annual_vol','gross']]+[u['log_parts']] for k,u in q['accounts'].items()}
page="""<!DOCTYPE html><html lang="zh"><meta charset=utf-8><meta name="viewport" content="width=device-width, initial-scale=1"><title>Z4-L 逐层归因</title>
<style>body{margin:0;background:#f3f5f6;color:#163845;font:15px/1.65 system-ui,'Microsoft YaHei',sans-serif}header{background:#12323f;color:white}main{max-width:1050px;margin:auto;padding:26px 4%}h1{font-size:clamp(24px,3vw,36px);margin:10px 0}small{color:#81dccc;letter-spacing:1.5px}p{margin:4px 0}select{padding:8px 12px;color:#12323f;background:white;border:1px solid #cdd8dd;border-radius:6px;margin:4px 4px 8px 0;font:inherit}section{background:white;border:1px solid #d7e2e6;border-radius:10px;margin:14px 0;padding:14px;overflow:auto}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;white-space:nowrap}td,th{padding:7px;text-align:right;border-bottom:1px solid #edf0f3}td:first-child,th:first-child{text-align:left}th{font-weight:500;color:#56707a}i{display:block;height:10px;background:#248677;border-radius:3px}tr.live{background:#e1f3ed}tbody tr{cursor:pointer}tbody tr:hover{background:#f4f8f8}h2{font-size:18px;margin:6px 0}.n{color:#ad4727}.p{color:#047661}footer{color:#56707a;font-size:13px}.bar{min-width:115px}</style>
<header><main><small>QUANTSAAS　 /　 Z4-L　 /　 2021.10.06 — 2026.12.10</small><h1>资金分给了谁，最终持有了谁？</h1><p>保留 Z3 的趋势、动态预算和保证金保护。选择放开顺序，点击任一步查看它与前一步的损益差。</p></main></header>
<main><select id="cost"><option value="main">10 bp 主成本</option><option value="stress">30 bp 压力成本</option></select><select id="route"><option value="path">完整路径</option><option value="outer">大类约束 · 调换顺序</option><option value="inner">八腿倒波动 · 调换顺序</option></select><select id="perm"></select><section id="table"></section><section><h2 id="title"></h2><div id="delta"></div><p>上表为对数财富差，正值增加终值。V7 含底层费用，手续费和资金费两列只含加密。分项按当期净收益同比例转换到对数口径。</p></section>
<footer>初始 10 万 USDT。长窗使用 V7 日收益代理，加密按分钟模拟成交。Calmar 使用共同收盘回撤。压力档成交参与上限也更低。历史归因不构成前瞻验证。</footer></main>
<script>const R=__R__,N=__N__,P=__P__,el=id=>document.getElementById(id),pct=x=>(100*x).toFixed(2)+'%',sign=x=>'<span class="'+(x<0?'n':'p')+'">'+(x>0?'+':'')+x.toFixed(3)+'</span>'
let selected=7
function render(reset=false){
let g=el('route').value,labels=g=='outer'?['去边界','去偏离带','每日审查']:['加密内部','V7 内部','两类总额']
if(reset){el('perm').innerHTML=P.map((a,i)=>'<option value="'+i+'">'+a.map(k=>labels[k]).join(' → ')+'</option>').join('');el('perm').value='0';selected=g=='path'?7:1}
el('perm').hidden=g=='path'
let keys=Object.keys(N),stages=Object.values(N),data=R[el('cost').value]
if(g!='path'){let m=0;keys=[g=='outer'?'O0':'E'];stages=[N[keys[0]]];for(let i of P[+el('perm').value]){m+=1<<i;keys.push((g=='outer'?'O':'I')+m);stages.push(labels[i])}}
let h='<table><thead><tr>'+['执行步骤','年化','相邻变化','年化对比','自然日回撤','Calmar','年化波动','平均名义'].map(q=>'<th>'+q+'</th>').join('')+'</tr></thead><tbody>'
keys.forEach((k,i)=>{let [a,b,c,v,m]=data[k];h+='<tr class="'+(i==selected?'live':'')+'" onclick="selected='+Math.max(1,i)+';render()"><td>'+k+'　'+stages[i]+'</td><td>'+pct(a)+'</td><td>'+(i?sign(100*(a-data[keys[i-1]][0]))+' pp':'—')+'</td><td class="bar"><i style="width:'+Math.min(100,100*a/2.2)+'%"></i></td><td>'+pct(b)+'</td><td>'+c.toFixed(2)+'</td><td>'+pct(v)+'</td><td>'+pct(m)+'</td></tr>'})
el('table').innerHTML=h+'</tbody></table>'
let a=keys[selected-1],b=keys[selected],v=data[b][5].map((x,i)=>x-data[a][5][i]);v.push(v.reduce((a,b)=>a+b,0))
el('title').textContent=a+' → '+b+'　'+stages[selected]
el('delta').innerHTML='<table><tr>'+['BTC','ETH','SOL','HYPE','V7','资金费','手续费','合计'].map(t=>'<th>'+t+'</th>').join('')+'</tr><tr>'+v.map(t=>'<td>'+sign(t)+'</td>').join('')+'</tr></table>'}
el('cost').onchange=el('perm').onchange=()=>render();el('route').onchange=()=>render(true);render(true)</script></html>"""
(root/'layers.html').write_text(page.replace('__R__',json.dumps(model)).replace('__N__',json.dumps(names,ensure_ascii=False)).replace('__P__',json.dumps(list(permutations([0,1,2])))),encoding='utf8')
