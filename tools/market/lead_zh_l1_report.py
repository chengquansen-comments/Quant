"""Build a standalone historical L1 event explorer and Markdown report."""
import csv,io,json
from pathlib import Path
from statistics import mean
from markdown import markdown
from tools.data_center.storage import atomic_write
from .lead_zh_l1_verify import D,check,sha

labels=dict(base='突破确认基准',buy='双币主动买额均达 55%',oi='滞后持仓量平均增加',
            breadth='至少 4 个外部币跑赢三币',hold='双币保持预警收盘',compress='BTC 波动收缩',
            volume='双币成交额均达 2 倍',flow='跟随三币主动买额中位数达 55%',
            rawbreadth='至少 6 个外部币上涨',startOI='预警时持仓量平均增加',bothOI='滞后持仓量双增',
            score2='至少两票',score3='至少三票',score4='至少四票',score5='五票',
            buyOI='主动买入与持仓量',strength='主动买入与守价',score3strong='三票后只选最强币',score3exit='三票后破位分批退')
periods={'earlier':'08-25 至 10-23','recent':'10-24 至 12-22'}


def csvfile(rows):
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
    atomic_write(D/'events.csv',buf.getvalue().encode('utf-8-sig'))


def fmt(x):
    return '—' if x is None else f'{x:+.3%}'


def run():
    p,r,l=check()
    cc=l['case']
    lines=['# L1 · ZEC 与 HYPE 领涨后的扩散检验','',
        '**保留为影子观察。** 用同一套五项条件复核 120 个自然日。三票方案在最近 60 天的单次平均净收益为 +0.117%，前一个 60 天为 −0.193%。四票案例集中在少数日期。暂无依据触发实盘。','',
        'L1-score3@0.1.0 为预先固定的主方案，L1-base@0.1.0 为原突破确认基准。时间均为北京时间。日期为 2026 年。今天只作问题案例，不参与样本。','',
        '## 12 月 23 日的判断','',
        '03:55 预警。ZEC、HYPE 五分钟涨幅分别为 5.83%、1.02%，成交额为各自此前 11 根五分钟中位数的 36.90 和 3.47 倍。04:25 开始的五分钟结束后，04:30 首次完成三币突破确认。','',
        '|票项|截至确认可得的观察|结果|','|---|---|---|',
        '|主动买入|03:50 至 03:55 主动买入成交额占比为 61.32%、67.45%，均达到 55%|通过|',
        '|持仓量|采用截至 04:25 的五分钟合约数量变化，ZEC −1.36%、HYPE −0.03%，平均未增加|未通过|',
        '|相对广度|外部币有 6 个可核实，全部上涨，其中 2 个涨幅超过跟随三币均值。LTC、TRX 尾段缺数，最终范围为 2 至 4 个|待核|',
        '|强势持续|04:30 相对预警收盘再涨 10.85%、2.34%|通过|',
        '|BTC 收缩|预警前 15 分钟波动为此前 40 分钟的 92.67%，排除预警自身五分钟|通过|',
        '','**可确认 3 票，最多 4 票。** 第四票无法确证。04:25 至 04:30 的 BTC、ETH、SOL 主动买额占比为 66.45%、57.61%、59.52%。合约总持仓量不能单独识别新多、平空或哪一类账户主导。','',
        '04:31 至 05:06 三币等名义价格参考毛收益 +2.013%，主、压成本后为 +1.811%、+1.407%。确认时第一段快速上涨已经发生。没有实盘成交。','',
        '### 案例时间线','',
        '下表时间为各五分钟结束时刻。持仓量原始变动在下一次决策才计入，04:30 当期变动没有用于 04:30 评分。','',
        '|结束时刻|ZEC 主买|HYPE 主买|ZEC 持仓变化|HYPE 持仓变化|外部上涨／可见|','|---|---:|---:|---:|---:|---:|']
    for v in cc['timeline']:
        lines.append(f"|{v['time'][-5:]}|{v['active'][0]:.1%}|{v['active'][1]:.1%}|{fmt(v['oi_change'][0])}|{fmt(v['oi_change'][1])}|{v['up']}/{v['coverage']}|")
    lines+=['','## 规则与范围','',
        '1. ZEC 五分钟上涨至少 1%、HYPE 至少 0.5%，各自涨幅超过 BTC、ETH、SOL 等权均值。预警间隔至少 90 分钟。','2. 最多等待 40 分钟。每五分钟检查，至少两枚跟随币收盘超过各自预警五分钟最高价，且至少一枚领先币守住预警收盘时首次确认。只看首次确认，不等评分变好。','3. 五票分别为预警时双币主动买额均达 55%、确认时滞后一根的双币持仓量平均增幅为正、确认时 8 币中至少 4 币当期涨幅高于跟随三币均值、双币都守住预警收盘、BTC 预警前波动收缩。外部池为 BNB、XRP、DOGE、ADA、AVAX、LINK、LTC、TRX。波动使用一分钟对数收益均方根。','4. 至少三票时等一分钟，以随后分钟开盘价作参考，三币等名义持有 35 分钟。主成本每侧 10 基点，压力每侧 30 基点，另计资金费。早段用资金结算分钟首个标记价。另看等五分钟的敏感性。没有订单簿和排队成交证据，不计账户复利。','5. 最强币对照只选确认收盘相对预警最高价突破幅度最大者。破位退出对照在确认后第 10 分钟若至少两币跌回预警最高价下方，申请退半，第 15 分钟仍失守则退出余量。其余持至第 35 分钟。','',
        '10 月 24 日至 12 月 22 日复用了已见历史，89 次预警中 54 次确认。规则冻结后，对 8 月 25 日至 10 月 23 日做向前追溯，32 次预警中 18 次确认。两个时期互不重叠，早段仍属历史复核，不作为实时前瞻。每个历史确认均有完整八币输入。','',
        '## 各条件和组合','',
        '下表为每次满足条件后的等权均值，未确认不计入笔数。净胜率按主成本。比较组有重叠，不能把笔数相加。','',
        '|版本 @0.1.0|条件|窗口|笔／日|主成本|净胜率|压力成本|去最佳日|等 5 分钟后主成本|',
        '|---|---|---|---:|---:|---:|---:|---:|---:|']
    for k,title in labels.items():
        for period,window in periods.items():
            u=r[period]['stats'][k]
            q=u['net10']
            rate=f"{q['win']:.1%}" if u['n'] else '—'
            lines.append(f"|L1-{k}|{title}|{window}|{u['n']}/{u['days']}|{fmt(q.get('mean'))}|{rate}|{fmt(u['net30'].get('mean'))}|{fmt(q.get('drop_day'))}|{fmt(u['delay_net10'].get('mean'))}|")
    lines+=['','## 三票还是四票','',
        '|条件|合计笔数|盈利笔数|主成本均值|压力成本均值|盈亏比|去最佳一笔|去最佳两笔|',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for k in ('base','score3','score4','breadth','score3strong','score3exit'):
        which={'score3strong':'strong1','score3exit':'exit1'}.get(k,'basket1')
        ts=[v['outcomes'][which] for q in periods for v in l[q] if v['rules'][k]]
        x=sorted(t['net10'] for t in ts)
        wins=[t for t in x if t>0]
        odds=mean(wins)/mean(-t for t in x if t<0)
        lines.append(f"|{labels[k]}|{len(ts)}|{len(wins)}|{fmt(mean(x))}|{fmt(mean(t['net30'] for t in ts))}|{odds:.2f}|{fmt(mean(x[:-1]))}|{fmt(mean(x[:-2]))}|")
    lines+=['','近期三票组在 18 个日期有 30 笔。按日期整块重采样 10,000 次，主成本均值的 95% 区间为 −0.211% 至 +0.514%。早段仅有 10 笔，区间为 −0.442% 至 +0.031%。最近的正均值未在早段复现。','',
        '四票组的 12 笔中，11 笔来自近期，早段唯一一笔亏损。11 月 4 日和 11 月 21 日各一次约 +3.3% 的交易对均值影响很大。分数越高的收益没有稳定递增，五票只有两笔。','',
        '仅看至少六币上涨，在近期 54 次确认中有 53 次成立。改看至少四个外部币跑赢跟随篮子，更能区分机会，但压力成本后两段仍为负。持仓量平均增加也未有效筛出补涨。','',
        '## 结论及限制','',
        '不启用实盘。19 个研究口径中，没有同时满足两段双成本为正、日聚类下界为正、去最佳日为正和延迟后仍为正的方案。保留评分和信号时间做前瞻观察。盘口、真实滑点和预警到达延迟尚未核验。未修改 Z3，未创建定时任务。','',
        '[币安合约行情及持仓统计](https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/market-data) · [历史数据归档](https://data.binance.vision/?prefix=data/futures/um/)']
    for block in periods:
        assert all(row['coverage']==8 for row in l[block])
    assert not any(all((x['n'] and x['net30']['mean']>0) for x in [r[q]['stats'][k] for q in periods]) for k in labels)
    md='\n'.join(lines)+'\n'
    atomic_write(D/'report.md',md.encode())
    table=[]
    for q in periods:
        for v in l[q]:
            row=dict(period=q,signal=v['signal'],decision=v['decision'],oi_at=v['oi_at'],score=v['score'],
                  zec_buy=v['buy'][0],hype_buy=v['buy'][1],zec_oi=v['oi'][0],hype_oi=v['oi'][1],
                  breadth=v['breadth'],beat=v['beat'],compression=v['compression'],
                  zec_since=v['since'][0],hype_since=v['since'][1])
            row.update({'rule_'+k:int(x) for k,x in v['rules'].items()})
            row.update({k+'_'+col:val[col] for k,val in v['outcomes'].items() for col in ('gross','net10','net30','funding','duration')})
            table.append(row)
    csvfile(table)
    header="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>L1 双币领涨研究</title>
<style>body{max-width:1180px;margin:auto;padding:1.6rem;background:#f5f8fb;color:#183247;font:16px/1.65 system-ui}h2,h3,strong{color:#00655d}section{padding:1rem;background:white;border-radius:12px}table{display:block;overflow:auto;background:white;font-variant-numeric:tabular-nums;white-space:nowrap;border-collapse:collapse;font-size:14px}td,th{padding:8px 12px;border-bottom:1px solid #dee6ee;text-align:right}th{background:#173955;color:white;position:sticky;top:0}td:first-child{text-align:left}select{padding:6px 12px;margin:4px;border:1px solid #8095a5;border-radius:6px;background:white;font-size:15px}#trades{max-height:400px}.up{color:#00776e}.down{color:#ba4428}a{color:#126258}</style>"""
    panel="""<section><h2>交互式事件筛选</h2><select id="rule" aria-label="条件"></select><select id="period" aria-label="日期"><option value="both">全部 120 天</option><option value="recent">最近 60 天</option><option value="earlier">早期 60 天</option></select><select id="cost" aria-label="费用"><option value="net10">主成本</option><option value="net30">压力成本</option></select><select id="wait" aria-label="等待"><option value="1">等待 1 分钟</option><option value="5">等待 5 分钟</option></select><p id="summary"></p><table id="trades"><thead><tr><th>预警时间</th><th>确认时间</th><th>票数</th><th>主动买入</th><th>持仓增加</th><th>相对广度</th><th>守价</th><th>波动收缩</th><th>净收益</th></tr></thead><tbody id="rows"></tbody></table></section>"""
    database=[dict(signal=v['signal'],decision=v['decision'],rules=v['rules'],flags=v['flags'],score=v['score'],outcomes=v['outcomes']) for q in periods for v in l[q]]
    js="""<script>const db="""+json.dumps(database)+""", labels="""+json.dumps(labels,ensure_ascii=False)+""";
const el=i=>document.getElementById(i),pct=x=>(x*100).toFixed(3)+'%';
for(let k in labels)el('rule').add(new Option(labels[k],k));
el('rule').value='score3';
function show(){
 const k=el('rule').value,d=el('period').value,z=el('cost').value,way=({score3strong:'strong',score3exit:'exit'}[k]||'basket')+el('wait').value;
 const ts=db.filter(v=>v.rules[k]&&(d==='both'||(v.signal<'2026-10-24'?'earlier':'recent')===d));
 const rr=ts.map(v=>v.outcomes[way][z]),n=ts.length;
 el('summary').textContent=n?(n+' 笔　平均净收益 '+pct(rr.reduce((a,b)=>a+b,0)/n)+'　胜率 '+pct(rr.filter(x=>x>0).length/n)):'无符合事件';
 el('rows').innerHTML=ts.map((v,i)=>'<tr>'+[v.signal,v.decision.slice(-5),v.score,...['buy','oi','breadth','hold','compress'].map(j=>v.flags[j]?'✓':'－')].map(t=>'<td>'+t+'</td>').join('')+'<td class="'+(rr[i]>0?'up':'down')+'">'+pct(rr[i])+'</td></tr>').join('')}
document.querySelectorAll('select').forEach(e=>e.onchange=show);show()</script></html>"""
    html=markdown(md,extensions=['tables']).replace('<h2>各条件和组合',panel+'<h2>各条件和组合')
    atomic_write(D/'viewer.html',(header+html+js).encode())
    binding={n:sha(D/n) for n in ('report.md','protocol.json','ledger.json','results.json','events.csv','viewer.html')}
    atomic_write(D/'binding.json',json.dumps(binding,indent=2).encode())


if __name__=='__main__':
    run()
