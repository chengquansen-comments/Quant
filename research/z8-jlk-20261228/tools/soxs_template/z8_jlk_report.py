"""Exhibit the return, occupancy, missed upside and survival tradeoffs independently."""
from .z8_jlk_audit import *
from .z8_jlr_report import render,pc,num,pair,tbl
from functools import lru_cache
@lru_cache(None)
def rows(f,n):return data(f,n)
def sel(n,folder=auditdir,**q):return [r for r in rows(folder,n)if all(r[k]==str(v)for k,v in q.items())]
def one(n,folder=auditdir,**q):
    a=sel(n,folder,**q);assert len(a)==1,(n,q,len(a));return a[0]
def met(k,c,r=parent,s='normal',p='all'):return one('metrics',key=k,cost=c,ref=r,case=s,phase=p)
def cell(k,n,r=parent,s='normal',p='all',fmt=pc):return pair(lambda c:fmt(met(k,c,r,s,p)[n]))
def integer(x):return str(int(round(float(x))))
def gates():
    out=[]
    for k in retest:
        for ref in refs:
            pbo=float(one('pbo',scope='unique',blocks=8)['pbo'])
            ev={};win={};dsr={};om={};delay=wf=nohit=True
            matched=True
            for c in cost:
                tag=dict(key=k,cost=c,ref=ref)
                win[c]={v['n']+('-tail'if v['tail']=='1'else'-head'):dict(status=v['status'])for v in sel('windows',phase='all',**tag)}
                a=one('robust',**tag);dsr[c]={v:float(a[v])for v in ['iid','adjusted']}
                ev[c]={v['start']:float(v['log'])for v in sel('events',**tag)}
                if k in retest:
                    m=one('matches',newdir(k),**tag)
                    matched=matched and m['ok']=='1'and float(m['relative'])>0 and float(m['cm'])>0
                w=one('wf',target=k,cost=c,ref=ref)
                wf=wf and float(w['calmar'])>float(w['base'])
                a=met(k,c,ref,'single');b=met(ref,c,ref,'single')
                delay=delay and float(a['relative'])>0 and float(a['calmar'])>float(b['calmar'])
                for q in sel('metrics',phase='all',**tag):
                    nohit=nohit and sum(int(q[n])for n in ['authHits','cutHits','closeHits'])==0
            cm=lambda key:all(float(met(key,c)['calmar'])>float(met(ref,c)['calmar'])for c in cost)
            near=near3.get(k,[]);checks=[cm(n)for n in near]
            s=one('screen',key=k)
            valid=bool(goal(k,ref)['complete'])
            z=gate0.decide(win,dsr,pbo,checks,matched,delay,cm(k),complete=True,independent_events=ev,omissions=om or None,walk_forward=wf,forward=None,original_limits=valid and nohit)
            out.append(dict(key=k,ref=ref,verdict=z['status'],**z['gates'],zero_gap=nohit,neighborsPassed=sum(checks),neighborsTotal=len(checks),qualified=False))
    return out

def role(k,c,n='DEEP'):
    return float(one('role',key=k,cost=c,phase='all',state=n)['V'])
def goal(k,ref):
    a=one('screen',key=k)
    q={n:int(all(float(met(k,c)[field])*direction>=float(met(ref,c)[field])*direction-1.e-10 for c in cost))for n,field,direction in [('annual','cagr',1),('maxdd','dd',-1)]}
    q.update({n:int(all(int(met(k,c)[m])<int(met(ref,c)[m])for c in cost))for n,m in [('fewer','n20'),('shorter','deep')]})
    q.update(deepV=int(all(role(k,c)>=role(ref,c)-1.e-8 for c in cost)),caps=int(a['inside']))
    return dict(key=k,ref=ref,complete=int(all(q.values())),groups=a['groups'],signals=a['signals'],**q)
def compare():return [goal(k,r)for k in trialkeys for r in refs]
def unit(k):
    return {base:'40／71',anchor:'38／65',parent:'20／32'}.get(k) if k in refs else '{groups}／{signals}'.format(**complexity_all(allparams[k]))
def rolepair(k,m):return pair(lambda c:integer(role(k,c,m)))
def preset(keys,period='all'):
    return tbl('版本|组／项|指数年化|最大回撤|超过20%次数|至少20%天数|第三仓名义|第三仓预留|平均总名义',[[k,unit(k),*[cell(k,n,p=period,fmt=str if n in ('n20','deep')else pc)for n in ('cagr','dd','n20','deep','thirdUsed','reserve','gross')]]for k in keys])
def review(gs):
    t=['# 精简加仓状态机　JLS57 至 JLS60',
    '53 个候选均达到 18 组、30 项以内。没有一条同时保住 JLR96 年化与深跌期 V7 净收益并减少两档深回撤次数和天数。保留正式 JYP06。JLS59-Merge 只作后续简化研究对照。没有修改任何正式检阅、仓位或委托。',
    '## 一　完整组合与分段',
    '固定 75000 U 执行，逐期净收益复合成指数，累计现金单列。2021-10-06 至 2026-12-10 共 1300 个共同收益期，主／压沿用 10／30 基点和原资金费、调拨费。纽约收盘与 UTC 20 时加密日线均完成后决策，保留原北京 08 时挂单和第三仓次开，分钟行情只估成交。原生合约 94 期独立起账，长窗含代理。全部为已见历史，未将模拟当成实盘成交。']
    add=t.append
    core=refs+retest+['JLS59-Flow']
    add(preset(core))
    add('原口径以自然日从前高至恢复算一个水下段，反复跨线只计一次。次数统计超过 20% 的段，天数统计至少 20% 的自然日。未四舍五入的回撤与年化用于比较。第三仓实际持仓名义与预留本金是两种口径，不相加。主试验沿用 JLR96 的第三仓资金公式，另用 Flow 等对照检查前轮约 11% 的目标。')
    for ph,head in [('pre','无 HYPE 的 982 期，截至 2025-09-05'),('post','含 HYPE 的 318 期，自 2025-09-05 收盘后')]:
        add(head);add(preset(core,ph))
    add('库存连续，分段统计单独重置峰值。前后市场阶段和币种同时变化，不能把差异直接归因于 HYPE。')
    add('## 二　把老缺口与新请求分开')
    add(labels5)
    def amount(k,sleeve,n):return pair(lambda c:integer(one('flow',key=k,phase='all',sleeve=sleeve,cost=c)[n]))
    add(tbl('JLR96 请求 U|首次|遗留|预留变化|增强变化|其他恢复|盈利主动加仓|亏损主动补仓',[[title,*[amount(parent,s,j)for j in fields[:7]]]for s,title in [('crypto','加密'),('V7','半导体'),('third','第三仓')]]))
    add('上表为逐日申请名义之和，反复未成交的目标可能连续出现。旧缺口只用于剥离前期已许可但未达到的目标，不等同于交易所挂单。第三仓预留变化按其自身供给变化归因。按当期标记价格与同向加权持仓成本判断毛浮盈亏，有符号数量计入 SOXS 空头。盈利且基础目标数量增加作为趋势延续的代理，不能据此判断未来一定上涨。')
    add('JLS57 保留连续仓龄，删除 BTC 轮换，已持仓浮亏或持平时只放行一半新增缺口。JLS58 取消仓龄和单独放量条件，对浮亏或被动新增只放行一半，盈利主动增加正常通过。JLS60 把 58 的退出、缩减、保持和扩张许可应用于第三仓。原有减仓和退出照常，重复信号只针对当期剩余缺口。V7 三腿等比缩放，任一腿触及原留存下限即止。原组合压力与旧仓义务始终优先。')
    add('JLS59 把 200 线下的原深跌及普通反弹许可合并成同一三步恢复，普通反弹要站回 20 线。保留均龄，删除独立的熊市首次等待、斜率判断和增强投票。57、58、60 采用 fast 对照，原深跌许可仍可直接进攻。四主项的双核增强额度平分，均按相同本金重演。')
    add(tbl('主项|加密受限名义 U|半导体受限名义 U|第三仓受限名义 U',[[k,*[amount(k,s,'denied')for s in ['crypto','V7','third']]]for k in main5]))
    add('## 三　单独改变一条规则的净效果')
    select=[('JLS57','JLS57-C0','限制亏损补仓'),('JLS57-W','JLS57-C0','限制盈利加仓'),('JLS57-P','JLS57-C0','限制全部被动'),('JLS57-F','JLS57-C0','只限资金与倍率'),('JLS57-C','JLS57-C0','只限加密亏损'),('JLS57-V','JLS57-C0','只限V7亏损'),('JLS58-C0','JLS58-Age','删除均龄'),('JLS58','JLS58-C0','双核统一状态'),('JLS60','JLS58','扩大到第三仓'),('JLS59','JLS17','改用同一恢复阶梯'),('JLS59-D','JLS59','长线下仅深跌进攻'),('JLS59-Base','JLS59-D','合并弱势与过热'),('JLS59-Merge','JLS59-Base','恢复增强投票'),('JLS59-Flow','JLS59-Merge','缩小第三仓供给')]
    add(tbl('干预|版本|参照|年化差百分点|最大回撤差百分点|超过20%次数差|至少20%天数差|现金净差 U',[[label,k,r,*[pair(lambda c:fmt(one('increment',key=k,cost=c,phase='all',ref=r)[j]))for j,fmt in [('cagrDelta',lambda v:num(100*float(v))),('ddDelta',lambda v:num(100*float(v))),('n20Delta',str),('daysDelta',str),('cashDelta',integer)]]]for k,r,label in select]))
    add('JLS17 是已冻结的原行业方向、双核增强平分参照。主版本与 JLR96 的差额含多个结构变化，表内各行用同结构对照隔离单项。JLS57-W 的主成本年化降到约 304%，限制盈利加仓损失最明显。限制浮亏加仓本身也使该组收益降低，尤其是限制 V7。三仓统一后，第三仓名义下降，预留仍被占用。')
    add('## 四　深跌收益和恢复')
    add(tbl('策略|DEEP 期 V7 净额 U|ATTACK 期 V7 净额 U|相对 JLR96 加密 U|V7 U|第三仓 U|净差 U|第三仓对同预留现金',[[k,rolepair(k,'DEEP'),rolepair(k,'ATTACK'),*[cell(k,j,fmt=integer)for j in ['crypto','v7','third','cashDelta']],cell(k,'thirdVsCash')]for k in [*core,'JLS59-D']]))
    add(tbl('原 DEEP 决策至结算|期数|JLR96|JLS57|JLS58|JLS59|JLS60|Merge|Flow',[[q['first']+' 至 '+q['last'],q['n'],*[pair(lambda c:integer(one('deep',key=k,cost=c,first=q['first'])['v7']))for k in [parent,*retest,'JLS59-Flow']]]for q in sel('deep',key=parent,cost='main')]))
    add('按 JLR96 当时的状态固定日期，计全 V7 仓扣调拨费后的净额。20 个决策日集中在 2022 年秋季的四个相邻区间，后段无此样本。不能把整个区间收益当作单一信号的因果收益。同预留现金固定实算双核心与调拨费，单独移去第三仓交易。')
    add('原深跌直接许可的 JLS59-F 和统一三步版只有 2022-09-29、09-30 状态标签不同，两天均无相应实际行业敞口。双成本行业路径一致，去重计票。JLS59-D 在长均线下仅保留原深跌，普通反弹不再进攻。追加的 Merge 再把泡沫和相对弱势合并成同一个动作，长均线上只留一半 SMH 等效，线下现金，原顶部优先，恢复增强投票。Flow 在此基础上恢复 JLS33 的净空 2.5 次方供给。')
    add('## 五　风险、效率与执行')
    add(tbl('版本|终值倍数|Calmar|Sharpe|Sortino|尾损|上涨捕获|年换手|费用 U|资金费 U',[[k,*[cell(k,m,fmt=pc if m in ['es','capture']else integer if m in ['fees','fund']else num)for m in ['multiple','calmar','sharpe','sortino','es','capture','turn','fees','fund']]]for k in core]))
    add(tbl('版本|超18%|超19%|超20%|超21%|超22%|至少15%天数|最长水下跨度',[[k,*[pair(lambda c:one('depth',key=k,cost=c,phase='all')['N'+str(x)])for x in range(18,23)],cell(k,'time15',fmt=str),cell(k,'duration',fmt=str)]for k in core]))
    add('Calmar 使用共同收盘高水位，日历最大回撤包括周末。上涨捕获和下表相对终值以 JLR96 为参照。压力越过 100% 是冲击模型警报，不能当作真实强平概率。')
    add(tbl('版本|原始终值差|延迟一期|旧仓阻塞|核心半量|第三仓半量|去布油|原生94期',[[k,*[cell(k,'relative',s=s)for s in ['normal',*tests]],pair(lambda c:pc(one('native',key=k,ref=parent,cost=c)['relative']))]for k in retest]))
    add(tbl('候选|对照|配平成功|重演终值差|Calmar 差|最大回撤差百分点|次数|天数|现金配平终值差',[[k,r,*[pair(lambda c:fmt(one('matches',case5(k),key=k,ref=r,cost=c)[n]))for n,fmt in [('ok',str),('relative',pc),('cm',num),('dd',lambda v:num(100*float(v))),('events',str),('days',str)]],pair(lambda c:pc(one('cash_match',key=k,ref=r,cost=c,phase='all')['relative']))]for k in retest for r in refs]))
    add('平均总名义较高的一侧下调双核心申请，最多四次修正，每次从头重新成交，误差不超过 0.10 个百分点记 1。调整会改变第三仓占用、成交和持仓路径。另用无息现金配平保留原订单的结果，作为第二种归因。')
    add('JLS58 和 JLS60 在 2023-11-10 常态订单审批后压力达到约 101.33%／101.28%。JLS59-Merge 常态没有越线，但压力成本延迟一期在 2025-09-12 仍有越线。JLS59-Merge 配平后相对 JLR96 终值低 4.10%／2.70%，Calmar 也较低。')
    add('## 六　抗过拟合复核')
    add(tbl('相对 JLR96|126 首|126 尾|252 首|252 尾|最大正段|前三占比|修正 DSR|扩窗终值差',[[k,*[pair(lambda c:pc(one('robust',key=k,cost=c,ref=parent)[z]))for z in ['126H','126T','252H','252T','top1','top3','adjusted']],pair(lambda c:pc(one('wf',target=k,ref=parent,cost=c)['relative']))]for k in retest]))
    add('非重叠 Calmar 胜率正反对齐均须达到 60%。先训练 504 期，每 126 期验证，留一期隔离。DSR 是绝对收益检验，不能代替相对增量。本轮 56 条含对照路径，八块 PBO 为 11.43%。累计 453 条路径，去重 446 条后六／八块 PBO 为 35.00%／45.71%，超过 20% 门槛。小族表面通过不构成独立样本外证据。')
    def omit(k,c,top):
        a=sel('omit',remove5(k),cost=c)
        q=max(a,key=lambda z:int(z['count'])) if top else next(z for z in a if z['best']=='1')
        return pc(q['relative'])
    add(tbl('候选|单项对照|撤最佳后终值差|撤前三后终值差|邻域对 JLR96 通过数',[[k,counter[k],*[pair(lambda c:omit(k,c,w))for w in [False,True]],*[str(v['neighborsPassed'])+'/'+str(v['neighborsTotal']) for v in gs if v['key']==k and v['ref']==parent]]for k in main5]))
    add('在既有 13 个事件段上计算贡献，主压最佳取并集交叉撤回。57、58、60 只关闭新增许可，59 恢复原行业规则并从预热期重建，跨段延续库存。撤全期均与相应机制对照逐项核对。三基线另有逐事件和逐年扣账，未将单项撤回冒充全部结构对三基线的策略撤回。Merge 是事后追加对照，未单独完成邻域和事件再成交，证据不足。')
    add('## 七　研究决定')
    add('不晋升。保留仓龄保护和盈利趋势扩张。亏损中的补仓可包含原半导体深跌后的有效恢复，按是否浮亏统一砍半会错过一部分恢复。额外限制第三仓令其持仓名义下降，预留本金仍然较高，无法同时缩短两档重亏时间。只删减加仓环节难以控制主要由存量暴露造成的损失。')
    add('后续应先检查重亏发生前的已有风险，按实际持有、未退出和当天新增分账，撤销新增后重演。若多数损失在不加仓时也会发生，就优先调整存量风险许可。JLS59-Merge 保留作方向合并对照，JLS59-Flow 保留作低占用对照，停止细调本轮增量放行率。')
    add('## 八　候选及版本')
    add(tbl('对照|编号',[[k,version(k)]for k in [*refs,'JLS17','JLS57-R']]))
    add(tbl('策略|版本|组／项|加密|半导体|新增限制|仓龄|投票',[[k,version(k),unit(k),v['cr'],v['se'],v['rule'],'开'if v['age']else '关','开'if v['vote']else '关']for k,v in allparams.items()]))
    return '\n\n'.join(t)+'\n'
def run():
    f=reportdir;links=[*paths0,auditdir]
    seals={x.name:verified(x)for x in links}
    gs=gates();vs=compare()
    assert not any(z['complete']for z in vs)and all(t['verdict']!='通过'for t in gs)
    assert all(t['ok']=='1'for k in retest for t in rows(case5(k),'matches'))
    report=review(gs)
    body=page.replace('REPORT',render(report)).replace('PACK',json.dumps(panel(),separators=(',',':'),ensure_ascii=False,allow_nan=False))
    lock(f,'report',allparams,dict(checks=retest,bindings=seals.copy(),variants=criteria),links)
    rowsave(f,'gates.csv',gs);rowsave(f,'goals.csv',vs)
    atomic_write(f/'report.md',report.encode())
    atomic_write(f/'state.json',canonical(dict(goal='区分盈利扩张、补亏与资金驱动，18组30项，保住年化和原深跌，降低次数及天数。',status='已见历史，无通过项',benchmarks=refs,completed=seals.copy(),observations=[merge,'JLS59-Flow'],negative='按浮亏统一限制无效，三仓统一许可和取消均龄未通过。',next='撤销新增后重建，分清存量持仓与加仓责任。',forward=0,orders=False)))
    atomic_write(f/'variants.json',canonical(dict(models={version(k):dict(params=v,route=cfg5(v),count=complexity_all(v))for k,v in allparams.items()},controls=refs,orderFields=fields,symbols=names5,live=False)))
    finish(f,dict(orders=False,qualified=[],forward=0));seals[f.name]=verified(f)
    path=cat(f);atomic_write(path/'JLK.html',body.encode())
    atomic_write(path/'JLK.binding.json',canonical(dict(seals=seals,report=digest(f/'report.md'),state=digest(f/'state.json'),config=digest(f/'variants.json'),html=digest(path/'JLK.html'))))
    print(seals[f.name],len(report),len(body),flush=True)
def panel():
    curves={}
    for k in refs+trialkeys:
        for c in cost:curves[k+c]=[round(n/size,7)for n in look(c,k)['cal']]
    data0=[{key:a[key]for key in ('key','cost','phase','cagr','dd','n20','deep','thirdUsed','reserve','calmar','turn','relative')}for a in sel('metrics',case='normal',ref=parent)]
    return dict(curves=curves,rows=data0,models=refs+trialkeys,bounds={ph:[int(funds.core.days[x]-funds.core.days[0]) for x in (l,h)]for ph,l,h in spans})
page="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>JLS57 至 JLS60 加仓许可</title><style>
body{background:#f2f5f4;color:#172e35;font:16px/1.7 system-ui,"Microsoft Yahei";margin:0}main{margin:auto;max-width:1130px;padding:24px}article,header{background:white;padding:24px;border-radius:16px;margin-bottom:20px}header{background:#153e46;color:white}h1{margin:8px 0}h3{color:#086451;font-size:21px}select{padding:7px 10px;margin:5px;border:1px solid #b6cdca;border-radius:6px;font-size:15px}table{border-collapse:collapse;font-variant-numeric:tabular-nums;width:100%;font-size:14px}section{overflow:auto}td{white-space:nowrap;text-align:right;border-bottom:1px solid #e8eeee;padding:7px 10px}tr:first-child{background:#ddeeea;font-weight:bold;position:sticky;top:0}td:first-child{text-align:left}small{color:#586b73}b{color:#047e66}i{color:#b55126}#pool{max-height:375px}svg{width:100%}text{fill:#567;font-size:15px}p{max-width:920px}tr:hover{background:#edf8f5}@media(max-width:600px){article,main,header{padding:12px}h1{font-size:24px}}</style>
<main><header>三仓研究　／　2026.12.28　／　已见历史<h1>亏损补仓和被动加仓，应该限制哪一种？</h1>53 个版本，3 条对照。按模拟库存分解加仓，比较半导体恢复与三仓统一许可。</header>
<article><label>候选<select id="k"></select></label><label>对照<select id="r"></select></label><label>成本<select id="c"><option value="main">主成本</option><option value="stress">压力成本</option></select></label><label>期间<select id="p"><option value="all">完整历史</option><option value="pre">无 HYPE</option><option value="post">含 HYPE</option></select></label>
<div id="title"></div><div id="svg"></div><section id="pair"></section>
<small>图中虚线标记 20% 回撤。相对终值以所选对照为准。日历峰值按所选期间重新计算。</small>
<details><summary>全部路径按所选期间的年化排序</summary><section id="pool"></section></details></article><article>REPORT</article></main>
<script>
const d=PACK,$=n=>document.getElementById(n),pc=n=>(100*n).toFixed(2)+'%',table=a=>'<table>'+a.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</table>';
for(let n of ['k','r'])$(n).innerHTML=(n=='r'?d.models.slice(0,3):d.models.slice(3)).map(t=>'<option>'+t+'</option>').join('');
$('k').value='JLS59-Merge';$('r').value='JLR96';
function draw(){
const [k,r,c,p]=['k','r','c','p'].map(n=>$(n).value),[l,h]=d.bounds[p],rows=d.rows.filter(m=>m.phase==p&&m.cost==c),a=rows.find(x=>x.key==k),b=rows.find(x=>x.key==r);
const dd=[k,r].map(n=>{let top=0;return d.curves[n+c].slice(l,h+1).map(v=>{top=Math.max(top,v);return 1-v/top})}),z=Math.max(.24,...dd.flat()),y=v=>20+175*v/z;
$('title').innerHTML='<h3>日历回撤　<b>'+k+'</b>　<i>'+r+'</i></h3>';
$('svg').innerHTML='<svg viewBox="0 0 1040 232"><path d="M70 20H1020" stroke="#d6dedf"/><path d="M70 '+y(.2)+'H1020" stroke="#b76239" stroke-dasharray="5 5"/><text x="5" y="24">0%</text><text x="5" y="'+(y(.2)+4)+'">−20%</text>'+dd.map((ar,i)=>'<polyline fill="none" stroke="'+['#047e66','#b55126'][i]+'" stroke-width="1.6" points="'+ar.map((v,t)=>[70+t*950/(h-l),y(v)].join(',')).join(' ')+'"/>').reverse().join('')+'<text x="70" y="224">'+(p=='post'?'2025-09-05':'2021-10-06')+'</text><text x="915" y="224">'+(p=='pre'?'2025-09-05':'2026-12-10')+'</text></svg>';
let head=['策略','年化','相对终值','最大回撤','超过20%次数','至少20%天数','第三仓名义','预留本金','Calmar','年换手'],line=x=>[x.key,pc(x.cagr),pc((1+Number(x.relative))/(1+Number(b.relative))-1),pc(x.dd),x.n20,x.deep,pc(x.thirdUsed),pc(x.reserve),Number(x.calmar).toFixed(2),Number(x.turn).toFixed(2)];
$('pair').innerHTML=table([head,line(b),line(a)]);$('pool').innerHTML=table([head,...rows.sort((m,n)=>n.cagr-m.cagr).map(line)])}
for(let n of ['k','r','c','p'])$(n).onchange=draw;draw()</script></html>"""
if __name__=='__main__':run()


