"""Final interactive research report. All views use corrected stress tables."""
from .z8_jy_absorb_final_r1 import *
from .z8_wx38_report import render,sel
from tools.data_center.storage import atomic_write,canonical
import json
bundles=packs+[FINAL]
labels=dict(all='双核即时',cash='全留现金',crypto='仅加密',semi='仅 V7',stage='分步归还',wait='等待后分步',buffer='收缩时留现',phase='分仓看周期',energy='分仓看势能',fresh='仅当期新需求',persist='需求确认后延续',stageLo='首步 1.25 点',stageHi='首步 3.75 点',energyFast='势能 5 期',energySlow='势能 63 期')
periods=dict(all='完整历史',pre='无 HYPE',post='有 HYPE',postEarly='入篮后前 224 期',last='最后 94 期连续',native='原生 94 期',single='原生延迟一期')
note="""# JY23–27　第三仓归还的资金，哪一仓真正用出了收益

保留正式 J01。研究中仍以 JY16 的即时回流作常态对照，保留 JY16D 做执行延迟观察。本轮没有出现优于相应原版且满足稳健性要求的新方案。最重要的区别在于能吸收更多名义的仓位，未必能创造更多净收益。V7 是全历史回流收益的主要来源，暂时没有证据支持固定给 V7 更高份额。

## JY23　水的供给与本金边界

比较只改变第三仓未承诺预留的去向。用原规则允许退回的额度作上限，先扣旧仓、当日已承诺需求和原有缓冲。原有主动减仓、选品、杠杆上限、报价时钟与反向工具规则均保留。两核心最多使用各自应得的资金，多余部分留在现金，不把加密未用额度再次给 V7。只给一仓的含义是关闭另一仓的额外回流，该仓的基础头寸仍正常运作。

长窗为 2021-10-06 至 2026-12-10，1,300 个纽约共同收益期。以 2025-09-05 收盘划分无 HYPE 982 期与有 HYPE 318 期。固定 75,000 U 执行规模，持仓与资金连续，收益指数逐期复合。主／压力成本单边 10／30 基点。纽约共同收盘、当时已完成的 UTC20 日线决策，08 时原始首挂，分钟只估成交。长窗 V7 用净收益与目标代理，第三仓用次开代理。原生 94 期另行开账，保留原档预置按手数取整的核心、第三仓空仓和已观察排名，覆盖 2026-07-29 至 2026-12-10。它与长窗重叠，不是独立前瞻。

JY16 主成本即时回流路径上，原规则可释放金额平均每期约 1,256 U，账面分给加密约 596 U、V7 约 660 U。相对留现金的完整对照，实际平均预留少约 1,243 U，加密平均名义增加约 346 U、V7 增加约 196 U。各路径成交和后续可释放额度会改变，名义也不是本金，不能把这几个数互相加减当作可再使用余额。

## JY24　木的吸收能力

对每个底座和每档成本独立跑四条完整路径。先让加密使用、再让 V7 使用，与相反顺序各算一遍，取平均。加密的归因等于仅加密减全现金、双核减仅 V7 两种差额的均值。V7 同理。归因衡量允许该仓使用回流本金后整套组合的变化，包含后续库存、调拨费用和第三仓反馈。固定执行净现金差可加；复合增量先对净对数差作同样分解，最后再转为终值比。

ARMS

表中 U 为主成本。全窗 JY16 主成本回流多赚约 6,987 U，V7 占约 80%。无 HYPE 段两者接近，入篮后加密贡献转负，V7 仍为正；最后 94 期连续账本与独立原生开账两者都负。入篮前后同时有行情变化，不能归因为 HYPE 自身。

原生 94 期，JY16 允许加密吸收的主成本边际损益约 −186 U，允许 V7 吸收为 −380 U。延迟一期后分别为 −1,106 U 和 −684 U。正常时 V7 的损失更大，延迟后加密损失更大。两种压力下都不能凭全历史排名决定永久分配。

## JY25 至 JY27　检验放行方式

即时回流是各自底座的原版。分步版每次连续可退的首期最多放行权益 2.5 个百分点，随后每期 5 点；等待版先观察一个共同收盘。可释放额度下降时，已不获准的部分优先撤回。JY26 在双核合成指数按 21／63 均线进入收缩时不放行。JY27 分别按两核心自己的收缩状态限制，另测试用各仓过去 21 个已结算的 J01 影子收益中正收益之和除以绝对收益之和来分配可退份额。该势能量度只在本次研究使用，预热不足取一半。条件版本均采用分步上限。

看过初步结果后追加 JY24B。只承认工具同向目标增加且当前库存仍不足的交集，按核心分别汇总；另测得到一次确认后在当轮持续放行。两版均使用相同步幅，与普通分步版共同对照。未用未来成交确认当日操作。

RESULTS

上表为主成本，最大回撤按日历，15% 以收复前高结束一轮。相对正式版衡量是否值得继续研究，相对各自即时回流才衡量新增规则有没有价值。所有改动在正常全窗双成本下均未超过各自即时版。等待和分步在原生窗口也没有一致改善。

## 水、木、火、土、金如何相互制约

按双核 21／63 均线对信号当日分层，主成本 JY16 在修复阶段的加密与 V7 边际净对数贡献分别为 +1.86、+1.71 个百分点，转弱阶段 +1.15、+3.87，收缩阶段 −1.13、+0.40。单看收缩阶段容易得出全部留现的结论。实际将该状态设为留现后，后续头寸和恢复速度一起改变，全期终值反而少 1.58%／1.52%。阶段归因不等于可交易增量。

原生窗口把 JY16 两仓的额度全部留现，相对 J01 从 −0.87%／−0.77% 改至 −0.06%／+0.04%。在正常长窗却相对即时回流落后 7.98%／7.46%。木的参与、火的收益、土的缓冲与金的退出必须在同一完整周期评价。原生短窗的改善不能直接推翻已经观察到的长期成本。

## 稳健性与反证

MATCH

等敞口对照从开账起将对应即时版两核心目标与 V7 贡献按固定比例调整，重新回放资金与成交。用全窗平均总名义求系数，偏差均小于 0.10 个百分点。配平是事后归因，未匹配逐期杠杆和尾部风险。仅 V7 版本在两个底座、两种成本都高于对应等敞口路径，但最大回撤也都更深，且低于未缩放的即时版。其余简单比例诊断另存，不与重放混用。

在 13 个分段首端对齐的非重叠 94 期块中，先平均两个成本的对数差。JY16 允许 V7 使用份额有 9 块正增，加密有 8 块，V7 超过加密仅 8 块。JY16D 两仓各 8 块。六项方向检验经 Holm 校正均未通过。63 期循环块重采样 4,000 次，JY16 的 V7 边际增量描述性 95% 区间 +1.78% 至 +14.88%，加密 −2.21% 至 +5.65%，两仓差的区间 −1.34% 至 +14.95%。V7 的正贡献和它能否稳定胜过加密是两个问题。

从第 504 期起，每 126 期使用截至前一个收盘的历史重选，先前状态不重置。JY16 扩窗七次都保留双核即时，最近 252 期估计在主／压下相对即时少 1.67%／1.03%，按较低 Calmar 在六种方式中复选少 0.84%／0.72%。JY16D 的三种学习方法全窗也均未胜出。固定版本的未预热数据已隔离，学习方法属事后诊断，不能替代新行情。

31 条路径含 J01、两个底座及新增对照，八块 PBO 为 45.71%，六块为 55%，不满足 20% 要求。JY16 与 JY16D 的主成本前三正贡献仍占约 65%。原 JY16 研究族没有重置。去布油重排、单次延迟、加密半量和换仓阻塞、第三仓半量和阻塞分开报告。老仓未退的本金仍占用，压力峰值为模型代理，不能换算成强平概率。

## 核验及使用边界

首轮 JY16D 第三仓半量与阻塞错误使用正常成交路径，对应 20 条结果已废弃。修订版先逐日复核即时版 4 条父级路径，再重放对应 20 条。两次汇总字段问题保留失败记录。最终只读 verified-r1 的联合表。94 期不能估计多段 63 期离散度，该列留空。全部是历史研究，无真实委托，无独立前瞻。

后续优先观察新增非布油期间的完整归还事件，记录哪一个核心收到了多少本金、实际增加多少名义、压力是否累积，以及恢复结束时是否赚回第三仓放弃的收益。JX132 另作历史观察，本轮没有纳入，也未改变正式 J01。"""
HTML="""<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>JY23–27 · 资金回流</title><style>body{margin:auto;max-width:1050px;background:#f1f1eb;color:#153244;font:16px/1.75 system-ui;padding:16px}header,article{padding:3%;border-radius:15px;background:white;margin:14px 0}header{background:#163548;color:white}h1{font-size:clamp(21px,4vw,35px)}h3,b{color:#047768}select{padding:10px;border:1px solid #9ab3b0;border-radius:6px;margin:4px}i{color:#a44c26;font-style:normal}table{border-collapse:collapse;width:100%;white-space:nowrap;font-size:14px;text-align:right}tr:first-child{background:#e4efeb;font-weight:bold}td{border-bottom:1px solid #ddd;padding:7px}td:first-child{text-align:left}section{overflow:auto}svg{width:100%}small{color:#506268}</style>
<header>QUANT　/　JY23 — 27　·　只读回放<h1>第三仓释放本金后，谁创造了收益？</h1>四条配对路径区分资金的使用权、仓位变化和组合收益。</header><article>
<select id=k><option>JY16</option><option>JY16D</option></select><select id=c><option value=main>主成本</option><option value=stress>压力成本</option></select><select id=p>OPTIONS</select>
<h3>允许各仓使用资金的边际价值</h3><b>V7</b>　<i>加密</i>　深蓝为两者合计　<small>累计净对数百分点</small><div id=graph></div>
<section id=arms></section><h3>不同放行方式</h3><section id=metrics></section><small>相对即时列用所选底座原版作对照。留现只涉及额外回流。原生短窗无真实交易，独立初始账户。</small><h3>周期与回流</h3><section id=states></section><small>相位使用共同收盘 21／63 均线。归因按信号当时的相位分组，不能当作滚动交易收益。正文固定列出双成本结果。</small>
</article><article>NOTES</article><script>
const d=DATA,$=s=>document.getElementById(s),pct=x=>(x*100).toFixed(2)+'%',pt=x=>(x*100).toFixed(2),num=x=>(+x).toFixed(0),tbl=(s,a)=>$(s).innerHTML='<table>'+a.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</table>';
function render(){let k=$('k').value,c=$('c').value,p=$('p').value,ok=x=>x.key===k&&x.cost===c&&x.period===p,[l,h]=d.spans[p],group=['native','single'].includes(p)?p:'normal',a=d.graph[k+c+group].map(q=>q.slice(l,h+1).map(v=>v-q[l]));a.push(a[0].map((v,i)=>v+a[1][i]));let hi=Math.max(.001,...a.flat()),lo=Math.min(-.001,...a.flat()),y=v=>22+155*(hi-v)/(hi-lo),offset=group==='normal'?0:1206;
$('graph').innerHTML='<svg viewBox="0 0 930 213"><path stroke="#bbb" d="M74 '+y(0)+'H920"/>'+a.map((q,j)=>'<polyline fill="none" stroke-width="1.9" stroke="'+['#a44c26','#047768','#163548'][j]+'" points="'+q.map((v,i)=>[76+842*i/(h-l),y(v)].join(',')).join(' ')+'"/>').join('')+'<text x="6" y="22">'+pt(hi)+'</text><text x="6" y="176">'+pt(lo)+'</text><text x="76" y="205">'+d.ds[l+offset]+'</text><text x="821" y="205">'+d.ds[h+offset]+'</text></svg>';
let z=d.arms.find(ok);tbl('arms',[['项目','加密','V7','合计'],['净现金贡献 U',num(z.cCash),num(z.vCash),num(+z.cCash+ +z.vCash)],['净对数百分点',pt(z.cLog),pt(z.vLog),pt(+z.cLog+ +z.vLog)]]);
tbl('metrics',[['方式','相对 J01','相对即时','最大回撤','期均给加密 U','期均给 V7 U','上涨捕获'],...d.metrics.filter(ok).map(q=>[d.labels[q.mode],pct(q.relative),pct(q.parent),pct(q.dd),num(q.acceptedC),num(q.acceptedV),pct(q.capture)])]);
let stages=d.stages.filter(ok);if(stages.length)tbl('states',[['时期','期数','加密对数点','V7 对数点','净终值差'],...stages.map(q=>[d.names[+q.stage],q.n,pt(q.cLog),pt(q.vLog),pct(q.net)])]);else $('states').innerHTML='原生区间仅 94 期。选择最后 94 期连续账本可查看同一时期的相位归因。'}
for(let t of ['k','c','p'])$(t).onchange=render;render()</script></html>"""
def run():
    seals={f.name:verified(f)for f in bundles}
    E.mkdir(exist_ok=True);p=read_json(FINAL/'protocol.json');p.update(strategy_id='Z8.JY23-27-report',data_visibility=dict(source=seals.copy(),script=digest(Path(__file__))))
    freeze(E,p)
    ar=data(U,'arms');mt=sel(data(FINAL,'results'),case='normal');modes=modes23+extra23
    for q in data(FINAL,'native'):
        q['period']='native'if q['case']=='native'else 'single';mt.append(q)
    def table(h,v):return '|'+h+'|\n|---|'+'---:|'*h.count('|')+'\n'+'\n'.join('|'+'|'.join(x)+'|'for x in v)
    def pct(x):return format(float(x),'.2%')
    def pair(t,f,**q):return '／'.join(pct(sel(t,cost=c,**q)[0][f])for c in cost)
    v=[]
    for ph in periods:
        for k in parents:
            r=sel(ar,key=k,cost='main',period=ph)[0];a=float(r['cCash']);b=float(r['vCash'])
            v.append([periods[ph],k,*[format(x,',.0f')for x in [a,b,a+b]],pair(ar,'total',key=k,period=ph)])
    text=note.replace('ARMS',table('区间|版本|加密边际 U|V7 边际 U|组合净增 U|相对留现终值主／压',v))
    v=[]
    for s in modes:
        a,b=[sel(mt,mode=s,key=k,cost='main',period='all')[0]for k in parents]
        v.append([labels[s],pct(a['cagr']),pct(a['dd']),a['n15'],pct(a['relative']),pct(a['parent']),pct(b['parent'])])
    text=text.replace('RESULTS',table('放行方式|JY16 年化|最大回撤|15% 次数|对 J01 终值|对 JY16 即时|对 JY16D 即时',v))
    m=data(M,'paired');assert all(t['ok']=='1'for t in m)
    text=text.replace('MATCH',table('相对等平均名义终值|JY16 主／压|JY16D 主／压',[[labels[s]]+[pair(m,'relative',mode=s,period='all',key=k)for k in parents]for s in ['semi','stage','buffer','energy','fresh']]))
    graph={}
    for k,c,case in product(parents,cost,['normal','native','singleNative']):
        a=arms([ret(loadcase(k,c,s,case))for s in modes23[:4]])
        group='single'if case=='singleNative'else case
        graph[k+c+group]=np.vstack([np.zeros(2),a.cumsum(0)]).T.round(10).tolist()
        ref=sel(ar,key=k,cost=c,period='all'if case=='normal'else group)[0]
        assert abs(float(ref['total'])-np.expm1(a.sum()))<1e-9
    cols='key cost period mode relative parent dd multiple worst capture reserve water acceptedC acceptedV left cash vsJ vsParent'.split()
    view=[{t:q[t]for t in cols}for q in mt]
    rowsave(E,'summary.csv',view)
    finish(E,dict(qualified=[],orders=False,forward=0));seals[E.name]=verified(E)
    body=text+'\n\n## 版本登记\n\n正式版本 '+j1+'。JY16 与 JY16D 各自原版为即时对照。\n\n'+'　'.join(p['variants'].values())+'\n\n'
    for f in bundles:
        q=read_json(f/'protocol.json');body+=q['strategy_id']+'@'+q['strategy_version']+'　'+'、'.join(q['parameters'].get('versions',[]))+'\n\n'
    atomic_write(E/'report.md',body.encode())
    state=dict(baseline=j1,goal='验证回流本金的分仓边际回报和放行时机',completed=list(seals),evidence=seals,watch=parents,qualified=[],forward=0,orders_enabled=False,result='全窗主要来自V7，入篮后加密边际为负；分步与等待损失终值。',limits='仅历史，最后94期活跃连续段少。已废弃首轮JY16D第三仓执行压力并重算。',next='分开记录未来非布油回流段两核心的实际吸收、风险与净增。')
    atomic_write(E/'state.json',canonical(state))
    spans0={ph:[l,h]for ph,l,h in slices}|{'native':[0,94],'single':[0,94]}
    payload=dict(labels=labels,names=['修复','扩张','转弱','收缩'],ds=clock23()['dates'].tolist(),graph=graph,spans=spans0,arms=ar,metrics=view,stages=sel(data(U,'regimes'),clock='mix21'))
    html=HTML.replace('OPTIONS',''.join('<option value="'+k+'">'+v+'</option>'for k,v in periods.items())).replace('NOTES',render(text)).replace('DATA',json.dumps(payload,allow_nan=False,ensure_ascii=False,separators=(',',':')))
    target=cat(E);atomic_write(target/'JY23-27.html',html.encode());atomic_write(target/'JY23-27.binding.json',canonical(dict(seals=seals,script=digest(Path(__file__)),html=digest(target/'JY23-27.html'),report=digest(E/'report.md'),state=digest(E/'state.json'))))
    print(target,len(html))
if __name__=='__main__':run()
