"""WX24 frozen result renderer."""
from .z8_wx24_confirm import *
from html import escape
from tools.data_center.storage import atomic_write,canonical
def run():
    seals={p.name:w.verified(p)for p in [P,Q,T]}
    m=w.data(Q,'metrics');a=w.data(T,'counter')
    for r in a:r.update(key='exclusive')
    labels=dict(J='J01',V='JV04',D='JD03',VD='JV04＋JD03',E='E',VE='JV04＋E',DE='JD03＋E',VDE='三项联合',VDElo='三项半档',VDEhi='三项增强',exclusive='错开防守')
    text="""# WX24　JV04、JD03 和 V7 利润保护的联合回测

保留正式 J01。增值观察优先 JV04，兼顾深回撤次数的观察为 JV04＋E。三项联合降低了部分深回撤频率，但终值和抗过拟合未达标。没有修改正式参数、仓位检阅、独立前瞻或委托权限。

## 口径和规则

2021-10-06 至 2026-12-10，1,300 个纽约共同收益期。2025-09-05 收盘前后 982／318 期。7.5 万 U 固定执行规模，原库存连续、净收益复合为指数。年化按实际天数，回撤深度和次数取日历净值，每次收复后重新计数。分段回撤在分界重新设高水位。Calmar 和滚动检验按共同收盘，口径与日历最大回撤不同。主压成本 10／30 基点，保留实际历史模拟的资金费、分档与加密分钟成交，V7 为日收益代理，第三仓为开盘代理。没有将小时行情作为买卖点。

V 为 JV04 上行100，联合改变核心配额、篮子内部和第三仓的风险输入。D 为 JD03，在对应篮子重算三个周期中至少两个出现顶部背离时的加密分步减仓，最多减15%，按趋势确认、低位修复或时间恢复。J01、JV04、JD03 双成本原始共同与日历净值均已逐日复现。

E 是本轮新定义的执行规则。用不受候选干预的 J01 影子新高日，沿用 WX23E 近21期利润模型和简化对照。第504期起每126期用已成熟结果更新。利润为正且预测下探加重时，减幅为两预测差除以两者之和，上限为当期 V7 许可目标的 15%。每日新增保护最多 2.5 个百分点，继续减需再次确认，确认变弱时可逐步恢复。最后确认起含当日维持五期，随后每天恢复最多5个百分点。下一共同收盘生效，不把减仓额度主动再分配。相邻版本同比减半或乘1.5。复算时补齐原诊断未评分的末端及跨界起点，不读取未来标签。原预测模型没有交易收益承诺。

## 全期结果

数值依次为主成本与压力成本。相对终值为累计差，所有结果来自已见历史。

|组合|年化|最大回撤|超过15%次数|相对J01终值|
|---|---:|---:|---:|---:|
"""
    for k in keys+['exclusive']:
        r=[next(q for q in m+a if q['phase']=='all'and q['cost']==c and q['key']==k and q['case']=='normal')for c in w.cost]
        text+='|'+labels[k]+'|'+'|'.join(' / '.join(q[b] if b=='n15'else format(float(q[b]),'.2%')for q in r)for b in ['cagr','dd','n15','relative'])+'|\n'
    text+="""
## 收益来源与代价

单独 JV04 终值领先 3.79%／2.74%。附加 E 后仍领先 3.37%／2.27%，超过15%的回撤比 JV04 各少一次。JV04＋E 无 HYPE 段终值落后 0.39%／1.57%，有 HYPE 段领先 3.77%／3.90%。分段是市场时期的差异，不等同于 HYPE 的因果影响。

三项联合无 HYPE 段终值落后 2.57%／3.64%，有 HYPE 段领先 0.71%／0.97%。相对 JV04＋JD03 加入 E 后，主压终值少 0.40%／0.46%。两种保护叠加 65／40 个共同期，期间相对净对数贡献合计 −1.31／−1.18 个百分点。主成本下对照下跌日少亏 12.65 个净对数百分点，上涨日少赚 13.06 个，负向抵消略多。按 J01 重大回撤固定日期，加入 E 在下跌段合计多保住约 8.9 个相对净对数百分点，但仅谷底后前三期就多损失约 2.4 个点，其他时期也要付出代价。不可把回撤段改善当全年收益。

2026-01-29 开始的日历回撤，JV04＋JD03 为 15.37%／15.61%，三项联合为 14.47%／14.69%。这是两档各少一次超过15%的原因。换到14%与16%，两者回撤次数一致。后验错开防守版在 JD03 生效时不再新增 E，按每日五点解除，仍保留次数改善，终值落后 J01 0.75%／1.76%。此项看过结果后才提出，未计入首轮选择族。

## 抗过拟合

按双成本较低共同 Calmar，十路径族八块 PBO 为88.57%，六块85%，超过20%门槛。DSR 的高值主要反映原组合本身的历史表现。三项联合 126 期首尾胜率主成本90%／60%，压力80%／60%，252 期四种口径均80%。前三阶段占正贡献 80.10%／74.60%，逐段撤销最大三段并连续重放后，相对 J01 终值为 −6.68%／−7.68%。JV04＋E 去前三段为 −0.27%／−1.79%。用原有13个阶段分组，各档按自身贡献排序并交叉重跑。年度剔除仅为收益差诊断。

三项联合与按平均总名义等比例缩放的 J01 相比，终值高 15.50%／12.61%，该对照仅缩放净收益，没有重建同风险成交。若延迟一个决策，三项相对同样延迟的 J01 落后 3.67%／3.20%，减半成交落后 1.28%／3.58%，换仓受阻时反而领先 7.64%／7.09%。邻近半档和增强也都落后 J01。扩窗按历史较低 Calmar 每126期选取后拼接，落后 J01 5.00%／5.31%。这是冻结路径拼接，不包含切换成本。所有结论均为历史模拟，未取得独立前瞻。没有候选满足全部晋级门槛。

## 版本

"""+'、'.join(list(trials.values())+['Z8.WX24-exclusive@1.0.0'])
    atomic_write(T/'report.md',text.encode())
    atomic_write(T/'state.json',canonical(dict(baseline=j,goal='三层联合及重复防守检验',seals=seals,completed=trials,decision='保留J01',negative='双成本撤销前三阶段后不成立，PBO失败',watch=['V','VE'],qualified=[],forward=0,orders=False,limits='已见短窗且V7成交代理',next='验证新增独立行情中VE的回撤频率与反弹损失，暂不调参。')))
    parts=text.split('|组合|')
    body=''.join(('<h2>'+escape(q.strip('# '))+'</h2>' if q.startswith('#') else '<p>'+escape(q)+'</p>') for q in (parts[0]+'\n\n## 收益来源'+parts[1].split('## 收益来源')[1]).split('\n\n'))
    template="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>WX24 · 联合回测</title><style>body{margin:auto;padding:3vw;max-width:1150px;background:#f5f5ef;color:#15363b;font:16px/1.7 system-ui;font-variant-numeric:tabular-nums}section{background:white;padding:16px;border-radius:12px;overflow:auto}select{font:inherit;margin:6px;padding:6px;border-radius:6px}th,td{white-space:nowrap;padding:7px 11px;text-align:right;border-bottom:1px solid #ddd}table{border-collapse:collapse;width:100%;font-size:14px}th,tr:first-child{background:#d6ebe5}td:first-child{text-align:left}svg{width:100%;min-width:630px}article{max-width:940px}b{color:#007267}</style>
<h1>WX24　联合回测</h1><p>2021-10-06 至 2026-12-10　·　固定执行规模 75,000 U　·　已见历史</p>
<select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="ph"><option value="all">全部</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select><select id="sc"><option value="normal">正常</option><option value="delay">延迟一期</option><option value="half">减半成交</option><option value="stuck">换仓受阻</option></select>
<section id="t"></section><p>E 为新高利润保护。相对终值按同场景 J01 比较。回撤按日历，Calmar 按共同收盘。</p><section><b>正常成交下三项联合相对 J01 的累计终值变化</b><div id="plot"></div></section><article>BODY</article>
<script>const D=DATA,$=n=>document.getElementById(n),p=x=>(x*100).toFixed(2)+'%';
function show(){const c=$('cost').value,f=$('ph').value,s=$('sc').value;
let a=D.rows.filter(x=>x.cost===c&&x.phase===f&&x.case===s);
$('t').innerHTML='<table><tr>'+['组合','年化','最大回撤','超过10%','超过15%','超过20%','相对终值','Calmar','夏普'].map(x=>'<th>'+x+'</th>').join('')+'</tr>'+a.map(x=>'<tr>'+[D.names[x.key],p(x.cagr),p(x.dd),x.n10,x.n15,x.n20,p(x.relative),(+x.calmar).toFixed(2),(+x.sharpe).toFixed(2)].map(y=>'<td>'+y+'</td>').join('')+'</tr>').join('')+'</table>';
let [l,h]=f==='all'?[0,1300]:f==='pre'?[0,982]:[982,1300],v=D.line[c].slice(l,h+1),y=v.map(z=>z/v[0]-1),m=Math.max(...y.map(Math.abs),.001);
$('plot').innerHTML='<svg viewBox="0 0 940 215"><path d="M85 100H910" stroke="#879795"/><polyline fill="none" stroke="#08796a" stroke-width="2" points="'+y.map((q,i)=>(85+825*i/(h-l))+','+(100-72*q/m)).join(' ')+'"/><text x="0" y="30">'+p(m)+'</text><text x="0" y="174">'+p(-m)+'</text><text x="85" y="204">'+D.days[l]+'</text><text x="805" y="204">'+D.days[h]+'</text></svg>'}
for(let n of ['cost','ph','sc'])$(n).onchange=show;show()</script></html>"""
    doc=template.replace('BODY',body).replace('DATA',json.dumps(dict(rows=m+a,names=labels,days=ds,line={c:(load(c,'VDE')['nav']/load(c,'J')['nav']).tolist()for c in w.cost}),ensure_ascii=False))
    folder=w.cat(T);atomic_write(folder/'WX24.html',doc.encode());atomic_write(folder/'WX24.binding.json',canonical(dict(seals=seals,html=w.digest(folder/'WX24.html'),report=w.digest(T/'report.md'),state=w.digest(T/'state.json'),code=w.digest(Path(__file__)))))
    print(folder)
if __name__=='__main__':run()
