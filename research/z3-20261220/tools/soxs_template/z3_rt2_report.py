"""RT2 research reports, position exports and standalone viewer."""
import json, csv, io
from statistics import mean
from pathlib import Path
from markdown import markdown
from tools.data_center.storage import atomic_write
from .z3_rt2_verify import verify,sha,HOME,RUN,CHECK

C={'main':'主','stress':'压'}


def publish(folder,lines,ledger,center,scores):
    fields='cost version symbol entry_signal opened end hours weight factor reason first_exit closed net basis fees funding r'.split()
    buf=io.StringIO()
    writer=csv.DictWriter(buf,fieldnames=fields,extrasaction='ignore')
    writer.writeheader()
    data={}
    for c,paths in ledger['paths'].items():
        data[c]={}
        for k,path in paths.items():
            for v in path['rows']:
                writer.writerow(dict(v,cost=c,version=k))
            data[c][k]=[[t['symbol'],t['opened'][:16],t['end'][:16],t['hours']/24,t['weight'],t['net'],t['r'],t['reason']] for t in path['rows']]
    atomic_write(folder/'trades.csv',buf.getvalue().encode('utf-8-sig'))
    md='\n'.join(lines)+'\n'
    atomic_write(folder/'report.md',md.encode('utf-8'))
    header="""<!doctype html><html lang=zh-CN><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Z3-RT2 短线研究</title>
<style>body{max-width:1180px;margin:auto;padding:2rem;color:#183747;background:#f6f8fa;font:16px/1.7 system-ui}h1,h2{line-height:1.3}h2{color:#12615b;margin-top:2em}select{padding:.5rem;margin:.3rem;font:inherit}table{display:block;overflow:auto;background:white;font-variant-numeric:tabular-nums;font-size:14px;border-collapse:collapse}td,th{padding:8px 11px;white-space:nowrap;border-bottom:1px solid #e5ebee;text-align:right}th{color:white;background:#133c50;position:sticky;top:0}td:first-child{text-align:left}tr:nth-child(even){background:#ecf2f5}#detail{max-height:400px}strong{color:#12615b}</style>"""
    panel="""<h2>逐笔核对</h2><select id="rule" aria-label="版本"></select><select id="cost" aria-label="成本"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="asset" aria-label="币种"><option value="">全部</option><option>ETH</option><option>SOL</option></select><p id="summary"></p><table id="detail"><thead><tr><th>币种</th><th>开仓 UTC</th><th>结束 UTC</th><th>天数</th><th>入场占比</th><th>净损益 U</th><th>收益率</th><th>退出</th></tr></thead><tbody id="out"></tbody></table>"""
    js="""<script>const db="""+json.dumps(data)+""";
const el=n=>document.getElementById(n),fmt=n=>Number.isFinite(n)?n.toFixed(2):'—',pct=n=>fmt(n*100)+'%';
for(const k in db.main)el('rule').add(new Option(k,k));
el('rule').value='"""+center+"""';
function show(){
 const ts=db[el('cost').value][el('rule').value].filter(t=>!el('asset').value||t[0]===el('asset').value);
 const done=ts.filter(t=>t[7]!=='open'),w=done.filter(t=>t[5]>0),loss=done.filter(t=>t[5]<0),avg=(a,j=6)=>a.reduce((s,t)=>s+t[j],0)/a.length;
 el('summary').textContent='已平 '+done.length+' 笔　胜率 '+pct(w.length/done.length)+'　盈亏比 '+fmt(-avg(w)/avg(loss))+'　平均 '+fmt(avg(done,3))+' 天　单笔期望 '+pct(avg(done));
 el('out').innerHTML=ts.map(t=>'<tr>'+[...t.slice(0,3),fmt(t[3]),pct(t[4]),fmt(t[5]),pct(t[6]),({time:'到期',loss:'仍亏',parent:'母目标归零',open:'未平',faded:'相对走弱'})[t[7]]].map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')}
document.querySelectorAll('select').forEach(e=>e.onchange=show);show()</script></html>"""
    body=markdown(md,extensions=['tables']).replace('<h2>全部版本',panel+'<h2>全部版本')
    dest=HOME/'backtest_catalog'/(folder.name+'.html')
    atomic_write(dest,(header+body+js).encode())
    binding=dict(generator=sha(Path(__file__)),report=sha(dest),status='research_only',
                 inputs={n:sha(folder/n) for n in ['report.md','results.json','protocol.json','ledger.json','trades.csv']})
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
    p,r,l=verify(RUN)
    _,z,q=verify(CHECK)
    a=p['center']
    b=p['baseline']
    s=r['scores']
    lines=['# Z3-RT2 · 短线交易第二轮','',
           '**19 个新版本均未同时达到两档成本下的三个目标。** 目标为胜率至少 50%、盈亏比至少 1.8、平均持单 3 至 5 个自然日。只有 slow 在主成本下同时达标。保留原登记，不启用实单。','',
           '2021-10-06 至 2026-12-10，共 1,301 个纽约共同收盘。10 万 USDT 独立复利模拟。基准为上一轮短线主方案 Z3-RT-3to5@0.1.0，已逐笔复现。Z3.73-20 只提供母目标，结果不能当作整个组合的增量。','',
           '## 固定主方案 Z3-RT2-111@0.2.0','',
           '1. 只做多 ETH、SOL，单仓不加码。母目标为正、本币 5 期收益为正且跑赢同伴，这三个条件首次同时成立时，额外要求 BTC 同期上涨。若确认失败，不补追。信号在共同收盘形成，下一北京时间 08 时开始限价模拟，分钟数据仅验证成交。','',
           '2. 入场基数取 10%、母目标、0.4% 除以近 20 期对数收益标准差三者的最低值。仓位乘数初始 75%。最近 20 笔已平交易从 50% 起算，胜率至少 50% 和盈亏比至少 1.8 各加 25 个百分点。历史不足或只有盈、亏一侧时目标为 75%。每笔最多调整 12.5 个百分点。','',
           '3. 成交后第二次共同收盘扣除预计平仓费仍未盈利，申请减半一次。第三次只有净盈利且仍领先同伴才继续持有，第四次全退。母目标归零优先全退，全退未成则下轮继续挂单。各版本持有期是申请时钟，不保证成交期限。','',
           '4. 三位数字依次表示 BTC 确认、上述提前退出和分级仓位。0 表示关闭该项，沿用首轮。fast／slow 改用 3／10 期，early／late 改为第 1／3 次复核，shortMemory／longMemory 改用 12／30 笔。ETHfirst／SOLfirst 仅对指定币提前一次复核。leader 改为强于 BTC，confirm 改为本币当日上涨。fastExit 为 3 期仅提前退出，fastBTC 再加 BTC 确认。','',
           '## 变化归因','',
           '单独使用 BTC 确认的 100 在主成本下胜率 42.19%，低于基准的 44.58%。仅改退出的 010 将平均持有期降至 4.73 天。110 与 111 在两档成本下胜负笔数相同，分级仓位压低回撤，也降低了账户年化。','']
    for c,label in C.items():
        u=s[c][a]
        t=u['trades']
        lines.append(f"- {label}成本共 {u['attempts']['open']} 次开仓申请，{u['attempts']['miss_open']} 次未成。{t['wins']} 胜 {t['losses']} 负，均盈 {t['avg_win']:.2%}，均亏 −{t['avg_loss']:.2%}。平均入场 {u['mean_weight']:.2%}，全期平均敞口 {u['average_exposure']:.2%}。{u['lagged_exits']} 笔首次全退申请后未在该轮平完，{u['over_120']} 笔超过 5 天。净损益 {t['net']:,.2f} USDT。")
    lines+=rows(p,s)
    lines+=['','## 稳健性审查','',
        '新增 19 组与首轮 10 组合并。八块 PBO 为 %.2f%%，六块 %.2f%%。均超过 20%%。历史母版搜索不完整，统计仅作诊断。按时间扩展训练 504 个收益、隔离 8 个、每 126 个重选。固定主方案与滚动选择都需要在两成本下改善。已见历史不构成独立前瞻。'%(100*r['pbo']['8']['pbo'],100*r['pbo']['6']['pbo'])]
    for c,label in C.items():
        u=r['checks'][c]
        w=r['walk']['results'][c]
        y=u['concentration']
        lines+=['',f"{label}成本后段 Calmar 为固定主方案 {w['fixed']:.3f}、滚动选择 {w['selected']:.3f}、基准 {w['base']:.3f}。调整后 DSR 为 {u['dsr']['adjusted']:.2%}。正贡献最大组占 {y['top1']:.2%}，前三组 {y['top3']:.2%}，有效正组 {y['effective']:.2f}，负贡献合计 {y['negative_sum']:.5f}。"]
    lines+=['','合并两成本主方案与基准重叠持仓及两个共同收盘恢复期。撤销 2022-10-17 起的最佳组后，主方案双成本 Calmar 均落后。首尾对齐的 126、252 收益窗口、邻域、时序和原风险约束均有失败。合并事件仍可能属于同一次危机。','',
            '同一历史上选择最高值会高估可迁移性。所有结果仅作研究，不替换 Z3 正式目标或影子报价。']
    publish(RUN,lines,l,a,s)
    lines=['# Z3-RT2 · 延迟、成本和事件复核','',
           '对应 Z3-RT2@0.2.0。事后复验所有版本，未新增策略。历史期及 10 万 USDT 初始资金不变。下方逐笔记录和全表是延迟一个共同收盘的模拟，母目标归零仍优先处理。','',
           '## 10 期回看为什么失去胜率','',
           '以下按入场信号日和币种配对原时钟的 slow 方案。两档成本各有 53 笔且一一匹配。只改手续费一列使用主档成交、资金费与数量，在原净损益上额外扣两倍原手续费。完整压力回放还重算容量、仓位和退出决策。','',
           '|信号日|币种|主档净收益|只改手续费|压力净收益|平仓时间相同|','|---|---|---:|---:|---:|---|']
    k='Z3-RT2-slow@0.2.0'
    pairs=[{(v['entry_signal'],v['symbol']):v for v in l['paths'][c][k]['rows']} for c in C]
    assert pairs[0].keys()==pairs[1].keys() and len(pairs[0])==53
    for day,sym in sorted(pairs[0]):
        v,u=[book[day,sym] for book in pairs]
        if (v['net']>0)!=(u['net']>0):
            same='是' if v['end']==u['end'] else '否'
            lines.append(f"|{day}|{sym}|{v['r']:.3%}|{v['r']-2*v['fees']/v['basis']:.3%}|{u['r']:.3%}|{same}|")
    lines+=['','前三笔仅增加费用就足以转亏。2024-11-27 的 ETH 单在压力档提前退出，最后一笔卖出价格从 3,905.71 变成 3,626.91。限价成交为历史代理。','',
            '## 原时钟复核','',
            '按首尾对齐给出胜窗次数，126 期共 9 窗，252 期共 4 窗。撤销最佳组以两档成本各自的最佳组做交叉撤销，列出最差 Calmar 差额。匹配差额为将较高敞口方缩量至另一方平均敞口后候选减基准。','',
            '|版本|成本|126 首／尾|252 首／尾|撤最佳最差差额|等敞口差额|调整 DSR|','|---|---|---|---|---:|---:|---:|']
    for k in p['order']:
        for c,label in C.items():
            x=z['checks'][k][c]
            win=lambda n:'／'.join(str(x['windows'][str(n)+'-'+side]['wins']) for side in ('head','tail'))
            m=x['matched']
            diff=f"{m[k][0]-m[b][0]:+.3f}" if abs(m[k][1]-m[b][1])<1e-4 else '未匹配'
            lines.append(f"|{k}|{label}|{win(126)}|{win(252)}|{min(u-v for u,v in x['omit'].values()):+.3f}|{diff}|{x['dsr']['adjusted']:.2%}|")
    lines+=rows(p,z['delay'])
    publish(CHECK,lines,q,a,z['delay'])


if __name__=='__main__':
    run()
