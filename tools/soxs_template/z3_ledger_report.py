from pathlib import Path
import json

ROOT=Path('data/local/soxs_template/research')


def build():
    data={}
    for win in ['expanded','native','early']:
        folder=ROOT/f'z3-budget-{win}_20261219'
        book=json.loads((folder/'ledger.json').read_bytes())
        results=json.loads((folder/'results.json').read_bytes())['results']
        data[win]={'dates':book['dates']}
        for cost,t in results.items():
            data[win][cost]={}
            for k,a in t.items():
                item=data[win][cost][k]={}
                for mode in ('normal','close','delay','half','lock5','stuck'):
                    v=a[mode]
                    ledger=book['paths'][cost][k]
                    nav=ledger['nav' if mode=='normal' else mode]
                    assert len(nav)==len(book['dates'])
                    item[mode]=[v['total'],v['drawdown'],v['calmar'],v['dd10'],v['coverage'],v.get('adverse110',{}).get('days'),[round(n/100000,7) for n in nav]]
    html="""<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Z3.58 统一账本复核</title>
<style>body{margin:auto;max-width:1060px;padding:4vw;background:#f4f6f9;color:#142d43;font:15px/1.65 system-ui,'Microsoft YaHei'}h1,h2,p{margin:.45em 0}h1{font-size:clamp(24px,4vw,36px)}small{color:#516b80}article{padding:18px;margin:18px 0;background:white;border-radius:12px;border:1px solid #dbe3e9}select{font:inherit;color:inherit;border:1px solid #b8c9d5;background:white;border-radius:6px;padding:7px;margin:3px}svg{width:100%;display:block}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;white-space:nowrap}td,th{padding:8px;text-align:right;border-bottom:1px solid #e5e9ee}td:first-child,th:first-child{text-align:left}tr.on{background:#e4f6f2}tr:hover{background:#ecf3ff}td:first-child{cursor:pointer}b{color:#077e74}.scroll{overflow:auto}label{display:inline-block}</style>
<small>QuantSaaS　/　执行研究　/　Z3.58</small>
<h1>同一笔资本，从日级目标到模拟成交</h1>
<p>修正收盘持仓与当日目标错位后，扩展窗 Z3.51-b60 主成本回撤从 37.50% 降至 27.40%。九组新方案均未同时保住 b60 收益并把回撤压至 Z3.20 以内。</p>
<article><label>窗口 <select id="win"><option value="expanded">2024–2025 扩展</option><option value="native">2026 七合约</option><option value="early">2021 早期</option></select></label>
<label>成本 <select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select></label>
<label>成交 <select id="mode"><option value="normal">08:00 挂单</option><option value="close">收盘全成交</option><option value="delay">延迟一轮</option><option value="half">减仓至多一半</option><option value="lock5">每十轮禁退五轮</option><option value="stuck">同时换仓禁退</option></select></label>
<label>观察 <select id="pick"></select></label><p id="note"></p>
<div id="legend"></div><div id="charts"></div>
<small>两图共用交易区间横轴，初始净值为 1。收益为区间累计，回撤按共同收盘估值。选择下表任一版本可更新曲线。</small>
<div class="scroll"><table><thead><tr><th>策略</th><th>收益</th><th>回撤</th><th>Calmar</th><th>≥10%回撤</th><th>减仓覆盖</th><th>触线区间</th></tr></thead><tbody id="rows"></tbody></table></div></article>
<article><h2>对账结论</h2><p>加密目标由当日已知信号、临时及周保护和资本份额计算。所有成交假设共享现金、数量、价格、费用和资金费的结算。收盘全额成交为诊断上界假设之一，不承诺能够按此成交。</p>
<p>55 用趋势限制额外风险，56 按下跌和反弹调整，57 使用实际模拟敞口及未对齐程度。扩展窗八块 PBO 为 84.29%，滚动选优双成本收益低于 b60。</p>
<p>早期和扩展窗只模拟加密订单，V7 沿用冻结日收益。原生窗模拟七合约。110% 触线用各腿不利方向冲击，空白表示未测。成交量代理不能代表真实排队或强平概率。所有版本均为已见历史研究。</p></article>
<script>const data=__DATA__,el=id=>document.getElementById(id),pct=n=>(n*100).toFixed(2)+'%',keys=Object.keys(data.expanded.main),colors=['#078579','#2356ad','#c96d16','#826096'];
const pick=el('pick');keys.forEach(k=>pick.add(new Option(k.split('@')[0],k)));pick.value=keys.find(k=>k.startsWith('Z3.55-x1@'));
function render(){const p=data[el('win').value],t=p[el('cost').value],m=el('mode').value,dates=p.dates,chosen=[...new Set([pick.value,...['Z3.51-b60','Z3.20','z2@'].map(s=>keys.find(k=>k.startsWith(s)))])],w=dates.length-1;
el('note').textContent=dates[0]+' 至 '+dates[w]+'　共 '+w+' 个区间';el('legend').innerHTML=chosen.map((k,i)=>'<span style="color:'+colors[i]+'">● '+k.split('@')[0]+'</span>').join('　　 ');
el('charts').innerHTML=[false,true].map(dd=>{const series=chosen.map(k=>{let peak=1;return t[k][m][6].map(n=>{peak=Math.max(n,peak);return dd?n/peak-1:n})});const all=series.flat(),lo=dd?Math.min(...all):0,hi=dd?0:Math.max(...all),x=i=>68+i/w*810,y=v=>28+165*(hi-v)/(hi-lo);let g='<svg viewBox="0 0 900 228"><text x="68" y="18" fill="#3a5469">'+(dd?'回撤':'净值倍数')+'</text>';for(let i=0;i<=4;i++){let n=lo+(hi-lo)*i/4;g+='<path stroke="#dce5ea" d="M68 '+y(n)+'h810"/><text text-anchor="end" fill="#516b80" x="62" y="'+(y(n)+4)+'" font-size="12">'+(dd?(n*100).toFixed(1)+'%':n.toFixed(2))+'</text>';let j=Math.round(w*i/4);g+='<text x="'+x(j)+'" y="215" text-anchor="'+(i===4?'end':'middle')+'" font-size="12">'+dates[j]+'</text>'}series.forEach((v,i)=>g+='<polyline fill="none" stroke="'+colors[i]+'" stroke-width="1.9" points="'+v.map((n,j)=>x(j)+','+y(n)).join(' ')+'"/>');return g+'</svg>'}).join('');
el('rows').innerHTML=keys.map(k=>{let a=t[k][m];return '<tr class="'+(k===pick.value?'on':'')+'"><td>'+k.split('@')[0]+'</td>'+[pct(a[0]),pct(a[1]),a[2].toFixed(2),a[3],pct(a[4]),a[5]??'—'].map(n=>'<td>'+n+'</td>').join('')+'</tr>'}).join('');[...el('rows').children].forEach((row,i)=>row.onclick=()=>{pick.value=keys[i];render()})}
document.querySelectorAll('select').forEach(v=>v.onchange=render);render()</script></html>"""
    (ROOT/'z3-budget-expanded_20261219'/'comparison.html').write_text(html.replace('__DATA__',json.dumps(data,allow_nan=False,separators=(',',':'))),encoding='utf8')


if __name__=='__main__':
    build()

