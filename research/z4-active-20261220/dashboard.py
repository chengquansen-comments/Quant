"""Rebuild the offline report using only the bundled frozen evidence."""
from verify import *
p=read(db/'protocol.json')['parameters']
labels=dict(zip(['O0']+['N'+str(i) for i in range(1,9)],p['labels']))
s=raw('comparisons')
attr=read(db/'attribution.json')
data={}
for c,t in s.items():
    sub=data[c]={}
    for k in labels:
        r=t[k];a=attr[c]['capital'][k]
        sub[k]=dict(r['metrics'],risk=r['execution']['risk']['days'],late=r['delay']['metrics']['calmar'],native=r['native']['metrics']['total'],matched=r['match']['gross']['cagr'],volmatched=r['match']['annual_vol']['cagr'],flow=a['transfers'],idle=a['capital_idle'],share=a['share'],days=a['intervals'],residual=a['unused'])
html="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name=viewport content="width=device-width,initial-scale=1"><title>Z4-N · 闲置预算流向</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f6f5;color:#193540;font:15px/1.6 system-ui,'Microsoft YaHei',sans-serif;font-variant-numeric:tabular-nums}main{max-width:1190px;margin:auto;padding:24px 4%}header{background:#133642;color:#fff}header small{letter-spacing:2px;color:#8bd4c7}h1{font-size:clamp(23px,3.4vw,36px);margin:8px 0}p{margin:7px 0}h2{font-size:18px;margin:0 0 10px}select{font:inherit;padding:7px;background:white;color:#163642;border:1px solid #afc9cb;border-radius:6px;margin:0 10px 12px 0}
section{background:white;padding:16px;margin:0 0 14px;border-radius:11px;border:1px solid #d9e5e5;min-width:0}.split{display:grid;grid-template-columns:1.13fr 1fr;gap:14px}.row{display:grid;grid-template-columns:1fr 1fr;gap:12px}.number{color:#087969;font-size:26px;font-weight:650}small,footer{color:#576d78}table{border-collapse:collapse;width:100%;white-space:nowrap;font-size:14px}.scroll{overflow:auto}td,th{text-align:right;border-bottom:1px solid #e7ecef;padding:8px 7px}td:first-child,th:first-child{text-align:left}th{font-weight:500;color:#536d7d}tbody tr:hover,.sel{background:#e2f5ee}tbody tr{cursor:pointer}.bar{background:#edf0ef;border-radius:4px;display:flex;height:14px;overflow:hidden;margin:3px 0 11px}.bar i{background:#327888}.bar b{background:#cf8238}.r{float:right}#caption{font-size:14px;min-height:44px} @media(max-width:800px){.split{grid-template-columns:1fr}main{padding:14px 10px}}
</style>
<header><main><small>QUANTSAAS　/　 Z4-N　 /　 2021.10.06 — 2026.12.10</small><h1>空仓让出的预算，最终去了哪里？</h1><p>保留原比例的跨类释放提高了年化，但等名义 Z3 的年化更高。八腿直接配置加深回撤。所有试验仅为离线历史诊断。</p></main></header>
<main><select id="cost" aria-label="成本"><option value="main">10 bp 主成本</option><option value="stress">30 bp 压力成本</option></select><select id="pick" aria-label="选择架构"></select>
<div class="split"><section><h2>全期日均预算分配</h2><div class="row"><div><small>释放前无目标预算</small><div id="idle" class="number"></div></div><div><small>实际分配给活跃腿的预算</small><div id="share" class="number"></div></div></div>
<p id="caption"></p><div class="row"><div><small>借出来源</small><div id="from"></div></div><div><small>接收方向</small><div id="to"></div></div></div>
<small>条形为占总转移额度的比例。蓝色代表加密，橙色代表 V7。预算不等于实际成交。</small></section>
<section><h2>同一成本下的净年化</h2><div id="compare"></div><small>匹配对照把 Z3 事后调整至所选版本的平均名义或波动率，另扣调整成本。仅用于归因。</small>
<h2 style="margin-top:20px">成交与压力核验</h2><div id="ext"></div>
<small>原生仅有 94 个共同收盘收益。极端压力不足为模拟冲击后权益不足以覆盖维持保证金的共同日数。</small></section></div>
<section><h2>逐步回测　<small>点击任意一行查看流向</small></h2><div class="scroll"><table><thead><tr><th>配置</th><th>年化</th><th>回撤</th><th>Calmar</th><th>Sharpe</th><th>ES99</th><th>平均名义</th><th>日均释放</th><th>延迟 Calmar</th></tr></thead><tbody id="grid"></tbody></table></div></section>
<footer>初始 10 万 USDT 连续复利。长窗加密按分钟模拟成交，V7 用冻结日收益代理。回撤与 ES 用自然日，Calmar 用共同收盘。未取得独立前瞻。无实盘操作。</footer></main>
<script>
const el=id=>document.getElementById(id),data=__DATA__,names=__NAMES__,K=Object.keys(names),legs=['BTC','ETH','SOL','HYPE','空 SOXX','空 SMH','多 SOXX','多 SMH'],pct=v=>(100*v).toFixed(2)+'%',sum=a=>a.reduce((m,n)=>m+n,0)
el('pick').innerHTML=K.map(k=>'<option value="'+k+'">'+k+'　'+names[k]+'</option>').join('');el('pick').value='N4'
const bar=(name,label,f,color=false)=>name+'<span class="r">'+label+'</span><div class="bar"><'+(color?'b':'i')+' style="width:'+Math.min(100,100*f)+'%"></'+(color?'b':'i')+'></div>'
function show(k){el('pick').value=k;paint()}
function paint(){
 let c=el('cost').value,k=el('pick').value,t=data[c],q=t[k],f=q.flow
 el('idle').textContent=pct(q.idle);el('share').textContent=pct(q.share)
 el('caption').textContent=q.days?'共 '+q.days+' 个持有区间使用释放的预算，平均仍有 '+pct(q.residual)+' 的预算没有对应目标。':'未启用空仓再分配，闲置份额保留。'
 for(let id of ['from','to']){let a=legs.map((_,i)=>id=='from'?sum(f[i]):sum(f.map(v=>v[i])));el(id).innerHTML=legs.map((name,i)=>bar(name,q.share?pct(a[i]/q.share):'—',q.share?a[i]/q.share:0,i>=4)).join('')}
 let pairs=[['所选版本',q.cagr],['Z3 原始',t.O0.cagr],['等名义 Z3',q.matched],['等波动 Z3',q.volmatched]],top=Math.max(...pairs.map(x=>x[1]))
 el('compare').innerHTML=pairs.map(([n,v],i)=>bar(n,pct(v),v/top,i===0)).join('')
 el('ext').innerHTML='<p>原生七合约累计　<b>'+pct(q.native)+'</b></p><p>极端压力不足　<b>'+q.risk+' 日</b></p><p>自然日最大回撤　<b>'+pct(q.calendar_dd)+'</b></p>'
 el('grid').innerHTML=K.map(j=>{let v=t[j];return '<tr class="'+(j==k?'sel':'')+'" data-k="'+j+'">'+[j+'　'+names[j],pct(v.cagr),pct(v.calendar_dd),v.calmar.toFixed(3),v.sharpe.toFixed(2),pct(v.ES99),pct(v.gross),pct(v.share),v.late.toFixed(2)].map(h=>'<td>'+h+'</td>').join('')+'</tr>'}).join('')
}
el('grid').onclick=e=>show(e.target.closest('tr').dataset.k);el('cost').onchange=el('pick').onchange=paint;paint()
</script></html>"""
(root/'active.html').write_text(html.replace('__DATA__',json.dumps(data)).replace('__NAMES__',json.dumps(labels,ensure_ascii=False)),encoding='utf8')
