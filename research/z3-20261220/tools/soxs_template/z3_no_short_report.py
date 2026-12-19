from pathlib import Path
import json
root=Path(__file__).resolve().parents[2]/'data/local/soxs_template/research'
home=root/'z3-no-short-readiness_20261220'
def load(name,stem):
    return json.loads((root/f'z3-no-short-{name}_20261220'/(stem+'.json')).read_bytes())


def build():
    stats=load('gate','results')['results']
    curves=load('gate','ledger')
    nav={cost:{key:{tag:[round(v,(4 if v<1e5 else 2)) for v in (item['nav'] if tag=='normal' else item[tag])] for tag in ['normal','delay','small','half','lock5','middle','stuck'] if tag=='normal' or tag in item} for key,item in rows.items()} for cost,rows in curves['paths'].items()}
    table={cost:{key:{tag:[v['cagr'],v['calendar_dd'],v['calmar'],v['sharpe'],v['total']] for tag,v in item.items()} for key,item in rows.items()} for cost,rows in stats.items()}
    content="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>无空头版正式检阅资格</title>
<style>body{font:15px/1.65 system-ui,"Microsoft Yahei";max-width:1040px;padding:3vw;margin:auto;background:#f1f5f8;color:#143249}header,section{background:white;border-radius:16px;padding:20px;margin:16px 0}header{background:#143249;color:white}h1,h2{margin:4px 0}small{color:#536e82}header small{color:#9ee0cf}table{width:100%;white-space:nowrap;border-collapse:collapse;font-variant-numeric:tabular-nums}td,th{padding:8px;text-align:right;border-bottom:1px solid #dce6eb}td:first-child,th:first-child{text-align:left}tr.on{background:#e1f4ef}.scroll{overflow:auto}select{font:inherit;padding:6px;border-radius:6px;margin:4px;color:inherit}svg{width:100%}strong{color:#99401a}a{color:#065a87}</style>
<header><small>QuantSaaS ／ 正式检阅资格复核</small><h1>Z3.51-no-short　只读观察</h1>冻结日级目标已复核。相对 Z2 达到收益目标，跨阶段稳定性仍未通过。正式 Z2 v1.3.0 保持不变。</header>
<section><h2>同一账本下的比较</h2>
<select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select>
<select id="mode"><option value="normal">正常执行</option><option value="delay">延迟一轮</option><option value="small">初始一万</option><option value="half">减仓最多一半</option><option value="lock5">每十轮前五轮禁退</option><option value="stuck">换仓时禁退</option><option value="middle">初始七万</option></select>
<p id="legend"></p><div id="graphs"></div><div class="scroll"><table><thead><tr><th>版本</th><th>年化</th><th>逐日最大回撤</th><th>共同 Calmar</th><th>夏普</th><th>期末倍数</th></tr></thead><tbody id="list"></tbody></table></div>
<small>2021-10-06 至 2026-12-10，默认初始 10 万 USDT。图按共同收盘绘制，表内回撤含休市日估值。加密为分钟成交模拟，V7 为冻结日级账本。50 与 70 档只做扰动测试。</small></section>
<section><h2>决定依据</h2><p><b>已核实</b>　双成本共 2,602 组目标在逐日递推与断点重启后复现，成交数量、时间与报价已核对。</p>
<p><strong>尚未满足</strong>　联合八块 PBO 为 65.71%，126 和 252 收益窗口未全部通过，缺少独立前瞻与共用决策实现。</p>
<p>取消独立 BTC 空头，保留 BTC 原生多头、V7 空头、预算分配与 85% 压力限额。两成本下正常路径均有一次盘中 110% 压力触线。</p>
<a href="README.md">研究结论与复核口径</a>　<a href="candidate.json">锁定版本</a>　<a href="../z3-no-short-gate_20261220/report.md">全部数据</a></section>
<script>const {nav,dates,stats}=__DATA__,el=k=>document.getElementById(k),pct=x=>(x*100).toFixed(2)+'%',selected=['Z3.51-no-short@0.1.0','z2@1.3.0','Z3.20-p85@0.1.0','Z3.51-b60@0.1.0'],col=['#00836e','#20396d','#b26f1f','#8c59b0'];
function render(){let c=el('cost').value,m=el('mode').value,n=dates.length-1;
el('legend').innerHTML=selected.map((k,i)=>'<b style="color:'+col[i]+'">● '+k.split('@')[0]+'</b>').join('　　 ');
el('graphs').innerHTML=[false,true].map(dd=>{let curves=selected.map(k=>{let z=nav[c][k][m],peak=z[0];return z.map(v=>{peak=Math.max(peak,v);return dd?v/peak-1:Math.log(v/z[0])})}),lo=Math.min(...curves.flat()),hi=Math.max(...curves.flat()),x=i=>70+815*i/n,y=v=>25+160*(hi-v)/(hi-lo);
let s='<svg viewBox="0 0 914 215"><text x="70" y="18" fill="#365771">'+(dd?'共同收盘回撤':'净值倍数 · 对数刻度')+'</text>';for(let i=0;i<=4;i++){let b=lo+i*(hi-lo)/4,j=Math.round(n*i/4);s+='<path stroke="#d8e3e8" d="M70 '+y(b)+'h815"/><text font-size="12" text-anchor="end" x="65" y="'+(y(b)+4)+'">'+(dd?pct(b):Math.exp(b).toFixed(1))+'</text><text x="'+x(j)+'" y="208" font-size="12" text-anchor="'+(i===4?'end':'middle')+'">'+dates[j]+'</text>'}
for(let i=3;i>=0;i--)s+='<polyline fill="none" stroke="'+col[i]+'" stroke-width="'+(i?1.2:2.1)+'" points="'+curves[i].map((v,j)=>x(j)+','+y(v)).join(' ')+'"/>';return s+'</svg>'}).join('');
el('list').innerHTML=Object.entries(stats[c]).filter(([k,t])=>t[m]).map(([k,t])=>{let a=t[m];return '<tr class="'+(k===selected[0]?'on':'')+'">'+[k.split('@')[0],pct(a[0]),pct(a[1]),a[2].toFixed(3),a[3].toFixed(3),(a[4]+1).toFixed(2)].map(v=>'<td>'+v+'</td>').join('')+'</tr>'}).join('')}
el('cost').onchange=render;el('mode').onchange=render;render()</script></html>"""
    (home/'review.html').write_text(content.replace('__DATA__',json.dumps(dict(nav=nav,dates=curves['dates'],stats=table),allow_nan=False,separators=(',',':'))),encoding='utf8')


if __name__=='__main__':build()

