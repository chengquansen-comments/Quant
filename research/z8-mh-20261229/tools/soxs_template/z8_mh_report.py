"""MH summary, interactive relative wealth comparison and version inventory."""
from .z8_mh_audit_r1 import *
from html import escape
def save(p,text):
    val=text.encode('utf-8')
    if p.exists():assert p.read_bytes()==val
    else:atomic_write(p,val)
def show(k):return {'R':'正式 R','B':'JLR96'}.get(k,allnames[k].split('@')[0].split('.')[-1] if '-' in k else 'MX'+k)
def make():
    seals={p.name:check(p)for p in [A,I,P,B,V,J,K,T]}
    assert seals[T.name]=='1d25a1212842a2a51362a0d566e6405962f6f49b5543735fe07ba2f178175e39'
    C.mkdir(exist_ok=True,parents=True)
    selected=selection()
    rows=rec(T/'metrics.csv')
    stats={(r['key'],r['phase'],r['cost']):r for r in rows}
    def pair(k,name,ph='post',fmt='.2%'):
        return '／'.join(format(float(stats[k,ph,c][name]),fmt)for c in COST)
    def lo(k,ph='post'):return f"{min(float(stats[k,ph,c]['calmar'])for c in COST):.3f}"
    title='HYPE 入篮后，回补速度和半导体风险能否同时改善？'
    md=['# '+title];html=[]
    def head(text):md.append('## '+text);html.append('<h2>'+escape(text)+'</h2>')
    def say(s):md.append(s);html.append('<p>'+escape(s)+'</p>')
    def group(cols,lines):
        md.append(prev.tablemd(cols,lines));html.append(prev.tablehtml(cols,lines))
    say('2025-09-05 至 2026-12-10，318 个共同收益期。三仓组合按固定 75,000 U 执行，指数逐期复合。主成本／压力成本，排名取较低的共同收盘 Calmar，日历最大回撤包含周末。全部为历史模拟。')
    head('01　后段提高，证据仍集中')
    say('优先观察 MH47-MX07。它把后段较低 Calmar 从 32.808 提高至 33.391，年化和日历最大回撤两档都改善。入篮前和全窗 Calmar 均保住。原 MX06 后段 33.427 仍略高。MX10 分支没有同时满足收益、回撤、全窗与双币段要求的方案。保留原正式策略。')
    chosen=['07-47','07','10-50','10-47','10','06','R','B','07-53','07-27']
    group(['版本','入篮后年化','入篮后日历回撤','入篮后低 Calmar','前段低 Calmar','全窗低 Calmar','后段相对 R 终值'],
          [[show(k),pair(k,'cagr'),pair(k,'dd'),lo(k),lo(k,'pre'),lo(k,'full'),pair(k,'vsR',fmt='+.2%')]for k in chosen])
    say('单看后段，MH27-MX07 的较低 Calmar 达到 34.538，但全窗降至 12.760。MH50-MX10 将后段较低 Calmar 从 32.246 提至 33.357，后段终值仍比 R 低 0.80%／1.25%。这两项保留为对照。')
    head('02　改动与来源')
    say('MX07 沿用 JMS103-relClip、SV44-live 与 RT03-14。MX10 的第三仓采用 RT02-105。此前 MX07 在 2026 年 8 月加密净现金比 R 少约 5,197 U，5 月深度回撤主要来自半导体。三币期 ETH、SOL、HYPE 的反转扣减分别只出现 1、3、4 个连续片段，不针对币名选参数。')
    say('MH47 在防守档保留各币自身原有上限。用需求最高的两份合格预算之和减去原聚合预算，只允许回补正差额的一半。额外额度每天最多增加该档名义上限的 1/16。每个币仍须经过原有趋势、暂停、反转及压力审批。两币或单币时没有这份稀释差额。')
    say('半导体只在最近 10 期上涨收益的均方根高于 252 期水平时启用附加保护。用 20 期和 3 期的净涨跌除以同期绝对波动之和衡量推进效率。长周期向上、短周期效率下降时分步收缩。与现有仓龄折扣取更严者，不重复减仓，回收额度当日不再投入。只用已完成收盘，分时仅辅助结算。')
    group(['单项及组合','后段终值相对母版','后段较低 Calmar','年换手倍数','平均总名义','最差 5% 平均损失','≥20% 天数'],
        [[show(k),pair(k,'relative',fmt='+.2%'),lo(k),pair(k,'turn',fmt='.2f'),pair(k,'gross'),pair(k,'tailLoss'),pair(k,'d20',fmt='.0f')] for k in ['07-05','07-39','07-47','10-50']])
    say('MH05 只恢复可用额度，MH39 只做半导体减速保护。MH47-MX07 相对 MX07 的固定规模加密、半导体和第三仓净现金变化为 +252、+881、−171 U，压力成本为 +21、+1,172、−314 U。主要改善来自半导体。第三仓、双核及费用持续记账，完整换手、同预留留现、资金费、成交和压力见 metrics.csv 与 execution.csv。')
    head('03　等敞口与反证')
    def gather(file):return [r for c in COST for r in rec(K/f'{file}-{c}.csv')]
    def pick(name,k,b,col='relative',fmt='+.2%',**filters):
        rows=gather(name)
        return '／'.join(format(float(next(r for r in rows if r['cost']==c and r['key']==k and r['ref']==b and all(r[f]==v for f,v in filters.items()))[col]),fmt)for c in COST)
    group(['观察项与对照','匹配平均名义后相对终值','延迟一日','加密减仓半量','旧仓阻塞','去布油','原生 94 期'],
        [[show(k)+' 对 '+show(b),pick('matched',k,b),*[pick('execution',k,b,case=s)for s in ['single','half','stuck','exOil','native']]]for k in selected for b in [k[:2],'R','B']])
    say('等敞口只下调原平均总名义较高的一方，重新审批与撮合。全部匹配误差低于账户 0.1 个百分点。MH47-MX07 对 MX07 等名义后 Calmar 仍高 0.518／0.647，终值仅 −0.35%／+0.39%。按仓分别线性配平时终值 −0.05%／−0.24%，仅作归因。94 期原生合约重叠从 2026-07-29 开始，使用模拟成交。')
    labels={'仅 5 月':'2026-04-30~2026-05-29','仅 8 月':'2026-07-31~2026-08-31','5 月和 8 月':'2026-04-30~2026-05-29_2026-07-31~2026-08-31','第二季度':'2026-03-31~2026-06-30'}
    group(['切回原申请并重放','MH47 对 MX07','MH47 对 R','MH50 对 MX10'],[[t,pick('withdraw','07-47','07',label=v),pick('withdraw','07-47','R',label=v),pick('withdraw','10-50','10',label=v)]for t,v in labels.items()])
    say('按收益结算月切回同母版，保留每日独立生成的上游信号和真实模拟库存，重算后续审批与成交。MH47-MX07 对 MX07 的正月度贡献中，最大月占 38.07%／38.46%，前三月占 81.32%／83.82%。仅切回 8 月，终值差缩至 +0.03%／−0.13%。合并到季度后只有 4 个正季度，证据不足。')
    head('04　抗过拟合和实际边界')
    def prob(scope,ph,b):
        r=next(r for r in rec(T/'pbo.csv')if r['scope']==scope and r['phase']==ph and r['dedup']=='1'and int(r['blocks'])==b)
        return r['trials'],format(float(r['pbo']),'.2%')
    group(['范围','去重路径','六块 PBO','八块 PBO'],[[t,prob(q,ph,8)[0],prob(q,ph,6)[1],prob(q,ph,8)[1]] for q,ph,t in [('current','full','本轮与 MX 全窗'),('current','post','本轮与 MX 后段'),('prior','full','合并同窗历史'),('prior','post','合并同窗历史后段')]])
    say('116 个变体来自两套母版和 58 个设计，后续轮次已见前轮结果。共 2 个通过历史收益风险筛查，均来自 MX07。MH47-MX07 的三个邻近配置均提升后段双成本 Calmar，均未满足全部筛查约束。相对母版全窗 126 期首尾仅赢 3/11、4/11 与 3/11、3/11，252 期两档首尾均 2/5。只有 318 期的窗口不足以做四个完整的 126 或 252 期验证。')
    say('合并历史去重八块 PBO 超过 20% 门槛。DSR 对绝对收益较高，不能证明微小的增量。按 504 期起训、每 126 期选择、隔离 1 期的滚动与扩展重放，MX07 家族选择器后段均落后母版。若将同一三币核提前至双币期，MH47 全窗较低 Calmar 仅 7.804。没有独立前瞻，不晋升。')
    say('主窗 2021-05-03 至 2026-12-10。前 109 期为历史代理，未还原所有挂单及永续资金费，按原 R10 库存差交接。后续 1,300 期沿用原上游份额、交易时钟、345 及统一账本。三币核仅在对应历史原许可段替换。2025-09-05 前的收益保留原双币机制，不能归功于后来的三币规则。成分等权利、独立状态。六种排列、单币、空篮、增删、迟入和截断测试保留。首次获准与实盘挂牌时间未重新核实，HYPE 首次目标及模拟持仓见 execution.csv。')
    say('原工程的两次双币反证导入错误、一次统计哈希导入错误留档，修订后复核。失败诊断不参与选优。全部比较为已看过的历史，未修改正式登记、检阅或委托。')
    head('05　研究版本')
    say('正式参照为 Z8.JLC60-R@0.1.0 与 Z8.JLR96@0.1.0。按各轮原协议冻结。表中附全部失败及邻域结果。')
    table=[]
    for k in allnames:
        rule=arms[k][1:]if k in arms else additions[k][1:]if k in additions else more[k][1:]if k in more else (allcross[k][1],allcross[k][-1])if k in allcross else ('对照',)
        table.append([allnames[k],str(rule),lo(k,'post'),lo(k,'pre'),lo(k,'full')])
    group(['版本','模块参数','入篮后','入篮前','全窗'],table)
    save(H/'report.md','\n\n'.join(md)+'\n')
    graph(html)
    writer.write_frozen(H/'state.json',dict(primary=selected,goal='提高HYPE后双成本Calmar，保住全窗和双币期',confirmed='短窗改善，缺独立证据',failures=['集中度','PBO','匹配敞口后收益','非重叠窗口','原生期','滚动选择'],next='冻结MH47，在新增独立回补和V7减速事件上核验，保持原母版并行比较。',qualified=False,forward=0,orders=False))
    writer.write_frozen(C/'MH.binding.json',dict(seals=seals,report=digest(H/'report.md'),html=digest(C/'MH.html'),script=digest(Path(__file__)),failed=digest(H/'07-challenge/failed_run.json'),history=[digest(H/f/'failed_run.json')for f in ['07-challenge-r1','04-audit']]))
    print(digest(C/'MH.binding.json'))

def graph(body):
    src=(prev.CAT/'MX.html').read_text(encoding='utf-8')
    top=src.split('<body>')[0].replace('三仓整合 · MX','HYPE 入篮后 · MH')
    selection=['07-47','10-50','10-47','07-53','07-27','07','10','06']
    labels={k:show(k) for k in selection+['R','B']}
    chart=src[src.index('<div class="card"><select id="k"'):src.index('<div id="number">')]
    chart=chart[:chart.index('<option>')] + ''.join('<option>'+k+'</option>'for k in selection)+chart[chart.index('</select>'):]
    chart=chart.replace('value="R">正式 R','value="07">MX07</option><option value="10">MX10</option><option value="06">MX06</option><option value="R">正式 R').replace('value="post"','value="post" selected')
    js=src[src.index('const el=n=>'):]
    data={c:{k:np.log(hist(c,k)['nav']).round(9).tolist()for k in labels} for c in COST}
    content=top+'<body><small>QUANT　／　MH · 已见历史</small><h1>HYPE 入篮后的组合表现</h1>'+chart+'<div id="number"></div><div id="graph"></div><small>共同收盘相对净值。零线以上表示领先。下方表格保留两档结果。</small></div>'
    content+=''.join(body)+'<script>const raw='+json.dumps(data)+',labels='+json.dumps(labels,ensure_ascii=False)+',dates='+json.dumps(dates)+',spans='+json.dumps(spans)+';'+js
    save(C/'MH.html',content)
if __name__=='__main__':make()
