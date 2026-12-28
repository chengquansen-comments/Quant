"""Exhibit the return, occupancy, missed upside and survival tradeoffs independently."""
from .z8_jld_audit import *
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
            matched=True if k in targetlist else None
            for c in cost:
                tag=dict(key=k,cost=c,ref=ref)
                win[c]={v['n']+('-tail'if v['tail']=='1'else'-head'):dict(status=v['status'])for v in sel('windows',phase='all',**tag)}
                a=one('robust',**tag);dsr[c]={v:float(a[v])for v in ['iid','adjusted']}
                ev[c]={v['start']:float(v['log'])for v in sel('events',**tag)}
                if k in targetlist:
                    if ref==b33:
                        om[c]={str(json.loads(v['events'])[0][0]):float(v['relative'])>0 and float(v['calmarDelta'])>0 for v in sel('omit',cutbook(k),cost=c,count=1)}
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
    q.update(deepV=int(all(role(k,c)>=role(ref,c)-1.e-8 for c in cost)),bothAmounts=int(a['bothAmounts']),caps=int(a['inside']))
    return dict(key=k,ref=ref,complete=int(all(q.values())),groups=a['groups'],signals=a['signals'],**q)
def compare():return [goal(k,r)for k in trialkeys for r in refs]
def unit(k):
    return {base:'40／71',anchor:'38／65',parent:'20／32',b33:'20／33'}.get(k) if k in refs else '{groups}／{signals}'.format(**measure4(allparams[k]))
def rolepair(k,m):return pair(lambda c:integer(role(k,c,m)))
def ac(k,t,fmt=pc):return pair(lambda c:fmt(one('allocations',key=k,cost=c,phase='all')[t]))
def preset(keys,period='all'):
    return tbl('版本|组／项|指数年化|最大回撤|超过20%次数|至少20%天数|第三仓名义|第三仓预留|平均总名义',[[k,unit(k),*[cell(k,n,p=period,fmt=str if n in ('n20','deep')else pc)for n in ('cagr','dd','n20','deep','thirdUsed','reserve','gross')]]for k in keys])
def review(gs):
    t=['# JLS54 至 JLS56　回收资金与风险许可分开管理',
    '在 20 组、35 项以内，51 条新路径均未达到联合目标。保留正式 JYP06，不替换 JLR96 和 JLS33。JLS54 可留作回收资金优先留现的研究对照。JLS55 增加趋势重启判断后没有稳定改善，JLS56 普遍收紧两核的成本过高。',
    '## 一　资金流转实验',
    '2021-10-06 至 2026-12-10，1300 个共同收益期。固定 75000 U 执行，净日收益按比例复合为指数，现金损益单列。主／压沿用 10／30 基点及原资金费、调拨费和成交模型。日线取纽约正式收盘和 UTC 20 时加密信号都完成的时点，沿用北京 08 时与第三仓次开，分钟行情只估算成交。长期半导体含代理，原生 94 期独立起账，均为历史模拟，独立前瞻为零。']
    add=t.append
    core=refs+main4
    add(preset(core))
    add('自然日从高点到恢复算一个水下段，反复穿越只记一次。以峰谷超过 20% 计次数，达到 20% 计天数。第三仓平均持仓市值和预留本金分别按共同决策期统计，两项都要求在 10% 至 12%。预留已涵盖尚未退出的义务，和持仓不可相加，也不代表实际交易所保证金。')
    add('三条主路径都沿用 JLS33。第三仓将原上限乘以 min(1,当前闲余空间 / 50%) 的 2.5 次方。另按相同空间计算不缩量的第三仓上限，第一步 2.5 点、随后最多 5 点。两者的计算都只用本路径当日信息。模拟未缩量上限超出实际预留的部分是可隔离差额。旧仓未成交持续占用。主路径删去 351 投票，原 15% 增强请求平分，腾出一组给新管理规则，JLS54-E 只改投票作对照。')
    add('JLS54 将差额留在账户现金中，同时约束两个核心的可用比例。JLS55 等新的趋势许可，加密为某币目标由零转正，半导体为正方向从未许可转入 NORMAL、ATTACK 或 DEEP。差额仍存在且许可持续时，本核心最多先放行 2.5 点、再每日 5 点。许可消失撤回，只能恢复至当前目标。')
    add('JLS56 使用分档压力模型，把实际库存、上期义务、待买、今日申请和第三仓承诺合并测算。压力从 50% 升到 80%，可回流比例从全额降到零，并按各自 1.075 倍和增强额收回额外放大。新折扣首次最多 6.25 点，续步 12.5 点，和现金约束、仓龄折扣取严，原硬性审批继续执行。')
    add(tbl('版本|出现差额期数|平均差额|加密未放行比例|V7 未放行比例|压力折扣期数|实际增强期数',[[k,*[ac(k,m,fmt=str if m in ('on','riskDays','activeBoost')else pc)for m in ['on','available','C_block','V_block','riskDays','activeBoost']]]for k in main4]))
    add('加密和 V7 的未放行比例是对同一笔可用资本分别设置的上限，不能相加。出现差额的期数与实际限制订单的期数不同。压力状态和现金差额会相互影响，并会改变次期库存。')
    add('## 二　分段及深跌收益')
    for p,h in [('pre','无 HYPE，982 期，至 2025-09-05 收盘'),('post','含 HYPE，318 期，自 2025-09-05 收盘后')]:
        add(h);add(preset(core,p))
    add('连续账本仅在统计时重置分段峰值。两个篮子处于不同时期，不能据此区分币种和市场周期的影响。')
    add(tbl('策略|DEEP 期间 V7 净额 U|ATTACK 期间 V7 净额 U|相对 JLS33 加密 U|V7 U|第三仓 U|现金总差 U|同预留下第三仓相对现金',[[k,rolepair(k,'DEEP'),rolepair(k,'ATTACK'),*[cell(k,m,r=b33,fmt=integer)for m in ['crypto','v7','third','cashDelta']],cell(k,'thirdVsCash',r=b33)]for k in core]))
    add(tbl('深跌许可至结算|期数|JLR96|JLS33|JLS54|JLS55|JLS56',[[q['first']+' 至 '+q['last'],q['n'],*[pair(lambda c:integer(one('deep',key=k,cost=c,first=q['first'])['v7']))for k in [parent,b33,*main4]]]for q in sel('deep',key=parent,cost='main')]))
    add('DEEP 仅有 2022 年秋季同一轮行情的 20 个决策日。该指标是原许可期内 V7 全仓扣调拨费用后的净现金，不能当成单独部署方向分支的因果收益。同预留现金用实际核心仓净收益并保留调拨费，移去第三仓交易。')
    add('## 三　删掉什么，代价是什么')
    add('按相邻控制逐项比较。54-E 对 33 只把投票分配改为平分。54 对 54-E 隔离留现金。55 对 54 检查新趋势放行。56-O 只对差额作压力分配，56 增加增强收缩。Z 取消增强，P 取消初始 1.075 放大。G0 对 33 只去掉两核仓龄折扣，G 对 G0 只改变资本分配。M 同时去掉仓龄和增强。')
    add(preset([b33,'JLS54-E','JLS54','JLS55','JLS56-O','JLS56','JLS56-H','JLS54-Z','JLS54-P','JLS54-G0','JLS54-G','JLS54-M']))
    add('信号删除对照保持 JLS33 的资金和投票方式。short 删背离暂停，union 合并三类弱势为暂停，nobtc 删 BTC 轮换，pin 取消扩张确认，weak 删放量条件。另把前三种与主机制组合并保留 351 投票，55-U 会超过项目上限，在冻结前排除。')
    add(preset([b33,*[k for k in trialkeys if k.startswith('JLS54-X')]]))
    add('## 四　统一账本与尾部风险')
    add(tbl('版本|终值倍数|Calmar|Sharpe|Sortino|尾损|上涨捕获|年换手|费用 U|资金费 U',[[k,*[cell(k,m,fmt=pc if m in ['es','capture']else integer if m in ['fees','fund']else num)for m in ['multiple','calmar','sharpe','sortino','es','capture','turn','fees','fund']]]for k in core]))
    add(tbl('版本|超过18%|超过19%|超过20%|超过21%|超过22%|至少15%天数|最长水下跨度',[[k,*[pair(lambda c:one('depth',key=k,cost=c,phase='all')['N'+str(x)])for x in range(18,23)],cell(k,'time15',fmt=str),cell(k,'duration',fmt=str)]for k in core]))
    add('Calmar 使用共同收盘高水位，最大回撤和回撤次数按自然日计。上涨捕获与 JLR96 比。下表的分仓现金按包围峰谷的共同收盘范围累加，跨周末可能多含相邻时段，现金与净值百分比不宜直接换算。')
    add(tbl('主成本|峰值日|低点日|恢复日|深度|至少20%天数|加密 U|V7 U|第三仓 U',[[k,q['peak'],q['low'],q['recover'],pc(q['depth']),q['days20'],*[integer(q[v])for v in ['C','V','T']]]for k in [b33,*main4]for q in sel('drawdowns',phase='all',key=k,cost='main')if float(q['depth'])>.20]))
    add('## 五　等敞口与执行')
    add(tbl('候选|对照|重演终值差|Calmar 差|回撤差|重演次数|对照次数|恒定现金配平终值差',[[k,r,*[pair(lambda c:fmt(one('matches',case4(k),key=k,ref=r,cost=c)[n]))for n,fmt in [('relative',pc),('cm',num),('dd',pc),('events',str),('baseEvents',str)]],pair(lambda c:pc(one('cash_match',key=k,ref=r,cost=c,phase='all')['relative']))]for k in main4 for r in refs]))
    add('平均总名义较高的一侧调低双核请求，从第一日重演，全部 24 个比较的误差均在 0.10 个百分点内。缩小核心会反过来改变第三仓额度，JLR96 的重演终值变化尤其大。现金配平保留已成交路径，和无息现金按比例混合，两者只作事后归因。JLS54 相对 JLS33 两档配平后终值和 Calmar 提高，原始两档终值反而较低。对 JPL37 两档配平后 Calmar 均未改善。')
    add(tbl('相对 JLS33|正常终值差|延迟一期|旧仓阻塞|核心减仓半量|第三仓半量|去布油|原生 94 期',[[k,*[cell(k,'relative',r=b33,s=s)for s in ['normal',*tests]],pair(lambda c:pc(one('native',key=k,ref=b33,cost=c)['relative']))]for k in main4]))
    add('相同场景双向重建。JLS54 和 JLS55 的常态及五个长窗压力情景未出现订单审批后 100% 越线，2024-02-29 核心减仓半量时决策端仍分别约 100.15%／100.14%。JLS56 延迟一期在 2021-11-12 两档审批越线。压力值是冲击模型结果，不等于强平概率或真实交易记录。原始预留并集的更保守诊断也保留在 breaches.csv 中。')
    add('## 六　稳健性与机会成本')
    add(tbl('相对 JLS33|126 首|126 尾|252 首|252 尾|最大正段|前三占比|修正 DSR|扩窗终值差',[[k,*[pair(lambda c:pc(one('robust',key=k,cost=c,ref=b33)[z]))for z in ['126H','126T','252H','252T','top1','top3','adjusted']],pair(lambda c:pc(one('wf',target=k,ref=b33,cost=c)['relative']))]for k in main4]))
    add('非重叠窗口按共同收盘 Calmar，头尾两端均须达到 60%。504 期后每 126 期滚动验证，选择只用带一期隔离的历史。DSR 检验绝对净收益，无法单独证明相对增益。本轮 55 条八块 PBO 为 25.71%，合并历史共 400 条，去重 396 条六／八块 PBO 为 35.00%／51.43%，超过 20% 门槛。')
    def omit(k,c,top):
        a=sel('omit',remove4(k),cost=c)
        q=max(a,key=lambda z:int(z['count'])) if top else next(z for z in a if z['best']=='1')
        return pc(q['relative'])
    add(tbl('对 JLS33|撤最佳后终值差|撤前三后终值差|邻域通过|验收',[[k,pair(lambda c:omit(k,c,False)),pair(lambda c:omit(k,c,True)),*[str(r['neighborsPassed'])+'/'+str(r['neighborsTotal'])for r in gs if r['key']==k and r['ref']==b33],'未通过']for k in main4]))
    add('按 13 个独立区段相对净对数增益排序，撤销新增干预并恢复 351 投票，跨段不清库存，全期撤回已精确对齐 JLS33。JLS54 和 JLS55 最佳段为 2023-01-26 至 2023-05-26。JLS56 仅有两个正段，交叉撤回两档最佳，上表前三列按现有两个正段合计，集中度证据不足。年度、邻域、时间外推、四基线逐项结果另附，独立前瞻不足，不能晋升。')
    add('## 七　研究决定')
    add('水和木。主成本 JLS55 在 493 个有回收差额的共同日中，加密得到部分或全部放行 110 期，半导体仅 21 期。新增状态机对后者大部分时间没有作用。与仅留现相比，压力成本深回撤天数从 47 升到 56，不保留这个状态机。')
    add('土和金。相对 JLS54-E，JLS56 主成本有差额日少赚约 21 U，无差额日少赚约 34311 U。统一压力折扣覆盖 564／567 期，影响了大量日常核心风险。这里按实际路径分组，含历史库存延续的影响。停止把回收规则延伸为全组合日常降杠杆。')
    add('火和周期。只去掉仓龄折扣时，JLS54-G0 的年化达到 376.45%／337.76%，回撤至少 20% 的天数增至 50／72。单独删除 5 种加密信号的对照都损失双成本年化。严格压缩结构时优先保留仓龄和原趋势许可，优先删除本轮新增的回流判断。')
    add('下一步优先研究亏损最集中的高仓位阶段。按实际库存，把延续已有盈利趋势、亏损中的重新加仓和纯粹因预留减少而出现的加仓分开，先核对与当前信号是否重复。不要继续对本轮反弹和危机日期微调门槛。')
    add('## 八　研究版本')
    add(tbl('对照|编号',[[k,version(k)]for k in refs]))
    add(tbl('候选及复原对照|编号|结构／信号|冻结批次',[[k,version(k),unit(k),simple.name if k in light else source4(k).name]for k in allparams]))
    return '\n\n'.join(t)+'\n'
def run():
    f=reportdir;linked4=paths0+[auditdir]
    seals={a.name:verified(a)for a in linked4}
    gs=gates();v=compare()
    assert not any(r['complete']for r in v)and not any(q['verdict']=='通过'for q in gs)
    assert all(q['ok']=='1' for k in main4 for q in rows(case4(k),'matches'))
    report=review(gs)
    body=page.replace('REPORT',render(report)).replace('PACK',json.dumps(panel(),separators=(',',':'),ensure_ascii=False,allow_nan=False))
    lock4(f,'report',allparams,dict(checks=main4,bindings=seals.copy()),linked4)
    rowsave(f,'gates.csv',gs);rowsave(f,'goals.csv',v)
    atomic_write(f/'report.md',report.encode())
    atomic_write(f/'state.json',canonical(dict(goal='三仓资金许可与风险许可独立，保收益降深度，结构20组、35项内',status='已见历史，均未验收',benchmarks=refs,completed=seals.copy(),observations=['JLS54','JLS54-E','JLS54-G0'],negative='趋势重启不稳定，折扣侵入日常持仓，不能去掉仓龄和普通回调防守。',next='归因亏损中重新加仓、被动放大和趋势延续，先查重复信号。',forward=0,orders=False)))
    atomic_write(f/'variants.json',canonical(dict(models={version(k):dict(params=v,route=model4(v),count=measure4(v))for k,v in allparams.items()},controls=refs,live=False)))
    finish(f,dict(orders=False,qualified=[],forward=0));seals[f.name]=verified(f)
    path=cat(f);atomic_write(path/'JLD.html',body.encode())
    atomic_write(path/'JLD.binding.json',canonical(dict(seals=seals,report=digest(f/'report.md'),state=digest(f/'state.json'),config=digest(f/'variants.json'),html=digest(path/'JLD.html'))))
    print(seals[f.name],len(report),len(body),flush=True)
def panel():
    curves={}
    for k in refs+trialkeys:
        for c in cost:curves[k+c]=[round(n/size,7)for n in look(c,k)['cal']]
    data0=[{key:a[key]for key in ('key','cost','phase','cagr','dd','n20','deep','thirdUsed','reserve','calmar','turn','relative')}for a in sel('metrics',case='normal',ref=parent)]
    return dict(curves=curves,rows=data0,models=refs+trialkeys,bounds={ph:[int(funds.core.days[x]-funds.core.days[0]) for x in (l,h)]for ph,l,h in spans})
page="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>JLS54–56 资金回收与风险许可</title><style>
body{background:#f2f5f4;color:#172e35;font:16px/1.7 system-ui,"Microsoft Yahei";margin:0}main{margin:auto;max-width:1130px;padding:24px}article,header{background:white;padding:24px;border-radius:16px;margin-bottom:20px}header{background:#153e46;color:white}h1{margin:8px 0}h3{color:#086451;font-size:21px}select{padding:7px 10px;margin:5px;border:1px solid #b6cdca;border-radius:6px;font-size:15px}table{border-collapse:collapse;font-variant-numeric:tabular-nums;width:100%;font-size:14px}section{overflow:auto}td{white-space:nowrap;text-align:right;border-bottom:1px solid #e8eeee;padding:7px 10px}tr:first-child{background:#ddeeea;font-weight:bold;position:sticky;top:0}td:first-child{text-align:left}small{color:#586b73}b{color:#047e66}i{color:#b55126}#pool{max-height:375px}svg{width:100%}text{fill:#567;font-size:15px}p{max-width:920px}tr:hover{background:#edf8f5}@media(max-width:600px){article,main,header{padding:12px}h1{font-size:24px}}</style>
<main><header>三仓研究　／　2026.12.28　／　已见历史<h1>收回第三仓资金后，双核心该加仓吗？</h1>51 个新版本。单独留现、趋势重启与压力预算都未同时保住深跌进攻并减少深回撤。</header>
<article><label>候选<select id="k"></select></label><label>对照<select id="r"></select></label><label>成本<select id="c"><option value="main">主成本</option><option value="stress">压力成本</option></select></label><label>期间<select id="p"><option value="all">完整历史</option><option value="pre">无 HYPE</option><option value="post">含 HYPE</option></select></label>
<div id="title"></div><div id="svg"></div><section id="pair"></section>
<small>图中虚线标记 20% 回撤。相对终值以所选对照为准。日历峰值按所选期间重新计算。</small>
<details><summary>全部路径按所选期间的年化排序</summary><section id="pool"></section></details></article><article>REPORT</article></main>
<script>
const d=PACK,$=n=>document.getElementById(n),pc=n=>(100*n).toFixed(2)+'%',table=a=>'<table>'+a.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</table>';
for(let n of ['k','r'])$(n).innerHTML=(n=='r'?d.models.slice(0,4):d.models.slice(4)).map(t=>'<option>'+t+'</option>').join('');
$('k').value='JLS54';$('r').value='JLS33';
function draw(){
const [k,r,c,p]=['k','r','c','p'].map(n=>$(n).value),[l,h]=d.bounds[p],rows=d.rows.filter(m=>m.phase==p&&m.cost==c),a=rows.find(x=>x.key==k),b=rows.find(x=>x.key==r);
const dd=[k,r].map(n=>{let top=0;return d.curves[n+c].slice(l,h+1).map(v=>{top=Math.max(top,v);return 1-v/top})}),z=Math.max(.24,...dd.flat()),y=v=>20+175*v/z;
$('title').innerHTML='<h3>日历回撤　<b>'+k+'</b>　<i>'+r+'</i></h3>';
$('svg').innerHTML='<svg viewBox="0 0 1040 232"><path d="M70 20H1020" stroke="#d6dedf"/><path d="M70 '+y(.2)+'H1020" stroke="#b76239" stroke-dasharray="5 5"/><text x="5" y="24">0%</text><text x="5" y="'+(y(.2)+4)+'">−20%</text>'+dd.map((ar,i)=>'<polyline fill="none" stroke="'+['#047e66','#b55126'][i]+'" stroke-width="1.6" points="'+ar.map((v,t)=>[70+t*950/(h-l),y(v)].join(',')).join(' ')+'"/>').reverse().join('')+'<text x="70" y="224">'+(p=='post'?'2025-09-05':'2021-10-06')+'</text><text x="915" y="224">'+(p=='pre'?'2025-09-05':'2026-12-10')+'</text></svg>';
let head=['策略','年化','相对终值','最大回撤','超过20%次数','至少20%天数','第三仓名义','预留本金','Calmar','年换手'],line=x=>[x.key,pc(x.cagr),pc((1+Number(x.relative))/(1+Number(b.relative))-1),pc(x.dd),x.n20,x.deep,pc(x.thirdUsed),pc(x.reserve),Number(x.calmar).toFixed(2),Number(x.turn).toFixed(2)];
$('pair').innerHTML=table([head,line(b),line(a)]);$('pool').innerHTML=table([head,...rows.sort((m,n)=>n.cagr-m.cagr).map(line)])}
for(let n of ['k','r','c','p'])$(n).onchange=draw;draw()</script></html>"""
if __name__=='__main__':run()

