"""Offline checks and publication for the ZEC / HYPE lead study."""
from pathlib import Path
import json,hashlib,csv,math
from statistics import mean
from html import escape
import sys

ROOT=Path(__file__).resolve().parents[2]
D=ROOT/'data/local/lead_zh_20261223/study'
def read(name):
    return json.loads((D/(name+'.json')).read_bytes())
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

p,r,e,c,f,fe=map(read,['protocol','results','events','case','follow_results','follow_events'])
v=r['events']['dual100']
names=['ZEC','HYPE','BTC','ETH','SOL']
def ret(i,j):
    return [x/y-1 for x,y in zip(c[str(j)]['close'],c[str(i)]['close'])]
def pct(x):
    return '—' if x is None else f'{x:+.3%}'
def check():
    for result,proto,script in ((r,'protocol','study'),(f,'follow_protocol','follow')):
        assert sha(D/(proto+'.json'))==result['protocol_sha256']
        assert sha(Path(__file__).with_name('lead_zh_'+script+'.py'))==read(proto)['code_sha256']
    assert read('follow_protocol')['parent']==sha(D/'results.json')
    for file,h in r['artifacts_sha256'].items():
        assert sha(D/file)==h
    assert f['events_sha256']==sha(D/'follow_events.json')
    for signal,x in r['events'].items():
        rows=[z for z in e if z['signal']==signal]
        assert len(rows)==x['h35']['n']
        assert all(b['i']-a['i']>=(120 if signal=='gap120' else 65) for a,b in zip(rows,rows[1:]))
        for z in rows:
            assert abs(mean(z['future'])-z['h35'])<1e-10
            for k in (10,30):
                assert abs(z['h35']-z['funding']-(2+z['h35'])*k/10000-z['net'+str(k)])<1e-10
        if rows:
            for col in ['h5','h15','h30','h35','h60','net10','net30']:
                assert abs(mean(z[col] for z in rows)-x[col]['mean'])<1e-10
                assert abs(mean(z[col]>0 for z in rows)-x[col]['win'])<1e-10
    matched=[z for z in e if 'control' in z]
    assert abs(mean(z['h35']-z['control'] for z in matched)-v['lift']['mean'])<1e-10
    for k,book in fe.items():
        active=[z for z in book if z['confirmed']]
        for col,stats in f['stats'][k]['stats'].items():
            assert len(active)==stats['n']
            assert abs(mean(z[col] for z in active)-stats['mean'])<1e-10
    for i in range(181,361):
        assert all(abs(a-b)<1e-10 for a,b in zip(ret(i-1,i),c[str(i)]['change']))
    print('verified',len(e),'events and',sum(map(len,fe.values())),'follow-up rows')


def figure():
    colors=['#c85116','#7144bc','#147785','#2156a3','#29804d']
    label=lambda i:f'{i//60:02d}:{i%60:02d}'
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="640" viewBox="0 0 1100 640"><rect width="1100" height="640" rx="12" fill="#f7fafc"/><g font-family="Arial,Microsoft YaHei,sans-serif" fill="#153247">',
         '<text x="42" y="46" font-size="26" font-weight="bold">12 月 23 日　相对 03:50 的累计涨跌幅</text>',
         '<text x="42" y="76" font-size="16">北京时间 · 币安 USDT 永续 · 完成分钟收盘 · 上下两图纵轴不同</text>']
    X=lambda i:82+950*(i-215)/85
    for lo,hi,top,jj,ticks in [(-2,23,114,[0],(0,5,10,15,20)),(-1,5,366,[1,2,3,4],(-1,0,1,2,3,4,5))]:
        Y=lambda y:top+212*(hi-y)/(hi-lo)
        for tick in ticks:
            y=Y(tick)
            svg.append(f'<path d="M82 {y}H1032" stroke="#d5e0e8"/><text x="70" y="{y+5}" text-anchor="end" font-size="14">{tick}%</text>')
        for i in [230,235,265,270]:
            svg.append(f'<path d="M{X(i)} {top}v212" stroke="#758492" stroke-dasharray="5 4"/>')
        for u,j in enumerate(jj):
            points=' '.join(f'{X(i):.2f},{Y(100*ret(230,i)[j]):.2f}' for i in range(215,301))
            svg.append(f'<polyline points="{points}" stroke="{colors[j]}" fill="none" stroke-width="3" stroke-linejoin="round"/><text x="{90+u*170}" y="{top-9}" fill="{colors[j]}" font-size="17" font-weight="bold">{names[j]}</text>')
    for i in (215,230,235,250,265,270,285,300):
        svg.append(f'<text x="{X(i)}" y="604" text-anchor="middle" font-size="15">{label(i)}</text>')
    svg.append('<text x="362" y="150" font-size="17">03:53　首轮同步放量</text><text x="655" y="291" font-size="17">04:25　三币加速</text></g></svg>')
    return ''.join(svg)


def run():
    check()
    from markdown import markdown
    svg=figure()
    (D/'morning.svg').write_bytes(svg.encode())
    lines=['# ZEC、HYPE 能否领先 BTC、ETH、SOL','',
        '2026-12-23 06:00 北京时间 · ZHlead@0.1.0 与 ZHfollow@0.1.0 · 独立分钟事件研究','',
        '**今天先出现相对强势。近 60 天没有验证出可覆盖成本的稳定补涨机会。** 03:53 的五币都在同一分钟上涨。04:25 的五币再次同时加速。不能用分钟数据判断秒级先后，也不能据此断定因果。','',
        '![当日五币累计收益](morning.svg)','',
        '## 今天的两个时点','',
        '表中 03:50 至 03:55 取 03:50 开始前至 03:55 开始前的五个完整分钟。价格采用币安 USDT 永续成交价，现货或其他平台可能不同。','',
        '|北京时间|ZEC|HYPE|BTC|ETH|SOL|','|---|---:|---:|---:|---:|---:|']
    for i,j in [(230,235),(233,234),(235,265),(230,265),(265,266),(265,270),(230,360)]:
        lines.append('|'+c[str(i)]['time'][-5:]+' 至 '+c[str(j)]['time'][-5:]+'|'+'|'.join(map(pct,ret(i,j)))+'|')
    lines+=['','03:55 能看到首个五分钟信号。03:55 到 04:25 的三币等权涨跌为 '+pct(mean(ret(235,265)[2:]))+'，下一段 5 分钟为 '+pct(mean(ret(265,270)[2:]))+'。今天信号完成后再等一分钟，以 03:56 和 04:31 分钟开盘价作参考，三币等名义毛变动 '+pct(r['example']['35'])+'。今天未纳入历史统计。','',
       '## 事前规则与成交边界','',
       '按北京时间取 2026-10-24 至 12-22 共 60 个完整自然日，每币 86,400 根一分钟线。每五分钟完成一次判断。ZEC 至少涨 1%、HYPE 至少涨 0.5%，且两者分别跑赢 BTC、ETH、SOL 简单平均涨幅。每组取第一例，至少间隔 65 分钟。同步交易日并非相互独立，按信号日整块重采样 10,000 次。','',
       '信号完成后再等一分钟，按三币等名义、随后分钟开盘价计算各期限毛变动。35 分钟成本按每侧 10 或 30 基点乘开平名义，另计持有区间资金费。历史开盘参考价没有排队和滑点证明，不能当作挂单成交。独立事件没有滚动本金或杠杆，未向 Z3 注入分钟交易点。','',
       '|时间|三币平均毛收益|中位数|上涨比例|均值 95% 区间|','|---|---:|---:|---:|---|']
    for h in (5,15,30,35,60):
        t=v['h'+str(h)]
        lines.append(f"|{h} 分钟|{pct(t['mean'])}|{pct(t['median'])}|{t['win']:.1%}|{pct(t['ci'][0])} 至 {pct(t['ci'][1])}|")
    lines+=['','主事件 95 次分布在 39 天。35 分钟平均毛收益按币种为 '+ '、'.join(k+' '+pct(q['mean']) for k,q in v['assets'].items())+'。前 30 天 '+pct(v['first']['mean'])+'，后 30 天 '+pct(v['last']['mean'])+'。剔除最佳事件 '+pct(v['h35']['drop_best'])+'，多等到第 5 分钟再测 '+pct(v['late']['mean'])+'。','',
        '35 分钟单边 10 基点后每次均值 '+pct(v['net10']['mean'])+'，胜率 %.1f%%，平均盈利率／平均亏损率绝对值 %.2f。单边 30 基点后均值 %s。这里的双成本是研究假设，实际费用以账户费率为准。'%(v['net10']['win']*100,v['net10']['payoff'],pct(v['net30']['mean'])),'',
        '## 是否只是共同上涨','',
        '88 个事件各匹配三条相同北京时间六小时段、前后相隔超过 65 分钟、没有双币信号的记录。限制三币同期涨幅差不超过 0.20 个百分点，再按 5 分钟、30 分钟涨幅和 60 分钟波动择近。允许跨事件重复取对照，仅作事后归因。','',
        f"事件组 35 分钟 {pct(v['matched']['mean'])}，对照组 {pct(v['control']['mean'])}。差值 {pct(v['lift']['mean'])}，按事件日重采样的 95% 区间为 {pct(v['lift']['ci'][0])} 至 {pct(v['lift']['ci'][1])}。控制组复用及跨日相关可能令区间偏窄。绝对变动差也未能排除零。",'',
        '|一分钟对数收益相关|同步|领先 1 分钟|领先 5 分钟|领先 35 分钟|反向 35 分钟|','|---|---:|---:|---:|---:|---:|']
    for name in ['ZEC','HYPE','both']:
        x=r['correlations']['1m-'+name]
        lines.append('|'+('两币平均' if name=='both' else name)+'|'+'|'.join(f'{x[str(n)]:.4f}' for n in (0,1,5,35,-35))+'|')
    lines+=['','领先 35 分钟指当前一分钟和 35 分钟后那一分钟的相关性。它与持有 35 分钟的累计涨跌是两个量。','',
            '## 阈值和方向','',
            '|组别|事件|35 分钟毛收益|上涨比例|扣主成本|','|---|---:|---:|---:|---:|']
    for k,title in [('dual75','阈值乘 0.75'),('dual100','主事件'),('dual125','阈值乘 1.25'),('zecSolo','仅 ZEC 达标'),('hypeSolo','仅 HYPE 达标'),('quiet','双币领涨且三币涨跌绝对值低于 0.3%'),('stagger','相邻两根分次触发'),('gap120','间隔增至 120 分钟'),('reverse','三币先强，反向看两币')]:
        q=r['events'][k]
        net=pct(q['net10']['mean']) if k!='reverse' else '仅看毛变动'
        lines.append(f"|{title}|{q['h35']['n']}|{pct(q['h35']['mean'])}|{q['h35']['win']:.1%}|{net}|")
    lines+=['','三币当时还没怎么涨的 22 例，剔除最佳事件后平均毛收益为 '+pct(r['events']['quiet']['h35']['drop_best'])+'。每档事件可交叠，不能相加。','',
         '## 追加检验 · 等待跟随确认','',
         '这部分看过主结果后另行冻结。改用 90 分钟间隔。每 5 分钟检查，若至少两枚跟随币收在各自原信号五分钟最高价之上，且至少一枚领先币守住信号收盘，才观察后续价格。表中等待组只统计确认成功者，未确认不交易。今天 03:55 预警，04:30 才确认，04:31 至 05:06 主成本后 '+pct(f['today']['35net10'])+'，不能倒推在 04:25 入场。','',
        '|组别|样本|毛收益|主成本后|压力成本后|主成本后胜率|去最佳日后主成本均值|','|---|---:|---:|---:|---:|---:|---:|']
    for k,title in [('grid','90 分钟间隔直接观察'),('wait30','最多等 30 分钟'),('wait40','最多等 40 分钟'),('wait45','最多等 45 分钟'),('rolling','每分钟滚动测 5 分钟'),('rollingExtreme','滚动 5 分钟涨幅达 5% 和 1%'),('minute','1 分钟涨幅达 1% 和 0.5%'),('trend','35 分钟涨幅达 5% 和 1%'),('trendExtreme','35 分钟涨幅达 10% 和 2%')]:
        q=f['stats'][k]['stats']
        t=q['35net10']
        lines.append(f"|{title}|{t['n']}|{pct(q['35']['mean'])}|{pct(t['mean'])}|{pct(q['35net30']['mean'])}|{t['win']:.1%}|{pct(t['drop_day'])}|")
    lines+=['','与今天接近的 5 分钟双涨 5%／1% 信号，固定五分钟边界在此前 60 天为零例。每分钟滑动只有 11 月 23 日 21:59 和 12 月 5 日 18:39 两例。不能用放宽后的 95 例替代这一强度的证据。','',
        '**结论**　双币急涨可作为观察提醒，尚无充分依据追多、反手做空或自动下单。下阶段按原门槛只记录新事件及实际盘口、资金费与可成交价，不把本次行情纳入参数优化。','',
        '[币安合约 K 线说明](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Kline-Candlestick-Data) · [公开历史数据](https://data.binance.vision/?prefix=data/futures/um/daily/klines/) · [资金费率接口](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Get-Funding-Rate-History)']
    md='\n'.join(lines)+'\n'
    (D/'report.md').write_bytes(md.encode())
    with (D/'events.csv').open('w',encoding='utf-8-sig',newline='') as file:
        wr=csv.writer(file)
        wr.writerow(['signal','time_BJT',*names,'pre_basket','r5','r15','r30','r35','r60','funding','net10','net30','control','difference'])
        for row in e:
            wr.writerow([row['signal'],row['time'],*row['pre'],row['basket'],*[row['h'+str(i)] for i in [5,15,30,35,60]],*([row['funding'],row['net10'],row['net30']] if row['signal']!='reverse' else ['','','']),row.get('control'),row.get('diff')])
    html="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>双币领涨检验</title>
<style>body{max-width:1060px;margin:auto;padding:2rem;background:#f7fafc;color:#153247;font:16px/1.65 system-ui}h2{margin-top:2rem;color:#006b62}svg{width:100%;height:auto}strong{color:#006b62}input{width:100%;accent-color:#006b62}section,table{background:white;border-radius:8px}section{padding:16px}table{border-collapse:collapse;font-variant-numeric:tabular-nums;display:block;overflow:auto}td,th{padding:7px 14px;border-bottom:1px solid #dae4ec;text-align:right;white-space:nowrap}td:first-child,th:first-child{text-align:left}th{background:#153247;color:white}a{color:#006558}button{border:1px solid #006b62;background:white;color:#006b62;padding:6px 12px;cursor:pointer;border-radius:5px;margin:4px}</style>"""
    panel="""<section><b>查看任一分钟相对 03:50 的涨跌</b><input id="at" type="range" min="180" max="360" value="265" aria-label="北京时间"><div id="out"></div><button onclick="pick(235)">03:55</button><button onclick="pick(265)">04:25</button><button onclick="pick(270)">04:30</button><button onclick="pick(360)">06:00</button></section>"""
    body=markdown(md,extensions=['tables'])
    start=body.index('<p><img')
    stop=body.index('</p>',start)+4
    body=body[:start]+svg+panel+body[stop:]
    js="""<script>const series="""+json.dumps(c)+""",sym=['ZEC','HYPE','BTC','ETH','SOL'],el=document.getElementById('at');
function pick(i){el.value=i;document.getElementById('out').textContent=series[i].time.slice(-5)+'　'+series[i].close.map((x,j)=>sym[j]+' '+((x/series[230].close[j]-1)*100).toFixed(2)+'%').join('　')}
el.oninput=()=>pick(el.value);pick(265)</script></html>"""
    (D/'viewer.html').write_bytes((html+body+js).encode())
    files=['report.md','events.csv','morning.svg','viewer.html']+[a.name for a in D.glob('*.json') if a.name!='binding.json']
    binding={'files':{fn:sha(D/fn) for fn in files},'scripts':{a.name:sha(a) for a in Path(__file__).parent.glob('lead_zh_*.py')}}
    (D/'binding.json').write_bytes(json.dumps(binding,indent=2).encode())


if __name__=='__main__':
    if '--verify' in sys.argv:
        check()
        m=read('binding')
        for name,h in m['files'].items():
            assert sha(D/name)==h
        for name,h in m['scripts'].items():
            assert sha(Path(__file__).with_name(name))==h
        print('bindings OK')
    else:
        run()
