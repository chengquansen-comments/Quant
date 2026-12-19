"""Build a portable, zero-network performance explorer."""
from pathlib import Path
import json,gzip,sys
root=Path(sys.argv[1])
base=root/'data/local/soxs_template/research/z4-pool_20261220'
def load(key):return json.load(gzip.open(base/(key+'.json.gz')))
compare=load('comparisons')
data={}
for c,rows in compare.items():
    data[c]={}
    for k,r in rows.items():
        src=load(c+'-'+k);rec=data[c][k]={}
        for tag in ['normal','native','delay','half']:
            if tag!='normal' and tag not in src:continue
            z=src if tag=='normal' else src[tag]
            rec[tag]=dict(z['metrics'],coverage=z['execution']['all']['coverage'],risk=z['execution'].get('risk',{}).get('days'))
            if k in ['A'+str(i) for i in range(8)]:
                rec[tag]['curve']=[round(v/100000,6) for v in z['path']['calendar']]
page="""<!doctype html><html lang="zh"><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1">
<title>Z4 · 统一资金池 | QuantSaaS</title><style>
*{box-sizing:border-box}body{background:#f3f5f7;color:#122d3c;font:15px/1.65 system-ui,'Microsoft YaHei',sans-serif;margin:0}main{max-width:1210px;padding:32px 4%;margin:auto}
header{background:#102d3b;color:white}header small{color:#76dbc3;letter-spacing:2px}h1{font-size:clamp(24px,3.6vw,40px);margin:12px 0}header p{color:#d8e5ec;max-width:820px}h2{font-size:19px;margin:0}nav{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin-bottom:18px}
select,input{font:inherit;background:white;color:#123648;border:1px solid #bacad0;padding:7px 12px;border-radius:6px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}section{background:white;border:1px solid #dce5e7;border-radius:12px;padding:18px;min-width:0;margin-bottom:16px}svg{width:100%;font:13px system-ui;fill:#526c7c}
table{border-collapse:collapse;white-space:nowrap;width:100%;font-variant-numeric:tabular-nums;font-size:14px}th,td{text-align:right;padding:9px 7px;border-bottom:1px solid #e3eaed}td:first-child,th:first-child{text-align:left}th{color:#516c7d;font-weight:500}tr.active{background:#e6f6f1}tbody tr:hover{background:#eff5f8}p{margin:6px 0}small,footer{color:#506c77}b{color:#047260}.scroll{overflow:auto}.key{margin:0 0 8px} @media(max-width:850px){.grid{grid-template-columns:1fr}main{padding:20px 12px}section{padding:12px}}
</style><header><main><small>QUANTSAAS　 /　 Z4　 ·　 2026.12.20</small><h1>统一配置未能超越 Z3</h1><p>七种架构在长窗的净年化都更低，自然日最大回撤都更大。按来源合并能消除重复计数，逐腿降险可降低尾损。累计 137 条路径的八块 PBO 为 74.29%，独立前瞻尚缺。</p></main></header>
<main><nav><select id="cost" aria-label="成本"><option value="main">10 bp 主成本</option><option value="stress">30 bp 压力</option></select>
<select id="mode" aria-label="场景"><option value="normal">长窗 · V7 日代理</option><option value="native">原生 · 七合约</option><option value="delay">长窗 · 延迟一轮</option><option value="half">长窗 · 减仓限半</option></select><select id="pick" aria-label="架构"></select><small id="dates"></small></nav>
<div class="grid"><section><h2>收益与自然日回撤</h2><p class="key" id="unit"></p><svg viewBox="0 0 480 282" id="front"></svg><small>横轴为最大回撤，向左风险更低。绿色标记所选架构。</small></section>
<section><h2>初始资金的增长倍数</h2><p class="key" id="key"></p><svg viewBox="0 0 480 282" id="chart"></svg><small>按自然日复利，对数刻度。起始权益 10 万 USDT。</small></section></div>
<section><h2>八个中心架构</h2><div class="scroll"><table id="main"></table></div><small>ES 为最差 5% 或 1% 自然日的平均损失。Calmar 按共同收盘。压力不足以日计，未执行压力检查显示 —。</small></section>
<section><h2>完整试验记录</h2><p>可输入 copy、near、drop 或 HYPE 变体后缀 no、trade、observe 筛选。仅主场景包含全部 91 条。</p>
<input id="q" placeholder="筛选版本" aria-label="筛选"><div class="scroll" style="max-height:390px"><table id="all"></table></div></section>
<footer>模拟成交覆盖按申请金额计算。长窗仅统计加密，V7 日收益不提供真实借贷与逐笔成交。原生窗口只有 94 个共同收益，禁止外推。此页为离线研究，未连接账户。</footer></main>
<script>const data=__DATA__,names=['Z3.73-20','等资金','倒波动','协方差平价','HRP','因子预算','逐腿预算','逐腿＋组合'],keys=names.map((_,i)=>'A'+i),el=id=>document.getElementById(id),pct=x=>(x*100).toFixed(2)+'%',num=x=>x==null?'—':x.toFixed(2)
el('pick').innerHTML=keys.map((k,i)=>'<option value="'+k+'">'+k+' '+names[i]+'</option>').join('');el('pick').value='A7'
function paint(){
const mode=el('mode').value,pick=el('pick').value,rows=data[el('cost').value],at=k=>rows[k][mode],nat=mode=='native',metric=nat?'total':'cagr'
el('dates').textContent=nat?'2026.07.29 — 12.10':'2021.10.06 — 2026.12.10'
el('unit').textContent=nat?'累计收益 · 94 期':'净年化收益 · 1,300 期'
const txt=(x,y,s,c='#526c7c',align='middle')=>'<text x="'+x+'" y="'+y+'" fill="'+c+'" text-anchor="'+align+'">'+s+'</text>',line=(x,y,u,v)=>'<path d="M'+x+' '+y+' L'+u+' '+v+'" stroke="#dce5e7"/>'
let xl=Math.min(...keys.map(k=>at(k).calendar_dd))-.01,xr=Math.max(...keys.map(k=>at(k).calendar_dd))+.01,
ys=keys.map(k=>at(k)[metric]),yl=Math.min(0,...ys),yr=Math.max(...ys)*1.1,svg='',pts=[]
for(let j=0;j<=4;j++){let y=242-j*54;svg+=line(55,y,454,y)+txt(48,y+4,Math.round((yl+(yr-yl)*j/4)*100)+'%','#526c7c','end')+txt(55+99*j,265,((xl+(xr-xl)*j/4)*100).toFixed(1)+'%')}
for(let k of keys){let v=at(k),x=55+396*(v.calendar_dd-xl)/(xr-xl),y=242-216*(v[metric]-yl)/(yr-yl),c=k===pick?'#008567':k=='A0'?'#183e5e':'#a56522'
let h=y-11;while(pts.some(([a,b])=>Math.abs(a-x)<26&&Math.abs(b-h)<16))h+=18;pts.push([x,h])
svg+='<circle cx="'+x+'" cy="'+y+'" r="5" fill="'+c+'"><title>'+k+' '+pct(v[metric])+'</title></circle>'+txt(x,h,k,c)}
el('front').innerHTML=svg;let curves=['A0',pick].map(k=>at(k).curve.map(Math.log)),min=Math.min(...curves.flat()),max=Math.max(...curves.flat()),path=''
for(let j=0;j<5;j++){let y=242-j*54;path+=line(60,y,457,y)+txt(55,y+4,Math.exp(min+(max-min)*j/4).toFixed(2)+'×','#526c7c','end')}
curves.forEach((a,i)=>{path+='<polyline fill="none" stroke="'+(i?'#008567':'#183e5e')+'" stroke-width="1.7" points="'+a.map((v,j)=>(60+j*397/(a.length-1))+','+(242-216*(v-min)/(max-min))).join(' ')+'"/>'})
el('chart').innerHTML=path+txt(65,265,'起点')+txt(445,265,'期末');el('key').innerHTML='A0  '+num(Math.exp(curves[0].at(-1)))+'×　 <b>'+pick+'  '+num(Math.exp(curves[1].at(-1)))+'×</b>'
function table(list){return '<thead><tr>'+['策略','累计','年化','回撤','Calmar','Sharpe','Sortino','ES95','ES99','最差日','覆盖','不足日'].map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+list.map(k=>{let v=at(k);return '<tr class="'+(pick==k?'active':'')+'">'+[k+' '+(names[keys.indexOf(k)]||''),pct(v.total),pct(v.cagr),pct(v.calendar_dd),num(v.calmar),num(v.sharpe),num(v.sortino),pct(v.ES95),pct(v.ES99),pct(v.worst),pct(v.coverage),v.risk??'—'].map(x=>'<td>'+x+'</td>').join('')+'</tr>'}).join('')+'</tbody>'}
el('main').innerHTML=table(keys);el('all').innerHTML=table(Object.keys(rows).filter(k=>at(k)&&k.toLowerCase().includes(el('q').value.toLowerCase())))}
for(let id of ['cost','mode','pick','q'])el(id).oninput=paint;paint()</script></html>"""
(root/'Z4.html').write_text(page.replace('__DATA__',json.dumps(data,separators=(',',':'))),encoding='utf-8')

