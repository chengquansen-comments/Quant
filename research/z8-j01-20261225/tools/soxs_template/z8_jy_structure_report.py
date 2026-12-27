"""JY06-12. Structure first, across market phases and capital states."""
from .z8_jy_structure_audit import *
from .z8_wx38_report import render,sel
from tools.data_center.storage import atomic_write,canonical
import json
parts=[G,GS,GC,F,GA]
labels=dict(J01='正式三仓',JY06='纯双核',JY07='归还未承诺预留',JY08='按核心需求归还',JY09='按合成周期归还',JY10='按各自周期归还')
labels.update({'JY11-2-21':'转弱暂停新增','JY12-2-21':'转弱分步收回'})
text6="""# 三仓资金如何流转　JY06–12

保留 J01 的双核心与第三仓。第三仓的价值由两个问题决定。第一，双核心让出本金，组合能减少多少风险、损失多少趋势收益。第二，第三仓能否利用这笔本金赚回机会成本，并在核心恢复时及时归还。研究先比较架构，再判断局部状态是否有权改变仓位。

## 五行是三仓共享的职责

|职责|要看的经济行为|本轮判断|
|---|---|---|
|水　流动性|未承诺预留、旧仓占用、已确认回款|最容易归还的是没有对应订单或旧仓的预留，释放未必立刻被核心使用|
|木　恢复|修复期实际可新增需求、重新进入的速度和损益|提高名义敞口未带来稳定净增，必须同时检验恢复后的表现|
|火　增长|各仓能独立赚取的收益、扩张期有效参与|双核有主要趋势来源，第三仓的独立收益需覆盖资金占用|
|土　承载|预留与实占、波动、水下时间、回撤后的恢复|留出本金本身承担缓冲作用，单看第三仓盈利会高估其净贡献|
|金　约束|旧仓未退时的限制、回收节奏、尾部与退出风险|过快抽回会截断第三仓收益，过慢则阻塞核心，需按完整周期验证|

## 三本账

2021-10-06 至 2026-12-10，1,300 个纽约共同收益期，2025-09-05 收盘前后各 982 和 318 期。固定 75,000 U 执行规模，连续记录实际模拟库存、费用与资金，逐期复合为指数。主／压成本单边 10／30 基点，保留分档、资金费与调拨费。按共同日线决策，加密 UTC20 日线完成后，08 时原 345 报价。分钟只估成交。V7 为日收益与目标代理，第三仓为次开代理。未改生产或下单。

纯双核取消第三仓和预留，保留原双核规则与增强申请条件。现金账逐期复制真实模拟三仓的预留、倍率与调拨费，只把第三仓交易换成现金，属于归因对照。三仓账则按 J01 重跑。下表以同一期间的纯双核为参照，波动率用共同收益期标准差乘根号 252。

THREE

主成本三仓账的年化波动为 59.53%，低于纯双核 62.19%，略高于同预留现金 59.04%。第三仓净交易与预留后核心收益的同期相关系数约 0.003。未见持续负相关的证据。把纯双核净收益线性调到三仓实现波动后再比，三仓全期主压终值领先约 63.04%／55.97%。这只是历史归因，未按缩放后订单重放。若按平均名义对齐，则三仓名义较高，线性缩小 J01 后纯双核主成本终值反而高 42.73%。不同资产单位名义的风险差异很大。研究保留两个结论，不依其中一个判定晋级。

## 第三仓的收益和代价

CASH

固定执行规模下按期加总现金，V7 扣自身调拨费，第三仓剥离这项费用。表中前三个数是三仓相对纯双核各腿净现金增量，单位 U。末列为复合末值比减一。两种口径的权重不同，有 HYPE 段主成本净现金少约 2,484 U，复合终值略高 0.29%，仍有明显风险缓冲。分段同时包含行情差异，不能将前后区别归因于 HYPE。

## 周期与势能

按共同收盘当时可见的双核心等权对数价格及 21／63 均线分四阶段。短均线低于慢均线时，价格高于短均线为修复，否则收缩。短均线高于慢均线时，价格高于短均线为扩张，否则转弱。该市场时钟不代表 V7 每天的实际方向。下表为主成本累计净对数百分点，前两列收益之和等于组合净贡献。阶段期数不同，不可把总额当每期优势。

PHASE

以此周期观察，收缩期在前后段均为正，转弱期均为负。换成 5／21 周期，收缩期反而为 −1.76／−5.09 个对数点，42／126 为 +6.58／+2.87。四个阶段按 63 期非重叠块作方向检验，经 Holm 校正均未通过。若按两核心各自 63 期累计对数收益除以平方和根的符号区分势能，去掉开头未预热期后，加密负且行业正时贡献由 +19.58 变成 −10.16 个对数点，不能按单一相位决定资金去向。这里只使用势能方向，尚未证实强度的独立作用。

## 流动性是否能转为增长

RESULT

上表为全期主成本，相对终值均以 J01 为基准，次数为日历回撤到 15% 后回到前高再重新计数。JY07 归还未承诺预留，JY08 以各核心目标名义和资本份额取小后求和作为归还比例。JY09 再要求合成市场修复或扩张。JY10 改为每个核心独立判断后合计需求。仍按原核心份额使用，不把同一笔本金算两次。首期最多 2.5 个权益百分点，连续确认后每期最多调整 5 点，旧仓和承诺需求优先。

主成本 JY07 把未承诺的预留从平均权益的 3.21% 降到 0.18%，上涨捕获升至 101.00%，最差 5% 收益期平均损失从 6.95% 升到 6.99%。修复期平均少预留 1,224 U，两核心名义合计只增加 479 U。水增加、木有更多空间，并未确保火能产生额外净收益。出现的现金余额不能提前当作已成交的回款。

## 反证与决策

看到转弱期归因后，另行冻结 JY11 和 JY12。分别在四种阶段做第三仓额度限制。JY11 只允许额度至旧仓市值，JY12 按旧仓市值再扣首期 2.5、连续期 5 个权益百分点。离开该状态才按原阶梯恢复。首版因复用分期代码解析错误未跑出结果，保留失败记录。修订版不更改规则。

转弱时分步收回的主压终值领先 J01 3.26%／3.17%。主成本在转弱期多 4.87 个净对数百分点，离开后少 1.66 个。延迟一天后只多 0.89%／0.87%。主成本最大回撤从 22.31% 升到 22.63%，15% 次数由 11 增至 13。快、慢周期主成本终值分别落后 13.91%、16.50%。最大正贡献阶段占 55.68%，扣除其同步差额后落后 8.53%，该项为归因扣除。初始十条路径八块 PBO 为 18.57%，计入追加反证后 22 条为 35.71%，六块为 55%。保留所有失败方案。历史已见，没有新的独立前瞻。

继续按三仓整体审核。先看核心是否有明确且合规的新增需求，第三仓何时可以无损归还，再看两者在完整修复和扩张周期中的净贡献。下一项优先验证双核周期错位时，新增资金究竟被哪一个核心吸收，以及各自获得的回报能否覆盖第三仓与流动性缓冲的损失。当前不修改 J01。"""
HTML="""<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>J01 · 三仓五行</title><style>body{background:#eff2ec;color:#172f3b;font:16px/1.8 system-ui;max-width:1060px;margin:auto;padding:16px}article,header{padding:3%;border-radius:15px;background:white;margin:12px 0}header{color:white;background:#183445}h1{font-size:clamp(20px,4vw,35px)}h3,b{color:#007768}table{border-collapse:collapse;text-align:right;width:100%;font-size:14px;white-space:nowrap}td{border-bottom:1px solid #d3dedc;padding:8px}td:first-child{text-align:left}tr:first-child{background:#e7f4ee;font-weight:bold}section{overflow:auto}select{padding:9px;border-radius:6px;margin:3px}svg{width:100%}i{color:#bb632a;font-style:normal}small{color:#576567}</style>
<header>JY06 — JY12　·　五行 / 周期 / 势能<h1>双核心让出的本金，第三仓赚回来了吗？</h1>分开看交易贡献、放弃的核心收益和组合实际承受的风险。</header>
<article><select id=c><option value=main>主成本</option><option value=stress>压力成本</option></select><select id=p><option value=all>全历史</option><option value=pre>无 HYPE</option><option value=post>有 HYPE</option></select><select id=b><option value=J01>J01 配额</option><option value=JV04>JV04 配额</option></select><select id=h><option value=mix21>21 / 63</option><option value=mix5>5 / 21</option><option value=mix42>42 / 126</option></select>
<h3>净贡献随时间变化</h3><b>三仓相对双核</b>　<i>交易贡献</i>　深蓝为预留影响　<small>累计净对数百分点</small><div id=chart></div><section id=top></section>
<h3>四阶段的分工</h3><section id=stages></section><small>交易贡献与预留影响相加得到净贡献。上方周期选择只改变阶段归因。</small>
<h3>不同资金安排的组合结果</h3><section id=more></section><small>各段从段首算回撤，底层库存连续。转弱收回是事后反证。正文表格采用固定口径。</small></article><article>NOTE</article>
<script>const d=DATA,$=s=>document.getElementById(s),pct=x=>(100*x).toFixed(2)+'%',pt=x=>(100*x).toFixed(2),tbl=(s,r)=>$(s).innerHTML='<table>'+r.map(q=>'<tr>'+q.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table>';
function draw(){let c=$('c').value,b=$('b').value,p=$('p').value,h=$('h').value,ok=x=>x.base===b&&x.cost===c&&x.phase===p,[l,r]=d.span[p],data=d.lines[b+c].map(z=>z.slice(l,r+1).map(x=>x-z[l])),lo=Math.min(...data.flat()),hi=Math.max(...data.flat()),y=x=>20+(hi-x)*155/(hi-lo);
$('chart').innerHTML='<svg viewBox="0 0 920 214"><path stroke="#999" d="M76 '+y(0)+'H910"/>'+data.map((q,j)=>'<polyline fill="none" stroke-width="1.9" stroke="'+['#007768','#bb632a','#183445'][j]+'" points="'+q.map((x,i)=>[78+830*i/(r-l),y(x)].join(',')).join(' ')+'"/>').join('')+'<text x="5" y="20">'+pt(hi)+'</text><text x="5" y="175">'+pt(lo)+'</text><text x="78" y="205">'+d.ds[l]+'</text><text x="820" y="205">'+d.ds[r]+'</text></svg>';
tbl('top',[['结构','年化','年化波动','相对纯双核末值'],...d.risk.filter(ok).map(x=>[x.name,pct(x.cagr),pct(x.vol),pct(x.relative)])]);
tbl('stages',[['阶段','期数','交易贡献','预留影响','净贡献','平均预留'],...d.groups.filter(x=>ok(x)&&x.group===h).map(x=>[d.phase[+x.state],x.n,pt(x.trade),pt(x.allocation),pt(x.net),pct(x.reserve)])]);
tbl('more',[['结构','相对本底终值','最大回撤','15% 次数','上涨捕获','尾损'],...d.metrics.filter(ok).map(x=>[x.key==='J01'?b+' 三仓':d.names[x.key],pct(x.relative),pct(x.dd),x.n15,pct(x.capture),pct(x.es)])])}
for(let k of ['b','c','p','h'])$(k).onchange=draw;draw()</script></html>"""
def run():
    seals={f.name:verified(f)for f in parts}
    GR.mkdir(exist_ok=True);p=read_json(GA/'protocol.json')
    p.update(strategy_id='Z8.JY06-12-review',data_visibility=dict(source=seals.copy(),script=digest(Path(__file__))))
    p['parameters'].update(recheck='保存纯双核、同预留现金和三仓指数比较。采用总体标准差年化，等波动按纯双核净收益线性缩放，预先可见性仅适用于原始历史决策。')
    freeze(GR,p)
    met=[r for r in data(GA,'metrics')if r['case']=='normal'and r['key']in labels]
    dec=sel(data(GA,'decomposition'),key='J01')
    risk=[];lines={};ds=phases()['dates'].tolist()
    for c,base in product(cost,['J01','JV04']):
        vs=[read6(c,'JY06',base)['nav'],np.load(GC/f'{base}-J01-{c}.npz')['nav'],read6(c,'J01',base)['nav']]
        a,b,e=vs;lines[base+c]=[np.log(x).tolist()for x in [e/a,e/b,b/a]]
        for ph,l,h in spans:
            r=[np.diff(z[l:h+1])/z[l:h]for z in vs]
            for j,n in enumerate(['纯双核','同预留持现金','三仓']):
                z=vs[j];years=(date.fromisoformat(ds[h])-date.fromisoformat(ds[l])).days/365.25
                v=z[h]/z[l]
                risk.append(dict(base=base,cost=c,phase=ph,name=n,cagr=v**(1/years)-1,vol=r[j].std()*np.sqrt(252),relative=v/(a[h]/a[l])-1,matched=np.expm1(np.log(v)-np.log1p(r[0]*r[j].std()/r[0].std()).sum()),corr=np.corrcoef(r[1],r[2]-r[1])[0,1]))
    rowsave(GR,'risk.csv',risk)
    def table(h,rows):return '|'+h+'|\n|---|'+'---:|'*h.count('|')+'\n'+'\n'.join('|'+'|'.join(q)+'|'for q in rows)
    def pp(r,k):return format(float(r[k]),'.2%')
    def pair(rows,keys,**opts):return ['／'.join(pp(sel(rows,cost=c,base='J01',**opts)[0],k)for c in cost)for k in keys.split()]
    t=table('三本账|年化主／压|波动主／压|相对纯双核末值主／压',[[n]+pair(risk,'cagr vol relative',name=n,phase='all')for n in ['纯双核','同预留持现金','三仓']])
    period={'all':'全期','pre':'无 HYPE','post':'有 HYPE'}
    c0=table('主成本|加密|V7|第三仓|净增 U|相对纯双核终值',[[period[x['phase']]]+[format(float(x[k]),',.0f')for k in ['crypto','v7','third','cash']]+[pp(x,'relative')]for x in sel(dec,base='J01',cost='main',group='all')])
    phase=table('时期与双核阶段|期数|第三仓交易|预留影响|净贡献',[[period[x['phase']]+' · '+clock.stages[int(x['state'])],x['n']]+[format(float(x[k])*100,'.2f')for k in ['trade','allocation','net']]for x in sel(dec,cost='main',base='J01',group='mix21')if x['phase']!='all'])
    scores=table('结构|年化|最大回撤|15%次数|深回撤天数|相对 J01 终值',[[x['key']+' '+labels[x['key']],pp(x,'cagr'),pp(x,'dd'),x['n15'],x['time15'],pp(x,'relative')]for x in sel(met,cost='main',phase='all',base='J01')])
    msg=text6.replace('THREE',t).replace('CASH',c0).replace('PHASE',phase).replace('RESULT',scores)
    report=msg+'\n\n## 版本登记\n\n'+'　'.join(p['variants'].values())+'\n\n各 JY11、12 编号中阶段 0、1、2、3 分别代表修复、扩张、转弱、收缩，末位表示快线。V 表示替换为 JV04 资金配额。'
    finish(GR,dict(qualified=[],forward=0,orders=False));seals[GR.name]=verified(GR)
    state=dict(baseline=j1,goal='三仓整体架构，优先五行流转、周期、势能',verified='全窗第三仓抵消核心本金机会成本，预留缓冲风险。后段收益增量弱。',negative='加快回流并无稳定增益。转弱分步回收对周期和单阶段敏感。',limits='已见历史、两阶段行情不同、代理成交与线性配平。',next='检验双核周期错位下，谁吸收回流，是否足以覆盖第三仓放弃收益和风险缓冲。',qualified=[],forward=0,orders_enabled=False,evidence=seals,completed=list(seals))
    atomic_write(GR/'state.json',canonical(state));atomic_write(GR/'report.md',report.encode())
    doc=HTML.replace('NOTE',render(msg)).replace('DATA',json.dumps(dict(ds=ds,names=labels,metrics=met,risk=risk,groups=dec,span={ph:[l,h]for ph,l,h in spans},phase=clock.stages,lines=lines),ensure_ascii=False,allow_nan=False,separators=(',',':')))
    root=cat(GR);atomic_write(root/'JY06-12.html',doc.encode());atomic_write(root/'JY06-12.binding.json',canonical(dict(seals=seals,code=digest(Path(__file__)),report=digest(GR/'report.md'),state=digest(GR/'state.json'),html=digest(root/'JY06-12.html'))))
    print(root,len(doc))
if __name__=='__main__':run()
