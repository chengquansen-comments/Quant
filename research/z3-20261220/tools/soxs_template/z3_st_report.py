"""Rebuild summaries from the three frozen ledgers without fetching market data."""
from collections import Counter
from statistics import mean,median
from pathlib import Path
import json, hashlib
from markdown import markdown

ROOT=Path(__file__).resolve().parents[2]
HOME=ROOT/'data/local/soxs_template'
BASE='Z3.73-20@0.1.0'
COST={'main':'主','stress':'压'}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check(name):
    folder=HOME/'research'/('z3-st-'+name+'_20261221')
    read=lambda n: json.loads((folder/n).read_bytes())
    res=read('results.json')
    assert sha(folder/'protocol.json')==res['protocol_sha256']
    for file,h in res['artifacts_sha256'].items():
        assert sha(folder/file)==h
    return folder,read('protocol.json'),res,read('ledger.json')


def pct(x):
    return '—' if x is None else f'{x:.3%}'


def audit(ledger,groups):
    lines=['# Z3-ST-Audit@0.1.0 · 首单和普通加档','',
           '正式基线 '+BASE+'。2021-10-06 至 2026-12-10，1,301 次共同收盘。主、压成本为 10、30 基点，长窗按日复利。两条原版净值逐日复现。以下均为历史模拟。','',
           '## 先区分新目标与成交','',
           '|成本|目标数|足额|部分|未成交|已有库存|可归因|全账本最大现金误差|',
           '|---|---:|---:|---:|---:|---:|---:|---:|']
    for c,label in COST.items():
        b=ledger[c]
        q=Counter(r['status'] for r in b['crypto'])
        assert len(b['crypto'])==sum(q.get(k,0) for k in ('filled','partial','unfilled','inventory'))==98
        lines.append(f"|{label}|98|{q['filled']}|{q['partial']}|{q['unfilled']}|{q['inventory']}|{q['filled']+q['partial']}|{b['max_error']:.3g}|")
    lines+=['','## 扣费后路径','',
          'ETH、SOL 取从零转正的首单模拟成交额为分母，分笔先进先出。自首笔成交后首个共同收盘起计，扣成交费和资金费，未平数量按收盘盯市，完全卖出后锁定已实现值。后续加仓不归入该批次。未成交和带有旧仓的首单不参与均值。表中按事件等权，不能解读为组合收益或延迟下单的收益。','',
          'V7 只统计执行日资金目标从 1 到 1.25 的 38 段。自执行日前收至各次收盘，离档后沿用最后一个在档收盘值。含存量、隔夜和其他模块损益，无法单独识别 0.25 倍增量。','',
          '|成本|对象|样本|第1次|第3次|第5次|第5次中位|第5次为正|剔除最佳组后第5次|',
          '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    annual=[]
    for c,label in COST.items():
        rows=[v for v in ledger[c]['crypto'] if v['path']]
        for title,sub in [('两币',rows),('ETH',[r for r in rows if r['asset']=='ETH']),('SOL',[r for r in rows if r['asset']=='SOL']),
                          ('首收亏损',[r for r in rows if r['path'][0]['net']<0]),('V7整仓',ledger[c]['weather'])]:
            assert all(len(r['path'])==5 for r in sub)
            ratios=[[p['net']/p['value'] for p in r['path']] for r in sub]
            u=[v[-1] for v in ratios]
            omit=None
            if title!='V7整仓':
                by=Counter()
                ids=[next(i for i,e in groups if i<=r['index']<e) for r in sub]
                for i,v in zip(ids,u):
                    by[i]+=v
                best=max(by,key=by.get)
                omit=mean(v for v,i in zip(u,ids) if i!=best)
            lines.append(f"|{label}|{title}|{len(sub)}|"+'|'.join(pct(mean(y[n] for y in ratios)) for n in (0,2,4))+f"|{pct(median(u))}|{sum(x>0 for x in u)}|{pct(omit)}|")
        for year in sorted(set(r['date'][:4] for r in rows))+['原生同期']:
            subset=[r for r in rows if (r['date'][:4]==year if year!='原生同期' else r['date']>='2026-07-29')]
            net=[r['path'][4]['net']/r['amount'] for r in subset]
            annual.append(f'|{label}|{year}|{len(net)}|{pct(mean(net))}|')
    lines+=['','首收亏损样本两档成本下均只有 18 次到第五次收盘已转正。均值回升不代表多数样本扭亏。最佳组按两币重叠持仓加 5 个收盘恢复期合并，按组内等权收益之和选取。V7 不沿用币种分组。','',
        '## 年度分布与成本','',
        '|成本|目标起点|有效首单|第5次均值|','|---|---|---:|---:|',*annual,'',
        '原生同期单列 2026-07-29 起的长窗子集，与年度有重叠。该区间无 V7 从 1 升至 1.25 的样本。','',
        '|成本|收盘序号|毛损益|交易费占比|资金费贡献|净损益|','|---|---:|---:|---:|---:|---:|']
    for c,label in COST.items():
        for n in (1,3,5):
            ps=[r['path'][n-1] for r in ledger[c]['crypto'] if r['path']]
            values=[mean(p[k]/p['value'] for p in ps) for k in ('gross','fees','funding','net')]
            assert abs(values[0]-values[1]+values[2]-values[3])<1e-10
            lines.append(f'|{label}|{n}|'+ '|'.join(map(pct,values))+'|')
    return lines


def trials(proto,res,ledger,short):
    dates=ledger['dates']
    lines=['# '+res['strategy_id']+'@0.1.0 · '+('限期对照' if short else '分批进场与走弱减仓'),'',
        '**两个中心方案均未通过，保留原版。** 以 '+BASE+' 为基准，10 万 USDT 独立起算。长窗 2021-10-06 至 2026-12-10，沿用原版加密模拟成交和 V7 冻结日收益。相同历史反复研究，不能认作独立前瞻。','',
        '## 规则与结果','',
        proto['data_visibility'],proto['execution'],'',
        '两组均只动 ETH、SOL。入场组暂缓 5%／10%／15%，减仓组最大调整 2.5%／5%／7.5%，每档一半。分母为从零转正至当时的最低正目标权重。相对强弱按同一起点的两币累计价格比比较。原版目标归零即注销，不改预算生成器。触发依据为目标与共同收盘，未用未来成交、未来持有天数或日内行情择时。','',
        '主、压成本分别为 10、30 基点。Calmar 使用共同收盘回撤。日历回撤含非共同日。星号标出事先冻结的中心。','',
        '|版本|成本|年化|共同回撤|日历回撤|Calmar|变更日|累计换手倍数|','|---|---|---:|---:|---:|---:|---:|---:|']
    for k in [BASE,*proto['variants']]:
        for c,label in COST.items():
            v=res['scores'][c][k]['normal']
            nav=ledger['paths'][c][k]['nav']
            assert abs(nav[-1]/nav[0]-1-v['total'])<1e-6
            lines.append(f"|{'★ ' if k in proto['centers'] else ''}{k}|{label}|{pct(v['cagr'])}|{pct(v['drawdown'])}|{pct(v['calendar_dd'])}|{v['calmar']:.5f}|{v['changed']}|{v['turnover']:.2f}|")
    lines+=['','## 对照与分段','',
        '以下均为 Calmar。等目标对照用每币恒定系数匹配全窗平均目标，不代表逐笔成交敞口已匹配。延迟列对双方都延后一轮。原生七合约 2026-07-29 至 2026-12-10 独立起算，仅 95 个收盘。','',
        '|版本|成本|延迟|等目标|原生|126 首／尾|252 首／尾|撤最佳组|','|---|---|---:|---:|---:|---|---|---:|']
    for k in [BASE,*proto['centers']]:
        for c,label in COST.items():
            v=res['scores'][c][k]
            row=f"|{k}|{label}|{v['delay']['calmar']:.5f}|"
            if k==BASE:
                lines.append(row+f"—|{v['native']['calmar']:.5f}|—|—|—|")
                continue
            q=res['details'][k][c]
            w=q['windows']
            wins=['、'.join(f"{w[n+h]['wins']}/{w[n+h]['count']}" for h in ('head','tail')) for n in ('126-','252-')]
            lines.append(row+f"{v['matched']['calmar']:.5f}|{v['native']['calmar']:.5f}|"+'|'.join(wins)+f"|{q['omit'][q['concentration']['best']]:.5f}|")
    lines+=['','## 事件集中度','',
        '按两币重叠持仓加五个共同收盘恢复期合并，共 19 组。按相对原版的净对数财富增量归因。正贡献份额与负贡献分列，未能证明各组危机独立。撤最佳组以该组目标还原为基线后重放。','',
        '|版本|成本|最佳组|最大份额|前三份额|有效正组|负贡献和|','|---|---|---|---:|---:|---:|---:|']
    for k,x in res['details'].items():
        for c,v in x.items():
            u=v['concentration']
            e=next(e for i,e in ledger['groups'] if dates[i]==u['best'])
            lines.append(f"|{k}|{COST[c]}|{u['best']} 至 {dates[e]}|{pct(u['top1'])}|{pct(u['top3'])}|{u['effective']:.2f}|{u['negative_sum']:.6f}|")
    lines+=['','## 验收','']
    for k,v in res['gates'].items():
        lines.append(f"- **{k}**　{v['status']}。126 与 252 窗口、贡献集中度和撤销最佳组均未通过。")
    q=res.get('cumulative',res)
    lines+=['',f"本轮计入{'累计 12' if short else '首批 6'} 个变体。八块 PBO 为 {pct(q['pbo']['8']['pbo'])}，六块为 {pct(q['pbo']['6']['pbo'])}，均高于 20% 门槛。更早的母版试验族不完整，PBO 和 DSR 仅作诊断。第 631 个收益起固定规则后段及 126 步分段仅作时序检查，严格滚动训练、独立前瞻及全部原始风险限制证据不足。未批准升级。",'',
        '结果文件保留全部邻档、两成本、收益和尾损、费用、资金费、上涨捕获、按日期分窗、双成本交叉撤销和各门槛。原生和混合路径不相加。']
    return lines


def main():
    from tools.data_center.storage import atomic_write
    data={n:check(n) for n in ('audit','pacing','bounded')}
    for name,(folder,p,r,l) in data.items():
        lines=audit(l,data['pacing'][3]['groups']) if name=='audit' else trials(p,r,l,name=='bounded')
        md='\n'.join(lines)+'\n'
        atomic_write(folder/'report.md',md.encode())
        html='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Z3 短线研究</title><style>body{max-width:1120px;margin:auto;padding:32px;color:#142e3c;font:16px/1.7 system-ui;background:#f5f8fb}h1{line-height:1.35}h2{margin-top:2em;color:#126759}table{display:block;overflow:auto;background:white;font-size:14px;white-space:nowrap;border-collapse:collapse;font-variant-numeric:tabular-nums}td,th{padding:8px 12px;text-align:right;border-bottom:1px solid #dae3ec}td:first-child{text-align:left}th{background:#123e50;color:white}tr:nth-child(even){background:#eaf2f6}</style>'''+markdown(md,extensions=['tables'])+'</html>'
        dest=HOME/'backtest_catalog'/(folder.name+'.html')
        atomic_write(dest,html.encode())
        record=dict(generator=sha(Path(__file__)),report=sha(dest),status='research_only',
                    files={n:sha(folder/n) for n in ('protocol.json','report.md','ledger.json','results.json')})
        atomic_write(dest.with_suffix('.binding.json'),json.dumps(record,indent=2).encode())


if __name__=='__main__':
    main()
