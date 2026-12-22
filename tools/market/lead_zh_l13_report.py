"""Standalone historical comparison for L1.3."""
from .lead_zh_l13_verify import verify,sha,D,PAIR
from tools.data_center.storage import atomic_write
from markdown import markdown
from statistics import mean
import io,csv,json

def pct(v):
    return '—' if v is None else f'{v:+.3%}'


def export(file,items):
    out=io.StringIO()
    w=csv.DictWriter(out,fieldnames=list(items[0]))
    w.writeheader()
    w.writerows(items)
    atomic_write(D/file,out.getvalue().encode('utf-8-sig'))


def run():
    p,r,l,fixed=verify()
    pool=p['universe']
    s=r['results']
    main=p['center']
    labels=dict(fixed='固定 ZEC、HYPE',raw='涨幅排序',surprise='波动标准化',noZH='剔除 ZEC、HYPE',
                skill30='30 日历史',skill45='45 日历史',skill60='60 日历史')
    data={}
    records=[]
    for k in s:
        if k=='chase':
            selected=[v for v in l if v['method']=='raw']
        else:
            method,tier=k.split('-')
            selected=[v for v in l if v['method']==method and v.get('points',-1)>=int(tier)]
        data[k]=[]
        for t in selected:
            chase=k=='chase'
            tr=t['chase' if chase else 'trade']
            lag=t['late_chase' if chase else 'late']
            leaders='/'.join(t['leaders'])
            decision=t['signal'] if chase else t['confirmed']
            points=None if chase else t['points']
            records.append(dict(version='L1.3-'+k+'@0.1.0',signal=t['signal'],decision=decision,leaders=leaders,
                section=1+t['section'],votes=points,oi_at='' if chase else t['oi_at'],
                oi1='' if chase else t['oi'][0],oi2='' if chase else t['oi'][1],gross=tr['gross'],
                funding=tr['funding'],net10=tr['net10'],net30=tr['net30'],late10=lag['net10'],late30=lag['net30']))
            data[k].append([t['signal'],decision[-5:],leaders,1+t['section'],points,tr['net10'],tr['net30'],lag['net10'],lag['net30']])
    export('events.csv',records)
    audit=[]
    for k,u in sorted(fixed.items(),key=lambda it:-it[1]['net']['n']):
        q=u['net']
        audit.append(dict(pair=k,alerts=u['alerts'],confirmed=u['confirmed'],n=q['n'],days=q.get('days',0),win=q.get('win'),
            net10=q.get('mean'),net30=u['stress'].get('mean'),omit2=q.get('omit2'),remove_two_dates=u['remove_dates'].get('mean'),
            **{'window'+str(j+1):x.get('mean') for j,x in enumerate(u['sections'])}))
    export('pairs.csv',audit)
    export('switches.csv',[dict(signal=x['time'],raw_pair='/'.join(x['raw_pair']),new_pair='/'.join(x['new_pair']),
                              raw_net=x['raw'],dynamic_net=x['dynamic'],diff=x['difference']) for x in r['pairs']['4']['changes']])
    lines=['# L1.3 · 动态领涨币能否预测补涨','',
        '**动态选币没有改善补涨收益。** 主方案从 322 次预警中确认 188 次，51 次达到四票。主成本盈利 18 次，胜率 35.29%，平均每次 −0.177%，压力成本 −0.577%。三个 60 天窗口均亏损。保留研究，不启用交易。','',
        '历史影子研究 L1.3@0.1.0，预先指定 L1.3-skill45-4@0.1.0 为主方案。使用币安 USDT 永续的已完成价格、主动成交额和未平仓合约数量。北京时间 2026-04-26 至 06-24 预热，06-25 至 12-21 评价。12-22 尾段资料不齐，12-23 为原始假设案例，均不计入。前轮覆盖的 72 次突破确认已逐笔复现。','',
        '## 三个关键比较','',
        '|方法|入场观察|主成本胜率|盈亏比|主成本均值|压力均值|去最佳两笔|','|---|---:|---:|---:|---:|---:|---:|']
    for k in ['chase','fixed-3','fixed-4','raw-4','surprise-4','skill30-4','skill45-4','skill60-4','noZH-4']:
        u=s[k]
        q=u['net10']
        lines.append(f"|{k}|{q['n']}|{q['win']:.2%}|{q['payoff']:.2f}|{pct(q['mean'])}|{pct(u['net30']['mean'])}|{pct(q['omit2'])}|")
    lines+=['','每笔为三币等名义的 35 分钟独立事件。信号完成后等 1 分钟，按随后分钟开盘价测算，另等 5 分钟复核。主、压成本分别按开平每侧 10、30 基点扣除，同时计资金费。盈亏比为正收益均值除以负收益均值绝对值。没有挂单队列和滑点验证，不能视作实收或整仓复利。','',
        '## 选币和确认怎样分开','',
        '1. 候选池为 '+ '、'.join(pool)+'。BTC、ETH、SOL 作为跟随篮子。每 5 分钟观察。动态双币分别涨至少 0.5% 且都跑赢篮子，至少一个涨 1%。固定组指定 ZEC 为 1% 门槛，HYPE 为 0.5%。每种方法去重 90 分钟，每段末尾 90 分钟不新增预警。','',
        '2. raw 按涨幅选一对，surprise 按当次涨幅除以前 7 天 5 分钟波动率，noZH 排除原始两币。skill 使用过去 30／45／60 天已结束的全池脉冲。计算某币入围时跟随篮子的随后 35 分钟毛涨幅与同期全部脉冲均值的偏差和，除以该币样本数加 10。只用已经结束的标签，选合分最高的合格币对。这是条件关联，不能解释为资金因果。','',
        '3. chase 预警后直接观察跟随篮子。其余最多等 40 分钟，首次至少两个跟随币收盘突破原预警五分钟最高价、且至少一个领涨币守住原收盘时评分。0 为仅等确认，3／4 为至少三票／四票。各币对按同一套规则计分。','',
        '4. 五票依次为两币主动买额占比均达 55%、确认前一根五分钟的两币持仓量增幅均值为正、其余八币至少四个跑赢跟随篮子、两个领涨币均守价、预警前 15 分钟 BTC 分钟对数收益均方根低于更早 40 分钟。','',
        '## 真实改变了多少选择','',
        '45 日排名和涨幅排序的 322 次预警时点完全相同。两者在 157 次选择了不同的币对。未通过确认的事件按零收益计入配对。','',
        '|要求|改变净收益的次数|换币事件平均增量|按日聚类 95% 区间|','|---|---:|---:|---|']
    for k in ('0','3','4'):
        v=r['pairs'][k]
        u=v['stats']
        lines.append(f"|{k} 票|{v['affected']}|{pct(u['mean'])}|{pct(u['ci'][0])} 至 {pct(u['ci'][1])}|")
    lines+=['','四票下 157 次换币只有 14 次改变结果，平均增量的区间跨零。改变领涨币通常仍会在同一时点确认同一篮子，或两边都不入场。未观察到动态排名的独立增益。','',
        '## 分段检验','',
        '|版本 @0.1.0|06-25 至 08-23|08-24 至 10-22|10-23 至 12-21|等 5 分钟主成本|主成本 95% 区间|',
        '|---|---:|---:|---:|---:|---|']
    for k,u in s.items():
        q=u['net10']
        chunks='|'.join(str(c['net10']['n'])+' 笔 '+pct(c['net10'].get('mean')) for c in u['sections'])
        lines.append(f"|L1.3-{k}|{chunks}|{pct(u['late']['net10']['mean'])}|{pct(q['ci'][0])} 至 {pct(q['ci'][1])}|")
    lines+=['','重采样单位为预警日期，固定种子抽 10,000 次。180 天含此前已见数据。条件和样本之间有重叠，不能把不同版本的笔数合并。','',
        '## 持仓量与资金性质','',
        '|主方案触发时的两币持仓变化|笔数|主成本胜率|主成本均值|','|---|---:|---:|---:|']
    for k,title in [('both_up','都增加'),('both_down','都减少'),('mixed','方向不一致或持平')]:
        q=r['buckets'][k]['net10']
        lines.append(f"|{title}|{q['n']}|{q['win']:.2%}|{pct(q['mean'])}|")
    lines+=['','总持仓变化和主动买入不能单独识别新多、平空或资金来源。持仓量也参与评分，以上分组只能作组内描述。','',
        '## L1.3-pairs@0.1.0 事后对照','',
        '10 币组成 90 个有方向的币对。首币涨幅门槛 1%，次币 0.5%，沿用四票。32 组完全没有四票样本，只有下列 8 组至少有 10 笔。全部失败和零样本见 pairs.csv。','',
        '|币对|笔数|主成本胜率|主成本均值|压力成本均值|去最佳两笔|','|---|---:|---:|---:|---:|---:|']
    for v in audit:
        if v['n']>=10:
            lines.append(f"|{v['pair']}|{v['n']}|{v['win']:.2%}|{pct(v['net10'])}|{pct(v['net30'])}|{pct(v['omit2'])}|")
    lines+=['','ZEC、HYPE 四票组增加到 16 次，9 胜 7 负。三段分别为 3、1、12 次，前两段均为负。11 月 4 日与 11 月 21 日两笔分别约 +3.34%、+3.37%。去掉两笔后剩余 14 笔均值为 −0.133%。没有一个币对能同时在主成本剔除最佳两笔后和压力成本全样本中保持正均值。','',
        '## 边界','',
        '新方案和对照均未达到进入前瞻验证的门槛。只有研究信号，未创建交易、定时监控或改动 Z3。资金费使用历史结算记录，早期使用结算分钟开盘标记价，6 月 29 日从同源日档补齐。收盘标签按时间戳排序。原始指标没有逐条实际送达时间；OI 留出五分钟可见性缓冲。','',
        '[币安公开历史数据](https://data.binance.vision/?prefix=data/futures/um/) · [上一轮影子报告](../l1/report.md)']
    md='\n'.join(lines)+'\n'
    atomic_write(D/'report.md',md.encode())
    header="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>L1.3 领涨与补涨</title>
<style>body{max-width:1120px;margin:auto;padding:1.6rem;background:#f5f8fb;color:#183247;font:16px/1.65 system-ui}h2,h3,strong{color:#00655d}section{padding:1rem;background:white;border-radius:12px}table{display:block;overflow:auto;background:white;font-variant-numeric:tabular-nums;white-space:nowrap;border-collapse:collapse;font-size:14px}td,th{padding:8px 12px;border-bottom:1px solid #dee6ee;text-align:right}th{background:#173955;color:white;position:sticky;top:0}td:first-child{text-align:left}select{padding:6px 12px;margin:4px;border:1px solid #8095a5;border-radius:6px;background:white;font-size:15px}#trades{max-height:340px}.up{color:#00776e}.down{color:#ba4428}a{color:#126258}</style>"""
    panel="""<section><h2>逐次观察</h2><select id="rule" aria-label="规则"></select><select id="period" aria-label="时间"><option value="0">180 天</option><option value="1">06-25 至 08-23</option><option value="2">08-24 至 10-22</option><option value="3">10-23 至 12-21</option></select><select id="metric" aria-label="时钟和成本"><option value="5">1 分钟 · 主成本</option><option value="6">1 分钟 · 压力</option><option value="7">5 分钟 · 主成本</option><option value="8">5 分钟 · 压力</option></select><p id="summary"></p><table id="trades"><thead><tr><th>北京预警时间</th><th>决策时间</th><th>领涨币</th><th>评分</th><th>篮子净变动</th></tr></thead><tbody id="rows"></tbody></table></section>"""
    js="""<script>const db="""+json.dumps(data)+""";
const el=k=>document.getElementById(k),pct=x=>(x*100).toFixed(3)+'%';
for(const k in db)el('rule').add(new Option(k,k));el('rule').value='skill45-4';
function show(){
 let n=+el('period').value,ix=+el('metric').value;
 let rows=db[el('rule').value].filter(x=>!n||x[3]===n),gains=rows.map(r=>r[ix]),count=gains.length;
 el('summary').textContent=count?(count+' 次　平均净收益 '+pct(gains.reduce((a,b)=>a+b,0)/count)+'　胜率 '+pct(gains.filter(x=>x>0).length/count)):'没有样本';
 el('rows').innerHTML=rows.map(v=>'<tr>'+[v[0],v[1],v[2],v[4]??'—'].map(t=>'<td>'+t+'</td>').join('')+'<td class="'+(v[ix]>0?'up':'down')+'">'+pct(v[ix])+'</td></tr>').join('')}
document.querySelectorAll('select').forEach(e=>e.onchange=show);show()</script></html>"""
    body=markdown(md,extensions=['tables']).replace('<h2>选币和确认怎样分开',panel+'<h2>选币和确认怎样分开').replace('../l1/report.md','https://github.com/chengquansen-comments/Quant/blob/fb9c638713825dd7c93f3bfeb30fe76190470a83/data/local/lead_zh_20261223/l1/report.md')
    atomic_write(D/'viewer.html',(header+body+js).encode())
    items=['report.md','ledger.json','protocol.json','results.json','events.csv','switches.csv','pairs.csv','viewer.html']
    items+=['../l13_pairs/'+v for v in ['protocol.json','results.json','ledger.json']]
    atomic_write(D/'binding.json',json.dumps({k:sha(D/k) for k in items},indent=2).encode())


if __name__=='__main__':
    run()
