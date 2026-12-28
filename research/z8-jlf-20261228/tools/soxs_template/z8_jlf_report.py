"""Exhibit the return, occupancy, missed upside and survival tradeoffs independently."""
from .z8_jlf_audit import *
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
                    if ref==parent and (rcase(k)/'omit.csv').exists():
                        om[c]={str(json.loads(v['events'])[0][0]):float(v['relative'])>0 and float(v['calmarDelta'])>0 for v in sel('omit',rcase(k),cost=c,count=1)}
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
            valid=bool(goal(k,ref)['originalLimits'])
            z=gate0.decide(win,dsr,pbo,checks,matched,delay,cm(k),complete=True,independent_events=ev,omissions=om or None,walk_forward=wf,forward=None,original_limits=valid and nohit)
            out.append(dict(key=k,ref=ref,verdict=z['status'],**z['gates'],zero_gap=nohit,neighborsPassed=sum(checks),neighborsTotal=len(checks),qualified=False))
    return out

def role(k,c,n='DEEP'):
    return float(one('role',key=k,cost=c,phase='all',state=n)['V'])
def goal(k,ref):
    a=one('screen',key=k)
    q={n:int(all(float(met(k,c)[field])*direction>=float(met(ref,c)[field])*direction-1.e-10 for c in cost))for n,field,direction in [('annual','cagr',1),('maxdd','dd',-1)]}
    q.update({n:int(all(int(met(k,c)[j])<int(met(ref,c)[j])for c in cost))for n,j in [('fewer','n20'),('shorter','deep')]})
    q.update(deepV=int(all(role(k,c)>=role(ref,c)-1.e-8 for c in cost)),caps=int(a['inside']),bothCalmar=int(all(float(met(k,c)['calmar'])>float(met(ref,c)['calmar'])+1.e-10 for c in cost)))
    return dict(key=k,ref=ref,originalLimits=int(q['caps']and q['annual']and q['maxdd']),groups=a['groups'],signals=a['signals'],**q)
def unit(k):
    return {base:'40／71',anchor:'38／65',parent:'20／32'}.get(k) if k in refs else '{groups}／{signals}'.format(**size6(allparams[k]))
def stat(k,ph='all',s='normal'):
    return one('rank',key=k,case=s,phase=ph)
def pairmetric(k,m,p='all',fmt=pc):return cell(k,m,p=p,fmt=fmt)
def table0(keys,ph='all'):
    return tbl('版本|组／项|较低 Calmar|主／压 Calmar|指数年化|最大回撤|超20%次数|至少20%天数|总名义',[[k,unit(k),format(float(stat(k,ph)['score']),'.4f'),*[pairmetric(k,n,p=ph,fmt=str if n in ('n20','deep')else num if n=='calmar'else pc)for n in ['calmar','cagr','dd','n20','deep','gross']]]for k in keys])
def report6(gs):
    t=['# JLR96　存量风险、势能衰减与利润保护',
      '以两档共同收盘 Calmar 中的较低值排名。JLS62-C 在已见历史领先，但主成本、同平均敞口、重亏时长和跨期验证存在反证。保留 JLR96 为研究母版，正式 JYP06 不变，没有通过全部验收的版本。无新委托、无独立前瞻。','## 一　同一完整组合',
      '2021-10-06 至 2026-12-10，共 1300 个共同收益期。固定 75000 U 执行，扣费后的逐期收益按比例复合成指数。左主右压，沿用 10／30 基点、资金费、调拨费、原有压力与成交模型。纽约实际收盘和 UTC 20 时加密日线都完成后决策，沿用北京 08 时与第三仓次开，分钟只估成交。长历史含代理，另列 94 期原生合约模拟。']
    add=t.append
    core=refs+['JLS61-None',*mains,'JLS62-C0',*watch6]
    add(table0(core))
    add('排序不以年化或平均值替代较低一档。验收更严格，要求同窗主、压 Calmar 分别提高，年化不降、日历最大回撤不增及完整稳健性通过。共同收盘 Calmar 与自然日最大回撤分列。日历次数按从峰值到恢复的独立区段，超过 20% 计一次，深度天数统计至少 20% 的自然日。')
    add('## 二　JLS61 先拆损失')
    def cash(ph,pct,field,fmt):
        return pair(lambda c:fmt(one('summary',attr,phase=ph,worstPct=pct,sleeve='all',cost=c)[field]))
    add(tbl('样本|实际累计净额 U|当期新增贡献 U|撤新增后净额 U|留存占比|V7 分腿替代占比',[[title,*[cash(ph,pct,n,integer if n in ('actual','increment','noAdd')else pc)for n in ['actual','increment','noAdd','share','altShare']]]for ph,pct,title in [('all',1,'最差13期'),('all',5,'最差65期'),('pre',5,'无HYPE最差5%'),('post',5,'含HYPE最差5%'),('all',100,'全窗累计')]]))
    add('每个共同期从 JLR96 原期初库存独立出发。加密去掉期间发生的买入成交及其手续费、资金费，保留不超过旧库存的卖出。第三仓去掉次开新增的收益、费用和对应占用成本。V7 长窗按整仓净收益与持仓压力的新增比例切分，再用三腿调整价差替代新增贡献。两种估计都保留原有调拨。余项包括已有仓位、退出及其余费用，不能当作精确的逐笔旧仓因果损失。最差期按原组合事后排序，两个分段各自重选，以上金额不能拼成连续策略。')
    add(tbl('停加班次|主／压 Calmar|年化|日历回撤|20%次数|20%天数',[[k,*[pair(lambda c:fmt(one('stop',key=k,phase='all',cost=c)[m]))for m,fmt in [('calmar',num),('cagr',pc),('dd',pc),('n20',str),('deep',str)]]]for k in cohorts]))
    add('连续检验将 1300 期按序号除以 5 的余数分为五班。每条路径固定 260 个决策暂停新增，其他时点照常重建。保留旧单义务，第三仓只退不买，V7 限制总目标压力不超开账实仓压力，允许内部换腿。全部五条路径的较低 Calmar 都低于母版。它们不是五份独立行情。')
    add('## 三　机制与反证')
    add('JLS62 以现有持仓上一次浮盈创新高后的停滞时间替代均龄，未出现正浮盈沿用原年龄。按原压力权重在每个核心内汇总。中心 12 期，6 至 18 期用平滑曲线从零增到 25% 的留存折扣。浮盈恢复创新高后分步恢复。不因持有盈利趋势本身而自动收紧。')
    add('JLS63 用每腿已回吐的正浮盈合计，除以峰值浮盈合计加当前压力名义。负浮盈只将原正浮盈归零，未盈利的持仓没有可保护利润。按此比例调整最高 25% 的存量折扣。Peak 只以峰值为分母，Red 加入跌穿成本的亏损。')
    add('JLS64 用原分档压力模型合并收盘实仓、在途买单及第三仓已占用与计划承诺的并集。预计损失率从 60% 到 80% 逐渐提高留存折扣。超过原硬上限的审批仍优先，减仓未完成不释放本金。主版第三仓有旧持仓时压力从未触及启动线。追加将起点降至 40% 才有覆盖，不能宣称主版已验证三仓同步收缩。')
    add('三者均沿用原信号、资产篮子、投票、半导体方向和交易时钟。只作用于同向重叠持仓，V7 依原杠杆工具压力比例统一折算。单期折扣变化最多 12.5 点，触发解除后只回到当前许可。持仓消失则清空对应状态。C 和 V 是只替换加密或半导体的单项，其余仓沿用 JLR96。两个独立输入的联合对照取消增强投票并平分，保留 20 组 32 项上限。')
    add(table0(['JLS61-Flat','JLS61-10','JLS61-14','JLS62-V','JLS63-V','JLS64-C','JLS64-V','JLS64-Core','JLS64-Third','JLS64-Shared','JLS64-T40']))
    add(tbl('版本|加密折扣均值|V7折扣均值|第三仓减量期数|深跌 V7 净额 U|第三仓名义|预留本金',[[k,*[pair(lambda c:pc(one('state',key=k,phase='all',sleeve=sl,cost=c)['avg']))for sl in ['crypto','V7']],pair(lambda c:one('state',key=k,phase='all',sleeve='V7',cost=c)['third']),pair(lambda c:integer(role(k,c))),cell(k,'thirdUsed'),cell(k,'reserve')]for k in ['JLS61-None',*mains,*watch6,'JLS64-Shared','JLS64-T40']]))
    add('## 四　HYPE 入篮前后')
    for ph,title in [('pre','无 HYPE 的 982 期，截至 2025-09-05 收盘'),('post','含 HYPE 的 318 期，从 2025-09-05 收盘后开始')]:
        add(title);add(table0(core,ph))
    add('分段保留原库存，只在统计时重置峰值。时期与篮子同时变化，不能把差异归因给 HYPE。原 DEEP 样本仅集中在 2022 年秋季的 20 个决策日，含 HYPE 段没有独立深跌验证。')
    add('## 五　执行和等敞口')
    add(tbl('版本|终值倍数|Sharpe|Sortino|尾损|上涨捕获|年换手|费用 U|资金费 U|相同预留下第三仓相对现金',[[k,*[cell(k,m,fmt=pc if m in ['es','capture','thirdVsCash']else integer if m in ['fees','fund']else num)for m in ['multiple','sharpe','sortino','es','capture','turn','fees','fund','thirdVsCash']]]for k in core]))
    add(tbl('版本|原深跌 V7 净额 U|加密净差 U|V7 净差 U|第三仓净差 U|现金总差 U|最长水下跨度|回撤15%天数',[[k,pair(lambda c:integer(role(k,c))),*[cell(k,m,fmt=integer)for m in ['crypto','v7','third','cashDelta','duration','time15']]]for k in core]))
    add('上涨捕获及下列情景相对同条件 JLR96。半导体净金额含相应调拨费用。现金对照保留双核和原有费项，将第三仓交易换成同等预留的无息现金。')
    add(tbl('相对终值|正常|延迟一期|换仓阻塞|加密减仓半量|第三仓半量|剔除布油|原生94期',[[k,*[cell(k,'relative',s=s)for s in ['normal',*tests]],pair(lambda c:pc(one('native',key=k,ref=parent,cost=c)['relative']))]for k in retest]))
    add(tbl('审批压力|正常峰值|常态越线|延迟越线|阻塞越线|加密减半越线|更保守未净额越线',[[k,cell(k,'authMax'),*[cell(k,'authHits',s=s,fmt=str)for s in ['normal','single','stuck','half']],cell(k,'uncutHits',fmt=str)]for k in refs+retest]))
    add('压力值来自冲击模型和历史分档近似，100% 越线是风险缺口，不是实际强平或概率。订单审批与未净额情景分别列示。')
    add(tbl('版本|对照|匹配终值差|Calmar差|日历回撤差百分点|匹配后20%次数|对照20%次数|现金配平终值差',[[k,r,*[pair(lambda c:fmt(one('matches',tcase(k),key=k,ref=r,cost=c)[n]))for n,fmt in [('relative',pc),('cm',num),('dd',lambda v:num(100*float(v))),('events',str),('baseEvents',str)]],pair(lambda c:pc(one('cash_match',key=k,ref=r,cost=c,phase='all')['relative']))]for k in retest for r in refs]))
    add('实际配平对平均总名义较高的一侧缩小双核输入，每次重新成交，最多四次，误差不超过 0.10 个百分点。由于资金回流和风险审批会改变路径，另列原成交与无息现金的恒定混合。两者均只作事后归因。')
    add('2023-11-10 常态模拟中，JLS62-C 已持加密约占权益 142%，已持 V7 约 39%。在次收盘前的下单审批点，两档冲击压力达到 102.21%／102.16%。JLR96 两档常态峰值分别为 97.65%／97.03%。同一风险日期也出现在取消加密仓龄的 C0，对新状态机缺少独立支持。')
    add('## 六　抗过拟合与选择代价')
    add(tbl('对 JLR96|126首|126尾|252首|252尾|最大正段|前三占比|修正DSR|扩窗终值差',[[k,*[pair(lambda c:pc(one('robust',key=k,cost=c,ref=parent)[z]))for z in ['126H','126T','252H','252T','top1','top3','adjusted']],pair(lambda c:pc(one('wf',target=k,ref=parent,cost=c)['relative']))]for k in retest]))
    def omit(k,c,top):
        a=sel('omit',rcase(k),cost=c)
        q=max(a,key=lambda z:int(z['count']))if top else next(z for z in a if z['best']=='1')
        return pc(q['relative'])
    add(tbl('版本|撤最佳后终值差|撤前三后终值差|双成本胜出邻档|结果',[[k,*[pair(lambda c:omit(k,c,w))for w in [False,True]],*[str(v['neighborsPassed'])+'/'+str(v['neighborsTotal'])for v in gs if v['key']==k and v['ref']==parent],'不通过']for k in retest]))
    add('按 13 个预先合并的事件段计算相对母版的净对数财富增量。各成本的最佳段交叉撤回，另撤各自前三正段。若不足三段，只撤已有正段。对应时段退回母版规则，库存、报价、保护和结算状态连续。全期撤回需逐项复原母版。对另外两条基线保留事件和逐年扣账，不将其当成政策重演。')
    add(tbl('选择族|路径数|六块 PBO|八块 PBO',[[title,one('pbo',scope=k,blocks=8)['versions'],*[pc(one('pbo',scope=k,blocks=n)['pbo'])for n in [6,8]]]for k,title in [('new','本轮含三基线'),('newUnique','本轮经济去重'),('history','合并历史含停加仓诊断'),('unique','累计经济去重')]]))
    add('PBO 上限 20%，DSR 至少 95%，非重叠 Calmar 胜率两端均至少 60%，正增益最大段及前三分别至多 30% 和 60%，相邻参数至少 70%。DSR 针对绝对收益，不保证增量。504 期后每 126 期扩窗，留一期隔离。固定版本和滚动选模分列。所有轮次都接触过相同历史，不能把扩窗复算当成独立前瞻。')
    add(tbl('滚动选择|相对母版终值|Calmar|母版 Calmar',[[label,*[pair(lambda c:fmt(one('wf',target=k,ref=parent,cost=c)[m]))for m,fmt in [('relative',pc),('calmar',num),('base',num)]]]for k,label in [('pick','仅从新族选择'),('retain','允许保留母版')]]))
    add('## 七　结论与边界')
    add('JLS62-C 在 2023-10-23 至 2024-01-24 的区段对结果影响最大。撤销这一段后终值相对母版为 −2.18%／−0.99%。其较低 Calmar 领先幅度小，去掉加密均龄而维持 V7 时钟的简单对照已经接近。保留原规则，停止在这一段寻优。')
    add('所有有效路径均保留在完整族。首轮 JLS61-10 和 JLS61-14 的原年龄参数未传到旧控制器，产生了与 JLR96 相同的两条重复路径。原文件仅用于复核，独立 ages-r1 批次按预设 10 和 14 期重演，并与原引擎仅改 h、V7 审批线仍为 95% 的账本逐项核对。首轮未将仅提高较低一档的路径指定为优胜；另行冻结的加密单项及邻域只作事后审查。')
    add('## 八　冻结版本和参数')
    add(tbl('基线|编号',[[k,version(k)]for k in refs]))
    add(tbl('策略或诊断|编号|组／项|信号|范围|中心|最大折扣|压力起点',[[k,version(k),unit(k)if k in allparams else '诊断',a['signal'],a['scope'],a['h'],pc(a['depth']),pc(a['lo'])if a['signal']in ('pool','tight')else '—']for k,a in (allparams|cohorts).items()]))
    add('Z8.JLS61@0.1.0 逐期撤新增和 Z8.JLS61-Vpx@0.1.0 分腿估算均不列入策略排名。参数表中的中心和折扣仅在对应信号生效时使用。')
    return '\n\n'.join(t)+'\n'
def run():
    f=reportdir;links=paths0+[auditdir]
    seals={x.name:verified(x)for x in links}
    gs=gates();vs=[goal(k,r)for k in trialkeys for r in refs]
    assert not any(t['verdict']=='通过'for t in gs)
    assert all(t['ok']=='1'for k in retest for t in rows(tcase(k),'matches'))
    report=report6(gs)
    body=page.replace('REPORT',render(report)).replace('PACK',json.dumps(panel(),separators=(',',':'),ensure_ascii=False,allow_nan=False))
    lock6(f,'report',allparams|cohorts,dict(checks=retest,bindings=seals.copy(),variants=definitions,follow=supplement),links)
    rowsave(f,'gates.csv',gs);rowsave(f,'goals.csv',vs)
    atomic_write(f/'report.md',report.encode())
    atomic_write(f/'state.json',canonical(dict(goal='JLR96存量、势能与利润保护。优先双成本较低Calmar。',status='历史下限领先，不满足量化验收',benchmarks=refs,completed=seals.copy(),observations=watch6,negative='统一时钟提高敞口，深回撤延长。加密单项有压力缺口，对单段和配平敏感。',next='冻结现有比较并跟踪新行情。先研究原仓龄达到限额前的留存库存风险，保留V7保护。',forward=0,orders=False)))
    atomic_write(f/'variants.json',canonical(dict(models={version(k):dict(params=v,route=spec6(v),count=size6(v))for k,v in (allparams|cohorts).items()},controls=refs,repair=keys6,live=False)))
    finish(f,dict(orders=False,qualified=[],forward=0));seals[f.name]=verified(f)
    path=cat(f);atomic_write(path/'JLF.html',body.encode())
    atomic_write(path/'JLF.binding.json',canonical(dict(seals=seals,report=digest(f/'report.md'),state=digest(f/'state.json'),config=digest(f/'variants.json'),html=digest(path/'JLF.html'))))
    print(seals[f.name],len(report),len(body),flush=True)
def panel():
    curves={}
    for k in refs+trialkeys:
        for c in cost:curves[k+c]=[round(n/size,7)for n in look(c,k)['cal']]
    data0=[{key:a[key]for key in ('key','cost','phase','cagr','dd','n20','deep','thirdUsed','reserve','calmar','turn','relative')}for a in sel('metrics',case='normal',ref=parent)]
    return dict(curves=curves,rows=data0,models=refs+trialkeys,bounds={ph:[int(funds.core.days[x]-funds.core.days[0]) for x in (l,h)]for ph,l,h in spans})
page="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>JLS61 至 JLS64　双成本 Calmar</title><style>
body{background:#f2f5f4;color:#172e35;font:16px/1.7 system-ui,"Microsoft Yahei";margin:0}main{margin:auto;max-width:1130px;padding:24px}article,header{background:white;padding:24px;border-radius:16px;margin-bottom:20px}header{background:#153e46;color:white}h1{margin:8px 0}h3{color:#086451;font-size:21px}select{padding:7px 10px;margin:5px;border:1px solid #b6cdca;border-radius:6px;font-size:15px}table{border-collapse:collapse;font-variant-numeric:tabular-nums;width:100%;font-size:14px}section{overflow:auto}td{white-space:nowrap;text-align:right;border-bottom:1px solid #e8eeee;padding:7px 10px}tr:first-child{background:#ddeeea;font-weight:bold;position:sticky;top:0}td:first-child{text-align:left}small{color:#586b73}b{color:#047e66}i{color:#b55126}#pool{max-height:375px}svg{width:100%}text{fill:#567;font-size:15px}p{max-width:920px}tr:hover{background:#edf8f5}@media(max-width:600px){article,main,header{padding:12px}h1{font-size:24px}}</style>
<main><header>三仓研究　／　2026.12.28　／　已见历史<h1>存量风险与浮盈保护</h1>全窗按双成本中较低的 Calmar 排名。JLS62-C 略高，等敞口和事件撤回没有确认增益。</header>
<article><label>候选<select id="k"></select></label><label>对照<select id="r"></select></label><label>成本<select id="c"><option value="main">主成本</option><option value="stress">压力成本</option></select></label><label>期间<select id="p"><option value="all">完整历史</option><option value="pre">无 HYPE</option><option value="post">含 HYPE</option></select></label>
<div id="title"></div><div id="svg"></div><section id="pair"></section>
<small>图中虚线标记 20% 回撤。切换成本只改变回撤曲线和单档指标，排名同时使用两档。相对终值以所选对照为准。日历峰值按所选期间重新计算。</small>
<details><summary>全部路径按所选期间的双成本 Calmar 下限排序</summary><section id="pool"></section></details></article><article>REPORT</article></main>
<script>
const d=PACK,$=n=>document.getElementById(n),pc=n=>(100*n).toFixed(2)+'%',table=a=>'<table>'+a.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</table>';
for(let n of ['k','r'])$(n).innerHTML=(n=='r'?d.models.slice(0,3):d.models.slice(3)).map(t=>'<option>'+t+'</option>').join('');
$('k').value='JLS62-C';$('r').value='JLR96';
function draw(){
const [k,r,c,p]=['k','r','c','p'].map(n=>$(n).value),[l,h]=d.bounds[p],rows=d.rows.filter(m=>m.phase==p&&m.cost==c),a=rows.find(x=>x.key==k),b=rows.find(x=>x.key==r);
const score=n=>Math.min(...d.rows.filter(m=>m.phase===p&&m.key===n).map(x=>Number(x.calmar)));
const rank=[...rows].sort((a,b)=>score(b.key)-score(a.key));
const dd=[k,r].map(n=>{let top=0;return d.curves[n+c].slice(l,h+1).map(v=>{top=Math.max(top,v);return 1-v/top})}),z=Math.max(.24,...dd.flat()),y=v=>20+175*v/z;
$('title').innerHTML='<h3>双成本较低 Calmar　<b>'+k+'　'+score(k).toFixed(4)+'</b>　<i>'+r+'　'+score(r).toFixed(4)+'</i></h3>';
$('svg').innerHTML='<svg viewBox="0 0 1040 232"><path d="M70 20H1020" stroke="#d6dedf"/><path d="M70 '+y(.2)+'H1020" stroke="#b76239" stroke-dasharray="5 5"/><text x="5" y="24">0%</text><text x="5" y="'+(y(.2)+4)+'">−20%</text>'+dd.map((ar,i)=>'<polyline fill="none" stroke="'+['#047e66','#b55126'][i]+'" stroke-width="1.6" points="'+ar.map((v,t)=>[70+t*950/(h-l),y(v)].join(',')).join(' ')+'"/>').reverse().join('')+'<text x="70" y="224">'+(p=='post'?'2025-09-05':'2021-10-06')+'</text><text x="915" y="224">'+(p=='pre'?'2025-09-05':'2026-12-10')+'</text></svg>';
let head=['策略','较低 Calmar','年化','相对终值','最大回撤','超过20%次数','至少20%天数','第三仓名义','预留本金','Calmar','年换手'],line=x=>[x.key,score(x.key).toFixed(4),pc(x.cagr),pc((1+Number(x.relative))/(1+Number(b.relative))-1),pc(x.dd),x.n20,x.deep,pc(x.thirdUsed),pc(x.reserve),Number(x.calmar).toFixed(2),Number(x.turn).toFixed(2)];
$('pair').innerHTML=table([head,line(b),line(a)]);$('pool').innerHTML=table([head,...rank.map(line)])}
for(let n of ['k','r','c','p'])$(n).onchange=draw;draw()</script></html>"""
if __name__=='__main__':run()


