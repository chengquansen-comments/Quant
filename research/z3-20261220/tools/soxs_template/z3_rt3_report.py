"""RT3 research reports, position exports and standalone viewer."""
import json, csv, io
from statistics import mean
from pathlib import Path
from markdown import markdown
from tools.data_center.storage import atomic_write
from .z3_rt3_verify import verify,sha,HOME,RUN

C={'main':'主','stress':'压'}


def publish(folder,lines,ledger,center,delayed,base):
    fields='clock cost version symbol entry_signal opened end hours weight factor edge reason first_exit closed net basis fees funding r'.split()
    buf=io.StringIO()
    writer=csv.DictWriter(buf,fieldnames=fields,extrasaction='ignore')
    writer.writeheader()
    data={}
    for name,book in [('normal',ledger),('delay',delayed)]:
        data[name]={}
        for c,paths in book['paths'].items():
            data[name][c]={}
            for k,path in paths.items():
                for v in path['rows']:
                    writer.writerow(dict(v,clock=name,cost=c,version=k))
                data[name][c][k]=dict(curve=[round(t/1000-100,3) for t in path['nav']],
                    rows=[[t['symbol'],t['opened'][:16],t['end'][:16],t['hours']/24,t['weight'],t['net'],t['r'],t['reason']] for t in path['rows']])
    atomic_write(folder/'trades.csv',buf.getvalue().encode('utf-8-sig'))
    md='\n'.join(lines)+'\n'
    atomic_write(folder/'report.md',md.encode('utf-8'))
    header="""<!doctype html><html lang=zh-CN><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Z3-RT3 短线研究</title>
<style>body{max-width:1180px;margin:auto;padding:2rem;color:#183747;background:#f6f8fa;font:16px/1.7 system-ui}h1,h2{line-height:1.3}h2{color:#12615b;margin-top:2em}select{padding:.5rem;margin:.3rem;font:inherit}table{display:block;overflow:auto;background:white;font-variant-numeric:tabular-nums;font-size:14px;border-collapse:collapse}td,th{padding:8px 11px;white-space:nowrap;border-bottom:1px solid #e5ebee;text-align:right}th{color:white;background:#133c50;position:sticky;top:0}td:first-child{text-align:left}tr:nth-child(even){background:#ecf2f5}#detail{max-height:400px}strong{color:#12615b}</style>"""
    panel="""<h2>逐笔核对</h2><select id="clock" aria-label="时钟"><option value="normal">原时钟</option><option value="delay">延迟一轮</option></select><select id="rule" aria-label="版本"></select><select id="cost" aria-label="成本"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="asset" aria-label="币种"><option value="">全部</option><option>ETH</option><option>SOL</option></select><p>累计收益率 · 全账户，不随下方币种明细筛选改变。<strong>绿色为所选版本</strong>，灰色为同成本基准。横轴按共同收盘排列。</p><svg viewBox="0 0 1000 230" id="chart" style="width:100%;background:white" aria-label="策略与基准累计收益曲线"></svg><p id="summary"></p><table id="detail"><thead><tr><th>币种</th><th>开仓 UTC</th><th>结束 UTC</th><th>天数</th><th>入场占比</th><th>净损益 U</th><th>收益率</th><th>退出</th></tr></thead><tbody id="out"></tbody></table>"""
    js="""<script>const db="""+json.dumps(data)+""";
const el=n=>document.getElementById(n),fmt=n=>Number.isFinite(n)?n.toFixed(2):'—',pct=n=>fmt(n*100)+'%';
for(const k in db.normal.main)el('rule').add(new Option(k,k));
el('rule').value='"""+center+"""';
function show(){
 const book=db[el('clock').value][el('cost').value],sel=book[el('rule').value],ref=book['"""+base+"""'];
 const lo=Math.min(0,...sel.curve,...ref.curve), hi=Math.max(1,...sel.curve,...ref.curve);
 const y=v=>195-(v-lo)*170/(hi-lo);
 const trace=(s,color)=>'<polyline stroke="'+color+'" fill="none" stroke-width="2" points="'+s.curve.map((t,i)=>(75+895*i/(s.curve.length-1))+','+y(t)).join(' ')+'"/>';
 el('chart').innerHTML=[lo,hi,0].map(h=>'<text x="7" y="'+(y(h)+4)+'">'+fmt(h)+'%</text><path d="M75 '+y(h)+'H970" stroke="#e0e8ee"/>').join('')+trace(ref,'#94a7b8')+trace(sel,'#007866')+'<text x="75" y="220">2021-10-06</text><text x="875" y="220">2026-12-10</text>';
 const ts=sel.rows.filter(t=>!el('asset').value||t[0]===el('asset').value);
 const done=ts.filter(t=>t[7]!=='open'),w=done.filter(t=>t[5]>0),loss=done.filter(t=>t[5]<0),avg=(a,j=6)=>a.reduce((s,t)=>s+t[j],0)/a.length;
 el('summary').textContent='已平 '+done.length+' 笔　胜率 '+pct(w.length/done.length)+'　盈亏比 '+fmt(-avg(w)/avg(loss))+'　平均 '+fmt(avg(done,3))+' 天　单笔期望 '+pct(avg(done));
 el('out').innerHTML=ts.map(t=>'<tr>'+[...t.slice(0,3),fmt(t[3]),pct(t[4]),fmt(t[5]),pct(t[6]),({time:'到期',loss:'仍亏',parent:'母目标归零',open:'未平',faded:'相对走弱',calendar:'日历离场',trail_exit:'利润回吐'})[t[7]]].map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')}
document.querySelectorAll('select').forEach(e=>e.onchange=show);show()</script></html>"""
    body=markdown(md,extensions=['tables']).replace('<h2>全部版本',panel+'<h2>全部版本')
    dest=HOME/'backtest_catalog'/(folder.name+'.html')
    atomic_write(dest,(header+body+js).encode())
    binding=dict(generator=sha(Path(__file__)),report=sha(dest),status='research_only',
                 inputs={n:sha(folder/n) for n in ['report.md','results.json','protocol.json','ledger.json','delay.json','trades.csv']})
    atomic_write(dest.with_suffix('.binding.json'),json.dumps(binding,indent=2).encode())


def rows(p,scores):
    lines=['','## 全部版本','',
          '完整交易等权，盈亏比为平均盈利率除以平均亏损率绝对值，平仓净损益除以开仓总额得到每笔收益率。持有天数为首笔成交至归零的日历小时数除以 24。年化和最大回撤基于含空仓的共同收盘净值。主、压分别为每次成交 10、30 基点，另计资金费。','',
          '|版本|成本|已平|胜率|盈亏比|平均天数|每笔净期望|年化|最大回撤|Calmar|三项目标|','|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|']
    for k in [p['baseline'],p['center'],*[v for v in p['order'] if v!=p['center']]]:
        for c,label in C.items():
            s=scores[c][k]
            t=s['trades']
            goal='达到' if t['win']>=.5 and t['payoff']>=1.8 and 72<=t['hours']<=120 else '未达到'
            lines.append(f"|{k}|{label}|{t['n']}|{t['win']:.2%}|{t['payoff']:.3f}|{t['hours']/24:.3f}|{t['expectancy']:.2%}|{s['cagr']:.2%}|{s['drawdown']:.2%}|{s['calmar']:.3f}|{goal}|")
    return lines


def run():
    p,r,l=verify()
    _,_,delayed=verify(delay=True)
    a,b=r['center'],r['baseline']
    s=r['scores']
    def key(i):
        return f'Z3-RT3-{i:04b}@0.3.0' if i else b
    wins=[k for k in p['order'] if s['main'][k]['quality']]
    assert len(wins)==5 and not any(s['stress'][k]['quality'] for k in s['stress'])
    lines=['# Z3-RT3 · 开仓确认与退出期限','',
        '**第三轮没有方案同时在两档成本下达标。** 研究目标为胜率至少 50%、盈亏比至少 1.8、平均持有 3 至 5 个自然日。保留正式 Z3.73-20，只在历史模拟中比较短线版本。','',
        '2021-10-06 至 2026-12-10，1,301 个纽约共同收盘。ETH、SOL 共享独立的 100,000 USDT 初始权益，按净值复利，单仓做多。比较基准为 Z3-RT2-fast@0.2.0，已复现两成本的每笔模拟成交和净值。正式版只提供母目标。','',
        '## 先看机会数量','',
        '按至少 8 个共同收盘间隔去重，3 期启动有 79 次，其中 53 次本币 10 期上涨、26 次未上涨。另从历史空间可用时起，在 10 期上涨的启动中重新去重，46 次有 28 次通过 1.2% 门槛。两次去重起点不同。统计只检验覆盖，未认定事件完全独立。','',
        '## 规则与试验编号','',
        '基准在母目标为正、本币 3 期上涨且强于另一币的组合条件首次成立时，要求 BTC 同期上涨。次北京时间 08 时模拟限价挂单，分钟数据只判断成交。入场基数取 10%、母目标、0.4% 除以最近 20 期波动率中的最小值。再按已平 20 笔胜率与盈亏比乘以 50% 至 100% 的系数，历史不足时目标 75%，每次最多移动 12.5 个百分点。','',
        '成交后第 2 次收盘未盈利申请半退，第 3 次仅允许扣费后盈利且继续领先的仓位续持，第 4 次申请全退。母目标归零优先退出。半退一次，全退未清则续挂。全部交易点由共同日收盘决定。','',
        '四位数字从左到右分别表示以下四项，1 开启，0 关闭，0000 为上轮 fast，1111 是预先指定的本轮主方案。','',
        '1. T 趋势确认要求本币过去 10 个共同收盘间隔上涨。','2. G 盈利空间筛选要求最近 20 个成熟同类信号的三期平均对数涨幅大于 1.2%。两币合并，取通过 BTC 确认的 3 期触发，间隔至少五期。触发后第 1 至 4 次收盘计算涨幅，第 5 次起可用。仅为历史毛涨幅代理，不代表未来可得利润。样本不足等待。','3. P 利润回吐按收盘盯市、含已付费用及预计退出费计算。正峰回吐至少一半首次申请减四分之一，下一收盘仍在回吐区则退出。原减半和强制退出优先。','4. D 日历约束在下一次决策对应的挂单时间距首次成交将达 120 小时时，本次即申请全退。限价并不保证在期限内平仓。','',
        '以 1111 为中心，T、G、P、D、M 的 L／H 分别为 8／12 期、0.6%／1.8%、三分之一／三分之二、96／144 小时、12／30 个成熟样本。ETHearly、ETHlate、SOLearly、SOLlate 只对指定币把复核点改为第 1 或 3 次收盘。','',
        '## 每次只改变一项','',
        '四个开关形成 16 组，逐项固定另外三项得到 8 对。表中统计开启该项后指标改善的对数，不能把同一段历史的多次比较当成独立样本。','',
        '|开关|成本|胜率提高|盈亏比提高|持有缩短|年化提高|Calmar 提高|','|---|---|---:|---:|---:|---:|---:|']
    for bit,name in ((8,'T 趋势'),(4,'G 空间'),(2,'P 回吐'),(1,'D 期限')):
        for c,label in C.items():
            pairs=[(s[c][key(i+bit)],s[c][key(i)]) for i in range(16) if not i&bit]
            counts=[sum(u['trades'][k]*sign>v['trades'][k]*sign for u,v in pairs) for k,sign in [('win',1),('payoff',1),('hours',-1)]]
            counts.extend(sum(u[k]>v[k] for u,v in pairs) for k in ('cagr','calmar'))
            lines.append(f'|{name}|{label}|'+ '|'.join(f'{n}/8' for n in counts)+'|')
    lines+=['','## 五个主成本达标版本的重叠','',
        '按入场信号日和币种配对。五组均未通过压力成本。跨版本的交易收益不可相加。','',
        '|版本|主档胜场|压力胜场|压力未达项|盈利转亏信号日|','|---|---:|---:|---|---|']
    sets=[]
    for k in wins:
        left,right=[{(v['entry_signal'],v['symbol']):v for v in l['paths'][c][k]['rows'] if v['eligible']} for c in C]
        assert set(left)==set(right)
        sets.append(set(left))
        changes=[day+' '+sym for (day,sym),v in left.items() if v['net']>0 and right[day,sym]['net']<0]
        t=s['stress'][k]['trades']
        miss=[key for key,test in [('胜率',t['win']<.5),('盈亏比',t['payoff']<1.8),('持有期',not 72<=t['hours']<=120)] if test]
        lines.append(f"|{k}|{s['main'][k]['trades']['wins']}/{len(left)}|{t['wins']}/{len(right)}|{'、'.join(miss)}|{'、'.join(changes) or '无'}|")
    lines+=['',f"合计 {sum(map(len,sets))} 条策略记录对应 {len(set.union(*sets))} 个不同开仓事件，{len(set.intersection(*sets))} 个事件在五组中都出现。压力档除费用外还改变成交容量和后续决策。",'',
        '## 收益与持有期限','',
        '|方案|成本|平均入场权重|全期平均敞口|首次全退未平完|超过 120 小时|剔除最佳三笔后每笔均值|净损益 USDT|','|---|---|---:|---:|---:|---:|---:|---:|']
    for k in (b,key(8),a):
        for c,label in C.items():
            v=s[c][k]
            t=v['trades']
            lines.append(f"|{k}|{label}|{v['mean_weight']:.2%}|{v['average_exposure']:.2%}|{v['lagged_exits']}|{v['over_120']}/{t['n']}|{t['without_top3']:.2%}|{t['net']:,.2f}|")
    lines+=rows(p,s)
    lines+=['','## 稳健性检验','',
       f"三轮累计 58 个版本，八块 PBO {r['pbo']['8']['pbo']:.2%}、六块 {r['pbo']['6']['pbo']:.2%}，均高于 20%。母版更早探索未完整覆盖，局部族只作诊断。完整历史已见，尚无独立前瞻。",'',
       '以下依次给出候选与基准的 Calmar。等敞口只通过缩量匹配全窗平均成交敞口。共同起点从 '+r['common_start']+' 起截取原路径，控制空间输入预热期不同的影响。延迟为推迟一个共同决策，母目标归零仍即时申请。','',
       '|版本|成本|共同起点|延迟一轮|等敞口|撤销本档最佳事件|调整 DSR|','|---|---|---:|---:|---:|---:|---:|']
    for k in p['order']:
        for c,label in C.items():
            x=r['checks'][k][c]
            mc=x['matched']
            omit=x['omit'].get(x['concentration']['best'])
            def duo(vals):
                return '／'.join(f'{v:.3f}' for v in vals)
            pair=(k,b)
            common=duo(r['common_calmar'][c][u] for u in pair)
            late=duo(r['delay'][c][u]['calmar'] for u in pair)
            matched=duo(mc[u]['calmar'] for u in pair) if abs(mc[k]['average_exposure']-mc[b]['average_exposure'])<1e-4 else '未匹配'
            remove=duo(omit[u] for u in pair) if omit else '不足'
            lines.append(f"|{k}|{label}|{common}|{late}|{matched}|{remove}|{x['dsr']['adjusted']:.2%}|")
    lines+=['','先跳过 126 个收益，扩展训练从 504 个收益开始，隔离 8 个，126 步锁定下一段，按双成本较低 Calmar 在本轮与基准中比较。重叠持仓与两期恢复段合并，跨事件相关仍可能存在。','']
    for c,label in C.items():
        u=r['checks'][a][c]['concentration']
        y=r['walk']['results'][c]
        lines.append(f"- {label}成本后段固定主方案 {y['fixed']:.3f}，滚动选择 {y['selected']:.3f}，基准 {y['base']:.3f}。主方案最大事件份额 {u['top1']:.2%}，前三 {u['top3']:.2%}，有效正事件 {u['effective']:.2f}，负贡献和 {u['negative_sum']:.4f}。")
    lines+=['','主方案全窗、等敞口、延迟、邻域、撤最佳、时序及 252 收益窗口均未通过。部分 126 窗口指标无法定义，保留证据不足。仅趋势确认的 1000 在两档成本下均保留较高的每笔期望，但主成本撤最佳后落后基准，压力调整 DSR 不足 95%。不晋升。']
    publish(RUN,lines,l,a,delayed,b)


if __name__=='__main__':
    run()
