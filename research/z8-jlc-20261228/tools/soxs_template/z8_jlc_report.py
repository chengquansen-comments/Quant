"""Exhibit the return, occupancy, missed upside and survival tradeoffs independently."""
from .z8_jlc_audit_r1 import *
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
    return {base:'40／71',anchor:'38／65',parent:'20／32'}.get(k) if k in refs else '{groups}／{signals}'.format(**shape(k))
def stat(k,ph='all',s='normal'):
    return one('rank',key=k,case=s,phase=ph)
def pairmetric(k,m,p='all',fmt=pc):return cell(k,m,p=p,fmt=fmt)
def table0(keys,ph='all'):
    return tbl('版本|组／项|较低 Calmar|主／压 Calmar|指数年化|最大回撤|超20%次数|至少20%天数|总名义',[[k,unit(k),format(float(stat(k,ph)['score']),'.4f'),*[pairmetric(k,n,p=ph,fmt=str if n in ('n20','deep')else num if n=='calmar'else pc)for n in ['calmar','cagr','dd','n20','deep','gross']]]for k in keys])
def report(gs):
    t=['# JLR96 精简复核　JLC01 至 JLC55',
       '保留正式 JLR96。JLC01 在历史回放完整复现正式结果，适合保留为精简实现。改变决策的版本中，JLC46 按较低 Calmar 排名第一，但主成本回撤加深。JLC38 和 JLC39 兼顾精简与全窗收益，未通过跨期、集中度和执行检验。独立前瞻为零。没有更改正式策略、注册或委托。',
       '## 一　能够保持历史路径的简化',
       'JLC01 把加密的暂停倒计时和弱势延续合进同一个有符号计时器，移除本版关闭的 SOL 退潮、独立放量计时与绝对轮换门槛分支。仍保留背离、放量和相对弱势输入。另独立重建不计算 ATR 退潮特征的信号输入，日级输出逐项一致。',
       '半导体继续输出原 13 种方向标签，跨日只保留顶部、普通、进攻、首步、可回防和其余六个类别及原冷却长度。第三仓只保留四标的月度正分择强，缓存排名和当月强度。审批只保留恢复标志、递延比例和净义务，沿用 80% 和 95% 上限。没有把实现层删减重复计成经济信号减少，仍是 20 组 32 项。',
       '核对了 2273 个加密日级输入、行业预热和历史方向序列、7 类回放各两档成本，合计 254 个数组，全部逐项一致。另以固定种子检查 12000 条加密状态输入与 2560 条行业状态输入。合成数据只检查程序逻辑。JLC02 取消背离边沿记忆和 JLC08 去 50 线复核在已见历史等价，但构造反例能改变输出。连续六天背离可使前者再暂停，后者在泡沫、站上 200 线但未站上 50 线时可把现金改为持仓。两条分支均保留在 JLC01。']
    add=t.append
    add(tbl('情景|成本|期数|完全相同数组|目标审批最大差|净值最大差',[[q[j]for j in ['case','cost','periods','identical','targetMax','navMax']]for q in rows(P7,'parity')]))
    add('## 二　变更规则的收益与风险')
    add('2021-10-06 至 2026-12-10 共 1300 个共同收益期。固定 75000 U 执行，扣费后逐期净收益按比例复合。左主右压，沿用 10／30 基点、资金费、调拨与历史成交模型。纽约收盘和 UTC 20 时加密信号均完成后决策，北京 08 时流程与第三仓次开不变，分钟只估成交。长窗含代理，94 期原生独立起账。全部为已见历史。')
    core=refs+['JLC15','JLC24','JLC38','JLC39','JLC41','JLC46','JLC51']
    add(table0(core))
    add('排名使用共同收盘 Calmar 主、压中较低的一档。日历回撤覆盖周末。每次从前高至恢复视作独立回撤段，次数按超过 20% 计算，深度天数按至少 20% 计算。验收仍要求相对母版两档 Calmar 都提高、年化不降、日历回撤不增和完整稳健性。')
    add('JLC15 在保留原弱区等待和阶梯的条件下，合并相对弱势和泡沫的执行动作。高于 200 线且高于 50 线时采用半仓 SMH 等效，否则现金。相对弱势先判，原等待仍优先于单独泡沫。JLC24 保留第三仓月初最高正分标的，取消按分数双曲正切再次定量，直接用当期批准本金，仍执行原风险上限和分步节奏。排名不合格可留现金。')
    add('JLC38 合并上述两项，保留加密原逻辑、351 投票、12 期均龄与未平义务。JLC39 再去合并防守中的 50 线复核。JLC46 从 38 去掉加密弱势延续一天的限制。JLC51 从 38 取消增强投票，恢复等分。41 是更紧的 18 组方向对照，沿用 JLS59-Merge 的弱区许可。')
    add('## 三　单项归因和分段')
    add(tbl('变化|参照|年化差百分点|Calmar 差|超20%次数|重亏天数|净额差 U',[[k,r,*[pair(lambda c:fmt(one('increment',key=k,ref=r,phase='all',cost=c)[j]))for j,fmt in [('annualDelta',lambda a:num(100*float(a))),('cmDelta',num),('n20',str),('deep',str),('cashDelta',integer)]]]for k,r in [('JLC38','JLC15'),('JLC38','JLC24'),('JLC39','JLC38'),('JLC46','JLC38'),('JLC51','JLC38'),('JLC53','JLC41')]]))
    add('年化、Calmar 和现金为相对参照的差。次数与天数为该路径本身。原始 ETH／SOL 背离暂停各只有 6／3 个连续区间。仅取消提前解锁改变了三个共同决策日，都在入篮前。V7 原先 ADD1 和 ADD2 各两日和一日，去掉熊市首日等待虽只影响一个方向决策，之后真实路径却可长期不同。')
    for p,title in [('pre','无 HYPE，至 2025-09-05 共 982 期'),('post','含 HYPE，之后 318 期')]:
        add(title);add(table0(core,p))
    add('按同一连续路径截取，统计高水位分段重置。市场与资产篮子同时变化，无法单独识别 HYPE 的因果贡献。JLC38 前段相对 JLR96 终值 +2.60%／+5.02%，后段 −0.15%／−0.18%。')
    add(tbl('版本|原 DEEP 期 V7 净额 U|加密差 U|V7差 U|第三仓差 U|组合差 U|同预留第三仓对现金|第三仓名义|预留',[[k,pair(lambda c:integer(role(k,c))),*[cell(k,m,fmt=integer)for m in ['crypto','v7','third','cashDelta']],*[cell(k,m)for m in ['thirdVsCash','thirdUsed','reserve']]]for k in core]))
    add('以 JLR96 的 20 个原 DEEP 许可日核算整个半导体仓的净现金，计对应调拨费。仅集中在 2022 年秋季，后段没有独立验证。JLC38 比原版约少 49／4 U，精简并未逐分保住该项。现金对照保持原预留、核心和调拨费，将第三仓交易替换为无息现金。')
    add('## 四　成交与配平')
    add(tbl('版本|终值倍数|Sharpe|Sortino|尾损|上涨捕获|年换手|费用 U|资金费 U|最长回撤跨度',[[k,*[cell(k,m,fmt=pc if m in ['es','capture']else integer if m in ['fees','fund','duration']else num)for m in ['multiple','sharpe','sortino','es','capture','turn','fees','fund','duration']]]for k in core]))
    add(tbl('相对 JLR96|正常终值差|延迟一期|换仓阻塞|加密减半|第三仓减半|去布油|原生94期',[[k,*[cell(k,'relative',s=s)for s in ['normal',*tests]],pair(lambda c:pc(one('native',key=k,ref=parent,cost=c)['relative']))]for k in retest]))
    add('去布油后 JLC38 全窗终值落后 4.34%／2.51%。2024-02-29 加密减仓半量及 2025-09-12 延迟一期的压力成本仍有审批压力越线。模拟冲击超过 100% 是压力缺口，不表示真实强平概率。')
    add(tbl('版本|对照|重演终值差|Calmar 差|回撤差百分点|重演次数|对照次数|现金配平终值差',[[k,r,*[pair(lambda c:fmt(one('matches',tcase(k),key=k,ref=r,cost=c)[n]))for n,fmt in [('relative',pc),('cm',num),('dd',lambda v:num(100*float(v))),('events',str),('baseEvents',str)]],pair(lambda c:pc(one('cash_match',key=k,ref=r,cost=c,phase='all')['relative']))]for k in retest for r in refs]))
    add('较高平均名义的一侧按偏差缩减核心输入，最多四次且每次从头成交，42 个比较误差均不超过 0.10 个百分点。另以恒定无息现金权重配平，不再成交。缩小一侧会改变后续分配路径，配平优势不能视为原始账户实得增量。')
    add('## 五　抗过拟合与研究决定')
    add(tbl('相对 JLR96|126首|126尾|252首|252尾|最大正段|前三占比|修正 DSR|时间扩窗终值差',[[k,*[pair(lambda c:pc(one('robust',key=k,cost=c,ref=parent)[z]))for z in ['126H','126T','252H','252T','top1','top3','adjusted']],pair(lambda c:pc(one('wf',target=k,ref=parent,cost=c)['relative']))]for k in retest]))
    def omit(k,c,top):
        a=sel('omit',rcase(k),cost=c)
        if not a:return '不足'
        q=max(a,key=lambda z:int(z['count']))if top else next(z for z in a if z['best']=='1')
        return pc(q['relative'])
    add(tbl('版本|撤最佳终值差|撤前三终值差|邻域通过|验收',[[k,*[pair(lambda c:omit(k,c,w))for w in [False,True]],*[str(v['neighborsPassed'])+'/'+str(v['neighborsTotal']) if v['neighborsTotal']else '未预设' for v in gs if v['key']==k and v['ref']==parent],'未通过']for k in retest]))
    add('按 13 段对数增量排序，撤销主压各自最佳段并交叉复核，前三不足时撤已有正段。完整重演时保留边界库存。全部撤回和完全不撤回须各自复原母版和候选。JLC38 撤首段 2021-10-06 至 2022-10-25 后主／压终值 −1.12%／+0.68%。对 JYP06 和 JPL37 逐段扣账，未进行相对这两者的全策略撤回。')
    add('本轮 62 条经济比较加三对照。八块 PBO 为 74.29%，本轮去重后 71.43%。合并历史共 568 条，经济去重 549 条后六／八块为 60.00%／55.71%。均高于 20%。首尾非重叠窗需达到 60%，时间扩窗从第 504 期开始，隔离一期，每 126 期一次。无独立前瞻。')
    add('JLC01 只作实现复核，不作为新经济路径增加支持票。首轮单项和组合 36 项，看到结果后再做 20 项联合与邻档、6 项投票消融。七条代表重演异常执行与撤回，其他路径保留完整同窗与现金配平。39、46 属于额外事后复核。初次复核去布油时旧类引用缺失，独立修正版直接从排名剔除并完成全量匹配。41 首次撤回遗漏翻转重置，已改用冻结的原方向调度再过两端对账。原失败协议与记录均保留。')
    add('建议保留现有正式 JLR96。工程上采用 JLC01 作为等价性测试参照。经济上保留 JLC38 与更简的 JLC39，仅在未见行情继续比较；不再根据少数恢复日微调计时。')
    add('## 六　冻结版本')
    add(tbl('对照及复核|版本',[[k,version(k)]for k in [*refs,'JLC00-R','JLC01']]))
    add(tbl('加密层|含义',[[version('JLC-C-'+k),v]for k,v in coins7.items()]))
    add(tbl('半导体层|含义',[[version('JLC-V-'+k),v]for k,v in methods.items()]))
    add(tbl('组合版本|组／项|加密|半导体|第三仓|增强',[[version(k),unit(k),*a[:3],'平分'if k in simple7 else '原投票']for k,a in allparams.items()]))
    return '\n\n'.join(t)+'\n'
def run():
    f=reportdir;links=paths0+[auditdir];seals={x.name:verified(x)for x in links}
    gs=gates();vs=[goal(k,r) for k in trialkeys for r in refs]
    assert all(t['verdict']!='通过' for t in gs)
    assert all(t['ok']=='1'for k in retest for t in rows(tcase(k),'matches'))
    report0=report(gs)
    body=page.replace('REPORT',render(report0)).replace('PACK',json.dumps(panel(),separators=(',',':'),ensure_ascii=False,allow_nan=False))
    seal7(f,'report',allparams|{'JLC01':exact},dict(checks=retest,bindings=seals.copy(),principal=plan7),links)
    rowsave(f,'gates.csv',gs);rowsave(f,'goals.csv',vs)
    atomic_write(f/'report.md',report0.encode())
    atomic_write(f/'state.json',canonical(dict(goal='精简JLR96的决策状态和有效信号，保留双成本Calmar、收益与风控。',status='未晋级',benchmarks=refs,completed=seals.copy(),observations=['JLC01','JLC38','JLC39'],negative='去布油、回撤段和跨期表现不稳。投票与仓龄保留。',next='仅在新行情观察弱势与过热、第三仓分配的增益。',forward=0,orders=False)))
    atomic_write(f/'variants.json',canonical(dict(models={version(k):dict(params=v,count=shape(k))for k,v in allparams.items()},exact=exact,controls=refs,live=False)))
    finish(f,dict(orders=False,qualified=[],forward=0));seals[f.name]=verified(f)
    path=cat(f);atomic_write(path/'JLC.html',body.encode())
    atomic_write(path/'JLC.binding.json',canonical(dict(seals=seals,report=digest(f/'report.md'),state=digest(f/'state.json'),config=digest(f/'variants.json'),html=digest(path/'JLC.html'))))
    print(seals[f.name],len(report0),len(body),flush=True)
def panel():
    curves={}
    for k in refs+trialkeys:
        for c in cost:curves[k+c]=[round(n/size,7)for n in look(c,k)['cal']]
    data0=[{key:a[key]for key in ('key','cost','phase','cagr','dd','n20','deep','thirdUsed','reserve','calmar','turn','relative')}for a in sel('metrics',case='normal',ref=parent)]
    for c in cost:
        curves['JLC01'+c]=[round(n/size,7)for n in np.load(P7/f'normal-{c}-JLC01.npz')['cal']]
    data0.extend([a|dict(key='JLC01')for a in data0 if a['key']==parent])
    return dict(units={k:unit(k)for k in refs+trialkeys}|{'JLC01':'20／32'},curves=curves,rows=data0,models=refs+['JLC01']+trialkeys,bounds={ph:[int(funds.core.days[x]-funds.core.days[0]) for x in (l,h)]for ph,l,h in spans})
page="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>JLR96 精简研究　双成本 Calmar</title><style>
body{background:#f2f5f4;color:#172e35;font:16px/1.7 system-ui,"Microsoft Yahei";margin:0}main{margin:auto;max-width:1130px;padding:24px}article,header{background:white;padding:24px;border-radius:16px;margin-bottom:20px}header{background:#153e46;color:white}h1{margin:8px 0}h3{color:#086451;font-size:21px}select{padding:7px 10px;margin:5px;border:1px solid #b6cdca;border-radius:6px;font-size:15px}table{border-collapse:collapse;font-variant-numeric:tabular-nums;width:100%;font-size:14px}section{overflow:auto}td{white-space:nowrap;text-align:right;border-bottom:1px solid #e8eeee;padding:7px 10px}tr:first-child{background:#ddeeea;font-weight:bold;position:sticky;top:0}td:first-child{text-align:left}small{color:#586b73}b{color:#047e66}i{color:#b55126}#pool{max-height:375px}svg{width:100%}text{fill:#567;font-size:15px}p{max-width:920px}tr:hover{background:#edf8f5}@media(max-width:600px){article,main,header{padding:12px}h1{font-size:24px}}</style>
<main><header>三仓研究　／　2026.12.28　／　已见历史<h1>哪些规则值得保留？</h1>JLC01 在 14 条历史路径逐字段对齐。规则改动按主压较低 Calmar 排名。</header>
<article><label>候选<select id="k"></select></label><label>对照<select id="r"></select></label><label>成本<select id="c"><option value="main">主成本</option><option value="stress">压力成本</option></select></label><label>期间<select id="p"><option value="all">完整历史</option><option value="pre">无 HYPE</option><option value="post">含 HYPE</option></select></label>
<div id="title"></div><div id="svg"></div><section id="pair"></section>
<small>图中虚线标记 20% 回撤。切换成本只改变回撤曲线和单档指标，排名同时使用两档。相对终值以所选对照为准。日历峰值按所选期间重新计算。</small>
<details><summary>全部路径按所选期间的双成本 Calmar 下限排序</summary><section id="pool"></section></details></article><article>REPORT</article></main>
<script>
const d=PACK,$=n=>document.getElementById(n),pc=n=>(100*n).toFixed(2)+'%',table=a=>'<table>'+a.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</table>';
for(let n of ['k','r'])$(n).innerHTML=(n=='r'?d.models.slice(0,3):d.models.slice(3)).map(t=>'<option>'+t+'</option>').join('');
$('k').value='JLC38';$('r').value='JLR96';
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
if __name__=='__main__':run()



