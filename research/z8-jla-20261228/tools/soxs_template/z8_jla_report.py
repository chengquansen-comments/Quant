"""Read-only JLC61/62 research report with joint attributions."""
from .z8_jla_blocks import *
look=view9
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
                    if ref in (parent,mother) and (rcase(k,ref)/'omit.csv').exists():
                        om[c]={str(json.loads(v['events'])[0][0]):float(v['relative'])>0 and float(v['calmarDelta'])>0 for v in sel('omit',rcase(k,ref),cost=c,count=1)}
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
    return {base:'40／71',anchor:'38／65',parent:'20／32',mother:'19／31'}.get(k) if k in refs else '{groups}／{signals}'.format(**shape9(k))
def stat(k,ph='all',s='normal'):
    return one('rank',key=k,case=s,phase=ph)
def pairmetric(k,m,p='all',fmt=pc):return cell(k,m,p=p,fmt=fmt)
def table0(keys,ph='all'):
    return tbl('版本|组／项|较低 Calmar|主／压 Calmar|指数年化|最大回撤|超20%次数|至少20%天数|总名义',[[k,unit(k),format(float(stat(k,ph)['score']),'.4f'),*[pairmetric(k,n,p=ph,fmt=str if n in ('n20','deep')else num if n=='calmar'else pc)for n in ['calmar','cagr','dd','n20','deep','gross']]]for k in keys])
def omit(k,r,c,top):
    a=sel('omit',rcase(k,r),cost=c)
    q=max(a,key=lambda z:int(z['count']))if top else next(z for z in a if z['best']=='1')
    return pc(q['relative'])
def remaining(k):
    a=rows(single9(k),'single')
    return sum(all(int(z['positive'])for z in a if z['ix']==str(i))for i in range(13))
def create(gs):
    t=['# JLC61 与 JLC62　三仓组合的收益来源与反证',
       '保留正式 JLR96。原始较低 Calmar 排名以 JLC60-V252 领先，同平均敞口下 JLC60-L252 领先，逐段撤销和延迟检验以 JLC60-R 更稳。没有通过全部验收的替代策略。三条路径都保留为已见历史研究，不涉及账户或委托。',
       '## 一　完整组合',
       '2021-10-06 至 2026-12-10，1300 个共同收益期。固定 75000 U 执行，净日收益率复合成指数，不能解释为实际账户逐日增大下单规模。左主右压，沿用 10／30 基点和原费用、资金费及占用、转账模型。取纽约收盘和 UTC 20 时加密信号均完成的时点，沿用北京时间 08 时流程及第三仓次开，分钟行情只用于估算成交。']
    add=t.append;core=refs+trio
    add(table0(core))
    add('排名以较低一档共同收盘 Calmar 为主，门槛另要求两档分别改善。最大回撤为自然日，计入周末。次数按从前高到恢复的独立水下段超过 20% 统计，天数按至少 20% 的自然日累计。主成本下 R 最大回撤为 21.8997%，JLR96 为 21.8985%，原始精度仍有微幅加深。')
    add(tbl('版本|加密许可|V7 防守|增强投票|第三仓定量',[
        ['JLR96','原两类降档','原 guarded','63、126、252','正分强度和原许可'],
        ['JLC38','原两类降档','合并弱势与过热，50线复核','63、126、252','获批本金'],
        ['JLC60-R','原两类降档','保留顶部锁定，统一半仓或现金','63、252','获批本金'],
        ['JLC60-L252','取消相对弱势降档','同 R','252','获批本金'],
        ['JLC60-V252','同 L252','保留原顶部，弱势与过热转 SPY','252','获批本金']]))
    add('L252、V252 仍保留放量破位与背离保护。V252 的非顶部防守在长线上首步 0.45、确认后 0.90，线下留现。R 与 L252 的统一动作按长线位置取一半 SMH 等效或现金。三条均保留原 1.075 倍、12 期连续仓龄、净义务及风险限制。')
    add('## 二　JLC61 四个改动分别贡献多少')
    add('独立交叉加密两种、半导体三种、投票三种、第三仓两种，36 个组合均从头成交。13 个已有编号逐字段复现，新增 23 个诊断编号。对每条候选与 JLR96 的差异，遍历四项改动的 24 种引入顺序，对边际贡献取平均，即 Shapley 分解。每一步先取两档较低 Calmar，再算差。交互由相关改动分摊，不能将一项贡献理解为单独部署的确定增益。')
    labels=['加密降档','V7 防守','增强投票','第三仓定量']
    for p,title in [('all','全窗'),('pre','无 HYPE'),('post','含 HYPE')]:
        add(title+'的较低 Calmar 增量')
        add(tbl('候选|'+'|'.join(labels)+'|合计',[[k,*[format(float(one('shapley',phase=p,key=k,factor=j)['floor']),'+.4f')for j in dimensions],format(float(stat(k,p)['scoreDelta']),'+.4f')]for k in trio]))
    add('L252 和 V252 的 252 期单票在入篮前均有正贡献，入篮后分别拖累较低 Calmar 约 0.23 和 0.20。V252 后段的主要增量来自半导体防守。取消相对弱势降档在 L252 和 V252 的压力成本下分别约少 10.25 和 12.08 个重亏日。小数为 24 种引入顺序的平均结果。')
    add('## 三　回撤是否普遍缩短')
    add(tbl('压力成本|超18%|超19%|超20%|超21%|超22%|至少20%天数|2021年末该段天数|其余天数',[[k,*[one('depth',key=k,cost='stress',phase='all')['N'+str(j)]for j in range(18,23)],met(k,'stress')['deep'],str(n),str(int(met(k,'stress')['deep'])-n)]for k in [parent,*trio]for n in [sum(int(r['days20'])for r in sel('drawdowns',key=k,cost='stress',phase='all')if r['peak'].startswith('2021-11'))]]))
    add('L252 对 JLR96 全期少 15 个重亏日，2021 年末同一段就少 16 天。其余时段合计多一天。2023 年 2 月的一段回撤约 20.017%，略高于统计线，3 月底至 4 月又出现一次。2024 年 4 月也出现额外深回撤。压力成本下达到 20% 的天数短，仍可能有较多独立受损阶段。')
    add(tbl('压力成本|高点日|低点日|恢复日|深度|至少20%天数',[[k,x['peak'],x['low'],x['recover'],format(float(x['depth']),'.3%'),x['days20']]for k in [parent,*trio] for x in sel('drawdowns',key=k,cost='stress',phase='all')if float(x['depth'])>.20]))
    add('## 四　同一执行规模和同一平均敞口')
    add('按各自原规则执行时，三者平均名义不同。配平检验一把相对较高的一侧调低，配平检验二统一对齐原 JYP06 平均总名义。后者复用六套完整成交账本，每档最大差小于 0.10 个百分点，所有组合都重新计算了调拨和成交。')
    add(tbl('策略|主／压平均名义|主／压 Calmar|较低值|年化|最大回撤|超20%次数|至少20%天数',[[k,*[pair(lambda c:fmt(one('pool',key=k,cost=c)[j]))for j,fmt in [('gross',pc),('calmar',num)]],num(min(float(one('pool',key=k,cost=c)['calmar'])for c in cost)),*[pair(lambda c:fmt(one('pool',key=k,cost=c)[j]))for j,fmt in [('cagr',pc),('dd',pc),('n20',str),('deep',str)]]]for k in [base,parent,mother,*trio]]))
    add('共同敞口后，V252 的较低 Calmar 由 14.05 变成 12.88，低于同口径 JLR96 的 12.95。L252 为 13.91，R 为 13.71。调低双核心申请会反过来改变第三仓预算，这不是单纯乘一个收益系数。另用恒定现金混合保持不改原始订单作为补充。')
    add(tbl('候选|对照|调低方|重演终值差|Calmar差|最大回撤差百分点|现金配平终值差',[[k,r,*[pair(lambda c:fmt(one('matches',tcase(k),key=k,ref=r,cost=c)[n]))for n,fmt in [('scaled',str),('relative',pc),('cm',num),('dd',lambda v:num(100*float(v)))]],pair(lambda c:pc(one('cash_match',key=k,ref=r,cost=c,phase='all')['relative']))]for k in trio for r in refs]))
    add('## 五　JLC62 逐段撤回')
    add('按原 13 个共同区段各自恢复一次 JLR96 的全套规则，保留区间外的候选规则以及连续库存。每次核对切换前的整条净值前缀。每段都用主压两档，三条路径合计 78 份结果。下表的胜出要求整个重演窗口相对原 JLR96 同时提高终值和 Calmar。')
    add(tbl('候选|双成本胜出次数|最差重演终值差|最差 Calmar 差|撤最佳段终值差|撤前三段终值差',[[k,str(remaining(k))+'/13',*[pair(lambda c:fmt(min(float(r[j])for r in sel('single',single9(k),cost=c))))for j,fmt in [('relative',pc),('cmDelta',lambda v:format(v,'+.4f'))]],*[pair(lambda c:omit(k,parent,c,w))for w in (False,True)]]for k in trio]))
    add('R 每次撤单段都仍占优，但最小主成本终值优势只有 0.09%，Calmar 差仅 0.0028。撤三段后转负。不同试验共享大量相同历史，13 次通过不能视为 13 个独立样本。对 JLC38 另做最大与前三正段撤回，其余参照保留逐年和事件扣账。')
    add('## 六　分段、执行与风险')
    for ph,label in [('pre','无 HYPE，982 期，至 2025-09-05 收盘'),('post','含 HYPE，318 期，自 2025-09-05 收盘后')]:
        add(label);add(table0(core,ph))
    add('分段只在统计时重置高水位，库存连续。入篮前后的市场环境不同，不能把差异归因于 HYPE。原 DEEP 仅有 20 个共同决策日，集中于 2022 年秋季。')
    add(tbl('版本|原 DEEP 期 V7 净额 U|加密差 U|半导体差 U|第三仓差 U|总差 U|第三仓名义|预留|同预留对现金',[[k,pair(lambda c:integer(role(k,c))),*[cell(k,m,fmt=integer)for m in ['crypto','v7','third','cashDelta']],*[cell(k,m)for m in ['thirdUsed','reserve','thirdVsCash']]]for k in core]))
    add('按 JLR96 原深跌许可日期计算整个半导体仓净现金，计入对应调拨费。其余现金差相对 JLR96。现金对照保留原双核与费用，将第三仓交易替换为同预留的无息现金。')
    add(tbl('版本|终值倍数|Sharpe|Sortino|尾损|上涨捕获|年换手|费用 U|资金费 U|最长水下跨度',[[k,*[cell(k,m,fmt=pc if m in ['es','capture']else integer if m in ['fees','fund','duration']else num)for m in ['multiple','sharpe','sortino','es','capture','turn','fees','fund','duration']]]for k in core]))
    add(tbl('对 JLR96 终值|正常|延迟一期|换仓阻塞|加密减仓半量|第三仓半量|去布油|原生 94 期',[[k,*[cell(k,'relative',s=s)for s in ['normal',*tests]],pair(lambda c:pc(one('native',key=k,ref=parent,cost=c)['relative']))]for k in trio]))
    add('R 在延迟和换仓阻塞下双正，去布油后转负。三者的独立原生窗口均落后。2024-02-29 核心减仓半量及 2025-09-12 额外延迟一期压力成本仍有模拟压力超过 100% 的日期。该指标衡量压力缺口，不能解释为实际爆仓或强平概率。')
    add('## 七　稳健性门槛')
    add(tbl('对 JLR96|126首|126尾|252首|252尾|最大正段|前三占比|有效正段|修正 DSR|扩窗终值差',[[k,*[pair(lambda c:fmt(one('robust',key=k,cost=c,ref=parent)[z]))for z,fmt in [(q,pc)for q in ['126H','126T','252H','252T','top1','top3']]+[('effective',num),('adjusted',pc)]],pair(lambda c:pc(one('wf',target=k,ref=parent,cost=c)['relative']))]for k in trio]))
    add(tbl('候选|邻域通过数|扩窗 Calmar|同期母版|综合门槛',[[v['key'],str(v['neighborsPassed'])+'/'+str(v['neighborsTotal']),pair(lambda c:num(one('wf',target=v['key'],ref=parent,cost=c)['calmar'])),pair(lambda c:num(one('wf',target=v['key'],ref=parent,cost=c)['base'])),v['verdict']]for v in gs if v['ref']==parent]))
    add('邻域为仅改变一项、其他三项完全相同的六个结构。须至少 70% 同时胜出。非重叠 Calmar 胜率两端各需 60%，正贡献最大区间和前三上限为 30% 和 60%，DSR 下限为 95%。按双成本较低 Calmar 排名，历史族 663 条，去重后 638 条的六／八块 PBO 为 80.00%／62.86%，高于 20%。这衡量试验族的选择风险，不是个别版本的失败概率。')
    add('从 504 期开始按 126 期扩窗复核，留 1 期隔离。事后在组合矩阵中滚动选优的双成本拼接 Calmar 均低于选择不变的正式 JLR96，固定 R 则略高。这些样本已经用于探索，独立前瞻为零。')
    add(tbl('候选|区块长度|较低 Calmar 胜出|两档同时胜出|较低 Calmar 差 2.5% 分位|中位|97.5% 分位',[[r['key'],r['length'],pc(r['floorWin']),pc(r['dualWin']),*[num(r[j])for j in ['low','median','high']]]for r in rows(samples9,'sensitivity')]))
    add('事后补充的配对循环区块重抽，在前后两个阶段各自抽样，按原长度拼接，每种长度 2000 次。各版本、成本使用完全相同的抽样索引，不跨块重算仓位。这是对历史顺序和抽样的敏感性诊断，不表示未来盈利概率，不能替代独立前瞻。')
    add('## 八　决定')
    add('R 优先观察，重点核对后续独立风险段和非布油时段的资金转移。L252 保留作较低深回撤天数的对照，同时监测跨线次数。V252 留作高名义上限对照。不能因 V252 在已见全窗排名领先而替换正式版。当前未启用真实检阅变更、委托或自动升级。')
    add('## 九　策略编号和完整组合')
    add(tbl('对照|版本',[[k,version(k)]for k in refs]))
    add(tbl('策略|编号|组／项|加密|半导体|投票|第三仓|来源',[[k,version(k),unit(k),*a,'既有重演'if k not in newkeys else '新增消融']for k,a in family9.items()]))
    add('JLC61 与 JLC62 为研究批次，三条原候选保持原编号。新增组合只用于机制诊断，未把历史表现较好的单元自动列为新优胜者。')
    return '\n\n'.join(t)+'\n'
def run():
    locked=[*archives,*map(single9,trio),auditdir,samples9,tcase(trio[1]),rcase(trio[1],parent),rcase(trio[1],mother)]
    seals={f.name:verified(f)for f in locked}
    for k in trio:
        for d0 in [tcase(k),rcase(k,parent),rcase(k,mother)]:verified(d0)
    gs=gates()
    assert all(q['verdict']!='通过' for q in gs)
    assert all(q['ok']=='1'for k in trio for q in rows(tcase(k),'matches'))
    vs=[goal(k,r)for k in trialkeys for r in refs]
    md=create(gs)
    body=page.replace('REPORT',render(md)).replace('PACK',json.dumps(panel(),separators=(',',':'),ensure_ascii=False,allow_nan=False))
    f=reportdir
    lock9(f,'report',family9,dict(checks=trio,bindings=seals.copy(),method=criteria9),locked)
    rowsave(f,'gates.csv',gs);rowsave(f,'goals.csv',vs)
    atomic_write(f/'report.md',md.encode())
    atomic_write(f/'state.json',canonical(dict(goal='R、L252、V252 的独立机制、同敞口与跨段证据',status='不晋升',controls=refs,completed=seals.copy(),observations=trio,negative='高分对敞口和路径敏感。L252重亏天数的改善集中在2021年末。R受布油和多事件影响。',next='跟踪新独立风险段和非布油行情，冻结当前候选，不继续在已见窗口上选参。',orders=False,forward=0)))
    atomic_write(f/'variants.json',canonical(dict(models={version(k):dict(params=v,count=shape9(k),prior=k not in newkeys)for k,v in family9.items()},controls=refs,live=False)))
    finish(f,dict(orders=False,qualified=[],forward=0));seals[f.name]=verified(f)
    path=cat(f);atomic_write(path/'JLA.html',body.encode())
    atomic_write(path/'JLA.binding.json',canonical(dict(seals=seals,report=digest(f/'report.md'),state=digest(f/'state.json'),config=digest(f/'variants.json'),html=digest(path/'JLA.html'))))
    print(seals[f.name],len(md),len(body),flush=True)
def panel():
    curves={}
    for k in refs+trialkeys:
        for c in cost:curves[k+c]=[round(n/size,7)for n in look(c,k)['cal']]
    data0=[{key:a[key]for key in ('key','cost','phase','cagr','dd','n20','deep','thirdUsed','reserve','calmar','turn','relative')}for a in sel('metrics',case='normal',ref=parent)]
    return dict(units={k:unit(k)for k in refs+trialkeys},curves=curves,rows=data0,models=refs+trialkeys,bounds={ph:[int(funds.core.days[x]-funds.core.days[0]) for x in (l,h)]for ph,l,h in spans},impact=rows(auditdir,'shapley'),cases={k:rows(single9(k),'single')for k in trio})
page="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>JLC61–62 精简研究　双成本 Calmar</title><style>
body{background:#f2f5f4;color:#172e35;font:16px/1.7 system-ui,"Microsoft Yahei";margin:0}main{margin:auto;max-width:1130px;padding:24px}article,header{background:white;padding:24px;border-radius:16px;margin-bottom:20px}header{background:#153e46;color:white}h1{margin:8px 0}h3{color:#086451;font-size:21px}select{padding:7px 10px;margin:5px;border:1px solid #b6cdca;border-radius:6px;font-size:15px}table{border-collapse:collapse;font-variant-numeric:tabular-nums;width:100%;font-size:14px}section{overflow:auto}td{white-space:nowrap;text-align:right;border-bottom:1px solid #e8eeee;padding:7px 10px}tr:first-child{background:#ddeeea;font-weight:bold;position:sticky;top:0}td:first-child{text-align:left}small{color:#586b73}b{color:#047e66}i{color:#b55126}#pool{max-height:375px}svg{width:100%}text{fill:#567;font-size:15px}p{max-width:920px}tr:hover{background:#edf8f5}@media(max-width:600px){article,main,header{padding:12px}h1{font-size:24px}}</style>
<main><header>三仓研究　／　2026.12.28　／　已见历史<h1>三条候选的收益来自哪里？</h1>JLC59 在 14 条历史路径逐字段对齐。规则改动按主压较低 Calmar 排名。</header>
<article><label>候选<select id="k"></select></label><label>对照<select id="r"></select></label><label>成本<select id="c"><option value="main">主成本</option><option value="stress">压力成本</option></select></label><label>期间<select id="p"><option value="all">完整历史</option><option value="pre">无 HYPE</option><option value="post">含 HYPE</option></select></label>
<div id="title"></div><div id="svg"></div><section id="pair"></section>
<small>图中虚线标记 20% 回撤。切换成本只改变回撤曲线和单档指标，排名同时使用两档。相对终值以所选对照为准。日历峰值按所选期间重新计算。</small>
<h3 id="fac"></h3><section id="impact"></section><section id="om"></section><details><summary>全部路径按所选期间的双成本 Calmar 下限排序</summary><section id="pool"></section></details></article><article>REPORT</article></main>
<script>
const d=PACK,$=n=>document.getElementById(n),pc=n=>(100*n).toFixed(2)+'%',table=a=>'<table>'+a.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</table>';
for(let n of ['k','r'])$(n).innerHTML=(n=='r'?d.models.slice(0,4):d.models.slice(4)).map(t=>'<option>'+t+'</option>').join('');
$('k').value='JLC60-R';$('r').value='JLR96';
function draw(){
const [k,r,c,p]=['k','r','c','p'].map(n=>$(n).value),[l,h]=d.bounds[p],rows=d.rows.filter(m=>m.phase==p&&m.cost==c),a=rows.find(x=>x.key==k),b=rows.find(x=>x.key==r);
const score=n=>Math.min(...d.rows.filter(m=>m.phase===p&&m.key===n).map(x=>Number(x.calmar)));
const rank=[...rows].sort((a,b)=>score(b.key)-score(a.key));
const dd=[k,r].map(n=>{let top=0;return d.curves[n+c].slice(l,h+1).map(v=>{top=Math.max(top,v);return 1-v/top})}),z=Math.max(.24,...dd.flat()),y=v=>20+175*v/z;
$('title').innerHTML='<h3>双成本较低 Calmar　<b>'+k+'　'+score(k).toFixed(4)+'</b>　<i>'+r+'　'+score(r).toFixed(4)+'</i></h3>';
$('svg').innerHTML='<svg viewBox="0 0 1040 232"><path d="M70 20H1020" stroke="#d6dedf"/><path d="M70 '+y(.2)+'H1020" stroke="#b76239" stroke-dasharray="5 5"/><text x="5" y="24">0%</text><text x="5" y="'+(y(.2)+4)+'">−20%</text>'+dd.map((ar,i)=>'<polyline fill="none" stroke="'+['#047e66','#b55126'][i]+'" stroke-width="1.6" points="'+ar.map((v,t)=>[70+t*950/(h-l),y(v)].join(',')).join(' ')+'"/>').reverse().join('')+'<text x="70" y="224">'+(p=='post'?'2025-09-05':'2021-10-06')+'</text><text x="915" y="224">'+(p=='pre'?'2025-09-05':'2026-12-10')+'</text></svg>';
let head=['策略','组／项','较低 Calmar','年化','相对终值','最大回撤','超过20%次数','至少20%天数','第三仓名义','预留本金','Calmar','年换手'],line=x=>[x.key,d.units[x.key],score(x.key).toFixed(4),pc(x.cagr),pc((1+Number(x.relative))/(1+Number(b.relative))-1),pc(x.dd),x.n20,x.deep,pc(x.thirdUsed),pc(x.reserve),Number(x.calmar).toFixed(2),Number(x.turn).toFixed(2)];
$('pair').innerHTML=table([head,line(b),line(a)]);$('pool').innerHTML=table([head,...rank.map(line)]);
let inc=d.impact.filter(t=>t.key===k&&t.phase===p),labels={crypto:'加密降档',semi:'半导体防守',votes:'增强投票',third:'第三仓定量'};
$('fac').innerHTML=inc.length?'相对 JLR96 的贡献分摊':'选择 JLC60-R、JLC60-L252 或 JLC60-V252 可查看归因';
$('impact').innerHTML=inc.length?table([['规则','较低 Calmar 贡献','当前成本 Calmar 贡献','重亏天数贡献','现金贡献 U'],...inc.map(t=>[labels[t.factor],Number(t.floor).toFixed(4),Number(t[c+'_calmar']).toFixed(4),Number(t[c+'_days']).toFixed(2),Math.round(t[c+'_cash'])])]):'';
$('om').innerHTML=inc.length&&p==='all'?'<h3>逐段恢复 JLR96 后，完整路径相对 JLR96 的表现</h3>'+table([['开始','结束','终值差','Calmar 差','最大回撤','重亏天数'],...d.cases[k].filter(t=>t.cost===c).map(t=>[t.first,t.last,pc(t.relative),Number(t.cmDelta).toFixed(4),pc(t.dd),t.deep])]):'';
}
for(let n of ['k','r','c','p'])$(n).onchange=draw;draw()</script></html>"""
if __name__=='__main__':run()




