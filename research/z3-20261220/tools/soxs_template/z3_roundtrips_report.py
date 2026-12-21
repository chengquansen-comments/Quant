"""Render Z3-RT records to Markdown, flat CSV and an offline trade viewer."""
from statistics import mean, median
from pathlib import Path
import io,csv,hashlib,json
from markdown import markdown
from .z3_roundtrips_verify import verify,ROOT,RUN
from tools.data_center.storage import atomic_write


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render():
    p,r,l,b=verify()
    center=r['center']
    base=r['baseline']
    costs={'main':'主','stress':'压'}
    lines=['# Z3 短线重建 · Z3-RT 0.1.0','',
           '**保留 Z3.73-20@0.1.0。** 独立短线主方案 Z3-RT-3to5@0.1.0 的持仓更短，平均每笔利润相对平均每笔亏损更高。胜率和每笔收益下降。延迟一轮及部分跨期检验失败，研究状态未通过。','',
           '2021-10-06 至 2026-12-10，1,301 个纽约共同收盘。初始 100,000 USDT，独立现金账本，净值复利，主、压每次成交成本为 10、30 基点，另计资金费。仅为已见历史的被动成交模拟。','',
           '## 交易规则','',
           '1. 只看 ETH、SOL 永续多头。当某币的原版保护后目标为正、过去 5 个共同收盘间隔的收益为正且领先另一币时，三个条件首次同时成立才申请开仓。已有持仓不换币、不加码，未成交等待下一次新信号。首次 21 个收盘不申请。','',
           '2. 以信号收盘净值为本金，开仓目标取 10%、原版对应币种目标、0.4% 除以近 20 个共同收盘对数收益样本标准差三者的最小值。10% 是申请上限，0.4% 是波动预算，均不保证最大亏损。建仓后不跟随母版小幅调仓。','',
           '3. 以首笔模拟成交后第一个共同收盘为第 1 次。第 3 次按当时标记价，计入已付费用、资金费和估算卖出费用后若净值不高于开仓前，申请减半一轮。第 4 次仍不高于开仓前则申请全退。恢复后不补回。第 5 次无条件申请全退。母目标归零优先全退。','',
           '4. 当日收盘形成意图，随后北京时间 08 时按原三日振幅和限价代理模拟，开盘处理余量，最长至下一共同收盘或 24 小时。分钟线只检验成交，参与率为主 1%、压 0.5%。部分开仓按已成交量持有，半退没有成交也继续计时，全退挂空或未清则下轮继续。无实盘授权。','',
           '## 完整交易与持仓时间','',
           '按单币从首次成交到仓位归零合并，金额包含加减仓。期初带入或期末未平的记录单列。单笔收益率为净损益除以累计开仓和增仓名义额，按笔等权。盈亏比为平均盈利率除以平均亏损率绝对值。旧仓可多币并持和多次加仓，只作描述对照。','',
           '|成本|组别|笔数|胜率|均盈|均亏|盈亏比|每笔净期望|平均天数|中位天数|','|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for c,label in costs.items():
        old=[v for v in b[c]['long']['rows'] if v['eligible'] and v['symbol'] in ('ETH','SOL')]
        new=[v for v in l['paths'][c][center]['rows'] if v['eligible']]
        for name,ts in [('原版两币',old),('短线两币',new),('短线 ETH',[v for v in new if v['symbol']=='ETH']),('短线 SOL',[v for v in new if v['symbol']=='SOL'])]:
            wins=[v['r'] for v in ts if v['r']>0]
            loss=[v['r'] for v in ts if v['r']<0]
            days=[v['hours']/24 for v in ts]
            lines.append(f'|{label}|{name}|{len(ts)}|{len(wins)/len(ts):.2%}|{mean(wins):.2%}|{mean(loss):.2%}|{mean(wins)/-mean(loss):.2f}|{mean(v["r"] for v in ts):.2%}|{mean(days):.2f}|{median(days):.2f}|')
    lines+=['','七合约原生短窗为 2026-07-29 至 2026-12-10，独立复现并记录为 original.json 的 native。V7 在该窗口没有可用的完整净头寸往返样本，长窗只有子仓收益。此次重建限定在 ETH、SOL，未把半导体净值当成完整交易。','',
            '## 主方案执行质量','']
    for c,label in costs.items():
        s=r['scores'][c][center]
        q=s['trades']
        t=l['paths'][c][center]['rows']
        lines+=[f"- {label}成本共 {s['attempts']['open']} 次开仓申请，{s['attempts']['miss_open']} 次未成交。完整交易 {q['wins']} 胜 {q['losses']} 负，期末未平 {s['pending']} 笔。平均入场占比 {mean(v['weight'] for v in t):.2%}，全期共同收盘平均敞口 {s['average_exposure']:.2%}。盈利单平均 {q['win_hours']/24:.2f} 天，亏损单平均 {q['loss_hours']/24:.2f} 天。持有超过 120 小时 {sum(v['hours']>120 for v in t)} 笔，90 分位 {q['p90_hours']/24:.2f} 天，最长 {s['max_holding']/24:.2f} 天。",
                f"- {label}成本盈亏平衡胜率 {q['breakeven']:.2%}。每笔收益率中位数 {q['median']:.2%}，剔除最佳三笔后均值 {q['without_top3']:.2%}。成交费 {q['fees']:,.2f}，资金费净贡献 {q['funding']:,.2f}，已平净损益 {q['net']:,.2f} USDT，盈利总额／亏损总额 {q['pf']:.2f}。"]
    lines+=['','## 全部对照','',
            '固定期限组沿用相同入场和原版归零退出，仅去掉亏损复核。fast 和 slow 分别改用 3、10 期强弱，flatSize 去掉波动预算，保留 10% 和母版上限。各组退出节奏改变了下一次可开仓的日期，因此不能把下表当成同一批交易只改变持有时长。','',
            '|版本|成本|笔数|胜率|盈亏比|每笔净期望|平均天数|每占用日|账户年化|最大回撤|Calmar|',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for k in p['variants']:
        for c,label in costs.items():
            s=r['scores'][c][k]
            t=s['trades']
            lines.append(f"|{k}|{label}|{t['n']}|{t['win']:.2%}|{t['payoff']:.2f}|{t['expectancy']:.2%}|{t['hours']/24:.2f}|{t['per_day']:.3%}|{s['cagr']:.2%}|{s['drawdown']:.2%}|{s['calmar']:.3f}|")
    lines+=['','每占用日为完整交易收益率之和除以持仓自然日之和，未计空仓，不可直接年化。账户年化和最大回撤来自含空仓的共同收盘净值。','',
            '## 分年与退出原因','',
            '按首次成交的 UTC 年份归类。退出原因表示首次全退触发，未按该类别做入场预测。','',
            '|成本|分类|笔数|胜率|平均净收益率|平均天数|合计净损益 USDT|','|---|---|---:|---:|---:|---:|---:|']
    for c,label in costs.items():
        ts=l['paths'][c][center]['rows']
        for cat in ['2021','2022','2023','2024','2025','2026','parent','loss','time']:
            group=[t for t in ts if t['eligible'] and cat in (t['opened'][:4],t['reason'])]
            title={'parent':'母目标归零','loss':'复核仍亏','time':'到期'}.get(cat,cat)
            if group:
                lines.append(f"|{label}|{title}|{len(group)}|{mean(t['net']>0 for t in group):.2%}|{mean(t['r'] for t in group):.2%}|{mean(t['hours'] for t in group)/24:.2f}|{sum(t['net'] for t in group):,.2f}|")
    lines+=['','## 稳健性与使用边界','',
            '固定主方案相对固定 5 期对照。延迟一轮时母目标归零仍优先。每半年净对数财富差只用于诊断，跨段持仓和危机未完全隔离。','']
    for c,label in costs.items():
        q=r['checks'][c]
        u=q['concentration']
        wins='、'.join(f"{n} 为 {v['wins']}/{v['count']}" for n,v in q['windows'].items())
        lines.append(f"- {label}成本延迟 Calmar 为 {q['delay'][center]['calmar']:.3f}，对照 {q['delay'][base]['calmar']:.3f}。匹配平均收盘敞口后分别为 {q['matched'][center]['calmar']:.3f} 和 {q['matched'][base]['calmar']:.3f}。{wins}。最佳半年 {u['best']}，最大份额 {u['top1']:.2%}，前三 {u['top3']:.2%}，有效正段 {u['effective']:.2f}，负贡献和 {u['negative_sum']:.5f}。")
    lines+=['',f"10 组局部八块 PBO {r['pbo']['8']['pbo']:.2%}，六块 {r['pbo']['6']['pbo']:.2%}。超过 20% 门槛。未覆盖前序探索，DSR、PBO 不能作为完整族认证。仅固定后段检查，缺严格滚动外推、独立事件检验与独立前瞻。正式结论为未通过。",'',
            '快慢窗口和固定仓位对照只作敏感性证据。成本变化也会改变模拟成交、决策与后续机会，不能从某组压力路径更强推出提高手续费有利。保留正式版，优先查限价退出延迟和连续亏损段。']
    md='\n'.join(lines)+'\n'
    atomic_write(RUN/'report.md',md.encode())
    buf=io.StringIO()
    fields='cost strategy symbol entry_signal entry_order opened end closed hours weight basis fees funding net r weak reason first_exit'.split()
    writer=csv.DictWriter(buf,fieldnames=fields,extrasaction='ignore')
    writer.writeheader()
    for c in costs:
        for k,path in l['paths'][c].items():
            for t in path['rows']:
                writer.writerow(dict(t,cost=c,strategy=k))
    atomic_write(RUN/'trades.csv',buf.getvalue().encode('utf-8-sig'))
    html='''<!doctype html><html lang=zh-CN><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Z3 短线交易回放</title>
<style>body{max-width:1180px;margin:auto;padding:2rem;color:#183747;background:#f6f8fa;font:16px/1.7 system-ui}h1,h2{line-height:1.3}h2{color:#12615b;margin-top:2em}select{padding:.5rem;margin:.3rem;font:inherit}table{display:block;overflow:auto;background:white;font-variant-numeric:tabular-nums;font-size:14px;border-collapse:collapse}td,th{padding:8px 11px;white-space:nowrap;border-bottom:1px solid #e5ebee;text-align:right}th{color:white;background:#133c50;position:sticky;top:0}td:first-child{text-align:left}tr:nth-child(even){background:#ecf2f5}#detail{max-height:425px}strong{color:#12615b}</style>'''
    detail='''<h2>逐单核对</h2><select id="rule" aria-label="版本"></select><select id="cost" aria-label="成本"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="asset" aria-label="币种"><option value="">全部</option><option>ETH</option><option>SOL</option></select><p id="summary"></p><table id="detail"><thead><tr><th>标的</th><th>开仓 UTC</th><th>结束 UTC</th><th>天数</th><th>入场占比</th><th>净损益 U</th><th>收益率</th><th>退出</th></tr></thead><tbody id="out"></tbody></table>'''
    body=markdown(md,extensions=['tables']).replace('<h2>全部对照',detail+'<h2>全部对照')
    db={c:{k:[[v['symbol'],v['opened'][:16],v['end'][:16],v['hours']/24,v['weight'],v['net'],v['r'],v['reason']] for v in path['rows']] for k,path in paths.items()} for c,paths in l['paths'].items()}
    js="""<script>const db="""+json.dumps(db)+""";
const el=n=>document.getElementById(n),fmt=n=>n.toFixed(2),pct=n=>fmt(n*100)+'%';
for(const k in db.main)el('rule').add(new Option(k,k));
el('rule').value='Z3-RT-3to5@0.1.0';
function show(){
 const ts=db[el('cost').value][el('rule').value].filter(t=>!el('asset').value||t[0]===el('asset').value);
 const done=ts.filter(t=>t[7]!=='open'),w=done.filter(t=>t[5]>0),loss=done.filter(t=>t[5]<0),avg=a=>a.reduce((s,t)=>s+t[6],0)/a.length;
 el('summary').textContent='已平 '+done.length+' 笔　胜率 '+pct(w.length/done.length)+'　盈亏比 '+fmt(-avg(w)/avg(loss))+'　单笔净期望 '+pct(avg(done));
 el('out').innerHTML=ts.map(t=>'<tr>'+[...t.slice(0,3),fmt(t[3]),pct(t[4]),fmt(t[5]),pct(t[6]),({time:'到期',loss:'仍亏',parent:'母目标归零',open:'未平'})[t[7]]].map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')}
document.querySelectorAll('select').forEach(e=>e.onchange=show);show()</script></html>"""
    dest=ROOT/'backtest_catalog'/(RUN.name+'.html')
    atomic_write(dest,(html+body+js).encode())
    binding=dict(generator=sha(Path(__file__)),report=sha(dest),status='research_only',
                 inputs={n:sha(RUN/n) for n in ['report.md','results.json','protocol.json','ledger.json','original.json','trades.csv']})
    atomic_write(dest.with_suffix('.binding.json'),json.dumps(binding,indent=2).encode())


if __name__=='__main__':
    render()
