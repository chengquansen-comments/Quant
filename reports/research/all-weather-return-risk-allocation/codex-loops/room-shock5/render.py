from pathlib import Path
import pandas as pd,numpy as np,json
p=Path(__file__).resolve().parent
e=p/'evidence'
def rd(f):return pd.read_csv(e/(f+'.csv'),float_precision='round_trip')
r=rd('results');x=r[(r.window=='full')&(r['mode']=='regular')].set_index('key')
pri=['S%02d'%i for i in range(1,11)]

y=rd('five').query("mode=='regular'").set_index('key')
p1=['L02c','WALK','L01']+pri

xx=rd('screen').set_index('key')


from html import escape
import sys
page=Path(sys.argv[1]) if len(sys.argv)>1 else p.parent/'five_day_protection.html'
case=pd.read_csv(p/'loop_registry.csv')
nav=rd('nav')
names=list(x.index)
worst=r.query('window=="full"').groupby('key').max_drawdown.max()
def name(k):
 label=x.loc[k,'name']
 if k=='P07c':label='20日总波动控制'
 if k=='P06':label='原五日急跌保护'
 if k=='S01':label='五日急跌只减一档'
 if k=='S09a':label='七成五底仓加急跌'
 if x.loc[k,'role']=='posthoc':label+='（事后对照）'
 return label
def table(keys):
    html=['<div class="scroll"><table><tr><th>账户</th><th>净年化</th><th>回撤</th><th>日尾损</th><th>索提诺</th><th>卡玛</th><th>夏普</th><th>20bp回撤</th></tr>']
    for k in keys:
        v=xx.loc[k]
        flag='safe' if worst[k]<=.1 else ('raw' if v.max_drawdown<=.1 else '')
        html.append(f'<tr data-choose="{k}" class="{flag}"><td>{escape(name(k))}</td><td>{v.cagr:.3%}</td><td>{v.max_drawdown:.3%}</td><td>{v.daily_es95:.3%}</td><td>{v.sortino:.3f}</td><td>{v.calmar:.3f}</td><td>{v.sharpe:.3f}</td><td>{v.over20_dd:.3%}</td></tr>')
    return ''.join(html)+'</table></div>'
def option(k):
    num=int(x.loc[k,'loop'])
    return f'<option value="{k}"'+(' selected' if k=='S01' else '')+f'>{num:02d}　{name(k)}</option>'
def lbox(row):
    k=row.key;v=x.loc[k];u=y.loc[k]
    lab=f'<details class="trial"><summary>{row.loop:02d}　{row.title}<span>年化 {v.cagr:.2%}　回撤 {v.max_drawdown:.2%}</span></summary><p>{row.mechanism}</p>'
    lab+='<div class="metrics">'
    for title,val,sub in [('木',f'{u.wood5:.2%}',f'修复前五日，失败组 {u.false5:.2%}'),('火',f'{u.up:.1%}',f'上涨捕获，下跌 {u.down:.1%}'),('土',f'{u.ulcer:.2%}',f'回撤均方根，最长 {int(u.longest)} 天'),('金',f'{u.es:.3%}',f'日尾损，深回撤 {int(u.over10)} 次'),('水',f'{u.BIL:.1%}',f'短债，年换手 {u.turnover:.1%}')]:
        lab+=f'<div><small>{title}</small><b>{val}</b><small>{sub}</small></div>'
    lab+=f'</div><p>{row.result}</p><p>{row.conclusion}</p>'+table(x[x.loop==row.loop].index)+f'<p class="follow"><strong>判断　</strong>{row.next_question}</p></details>'
    return lab
def events():
    ev=rd('event_decomposition')
    rows=['<div class="scroll"><table><tr><th>减仓至恢复开盘</th><th>两档比母本</th><th>单档比两档</th><th style="text-align:left">单档相对增量 · 对数点</th></tr>']
    for t in ev[ev.deep==1].itertuples():
        delta=t.skip_deep_net*100
        exit=t.end if t.complete else '期末未恢复'
        color='#327379' if delta>0 else '#b65c41'
        rows.append(f'<tr><td>{t.entry} → {exit}</td><td>{100*t.total_net:+.3f}</td><td>{delta:+.3f}</td><td><div style="height:11px;background:{color};width:{abs(delta)*62:.2f}%"></div></td></tr>')
    return ''.join(rows)+'</table></div>'
data={k:dict(label=name(k),c=xx.loc[k,'cagr'],d=xx.loc[k,'max_drawdown'],es=xx.loc[k,'daily_es95'],f=x.loc[k,'turnover'],so=x.loc[k,'sortino'],ca=x.loc[k,'calmar'],sh=x.loc[k,'sharpe'],q=(nav[k].values/100000).round(6).tolist()) for k in names}
doc="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>全天候研究｜五日急跌保护的第二档</title>
<style>*{box-sizing:border-box}body{margin:0;background:#f6f5f0;color:#1a3b50;font:16px/1.8 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}main{max-width:1160px;margin:auto;padding:42px 4%}header,section{border-top:1px solid #b3c8cb;padding:24px 0}header{border-top:5px solid #164969}h1,h2{font-family:SimSun,serif;margin:.2em 0 .4em;line-height:1.4}h1{font-size:clamp(29px,4vw,48px)}h2{font-size:26px}p{margin:.55em 0}small,footer{font-size:14px;color:#526775}strong,summary{color:#104e70}.numbers,.metrics,.pair{display:grid;gap:14px;margin:18px 0}.numbers{grid-template-columns:repeat(3,1fr)}.metrics{grid-template-columns:repeat(5,1fr)}.numbers div,.metrics div{border-left:2px solid #adc2c8;padding-left:14px}.numbers b,.metrics b{display:block;color:#115273;font:600 clamp(23px,3.2vw,39px)/1.35 Georgia}.metrics b{font-size:24px}.metrics small{font-size:13px}.pair{grid-template-columns:1.1fr 1fr;gap:32px}.bar{display:grid;grid-template-columns:58px 1fr 70px;font-size:14px;align-items:center;margin:7px 0}.bar div{background:#e3e8e6;width:100%}.bar b{display:block;height:15px;background:#246f87}.bar strong{text-align:right}.scroll{overflow:auto}table{width:100%;min-width:730px;white-space:nowrap;border-collapse:collapse;font-size:14px}td,th{border-bottom:1px solid #cfdbdc;text-align:right;padding:8px 10px}th:first-child,td:first-child{text-align:left}th{background:#19435f;color:white}.safe{background:#dcebe6;color:#0f5f54}.raw{background:#eee1cd}.follow{padding:10px 14px;background:#e5ecef;border-left:3px solid #285774}tr[data-choose],select,summary{cursor:pointer}tr:hover{background:#e2e9ec}select{max-width:100%;font:inherit;padding:5px 12px;color:#155678;background:transparent;border:1px solid #9caeb0}summary{font-weight:650}summary span{float:right;font-weight:400;font-size:14px}details{padding:12px 0;border-bottom:1px solid #ccd7d4}canvas{width:100%;height:370px;display:block}.key{display:flex;flex-wrap:wrap;gap:16px;align-items:center}#stats{font-size:15px;margin-top:10px}@media(max-width:680px){.pair{display:block}.numbers{gap:5px}.numbers small{font-size:12px}.numbers div,.metrics div{padding-left:6px}.metrics{grid-template-columns:repeat(2,1fr)}summary span{float:none;display:block}}@media print{section,details{break-inside:avoid}.scroll{overflow:visible}table{min-width:0;font-size:11px}th,td{padding:5px}}</style>
<main><header><small>七资产全天候研究　／　2008.06.02 – 2026.11.30　／　10 万美元　／　单边 0.10%</small><h1>五日急跌后，要不要再减第二档？</h1><p>原策略在五日跌超 3% 时把风险仓降到原目标的 75%，连续三个收盘触发则再降到 50%。只保留第一档后，净年化提高 0.198 个百分点，最大回撤几乎不变。55 条路径没有一条同时满足 15% 年化和 10% 回撤。</p>
<div class="numbers"><div><small>原两档 · 年化</small><b>9.752%</b><small>回撤 12.538% · 保护 309 天</small></div><div><small>单档观察 · 年化</small><b>9.950%</b><small>回撤 12.541% · 保护 283 天</small></div><div><small>守限最高年化 · 总波动</small><b>7.692%</b><small>回撤 8.166% · 距目标 7.308 点</small></div></div></header>
<section><h2>可实现的收益与防御代价</h2><p>绿色表示三档成本与两类延迟的最大回撤均不超过 10%。七成五底仓加五日急跌保护的主成本年化只比总波动控制低 0.042 个百分点，成本升至 20bp 时反超 0.461 个百分点。点击任一行切换图表。</p>"""+table(['WALK','L02c','SHAM','P06','S01','S03b','S07c','S09','S09a','P07c','L01','S10'])+"""
<details><summary>查看全部 55 个账户</summary>"""+table(x.sort_values('cagr',ascending=False).index)+"""</details></section>
<section id="compare"><h2>累计净值和距前高回撤</h2><div class="key"><select id="pick">"""+''.join(option(k) for k in names)+"""</select><strong>━ 所选账户</strong><b style="color:#ae6c40">━ 延后卖出</b><b style="color:#708e80">━ 原五日急跌</b></div><div id="stats"></div><canvas id="plot"></canvas><small id="tip"></small></section>
<section><h2>第二档只出现了六次完整样本</h2><p>使用原方案的同一组开盘边界比较。单档多参与上涨 13.14 点，多承受下跌 10.37 点，少付费用 0.57 点，合计增加 3.35 个对数点。2020 年一次反弹就贡献约 45%。未结束的一次不计入胜率。</p>"""+events()+"""<small>计量单位为两账户财富比的自然对数乘 100。入场前隔夜收益剔除，恢复成交费用计入。</small></section>
<section class="pair"><div><h2>原保护损失发生在哪</h2><p>完整的 21 次五日保护只有 5 次跑赢未保护母本。下跌阶段少亏 39.26 个对数点，上涨阶段少赚 44.18 点，交易费用再损耗 2.34 点。按相同调仓日拆分，真正减仓贡献 −7.07 点，额外再平衡贡献 −0.18 点。</p><p>只减一次的收益改善在三个历史分段均为正。63 日配对区块抽样，校正全部候选后年化增量区间为 −1.40 至 +1.79 个百分点，证据不足。</p></div>
<div><h2>2022 年为什么没守住</h2><p>7 月 20 日回补信号发出时，影子净值还比前高低 8.76%。到 9 月 26 日的 48 个决策日没有一次五日跌超 3%。即使加上二十日缓跌线，也只覆盖其中 5 日。</p><p>等回撤小于 6% 才回满，最大回撤缩至 11.43%。改用 8% 线又升至 12.86%，仍超目标。</p></div></section>
<section><h2>十项五行复盘</h2><p>木看共同 35 次成功修复的前五日，火以原年度组合的涨跌日作基准，土计日历回撤和最长未收复时间，金看最差 5% 交易日与超过 10% 的回撤次数，水看短债、换手和费用。</p>"""+''.join(lbox(row) for row in case.itertuples())+"""</section>
<footer>研究观察 · 无杠杆、无做空 · 10 轮已结束。全部是反复使用的历史数据，未改 12 月课程模拟或生产策略。10% 仅是历史检验上限。</footer></main>
<script>
const U=__DATA__,dates=__DATES__,n=dates.length,pick=document.getElementById('pick'),canvas=document.getElementById('plot'),ctx=canvas.getContext('2d');const pct=n=>(n*100).toFixed(3)+'%';
function render(mx=-1){
 const v=U[pick.value],w=canvas.clientWidth||940,dpr=window.devicePixelRatio||1;
 canvas.width=w*dpr;canvas.height=370*dpr;ctx.scale(dpr,dpr);ctx.font='12px system-ui';
 const X=i=>48+(w-66)*i/(n-1),Y=i=>203-(i-.6)*33,Z=i=>233-i*650;
 const guide=(h,t,c)=>{ctx.beginPath();ctx.strokeStyle=c||'#d0dddc';ctx.moveTo(48,h);ctx.lineTo(w-18,h);ctx.stroke();ctx.textAlign='right';ctx.fillStyle='#516a79';ctx.fillText(t,42,h+4)};
 [1,2,3,4,5,6].forEach(j=>guide(Y(j),j+'×'));[0,-.05,-.1,-.15].forEach(j=>guide(Z(j),(j*100).toFixed(0)+'%',j==-.1?'#a96746':null));
 ctx.textAlign='center';for(let year=2008;year<=2026;year+=(w>580?3:6)){let i=dates.findIndex(d=>d.startsWith(String(year)));ctx.fillText(year,X(i),358)}
 const drawdown=x=>{let high=1;return x.map(a=>{high=Math.max(high,a);return a/high-1})};
 for(let [a,c] of [[U.L02c.q,'#ae6c40'],[U.P06.q,'#779386'],[v.q,'#114d70']]){for(let [z,f]of [[a,Y],[drawdown(a),Z]]){ctx.strokeStyle=c;ctx.lineWidth=1.3;ctx.beginPath();z.forEach((x,i)=>ctx.lineTo(X(i),f(x)));ctx.stroke()}}
 document.getElementById('stats').textContent='净年化 '+pct(v.c)+'　最大回撤 '+pct(v.d)+'　日尾损 '+pct(v.es)+'　索提诺 '+v.so.toFixed(3)+'　卡玛 '+v.ca.toFixed(3)+'　夏普 '+v.sh.toFixed(3);
 let str='上图为本金倍数，下图为相对峰值的回撤。移动指针可以查看每日净值。';
 if(mx>=0){let i=Math.min(n-1,Math.max(0,Math.round((mx-48)/(w-66)*(n-1))));ctx.strokeStyle='#7696a5';ctx.beginPath();ctx.moveTo(X(i),10);ctx.lineTo(X(i),335);ctx.stroke();str=dates[i]+'　所选 '+v.q[i].toFixed(3)+' 倍 / '+pct(drawdown(v.q)[i])+'　延后卖出 '+U.L02c.q[i].toFixed(3)+' 倍　原五日急跌 '+U.P06.q[i].toFixed(3)+' 倍'}
 document.getElementById('tip').textContent=str;
}
document.querySelectorAll('[data-choose]').forEach(tr=>tr.onclick=()=>{pick.value=tr.dataset.choose;render();document.getElementById('compare').scrollIntoView()});
pick.onchange=()=>render();canvas.onpointermove=ev=>render(ev.clientX-canvas.getBoundingClientRect().left);canvas.onpointerleave=()=>render();window.onresize=()=>render();render();
</script></html>"""
doc=doc.replace('__DATA__',json.dumps(data,ensure_ascii=False,separators=(',',':'))).replace('__DATES__',json.dumps(nav.date.to_list()))
page.write_bytes(doc.encode())
print(page,page.stat().st_size)

