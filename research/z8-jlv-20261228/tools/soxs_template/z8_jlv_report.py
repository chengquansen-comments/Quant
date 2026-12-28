"""Exhibit the return, occupancy, missed upside and survival tradeoffs independently."""
from .z8_jlv_validation import *
retest,paths0=reviewed()
paths0=paths0+[rcase('JLC60-R',parent),rcase('JLC56-cool'),rcase('JLC56-cool',parent)]
look=readall
from . import z8_jlv_ledger as compactledger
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
    return {base:'40／71',anchor:'38／65',parent:'20／32',mother:'19／31'}.get(k) if k in refs else '{groups}／{signals}'.format(**shape8(k))
def stat(k,ph='all',s='normal'):
    return one('rank',key=k,case=s,phase=ph)
def pairmetric(k,m,p='all',fmt=pc):return cell(k,m,p=p,fmt=fmt)
def table0(keys,ph='all'):
    return tbl('版本|组／项|较低 Calmar|主／压 Calmar|指数年化|最大回撤|超20%次数|至少20%天数|总名义',[[k,unit(k),format(float(stat(k,ph)['score']),'.4f'),*[pairmetric(k,n,p=ph,fmt=str if n in ('n20','deep')else num if n=='calmar'else pc)for n in ['calmar','cagr','dd','n20','deep','gross']]]for k in keys])
def delta(k,c,r,j):
    column={'annualDelta':'cagr','cmDelta':'calmar','ddDelta':'dd','cashDelta':'cash'}[j]
    return float(met(k,c)[column])-float(met(r,c)[column])
def report(gs):
    core=[*refs,*main8,'JLC56-spread','JLC56-cool','JLC60-R','JLC60-V252','JLC60-X252']
    focus=[*refs,'JLC56-cool','JLC60-R','JLC60-V252','JLC60-X252']
    t=['# 三仓精简　JLC56 至 JLC60',
       '正式 JLR96 保留。72 个改动决策的版本中，JLC60-V252 的较低 Calmar 最高。跨期与等敞口复核不支持替换母版。JLC60-R 保留为兼顾风险与简化的观察项。JLC59 在计算层实现可验证的简化。未更改实际登记、仓位或交易。',
       '## 一　主项与组合对比',
       '历史从 2021-10-06 至 2026-12-10，1300 个共同收益期。固定 75000 U 执行，扣费净收益按比例复合为指数，现金损益单独累计。左主右压，沿用 10／30 基点、资金费、承诺余额和调拨费用。纽约实际收盘和 UTC 20 时加密日线均完成后决策，北京 08 时挂单与第三仓次开不变，分钟数据仅估算成交。长历史含半导体代理，原生 94 期另起账。']
    add=t.append
    add(table0(core))
    add('以共同收盘两档 Calmar 中较低者排序，验收要求各自改善。最大回撤按自然日，超过 20% 的次数从前高到恢复只算一段。天数为达到 20% 的自然日。精简目标为 18 组 28 项。19 组 29 项的观察方案单列。所有分仓共用一套本金。')
    add('JLC60-V252 保留顶部锁定。非顶部出现相对弱势或过热时，长线上改用 SPY，首次 0.45、连续确认后 0.90，线下留现。加密普通降档只看放量破位，保留背离暂停，双核心增强只看 252 期。它的主成本最大回撤达到 22.0861%，高于母版 21.8985%，压力成本重亏出现 6 次。')
    add('JLC60-R 保留顶部触发及退出记忆，把顶部、相对弱势和过热的动作合并为长线上半仓 SMH 等效、线下留现。加密保留原决定。双核心额外 15% 申请按 63 和 252 期两票倾斜，不再用 126 期。原 12 期均龄和硬性压力审批保留。较低 Calmar 为 13.84，主成本回撤 21.8997%，比原版约深 0.0013 个百分点，按未四舍五入值判定。')
    add('JLC60-X252 压到 18 组 27 项，取消普通弱势降档，只保留背离暂停，采用 252 期单票。两档重亏次数变为 5／7，且主成本收益与 Calmar 降低。没有一条达到 18 组 28 项以内并同时保住两档年化与最大回撤。')
    add('## 二　逐项删除的影响')
    add('JLC56 合并顶部、弱势与过热，删除独立顶部锁定。JLC56-cool 保留顶部锁定，其他条件相同。两者差异说明顶部警报撤销后继续留在防守状态的历史价值。顶部仅四个区间，入篮后仅一个，不宜用这几个样本反复选阈值。')
    add(table0(['JLC38','JLC56','JLC56-cool','JLC56-lock','JLC56-cash','JLC56-spread','JLC56-broad']))
    add('JLC57 将背离与低档合并，进攻中遇到背离时撤销热度，低档延续一日，重新突破才能再进入进攻。第三轮在保留顶部锁定下比较直接删除低档和共用暂停。原加密背离暂停在 ETH、SOL 各有 6／3 段，全部发生在无 HYPE 段，后段不支持独立判断。')
    add(table0(['JLC38','JLC57','JLC57-watch','JLC57-breakonly','JLC60-H252','JLC60-P252','JLC60-Q252','JLC60-X252']))
    add('JLC58 将 351 的三票改为 252 期一票。冻结母版主成本有 507 个决策期可申请增强，其中 207 期原窗口判断分歧。保留长短窗口可避免只看一票的全额倾斜，原额度迁移和旧仓占用仍有效。')
    add(table0(['JLC38','JLC58','JLC58-short','JLC58-mid','JLC58-ends','JLC58-majority','JLC58-direct','JLC60-R','JLC60-G']))
    add('JLC60 是三项直接合并的负例。它只有 17 组 27 项，丢掉顶部锁定后回撤明显加深。R、V252 等为看到第一轮表现后追加的分解，属于已见历史。')
    add(tbl('候选|单项对照|年化差百分点|Calmar 差|最大回撤差百分点|净额差 U',[[k,r,*[pair(lambda c:fmt(delta(k,c,r,j)))for j,fmt in [('annualDelta',lambda a:num(100*float(a))),('cmDelta',num),('ddDelta',lambda a:num(100*float(a))),('cashDelta',integer)]]]for k,r in [('JLC56','JLC56-cool'),('JLC58','JLC58-ends'),('JLC60-R','JLC56-cool'),('JLC60-R','JLC58-ends'),('JLC60-V252','JLC60-G252'),('JLC60-X252','JLC60-L252')]]))
    add('## 三　JLC59 等价实现')
    add('把 ETH 和 SOL 的突破、持有、低档和暂停压进同一个状态转移。加密的原四币目标复核通过。V7 和加密共用压力上限求解器，分别保留 95% 和 80% 线及原二分精度。只复用同一次决策、同一库存与同一第三仓承诺的压力值，不跨期复用。')
    add(tbl('场景|成本|调用|复用|实际求值|完全相同数组|净值最大差',[[q[n]for n in ['case','cost','calls','skipped','evaluated','identical','navMax']]for q in rows(P8,'parity')]))
    add('14 条历史路径 254 个输出数组全部一致。79896 次压力请求中避免 34471 次重复求值，约 43.15%。这是函数求值次数，未推算系统运行时间。另做 12000 条合成状态和 1000 组压力向量核验。JLC59 保留 JLC38 的 19 组 31 项，不作为新的经济路径投票。')
    add('## 四　HYPE 入篮前后')
    for ph,head in [('pre','无 HYPE 的 982 期，至 2025-09-05'),('post','含 HYPE 的 318 期，从该日收盘后开始')]:
        add(head);add(table0(focus,ph))
    add('连续库存按统计窗重置峰值。篮子与行情同时变化，不能把差异归因于 HYPE。原 DEEP 的 20 个决策日全部在 2022 年秋季，入篮后无独立样本。')
    add(tbl('策略|原深跌 V7 净额 U|加密差 U|V7 差 U|第三仓差 U|总差 U|第三仓名义|预留|同预留对现金',[[k,pair(lambda c:integer(role(k,c))),*[cell(k,m,fmt=integer)for m in ['crypto','v7','third','cashDelta']],*[cell(k,m)for m in ['thirdUsed','reserve','thirdVsCash']]]for k in focus]))
    add('相对 JLR96 分仓列示现金差，V7 净损益计对应调拨费。现金对照保留双核与调拨费，第三仓保持原预留、取消其交易。各版的实际库存和资金流均独立重演。')
    add('## 五　执行和稳健性')
    add(tbl('版本|终值倍数|Sharpe|Sortino|尾损|上涨捕获|年换手|费用 U|资金费 U|最长回撤跨度',[[k,*[cell(k,m,fmt=pc if m in ['es','capture']else integer if m in ['fees','fund','duration']else num)for m in ['multiple','sharpe','sortino','es','capture','turn','fees','fund','duration']]]for k in focus]))
    add(tbl('相对 JLR96|正常终值差|延迟一期|换仓阻塞|加密减半|第三仓减半|去布油|原生94期',[[k,*[cell(k,'relative',s=s)for s in ['normal',*tests]],pair(lambda c:pc(one('native',key=k,ref=parent,cost=c)['relative']))]for k in retest]))
    add('V252 的原始终值优势在延迟与新旧仓阻塞时反转。R 的延迟和阻塞仍领先，但去除布油及原生短窗落后。2024-02-29 加密减仓半量、2025-09-12 压力成本执行延迟时，R 和 V252 仍存在审批压力达到 100% 的缺口。压力值是冲击情景指标，不能解释成真实强平概率。')
    add(tbl('候选|对照|调整方|重演终值差|Calmar 差|回撤差百分点|现金配平终值差',[[k,r,*[pair(lambda c:fmt(one('matches',tcase(k),key=k,ref=r,cost=c)[n]))for n,fmt in [('scaled',str),('relative',pc),('cm',num),('dd',lambda v:num(100*float(v)))]],pair(lambda c:pc(one('cash_match',key=k,ref=r,cost=c,phase='all')['relative']))]for k in retest for r in refs]))
    add('每次降低平均总名义较高一方的核心申请，最多修正四次，全部 80 组误差在 0.10 个百分点内。R 的实际平均总名义为 76.10%／76.18%，低于正式版，需降低正式版核心请求。配平后正式版的模拟年化降至 323.23%／290.43%，所以 R 的配平终值优势远大于原账本的 +4.48%／+5.40%。不应把配平结果当作实得增量。现金配平保留各自原路径，另以无息现金混合。')
    add(tbl('对 JLR96|126 首|126 尾|252 首|252 尾|最大正段|前三份额|修正 DSR|扩窗终值差',[[k,*[pair(lambda c:pc(one('robust',key=k,cost=c,ref=parent)[z]))for z in ['126H','126T','252H','252T','top1','top3','adjusted']],pair(lambda c:pc(one('wf',target=k,ref=parent,cost=c)['relative']))]for k in retest]))
    def omit(k,r,c,top):
        folder=rcase(k,r)
        if not (folder/'omit.csv').exists():return '不足'
        a=sel('omit',folder,cost=c)
        q=max(a,key=lambda z:int(z['count'])) if top else next((z for z in a if z['best']=='1'),None)
        return pc(q['relative']) if q else '无正段'
    add(tbl('版本|参照|撤最佳终值差|撤前三终值差|邻域通过|验收',[[k,r,*[pair(lambda c:omit(k,r,c,w))for w in [False,True]],*[str(v['neighborsPassed'])+'/'+str(v['neighborsTotal']) if v['neighborsTotal']else '未预设' for v in gs if v['key']==k and v['ref']==r],'未通过']for k in retest for r in [mother,parent]if (rcase(k,r)/'results.json').exists()]))
    add('在 13 个预先合并区间中选各成本最大正段并交叉撤销，另撤前三正段，不足三段按已有正段。相对 JLC38 恢复母版主体，相对 JLR96 也恢复第三仓强度。库存跨段延续。全撤与全保留均逐项核对。其他对照只用分段及逐年扣账。R 对 JLR96 撤最佳仍高 0.09%／0.92%，撤前三变为 −3.36%／−2.26%。')
    add('本轮 76 条含对照路径，8 块 PBO 为 41.43%。累计 640 条，经济去重 615 条后 6／8 块为 80.00%／57.14%，远高于 20% 门槛。扩窗从第 504 期开始，每 126 期重选，隔离一期。历史已用于多轮判断，没有独立前瞻。')
    add('## 六　边界与决定')
    add('保留原顶部退出记忆、原仓龄和相应压力上限。JLC56-cool 保留三窗投票，JLC60-R 改为两窗。两者均在前后段提高了两档 Calmar，前者满足全窗保年化且最大回撤不加深，后者减少一个投票窗口且压力成本重亏少一天。两者的原深跌期行业净贡献均比 JLR96 少约 81／279 U。风险缺口、去布油和前三段撤回仍有反证，只作观察。')
    add('先验第一轮 40 条，保留顶部的第二轮 17 条，最后合并弱势计时 15 条。全部保留同窗与现金配平。10 条代表另做实际匹配与异常成交。R、cool 及追加组均属历史事后复核。未调整正式策略或委托。研究环境单独恢复 NumPy 1.26.4，未改用户默认环境。')
    add('## 七　版本与对照')
    add(tbl('对照及实现|编号',[[k,version(k)]for k in [*refs,'JLC56-R','JLC59','JLC56-base']]))
    add(tbl('半导体层|规则',[[version('JLC56-'+k),v]for k,v in sem.configs.items()]))
    add(tbl('加密层|规则',[[version('JLC57-'+k),v]for k,v in cm.modes.items()]))
    add('pulse 表示进攻中背离或放量统一触发暂停。both 还包括相对弱势。divonly 只保留背离。三类都取消独立低档。投票 long、mid、short 分别是 252、126、63 期，ends 是 63 与 252，original 是三窗同权。')
    add(tbl('版本|结构／信号|加密|半导体|增强分配',[[version(k),unit(k),*v]for k,v in allparams.items()]))
    return '\n\n'.join(t)+'\n'
def run_report():
    f=reportdir;links=paths0+[auditdir]
    seals={p.name:verified(p)for p in links}
    gs=gates();vs=[goal(k,r)for k in trialkeys for r in refs]
    assert all(t['verdict']!='通过'for t in gs)
    assert all(t['ok']=='1'for k in retest for t in rows(tcase(k),'matches'))
    report0=report(gs)
    body=page.replace('REPORT',render(report0)).replace('PACK',json.dumps(panel(),separators=(',',':'),ensure_ascii=False,allow_nan=False))
    lock8(f,'report',allparams|{'JLC59':base8},dict(checks=retest,bindings=seals.copy(),variants=details8,second=detail9,third=note10),links)
    rowsave(f,'gates.csv',gs);rowsave(f,'goals.csv',vs)
    atomic_write(f/'report.md',report0.encode())
    atomic_write(f/'state.json',canonical(dict(goal='18组28项，保住双成本Calmar和深跌收益。',status='无通过项',benchmarks=refs,completed=seals.copy(),observations=['JLC59','JLC56-cool','JLC60-R','JLC60-V252','JLC60-X252'],negative='独立顶部锁定不能随意取消。去布油、压力和贡献集中度不稳。',next='仅用未见行情跟踪顶部转换、普通弱势和增强投票。',forward=0,orders=False)))
    atomic_write(f/'variants.json',canonical(dict(models={version(k):dict(params=v,count=shape8(k))for k,v in allparams.items()},equivalence=base8,controls=refs,live=False)))
    finish(f,dict(orders=False,qualified=[],forward=0));seals[f.name]=verified(f)
    path=cat(f);atomic_write(path/'JLV.html',body.encode())
    atomic_write(path/'JLV.binding.json',canonical(dict(seals=seals,report=digest(f/'report.md'),state=digest(f/'state.json'),config=digest(f/'variants.json'),html=digest(path/'JLV.html'))))
    print(seals[f.name],len(report0),len(body),flush=True)
def panel():
    curves={}
    for k in refs+trialkeys:
        for c in cost:curves[k+c]=[round(n/size,7)for n in look(c,k)['cal']]
    data0=[{key:a[key]for key in ('key','cost','phase','cagr','dd','n20','deep','thirdUsed','reserve','calmar','turn','relative')}for a in sel('metrics',case='normal',ref=parent)]
    for c in cost:
        curves['JLC59'+c]=[round(n/size,7)for n in np.load(P8/f'normal-{c}-JLC59.npz')['cal']]
    data0.extend([a|dict(key='JLC59')for a in data0 if a['key']==mother])
    return dict(units={k:unit(k)for k in refs+trialkeys}|{'JLC59':'19／31'},curves=curves,rows=data0,models=refs+['JLC59']+trialkeys,bounds={ph:[int(funds.core.days[x]-funds.core.days[0]) for x in (l,h)]for ph,l,h in spans})
page="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>JLC56–60 精简研究　双成本 Calmar</title><style>
body{background:#f2f5f4;color:#172e35;font:16px/1.7 system-ui,"Microsoft Yahei";margin:0}main{margin:auto;max-width:1130px;padding:24px}article,header{background:white;padding:24px;border-radius:16px;margin-bottom:20px}header{background:#153e46;color:white}h1{margin:8px 0}h3{color:#086451;font-size:21px}select{padding:7px 10px;margin:5px;border:1px solid #b6cdca;border-radius:6px;font-size:15px}table{border-collapse:collapse;font-variant-numeric:tabular-nums;width:100%;font-size:14px}section{overflow:auto}td{white-space:nowrap;text-align:right;border-bottom:1px solid #e8eeee;padding:7px 10px}tr:first-child{background:#ddeeea;font-weight:bold;position:sticky;top:0}td:first-child{text-align:left}small{color:#586b73}b{color:#047e66}i{color:#b55126}#pool{max-height:375px}svg{width:100%}text{fill:#567;font-size:15px}p{max-width:920px}tr:hover{background:#edf8f5}@media(max-width:600px){article,main,header{padding:12px}h1{font-size:24px}}</style>
<main><header>三仓研究　／　2026.12.28　／　已见历史<h1>保留顶部锁定，能少用几个信号？</h1>JLC59 在 14 条历史路径逐字段对齐。规则改动按主压较低 Calmar 排名。</header>
<article><label>候选<select id="k"></select></label><label>对照<select id="r"></select></label><label>成本<select id="c"><option value="main">主成本</option><option value="stress">压力成本</option></select></label><label>期间<select id="p"><option value="all">完整历史</option><option value="pre">无 HYPE</option><option value="post">含 HYPE</option></select></label>
<div id="title"></div><div id="svg"></div><section id="pair"></section>
<small>图中虚线标记 20% 回撤。切换成本只改变回撤曲线和单档指标，排名同时使用两档。相对终值以所选对照为准。日历峰值按所选期间重新计算。</small>
<details><summary>全部路径按所选期间的双成本 Calmar 下限排序</summary><section id="pool"></section></details></article><article>REPORT</article></main>
<script>
const d=PACK,$=n=>document.getElementById(n),pc=n=>(100*n).toFixed(2)+'%',table=a=>'<table>'+a.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</table>';
for(let n of ['k','r'])$(n).innerHTML=(n=='r'?d.models.slice(0,4):d.models.slice(4)).map(t=>'<option>'+t+'</option>').join('');
$('k').value='JLC60-V252';$('r').value='JLR96';
function draw(){
const [k,r,c,p]=['k','r','c','p'].map(n=>$(n).value),[l,h]=d.bounds[p],rows=d.rows.filter(m=>m.phase==p&&m.cost==c),a=rows.find(x=>x.key==k),b=rows.find(x=>x.key==r);
const score=n=>Math.min(...d.rows.filter(m=>m.phase===p&&m.key===n).map(x=>Number(x.calmar)));
const rank=[...rows].sort((a,b)=>score(b.key)-score(a.key));
const dd=[k,r].map(n=>{let top=0;return d.curves[n+c].slice(l,h+1).map(v=>{top=Math.max(top,v);return 1-v/top})}),z=Math.max(.24,...dd.flat()),y=v=>20+175*v/z;
$('title').innerHTML='<h3>双成本较低 Calmar　<b>'+k+'　'+score(k).toFixed(4)+'</b>　<i>'+r+'　'+score(r).toFixed(4)+'</i></h3>';
$('svg').innerHTML='<svg viewBox="0 0 1040 232"><path d="M70 20H1020" stroke="#d6dedf"/><path d="M70 '+y(.2)+'H1020" stroke="#b76239" stroke-dasharray="5 5"/><text x="5" y="24">0%</text><text x="5" y="'+(y(.2)+4)+'">−20%</text>'+dd.map((ar,i)=>'<polyline fill="none" stroke="'+['#047e66','#b55126'][i]+'" stroke-width="1.6" points="'+ar.map((v,t)=>[70+t*950/(h-l),y(v)].join(',')).join(' ')+'"/>').reverse().join('')+'<text x="70" y="224">'+(p=='post'?'2025-09-05':'2021-10-06')+'</text><text x="915" y="224">'+(p=='pre'?'2025-09-05':'2026-12-10')+'</text></svg>';
let head=['策略','组／项','较低 Calmar','年化','相对终值','最大回撤','超过20%次数','至少20%天数','第三仓名义','预留本金','Calmar','年换手'],line=x=>[x.key,d.units[x.key],score(x.key).toFixed(4),pc(x.cagr),pc((1+Number(x.relative))/(1+Number(b.relative))-1),pc(x.dd),x.n20,x.deep,pc(x.thirdUsed),pc(x.reserve),Number(x.calmar).toFixed(2),Number(x.turn).toFixed(2)];
$('pair').innerHTML=table([head,line(b),line(a)]);$('pool').innerHTML=table([head,...rank.map(line)])}
for(let n of ['k','r','c','p'])$(n).onchange=draw;draw()</script></html>"""
if __name__=='__main__':run_report()




