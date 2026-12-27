"""Offline research report for the five-role three-sleeve integration."""
from .z8_jy_integrated_check import *
from .z8_wx38_report import render
from tools.data_center.storage import atomic_write,canonical
selected=['J01','C','V','X57','X93','X109','X93+C+V','JY13','JY14','JY15','JY15R','JY16','JY16D']
titles=dict(J01='正式 J01',C='WXC15',V='SV12',X57='JX57',X93='JX93',X109='JX109')
titles['X93+C+V']='JX93 直接叠加'
roles=dict(wood='木 · 恢复报价',fire='火 · 盈利增强',earth='土 · 限制普通补仓',metal='金 · 防守退出',water='水 · 额外退预留')
cases0=dict(normal='正常执行',single='延迟一期，单次平移',delay='原延迟压力',half='加密卖出半量',stuck='加密换仓阻塞',thin='加密容量减半',half3='第三仓半量',block3='第三仓卖出阻塞',lagV='V7 市场状态滞后',drop1='撤回最大贡献段',drop3='撤回前三贡献段',core3='对第三仓单项撤前三段',BNO='布油当选时撤第三仓改动',catch3='撤三次重启报价',walk='滚动选择，796 期')
note="""# 三仓整合　JY13 至 JY16D

建议保留正式 J01。优先观察 JY16，保留 JY16D 检验执行延迟。最有用的结构调整是核心新增需求出现时先退还闲置预留，第三仓的盈利增强继续受原有约束。额外强制暂停这部分增强，在两个第三仓底座上都降低了收益。JY16 是查看拆解结果后保留的版本，尚未通过正式验收。

## 收益和风险

TABLE

双值均为主／压力成本。相对终值为候选与同一成本、同一时期 J01 的末值比减一。年化按时间跨度计算。最大回撤和达到 15% 的回撤次数按日历净值，每次恢复前高后重新计数。Calmar 按共同收盘。2021-10-06 至 2026-12-10 共 1,300 期。固定执行规模 75,000 U，持仓和在途连续，收益指数复合；实际模拟净现金另列，不能用指数放大真实可执行规模。

## 五行决定哪项操作先做

水负责释放未承诺本金。沿用 JX57 的加密逐币目标上调和库存不足交集，旧缺口要有已完成的同向增量确认。JX93 在此基础上增加盈利增强和五个有额度决策期的预留回收。JX109 还对本次加密新增提前回流，并给第三仓首次买入加上半倍 21 期对数日收益均方根的价格上限。转回资金仍归共同核心，加密与 V7 不对同一笔本金分别记账。

木使用 WXC15。原 ETH、SOL、HYPE 目标从零恢复后的第 1 至 5 个后续共同决策，仍空仓、比重启日上涨且原有买单时，首挂向该阶段的被动买价边界靠近剩余距离的 50%，按整跳处理。重启当天、开盘余量、原清仓逻辑不变。BTC 不应用此改动。

火使用 JX93 盈利增强。第三仓沿用 195，在持仓浮盈、连续两个日收盘高于 21 日均线、上一个已完成周和月均强、无过热和待满足的加密回收缺口时，允许保留上涨漂移并分步增持，受原步幅、1.5 倍当日核准预算及压力约束。无合格机会允许留现。

土与金使用 SV12。半导体行业方向已超过仓内权益 2.5 倍时限制普通补仓，保留防守后的首次恢复。两把行业尺度均弱、五日下行占优且原有部分天气保护时加强退出。V7 按原上游调资时刻和固定保护比例重建名义与收益，锁定 J01 资本份额，不将 JV04 的另一套上游份额混入。三仓按当天持仓和剩余额度重新核算。

## 结构试验

JY13 直接组合 WXC15、SV12、JX109。JY14 在已确认的加密需求出现时，暂停第三仓超出已有库存的额外增强。JY15 把 V7 的逐腿新增也纳入让位，退还多余被动预留。JY15R 在 JX93 底座上执行同样的协调。

JY16 和 JY16D 分别保留 JX93 和 JX109 原有增强。每个共同收盘，对 V7 的各有符号工具计算当期目标相对上次同向目标的正增量，再与相对同向实仓的不足取小，最后相加。换向只认新方向。若有新需求，退还金额不超过未承诺预留扣除 2.5 个权益百分点缓冲后的余额。与已有回流要求取较大者。旧仓仍占用；这条额外规则不强卖第三仓，也不下调合格盈利仓的原许可。退回额与实际增加的名义敞口分别记账。

ALLOC

本表只相对相同三项直接叠加的结果，单列协调净增。JY16 对应 JX93 直接叠加，JY16D 对应 JY13。联合增量不能全部归功于协调。已有三项各自的获利与它们之间的相互影响按对数收益分解，不能把多个单独年化相加。

## 逐项撤回

ROLES

按 JY15R 额外冲突约束仍开启时，完整方案相对撤去各职责的累计终值差。各项不可相加。水保留 JX57 核心回收，只撤额外退预留机制。土和金分别用 SV10 和 SV09 作对照。该表用于解释 JY16 的来源，不能当成 JY16 独立消融结果。

## HYPE 入篮前后

ERA

分界为 2025-09-05 共同收盘，无 HYPE 982 期，有 HYPE 318 期，状态连续。市场环境同时变化，不能把前后差异归因于 HYPE。势能用于核查双核需求、已确认净增和第三仓盈利趋势是否同时出现。附表按双核 21／63 均线所处阶段及各自 63 期方向分层，不引入额外择时授权。

## 调拨和机会成本

FLOW

固定执行净增，单位 U，相对正式 J01。V7 扣除实际调拨费，第三仓不重复扣费。锁定逐日预留、目标倍率和调拨费，将第三仓按现金重放以复核两核心损益。加密按已完成 UTC20 日线及纽约共同收盘原时钟，北京时间 08 时按 345 首挂，分钟只估成交。原单边主压费用 10／30 基点，保留资金费、分档和未成交余量。V7 长窗为目标和日净损益代理，第三仓次开为成交代理，报价边界不保证真实挂单被接受。

## 反证

STRESS

除原生短窗外，各列均相对同情景 J01。原延迟压力保留既有组合平移；单次平移去除重复延迟，均不等于所有 V7 成交推迟一天，V7 市场状态另测。撤最大和前三段按原 13 段中较低成本表现排序，段内关闭候选变更，重放连续账本。切换 V7 使用两套冻结目标，未重训内部状态。布油对照在原 J01 布油当选时撤第三仓相对 195 的干预，保留其他两仓。三次报价撤回取 WXC15 发生有效改价且双成本较低的当期净对数差最大的三日，日期为 2022-03-25、2024-02-27、2026-03-30。

原生窗口是 2026-07-29 至 2026-12-10 共 94 期，原始持仓与重启年龄清零，195 排名保留当日冻结历史。使用原生合约与第三仓可成交序列的数量、容量和资金费约束，JX109 价格上限逐次限制开仓报价。三条基线净值分别核回独立原生档案。这段与长窗重叠，不是冻结后前瞻。

AUDIT

## 证据边界

本轮已见历史含上游选择，统计无法涵盖此前全部搜索。研究使用单项和联合路径，未验证不同账户规模的实盘容量。已保留仓内收益与组合贡献单位核对失败、原生窗口月中排名重置、原生限价偏移变量重名以及同预留现金函数缺失的失败记录。修订后 6 组长窗对照双成本逐日复现。历史首选不等于晋级，没有独立前瞻。下一步冻结 JY16 和 JY16D，对新增非布油时期的回流、V7 真实吸收金额及重启后首挂实效作前瞻对照。"""
HTML="""<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>JY16 · 三仓资金优先顺序</title><style>body{background:#f2f3ee;color:#193242;font:16px/1.75 system-ui;margin:18px auto;max-width:1080px;padding:0 14px}header,article{background:white;padding:3%;border-radius:16px;margin:16px auto}header{background:#103447;color:white}h1{font-size:clamp(22px,4vw,34px)}h3,b{color:#057467}section{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px;white-space:nowrap;text-align:right}td{padding:7px;border-bottom:1px solid #e1e7e4}td:first-child{text-align:left}tr:first-child{background:#e6f1eb;font-weight:650}select{border-radius:6px;padding:9px;border:1px solid #92aaa4;margin:4px}i{color:#b45423;font-style:normal}svg{width:100%}small{color:#47616a}</style><header>JY13 — JY16D　/　研究观察　/　无委托<h1>三仓联合与资金归还</h1>比较单仓贡献、直接组合，以及仅退还闲置预留的效果。</header><article>
<select id=k><option>JY16</option><option>JY16D</option></select><select id=p><option value=all>全历史</option><option value=pre>无 HYPE</option><option value=post>有 HYPE</option></select><select id=c><option value=main>主成本</option><option value=stress>压力成本</option></select>
<h3>相对正式 J01 的累计终值差</h3><b>协调后</b>　<i>直接叠加</i>　深蓝为仅加入第三仓候选<div id=chart></div><section id=compare></section>
<h3>与各对照相比，资金去了哪里？</h3><section id=flow></section><small>预留变化是期均 U，三仓净损益是逐期累计 U。负预留变化表示资金释放。</small>
<h3>相对同一直接组合的末值差</h3><section id=alloc></section>
<h3>稳健性检查</h3><section id=test></section><small>延迟等执行场景分别对同情景基准。滚动选择从第 504 期起，入篮前部分相应缩短。原生短窗单独列在下方报告。</small><details><summary>显示所有正常方案</summary><section id=all></section></details></article><article>NOTES</article><script>
const d=DATA,$=s=>document.getElementById(s),pct=x=>(100*x).toFixed(2)+'%',tbl=(s,r)=>$(s).innerHTML='<table>'+r.map(q=>'<tr>'+q.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table>';
function draw(){let c=$('c').value,p=$('p').value,k=$('k').value,[l,h]=d.span[p],[t,z,m]=k==='JY16'?['X93','X93+C+V','JY15R']:['X109','JY13','JY15'],ok=x=>x.phase===p&&x.cost===c,sub=x=>ok(x)&&x.key===k,v=[k,z,t].map(n=>{let a=d.nav[c+n];return a.slice(l,h+1).map(x=>x/a[l]-1)}),lo=Math.min(...v.flat()),hi=Math.max(...v.flat()),y=x=>23+150*(hi-x)/(hi-lo);
$('chart').innerHTML='<svg viewBox="0 0 920 210"><path stroke="#9caaab" d="M80 '+y(0)+'H910"/>'+v.map((q,j)=>'<polyline fill="none" stroke-width="1.6" stroke="'+['#057467','#b45423','#213c53'][j]+'" points="'+q.map((x,i)=>[80+827*i/(h-l),y(x)].join(',')).join(' ')+'"/>').join('')+'<text x="0" y="24">'+pct(hi)+'</text><text x="0" y="174">'+pct(lo)+'</text><text x="80" y="204">'+d.ds[l]+'</text><text x="804" y="204">'+d.ds[h]+'</text></svg>';
let head=['方案','年化','末值差','最大回撤','15% 次数','20% 次数','最差一期','上涨捕获','Calmar'],row=x=>[d.names[x.key]||x.key,pct(x.cagr),pct(x.relative),pct(x.dd),x.n15,x.n20,pct(x.worst),pct(x.capture),(+x.calmar).toFixed(2)],met=d.metrics.filter(ok);
tbl('compare',[head,...['J01',t,z,m,k].map(n=>row(met.find(x=>x.key===n)))]);tbl('all',[head,...met.map(row)]);
tbl('flow',[['对照','相对终值','平均预留变化','加密','V7','第三仓','合计'],...d.flows.filter(sub).map(x=>[d.names[x.ref]||x.ref,pct(x.relative),...['reserve','C','V','T','cash'].map(n=>Math.round(x[n]))])]);
tbl('alloc',[['方式','末值差','期均少预留 U','净现金差 U'],...d.coord.filter(x=>ok(x)&&x.key===m).map(x=>[({raw:'直接组合',cool:'仅暂停额外增持',cash:'仅退还闲置预留',joint:'两者同时'})[x.mode],pct(x.relative),Math.round(x.reserve),Math.round(x.cash)])]);
tbl('test',[['场景','相对 J01','相对 '+d.names[t],'相对该单项 Calmar 差'],...d.test.filter(x=>sub(x)&&d.cases[x.case]).map(x=>[d.cases[x.case],pct(x.vsJ),pct(x.vsThird),(+x.diff).toFixed(3)])])}
for(let s of ['c','k','p'])$(s).onchange=draw;draw()</script></html>"""
def run():
    packs=allruns+[R16]
    seals={f.name:verified(f)for f in packs}
    H16.mkdir(exist_ok=True);p=read_json(R16/'protocol.json')
    p.update(strategy_id='Z8.JY13-16-review',data_visibility=dict(parent=seals.copy(),script=digest(Path(__file__))))
    freeze(H16,p)
    mt=sel(data(A,'metrics')+data(R16,'metrics'),case='normal')
    flows=data(R16,'attribution');test=data(R16,'comparisons')
    coord=data(D,'metrics');nat=data(L,'metrics')+data(R16,'native');remove=data(A,'roles')
    def table(header,rows):return '|'+header+'|\n|---|'+'---:|'*header.count('|')+'\n'+'\n'.join('|'+'|'.join(v)+'|'for v in rows)
    def pair(src,cols,**kw):
        both=[sel(src,cost=c,**kw)[0]for c in cost]
        return ['／'.join(x[n]if n in ['n15','n20']else format(float(x[n]),',.0f'if n in ['C','V','T','cash','reserve']else '.2%')for x in both)for n in cols.split()]
    text=note.replace('TABLE',table('版本|年化|最大回撤|15% 次数|20% 次数|相对 J01 终值',[[titles.get(k,k)]+pair(mt,'cagr dd n15 n20 relative',key=k,phase='all')for k in selected]))
    text=text.replace('ERA',table('版本|无 HYPE 相对 J01|有 HYPE 相对 J01|有 HYPE 最大回撤',[[titles.get(k,k)]+pair(mt,'relative',key=k,phase='pre')+pair(mt,'relative dd',key=k,phase='post')for k in selected]))
    text=text.replace('ALLOC',table('底座|只退未承诺预留|只停额外增持|两者同时',[[t]+[pair(coord,'relative',mode=n,key=k,phase='all')[0]for n in ['cash','cool','joint']]for k,t in [('JY15R','JX93'),('JY15','JX109')]]))
    text=text.replace('ROLES',table('关闭一项后测得该项增量|全窗|无 HYPE|有 HYPE',[[role]+[pair(remove,'relative',role=k,phase=ph)[0]for ph,l,h in spans]for k,role in roles.items()]))
    text=text.replace('FLOW',table('版本|加密|V7|第三仓|合计|期均预留变化',[[k]+pair(flows,'C V T cash reserve',key=k,phase='all',ref='J01')for k in candidates]))
    text=text.replace('STRESS',table('相对 J01 的终值差|JY16|JY16D',[[s]+[pair(test,'vsJ',key=k,phase='all',case=n)[0]for k in candidates]for n,s in cases0.items()if n!='core3']+[['原生合约 94 期']+[pair(nat,'relative',key=k)[0]for k in candidates]]))
    text=text.replace('AUDIT',extra)
    rowsave(H16,'comparison.csv',mt);rowsave(H16,'native.csv',nat)
    finish(H16,dict(forward=0,orders=False,qualified=[]));seals[H16.name]=verified(H16)
    doc=text+'\n\n## 冻结版本与复算\n\n'+'　'.join(k+' = '+v for k,v in p['variants'].items())+'\n\n'
    for s in packs:
        q=read_json(s/'protocol.json')
        doc+=q['strategy_id']+'@'+q['strategy_version']+'　'+'、'.join(str(v)for v in q['parameters'].get('variants',{}).values())+'\n\n'
    state=dict(baseline=j1,goal='五行职责协调三仓风险与本金，以最强独立候选及正式组合为对照。',completed=list(seals),evidence=seals,orders_enabled=False,forward=0,qualified=[],watch=['JY16','JY16D'],result='常态看JY16，延迟看JY16D。只退预留好于同时禁火。',negative='原生短窗落后，压力回撤增加，贡献集中，族PBO超限。',limits='SV12锁原份额与调资，历史代理和后验简化。',next='验证独立非布油阶段与实盘成交约束下的回流。')
    atomic_write(H16/'report.md',doc.encode());atomic_write(H16/'state.json',canonical(state));atomic_write(H16/'candidates.json',canonical(dict(versions={k:p['variants'][k]for k in candidates},read_only=True,structural_rule='V7同向库存缺口与许可正增量逐腿取小后相加，额外退被动预留，保留2.5点缓冲和盈利增强。',modules={k:[versions['C'],versions['V'],versions[thirdref(k)]]for k in candidates},orders_enabled=False)))
    ds=np.load(study/'clock.npz')['dates'].tolist();lines={}
    for c in cost:
        b=readp(c,'J01')['nav']
        for k in ['JY16','JY16D','JY13','X93+C+V','X93','X109']:lines[c+k]=(real(c,k)['nav']/b).round(10).tolist()
    payload=dict(metrics=mt,names=titles,flows=flows,coord=coord,test=test,cases=cases0,span={ph:[l,h]for ph,l,h in spans},ds=ds,nav=lines)
    html=HTML.replace('NOTES',render(text)).replace('DATA',json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    out=cat(H16);atomic_write(out/'JY13-16.html',html.encode())
    atomic_write(out/'JY13-16.binding.json',canonical(dict(seals=seals,script=digest(Path(__file__)),html=digest(out/'JY13-16.html'),report=digest(H16/'report.md'),state=digest(H16/'state.json'),candidates=digest(H16/'candidates.json'))))
    print(out,len(html))
extra="""## 抗过拟合判断

JY16 主压年化分别比正式版增加 24.30 和 21.09 个百分点。压力成本最大回撤从 23.27% 增至 23.32%，未过不恶化要求。JY16 的平均总名义主压 77.58%／77.64%，J01 为 77.36%／77.44%。按事后平均名义同比缩小两核心再重跑，误差小于 0.10 个百分点，JY16 仍多 33.81%／29.56%，JY16D 多 31.64%／27.29%。不能把预知均值的对照用作交易信号。

相对 J01，JY16 两成本 126 期首尾均赢 9/10，252 期首端 4/5、末端 5/5。各历年可见部分均为正。每 126 期基于此前已成熟历史，在联合和相应第三仓单项之间选择双成本较低 Calmar 较高者，从第 504 期连续回放。相对各自单项，JY16 多 8.09%／7.66%，JY16D 多 6.37%／5.95%。JY16 的四个邻域、JY16D 的六个邻域均提高双成本相对对应单项的收益和 Calmar，重启窗口 3 与 10 期的结果与原路径相同，不是独立验证。

JY16 最大正贡献阶段占 30.73%／32.36%，前三占 65.10%／66.40%，超过 30%／60% 的上限。对 JX93 单独排序，撤回三段核心与协调变化，保留第三仓的情况下仅领先 1.98%／1.80%，压力 Calmar 已落后。JY16 在没有布油额外干预时也落后未撤回的 JX93，不能把这个非对称比较解释为标的本身的独立因果贡献。按两成本日交互平均、前后段独立进行 4,000 次 63 期循环块重采样，JY16 只退预留相对直接组合的 95% 区间为 −0.15% 至 +3.58%，JY16D 为 −0.39% 至 +2.46%。

19 条首轮主路径八块 PBO 10%，六块 30%。计入拆除项、邻域和两个追加版的 62 条路径后，八块 64.29%、六块 60%；压缩至双成本日收益不同的 48 条后仍为 54.29% 和 60%。自相关修正 DSR 很高，但不能证明与强单项相比的增量。JY16 主压新仓先成压力峰值仍为 96.98%／94.80%，属于压力代理，不是强平概率。"""
if __name__=='__main__':run()
