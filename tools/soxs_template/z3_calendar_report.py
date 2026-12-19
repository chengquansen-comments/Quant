"""Offline report with calendar-day price, cash and position reconciliation."""
from pathlib import Path
import json
import numpy as np
from datetime import date,timedelta
ROOT=Path('data/local/soxs_template/research')
OUT=ROOT/'z3-holiday-full_20261219'


def build():
    data={}
    for window in ('full','expanded','early','native'):
        folder=ROOT/f'z3-holiday-{window}_20261219'
        result=json.loads((folder/'results.json').read_bytes())
        ledger=json.loads((folder/'ledger.json').read_bytes())
        dates=ledger['dates']
        first=date.fromisoformat(dates[0])
        days=[(first+timedelta(days=i)).isoformat() for i in range((date.fromisoformat(dates[-1])-first).days+1)]
        z=data[window]=dict(days=days,common=dates,pbo=result['pbo']['8']['pbo'])
        for cost,t in result['results'].items():
            z[cost]={}
            for key,b in t.items():
                v=b['normal']; path=ledger['paths'][cost][key]
                assert len(path['calendar'])==len(days)
                cash=[[round(x,4) for x in (r[8],r[9],r[10],r[11])] for r in path['ledger']]
                # Show close-level reconciliations, using the raw ledger for full precision.
                z[cost][key]=dict(total=v['total'],ret=v['cagr'],dd=v['calendar_dd'],common=v['drawdown'],
                     cal=v['calmar'],delay=b['delay']['total'],risk=v['risk']['days'],week=v['weekend']['orders'],holiday=v['holiday']['orders'],
                     nav=[round(n,4) for n in path['calendar']],cash=cash)
    html="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Z3.62 自然日权益与休市交易</title><style>
*{box-sizing:border-box}body{max-width:1120px;margin:auto;background:#f1f5f8;color:#132d43;padding:24px;font:15px/1.6 system-ui,"Microsoft YaHei"}header{background:#112e45;padding:28px;color:#f6fbff;border-radius:16px}header small{color:#8cddce;letter-spacing:2px}h1{font-size:clamp(22px,4vw,32px);margin:8px 0}h2{font-size:18px}article{background:white;border:1px solid #d8e3ec;border-radius:16px;padding:18px;margin:16px 0}select,input{accent-color:#007d72;font:inherit;color:inherit;padding:6px;border:1px solid #c1d3e0;border-radius:6px;margin:4px}label{display:inline-block}table{width:100%;font-variant-numeric:tabular-nums;white-space:nowrap;border-collapse:collapse}td,th{padding:7px;text-align:right;border-bottom:1px solid #e5edf3}td:first-child,th:first-child{text-align:left}tbody tr{cursor:pointer}tr.active,tr:hover{background:#daf4ed}.scroll{overflow:auto}svg{width:100%;display:block}small{color:#4f6b82}input[type=range]{width:98%}#detail{background:#f3f7fc;padding:12px}#legend{margin-top:12px;font-weight:600}#note{margin:5px;color:#4f6b82}</style>
<header><small>QuantSaaS　／　Z3.62</small><h1>休市交易与自然日权益</h1>初始权益 100,000 USDT。选择窗口和成本，再点表格中的策略，可逐日检查净值、回撤、手续费和资金费。</header>
<article><label>样本 <select id="win"><option value="full">五年连续回放</option><option value="expanded">2024–2025 扩展窗</option><option value="early">2021 早期</option><option value="native">2026 原生七合约</option></select></label>
<label>成本 <select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select></label>
<label>策略 <select id="pick"></select></label><div id="note"></div><div id="legend"></div><div id="charts"></div>
<input type="range" min="1" id="slider" aria-label="选取自然日"><div id="detail"></div>
<small>净值倍数为对数纵轴。V7 入账列只列冻结日收益，原生窗 V7 盈亏包含在实际模拟头寸中，资金费与交易费为有符号现金流。计价日包括周末。图表为展示值，原始账本保留完整精度。</small>
<div class="scroll"><table><thead><tr><th>版本</th><th>累计收益</th><th>年化</th><th>逐日回撤</th><th>共同回撤</th><th>共同 Calmar</th><th>周末单</th><th>休市单</th><th>触线区间</th></tr></thead><tbody id="rows"></tbody></table></div></article>
<article><h2>如何读这份报告</h2><p>59 在休市时按统一权益和更新后的加密目标交易。60 根据休市期间账户盈亏逐日微调预算。61 冻结原资本和分腿方向上限，只允许减仓或恢复。p75 表示向当日目标调整差额的 75%，清零目标一次退出。周末和休市按信号日期分类，北京时间次日 08 首挂。</p>
<p>长窗、扩展窗和早期窗口用加密分钟行情模拟成交，V7 以冻结日收益入账。原生窗口单独重放七合约。收盘与分钟成交价为估值代理，无法还原真实委托队列。触线只指各腿同时遭受不利冲击时的情景测算。年化只在连续长窗列出，区间之间不拼接。</p></article>
<script>const data=__DATA__,el=id=>document.getElementById(id),fmt=v=>v.toLocaleString('zh-CN',{maximumFractionDigits:2}),pct=n=>(100*n).toFixed(2)+'%',keys=Object.keys(data.full.main),colors=['#007e70','#285cca','#cb7312','#8c59b0'];
const pick=el('pick'),slider=el('slider');keys.forEach(k=>pick.add(new Option(k.split('@')[0],k)));pick.value=keys.find(k=>k.startsWith('Z3.59-p75'));
function detail(){const p=data[el('win').value],n=+slider.value,v=p[el('cost').value][pick.value],f=v.cash[n-1];
el('detail').textContent=p.days[n]+'　'+(p.common.includes(p.days[n])?'共同收盘': '休市估值')+'　权益 '+fmt(v.nav[n])+'　当日变化 '+fmt(v.nav[n]-v.nav[n-1])+'　V7 入账 '+fmt(f[0])+'　资金费 '+fmt(f[1])+'　手续费 '+fmt(f[2])+'　成交名义 '+fmt(f[3])+' U';}
function render(){const w=el('win').value,p=data[w],t=p[el('cost').value],dates=p.days,n=dates.length-1,chosen=[...new Set([pick.value,...['Z3.51-b60','Z3.55','z2@'].map(s=>keys.find(k=>k.startsWith(s)))])];
slider.max=n;slider.value=n;detail();el('note').textContent=dates[0]+' 至 '+dates[n]+'　'+n+' 个自然日区间　'+(p.common.length-1)+' 个共同区间　八块 PBO '+pct(p.pbo);
el('legend').innerHTML=chosen.map((k,i)=>'<span style="color:'+colors[i]+'">● '+k.split('@')[0]+'</span>').join('　　 ');
el('charts').innerHTML=[false,true].map(dd=>{const series=chosen.map(k=>{let peak=0;return t[k].nav.map(v=>{peak=Math.max(v,peak);return dd?v/peak-1:Math.log(v/100000)})}),all=series.flat(),lo=Math.min(...all),hi=dd?0:Math.max(...all),x=i=>75+805*i/n,y=v=>25+162*(hi-v)/(hi-lo);let g='<svg viewBox="0 0 900 224"><text x="76" y="16" fill="#334c60">'+(dd?'逐日回撤':'净值倍数')+'</text>';for(let i=0;i<=4;i++){let b=lo+(hi-lo)*i/4,j=Math.round(n*i/4);g+='<path stroke="#dae5ec" d="M75 '+y(b)+'h805"/><text text-anchor="end" fill="#516b80" x="66" y="'+(y(b)+4)+'" font-size="12">'+(dd?pct(b):Math.exp(b).toFixed(2))+'</text><text x="'+x(j)+'" y="212" text-anchor="'+(i===4?'end':'middle')+'" font-size="12">'+dates[j]+'</text>'}series.forEach((v,i)=>g+='<polyline fill="none" stroke="'+colors[i]+'" stroke-width="1.6" points="'+v.map((b,j)=>x(j)+','+y(b)).join(' ')+'"/>');return g+'</svg>'}).join('');
el('rows').innerHTML=keys.map(k=>{let a=t[k];return '<tr class="'+(k===pick.value?'active':'')+'"><td>'+k.split('@')[0]+'</td>'+[pct(a.total),w==='full'?pct(a.ret):'—',pct(a.dd),pct(a.common),a.cal.toFixed(2),a.week,a.holiday,a.risk].map(n=>'<td>'+n+'</td>').join('')+'</tr>'}).join('');[...el('rows').children].forEach((row,i)=>row.onclick=()=>{pick.value=keys[i];render()})}
document.querySelectorAll('select').forEach(v=>v.onchange=render);slider.oninput=detail;render()</script></html>"""
    (OUT/'calendar.html').write_text(html.replace('__DATA__',json.dumps(data,separators=(',',':'),allow_nan=False)),encoding='utf8')


if __name__=='__main__':build()

