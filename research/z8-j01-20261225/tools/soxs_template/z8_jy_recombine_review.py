"""JY28–33 frozen evidence, review and offline comparisons."""
from .z8_jy_recombine_extra import *
from .z8_wx38_report import render
from tools.data_center.storage import atomic_write,canonical
import json
E=loc28("review")
packs=[*bundles28,A33,F33,U33]
display=['J01','JY16','JY16D','CW','S31','X138','JY28','JY29','JY29S','JY30','JY31','JY31D','JY32','JY32D','JY33','JY33L','JY33H']
labels={'J01':'正式 J01','S31':'SV31 三分账','X138':'JX138 仅限新增','CW':'CW08R 仓龄','sizeOnly':'J01 仅放大','ageOnly':'J01 仅仓龄','size16':'JY16 仅放大'}
memo="""# 三仓候选整合与五行复核

正式 J01 保持不变。若按生存优先安排研究，先验证 JY33L 的旧新仓重叠风险，JY31D 作为收益对照，JY32 作为不放大的防守对照。三者均没有通过全部验收。此前 JY16 和 JY16D 仍是对应的对照组。

## 一　先审查风险

RISK

数字依次为主／压力成本。收盘缺口按当期实际模拟合约名义、资金、分档保证金与第三仓实占测算。每个核心工具向不利方向施加既有极端冲击向量的 1.3 倍，第三仓损失 45% 并对剩余名义计 15% 保证金及额外成本，压力达到权益 100% 记一天。两种成本共用日期，不是独立事件。旧新重叠列是更保守的上界，对核心反向仓位合并绝对量，第三仓旧仓和目标相加，即使同向也可能重复计算。未获批的目标也会计入该上界。它只用于检查脆弱性，不能换算成实际强平次数或概率。

JY31D 相对 J01，主成本在极端收盘情景新增 7 个日期，也消除 2 个，压力成本新增 6 个、消除 1 个。所有新增日期的决策时加密压力加权仓龄均低于 10 期。2024-03-01 发出目标，下一共同收盘 2024-03-04 的主成本压力由 67.90% 升到 107.46%，加密仓龄约 3.31 期。仓龄只能约束存续时间较长的仓位，不能单独控制新仓风险。

JY33 是看到该缺口后追加的反证。以 JY31D 为基础，在每次加密数量审批时，旧仓继续占用，预留 V7 旧新重叠与第三仓需求。用 85% 限制通过原规则的新增量，仍按原价、原时刻执行，原退出不受阻。80% 和 90% 为敏感性对照。JY33L 在正常、单移、加密卖量减半、换仓阻塞、第三仓半量和移除布油六种情景的两成本下，极端收盘缺口为零。正常情景审批后仍有 1／2 个日期测得压力达到 100%，既有仓位无需发生新交易即可超线。最不利重叠上界也有 22／21 天达到 100%。不得宣称安全或自动晋级。

## 二　候选结构

固定执行规模 75,000 U，2021-10-06 到 2026-12-10 共 1,300 个纽约共同收益期。主压单边 10／30 基点，含实际模拟交易、分档和资金费。以实际日期年化，日历净值算回撤与恢复前高的事件次数，Calmar 与尾损按共同收盘。日线决定买卖，加密使用已结束 UTC20 信号、北京时间 08 时挂单和已有余量规则。分钟只估成交。长期收益指数逐期复合，现金单独按固定规模加总。V7 长窗使用冻结保护时钟下的日收益与有符号目标，第三仓使用次开代理，资金预留、加密成交、回收、库存和调拨费用按路径重算。

JY16 是 WXC15、SV12、JX93 与 V7 增量归还规则，JY16D 改用 JX109。JY28 用 SV31 三分账替代 SV12，两条独立的短模块各 30%，SMH 同源方向模块合计 40%。与 SV28 同一经济路径，只统计一次。JY29 在 JY16D 上加入 JX138 五期增强接替和相对原 JX109 新增审批限制，JY29S 同时用 SV31。85% 只限新增与 90% 反证各自独立。JX132 只做原始增强对照，未把无保护版本列为推荐。

CW08R 先将两核心基础请求同比乘 1.075。按实际模拟持仓更新成本和剩余数量的压力加权仓龄。满 10 个共同期时仅对与当期目标重合的存量每次减 12.5%，最多 25%，解除后逐级恢复。JY30 在 CW08R 上引入 SV12、JX93 和 V7 归还，保留原加密报价。JY31 另启 WXC15，JY31D 用 JX109。JY32 与 JY32D 去掉 1.075 倍放大。仓龄和 JX138 接替各自重算，不同时放大同一风险额度。JY33 系列另按绝对压力约束加密新增，不等同于 JX138。

TABLE

对照中单纯同比放大可能取得更高终值，需同时检查下行风险。JY16 只放大到 1.075 倍的主压年化为 381.78%／339.69%，最大回撤为 24.15%／25.72%，主成本 15% 回撤增至 14 次，极端收盘缺口 25／20 天。不能把这部分杠杆收益当成仓龄规则的独立增益。相对同倍数、同模块无仓龄版本，JY31D 终值少 18.67%／21.75%，但最大回撤从 24.51%／26.13% 降至 22.42%／24.06%。

## 三　五行评价

ROLES

主成本相对 J01。水是配平同类减仓请求后到下一共同收盘的兑现率差。木与火是修复、扩张期的累计净对数百分点。土是日历水下回撤均方根的改善，金是最差 5% 收益期平均损失的改善，水土金单位均为基点。正值为该指标改善，不汇总为一个分数。为与前版一致，水按同日同类任务较小名义加权，不是逐笔实单。

水。JY31D 平均每期少预留约 2,533／2,496 U。主成本的减仓及时率却从配平后的 90.89% 到 90.82%，现金回流和成交改善应分开判断。相对 JY16D 的额外现金收益 16,478 U 中，加密多 10,386 U、V7 多 7,242 U、第三仓少 1,150 U。三仓都使用同一笔本金，调拨费归 V7，另以原预留、原交易数量保持不动、第三仓改持现金的逐期恒等式核对交易贡献。

木。JY31D 在修复期多 13.80 个净对数点。单独识别报价贡献要看 JY31 对 JY30，两者保持同一 X93 结构，开启 WXC15 使累计终值提高 8.37%／6.95%。样本来自既有重启和空仓未成交情形，不外推至所有买单。

火。JY31D 在扩张期多 28.51 个净对数点，在转弱期少 3.94 个。按 63 期市场势能方向分层，行业为正而加密不正时累计多 22.09 个对数点，反过来少约 1.01 个。期数不同，不能以此推导未来优先权。JY31D 与两个独立版本相对收益相乘的差为 −6.07%／−3.05%，存在收益重叠。

土。JY31D 主成本 15% 深回撤次数由 11 降至 9，深回撤天数由 147 降至 132，最深一次却加深，压力成本的 20% 次数由 3 增至 4。JY32 只做仓龄不放大，主压深回撤天数降至 85／102，但固定执行净现金落后 J01 约 5,816／7,575 U。复利指数和固定执行净现金可出现不同方向。

金。JY31D 的最差 5% 共同期平均损失从 6.95%／6.98% 降到 6.82%／6.85%。看似改善的平均尾损不能覆盖跳空、未平和新仓风险。JY33L 是新增风险的研究对照，原有仓位压力仍须另管。

## 四　分段与执行

ERA

表中均为相对对应情景 J01 的累计终值差。2025-09-05 收盘分界，无 HYPE 982 期、有 HYPE 318 期。去布油从开账在各自第三仓排名中排除 BNO，再记交易，JX138 保留其冻结影子审批参考。单移取历史信号及报价状态延后一期，原有复合延迟另列，均不代表 V7 每笔真实订单都延迟一天。原生为 2026-07-29 至 2026-12-10 独立开账 94 期，核心以当日目标按手数预置、第三仓空仓，沿用已有 195 排名和原生合约成交模拟。这段历史已用于研究。

JY31D 单移下最大回撤为 31.64%／33.49%，同情景 J01 为 29.31%／31.08%。JY29 单移最大回撤 28.91%／30.72%，但在原生短窗落后 1.40%／1.30%。CW08R 单独的原生领先 2.84%／2.74%，合并成 JY31D 后只剩 0.12%／0.18%。短窗支持度不足，无法用长期排名替代执行证据。

## 五　稳健性与取舍

以全窗实际平均总名义为目标，同比缩小较高一侧双核心，从开账重做成交，仅按名义误差修正，误差小于 0.10 个百分点。JY31D 对等平均敞口 JY16D 终值高 38.73%／29.04%，最大回撤深 0.28／0.71 个百分点。JY28 对配平 JY16 仅高 0.59%／低 2.63%。这是事后控制，不能当作可用的前瞻系数。风险分布不因平均名义一致而自动相同。

JY31D 的 5 期仓龄对照终值相对 J01 为 −27.09%／−31.69%，21 期为 +93.80%／+81.88%，后者最大回撤升至 24.51%／26.13%。10 期获利不能证明门槛稳定。主压分别有 301／299 个加密限仓日和 792／805 个 V7 限仓日，二者高度重叠，不能按日当作独立样本。

JY31D 的 126 期首端 Calmar 胜率 70%／70%，252 期为 80%／60%。前三正贡献段占比 57.79%／63.51%，压力未过 60% 线。按相对 J01 的同步差额扣前三段后仍领先 18.45%／9.90%。另按相对无仓龄同倍数的贡献排序，撤去前三段仓龄干预并重做库存，仍对 J01 领先 50.65%／38.13%，但对同倍数无仓龄版落后 26.63%／28.69%。两个撤回问题不同。

29 个首轮方案的八块 PBO 为 28.57%，加入拆分与邻域后 37 条为 40%，再含三条新增限制后 40 条为 52.86%，六块为 55%。DSR 衡量自身收益，不能证明相对增量。扩窗从第 504 期起每 126 期用前一收盘前双成本较低的 Calmar 排名，七次均选择 JY32，下一段并非持续领先。JY33L 压力成本扣前三正贡献段后优势接近零。各分支历史搜索未全部纳入，本轮 PBO 仅作局部诊断。

冻结后收到的 CW11 平滑仓龄线索只作后续独立对照，不与 CW08R 叠加，未计入本次 40 路径。没有触发正式策略变更或交易。保留 JY31D 作为增长观察、JY32 作为防守观察、JY33 与 JY33L 作为新增风险对照，JY29 作为接替对照。下一轮优先验证实际批准后的跨日未平、双核与第三仓同时成交时的风险路径，以及新的独立原生事件。"""

HTML="""<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>JY28–33 五行复核</title><style>body{margin:auto;max-width:1110px;background:#f0f2ee;color:#173445;font:16px/1.75 system-ui;padding:14px}header,article{background:white;padding:3%;border-radius:14px;margin:14px 0}header{background:#123448;color:white}h1{font-size:clamp(22px,4vw,34px)}h3,b{color:#087465}section{overflow:auto}table{border-collapse:collapse;white-space:nowrap;text-align:right;width:100%;font-size:14px}td{padding:7px;border-bottom:1px solid #dce3dd}td:first-child{text-align:left}tr:first-child{background:#e2efeb;font-weight:650}select{padding:9px;border-radius:6px;border:1px solid #98b4ae;margin:3px}svg{width:100%}small{color:#476273}i{color:#bc4b1d;font-style:normal}</style><header>QUANT　/　JY28–33　·　历史研究　·　无交易权限<h1>三仓收益、风险与五行职责</h1>以 J01 为强基线。将收益、资金兑现、回撤和极端压力分别评估。</header><article>
<select id=k>OPTIONS</select><select id=c><option value=main>主成本</option><option value=stress>压力成本</option></select><select id=p><option value=all>全窗</option><option value=pre>无 HYPE</option><option value=post>有 HYPE</option></select>
<h3>共同收盘回撤</h3><b>候选</b>　<i>正式 J01</i>　<small>下表最大回撤按日历计算。</small><div id=chart></div><section id=base></section><h3>五行变化</h3><section id=roles></section><small>水、土、金为改善的基点数。木和火为累计净对数百分点。各项正值表示该项历史表现较好。</small><h3>完整历史下的执行风险</h3><section id=stress></section><small>压力列是 1.3 倍极端冲击下的缺口天数，旧新重叠为目标上界。各情景相对同情景 J01。未覆盖的情景不补值。</small>
<details><summary>展开常态版本</summary><section id=more></section></details></article><article>NOTE</article><script>
const d=DATA,$=s=>document.getElementById(s),pct=x=>(x*100).toFixed(2)+'%',num=x=>(+x).toFixed(2),tbl=(id,r)=>$(id).innerHTML='<table>'+r.map(t=>'<tr>'+t.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table>';
function draw(){let k=$('k').value,c=$('c').value,p=$('p').value,[l,h]=d.span[p],ok=x=>x.cost===c&&x.phase===p,rows=d.mt.filter(x=>ok(x)&&x.case==='normal'),v=[k,'J01'].map(s=>{let a=d.lines[c+s],b=a[l];return a.slice(l,h+1).map(t=>{b=Math.max(t,b);return 1-t/b})}),top=Math.max(...v.flat()),y=x=>15+x*155/top;
$('chart').innerHTML='<svg viewBox="0 0 920 212"><text x="4" y="19">0%</text><text x="4" y="171">−'+pct(top)+'</text>'+v.map((q,j)=>'<polyline fill="none" stroke="'+['#087465','#bc4b1d'][j]+'" stroke-width="1.7" points="'+q.map((x,i)=>[85+820*i/(h-l),y(x)].join(',')).join(' ')+'"/>').reverse().join('')+'<text x="85" y="202">'+d.ds[l]+'</text><text x="815" y="202">'+d.ds[h]+'</text></svg>';
let head=['方案','年化','相对终值','最大回撤','15%次数','20%次数','水下≥15%天数','尾损','Calmar'],line=x=>[d.labels[x.key]||x.key,pct(x.cagr),pct(x.relative),pct(x.dd),x.n15,x.n20,x.time15,pct(x.es),num(x.calmar)];
tbl('base',[head,...['J01',k].map(t=>line(rows.find(x=>x.key===t)))]);tbl('more',[head,...rows.map(line)]);
let q=d.roles.find(x=>ok(x)&&x.key===k);tbl('roles',[['水 · 减仓兑现','木 · 修复','火 · 扩张','土 · 水下负担','金 · 尾损'],[num(q.water*10000),num(q.wood*100),num(q.fire*100),num(q.earth*10000),num(q.metal*10000)]]);
tbl('stress',[['场景','终值差','最大回撤','收盘缺口','新增日期','旧新重叠'],...d.sc.filter(t=>t.cost===c&&t.key===k).map(x=>[d.cases[x.case],pct(x.relative),pct(x.dd),x.hit,x.added,x.overlap])])}
for(let id of ['c','k','p'])$(id).onchange=draw;draw()</script></html>"""
def run():
    seals={f.name:verified(f)for f in packs}
    E.mkdir(exist_ok=True);p=read_json(P/'protocol.json')
    p.update(strategy_id='Z8.JY28-33-review',strategy_version='0.1.0',data_visibility=dict(parents=seals.copy(),scripts={f.name:digest(f)for f in Path(__file__).parent.glob('z8_jy_recombine*.py')}))
    p['variants'].update({k:'Z8.'+k+'@0.1.0'for k in tests33})
    freeze(E,p)
    stages=dict(normal='正常',delay='复合延迟',single='单次延迟',half='加密卖量减半',half3='第三仓半量',stuck='换仓阻塞',exOil='剔除布油')
    met=data(K,'metrics')+data(F33,'metrics')+data(U33,'metrics')
    risk=data(K,'stress')+data(F33,'stress')+data(U33,'stress')
    native=data(K,'native')+data(F33,'native')
    roles=sel(data(K,'roles'),ref='J01');lines={};ds=np.load(study/'clock.npz')['dates'].tolist()
    view=['JY31D','JY33','JY33L','JY31','JY30','JY32','JY32D','JY16','JY16D','JY28','JY29','JY29S','CW','S31','X138']
    for c in cost:
        b=read28(c,'J01')
        for k in ['J01',*view,'JY33H']:
            x=read28(c,k)if k not in tests33 else dict(np.load(D33/f'{c}-normal-{k}.npz'))
            lines[c+k]=(x['nav']/size).round(10).tolist()
            for ph,l,h in spans:
                row=sel(met,key=k,cost=c,case='normal',phase=ph)[0]
                assert abs(float(row['multiple'])-x['nav'][h]/x['nav'][l])<1.e-8
                if k not in tests33:continue
                ref=sel(met,key='J01',cost=c,case='normal',phase=ph)[0]
                def s(z):return z['order'][l:h,1:,0],z['flow'][l:h,1:,0]
                m,v=s(x);f,a=s(b);w=np.minimum(m,f)
                def rate(q,t):return (w*np.divide(t,q,out=np.zeros_like(t),where=q>1.e-9)).sum()/w.sum()
                z=edge(x,b)[l:h];phase=np.load(study/'clock.npz')['mix21'][l:h]
                roles.append(dict(cost=c,key=k,phase=ph,water=rate(m,v)-rate(f,a),wood=z[phase==0].sum(),fire=z[phase==1].sum(),earth=float(ref['ulcer'])-float(row['ulcer']),metal=float(ref['es'])-float(row['es'])))
    def table(h,v):return '|'+h+'|\n|---|'+'---:|'*h.count('|')+'\n'+'\n'.join('|'+'|'.join(x)+'|'for x in v)
    def pair(tab,k,fields,**kw):
        if k=='JY33H' and kw.get('case')=='exOil':return ['未测']
        rows=[sel(tab,cost=c,key=k,**kw)[0]for c in cost]
        return ['／'.join(r[n] if n in ['n100','n15','added','n20']else format(float(r[n]),'.2%')for r in rows)for n in fields.split()]
    def normal(k,f,ph='all'):return pair(met,k,f,case='normal',phase=ph)
    def extreme(k,clock):return pair(risk,k,'n100',case='normal',test='extreme',clock=clock)
    def name(k):return labels.get(k,k)
    leaders=['J01','JY16','CW','JY29','JY31D','JY32','JY33','JY33L','JY33H']
    rv=table('方案|极端收盘缺口天数|新增日期|旧新重叠上界天数|最差一期',[[name(k)]+extreme(k,'close')+pair(risk,k,'added',case='normal',test='extreme',clock='close')+extreme(k,'overlap')+normal(k,'worst')for k in leaders])
    mt=table('版本|年化|日历最大回撤|15% 次数|20% 次数|相对 J01 终值',[[name(k)]+normal(k,'cagr dd n15 n20 relative')for k in display])
    er=table('版本|无 HYPE|有 HYPE|单次延迟|去布油|原生 94 期',[[name(k)]+normal(k,'relative','pre')+normal(k,'relative','post')+pair(met,k,'relative',case='single',phase='all')+pair(met,k,'relative',case='exOil',phase='all')+pair(native,k,'relative')for k in leaders[1:]])
    rr=table('方案|水|木|火|土|金',[[name(k)]+[format(float(sel(roles,key=k,phase='all',cost='main')[0][n])*scale,'.2f')for n,scale in [('water',10000),('wood',100),('fire',100),('earth',10000),('metal',10000)]]for k in leaders[1:]])
    msg=memo.replace('RISK',rv).replace('TABLE',mt).replace('ROLES',rr).replace('ERA',er)
    sc=[]
    for r in met:
        if r['phase']!='all' or r['key']not in ['J01',*view,'JY33H']:continue
        a={k:r[k]for k in ['cost','key','case']};u=sel(risk,test='extreme',**a)
        p0=sel(u,clock='close')[0];q=sel(u,clock='overlap')[0]
        sc.append(dict(**a,relative=r['relative'],dd=r['dd'],hit=p0['n100'],added=p0['added'],overlap=q['n100']))
    def slim(t,f):return [{n:r[n]for n in f.split()}for r in t]
    clean=slim(met,'cost key case phase cagr multiple relative dd n5 n10 n15 n20 time15 duration ulcer calmar sharpe sortino es worst capture')
    flags=slim(roles,'key cost phase water wood fire earth metal')
    for f,v in [('comparison',clean),('risk',sc),('roles',flags),('native',slim(native,'key cost total relative dd'))]:rowsave(E,f+'.csv',v)
    finish(E,dict(orders=False,forward=0,qualified=[]));seals[E.name]=verified(E)
    report=msg+'\n\n## 版本和复核\n\n'+'　'.join(k+' = '+v for k,v in p['variants'].items())+'\n\n'
    for f in packs:
        q=read_json(f/'protocol.json');report+=q['strategy_id']+'@'+q['strategy_version']+'　'+('、'.join(q['parameters']['extra']) if isinstance(q['parameters'].get('extra'),(list,dict)) else '')+'\n\n'
    report+='首批返回值提取、V7旧仓占用时点、持仓矩阵维度和压力对照索引均已修订，保留失败记录。半量 X109 改用同口径 JY13 归档核对。部分精简执行路径不含旧仓明细，对应字段留空。未收到独立前瞻证据。'
    atomic_write(E/'report.md',report.encode())
    state=dict(goal='重组候选与五行风险审查',baseline=j1,orders_enabled=False,completed=list(seals),evidence=seals,forward=0,qualified=[],watch=['JY33L','JY33','JY31D','JY32','JY29'],verified='仓龄保护降低部分尾部亏损。新增压力集中在加密低龄阶段。',negative='复合版本存在负交互，压力、延迟与原生证据未过，JY33为事后对照。',next='检验审批后至次收盘的实际压力变化和独立非布油成交。')
    atomic_write(E/'state.json',canonical(state))
    atomic_write(E/'candidates.json',canonical(dict(base=j1,orders=False,config={k:dict(zip(['third','catch','semi','return_priority','initial','age','enhancement_guard'],v))for k,v in cfg28.items()},age_step=.125,age_cap=.25,submission={k:dict(parent='JY31D',ceiling=v)for k,v in zip(tests33,[.85,.90,.80])},versions=p['variants'],qualifications=[])))
    z=dict(mt=clean,roles=flags,sc=sc,labels=labels,cases=stages,ds=ds,span={ph:[l,h]for ph,l,h in spans},lines=lines)
    text=HTML.replace('OPTIONS',''.join('<option value="'+k+'">'+name(k)+'</option>'for k in view+['JY33H'])).replace('NOTE',render(msg)).replace('DATA',json.dumps(z,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    target=cat(E);atomic_write(target/'JY28-33.html',text.encode());atomic_write(target/'JY28-33.binding.json',canonical(dict(seals=seals,html=digest(target/'JY28-33.html'),report=digest(E/'report.md'),state=digest(E/'state.json'),config=digest(E/'candidates.json'))))
    print(target,len(text))
if __name__=='__main__':run()
