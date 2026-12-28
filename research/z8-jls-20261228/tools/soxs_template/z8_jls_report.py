"""Exhibit the return, occupancy, missed upside and survival tradeoffs independently."""
from .z8_jls_audit import *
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
                    if ref==parent:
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
            valid=all(s[t]=='1'for t in ['both','bothAmounts','less20','preGain'])
            z=gate0.decide(win,dsr,pbo,checks,matched,delay,cm(k),complete=True,independent_events=ev,omissions=om or None,walk_forward=wf,forward=None,original_limits=valid and nohit)
            out.append(dict(key=k,ref=ref,verdict=z['status'],**z['gates'],zero_gap=nohit,neighborsPassed=sum(checks),neighborsTotal=len(checks),qualified=False))
    return out
def compare():
    out=[]
    for k in trialkeys:
        a=one('screen',key=k)
        prev=lambda c,v:float(one('role',key=v,cost=c,phase='all',state='DEEP')['V'])
        gain=all(prev(c,k)>=prev(c,parent)for c in cost)
        goals=all(a[f]=='1'for f in ['inside','bothAmounts','preGain','less20','JLR96']) and gain
        out.append(dict(key=k,netDeepPreserved=int(gain),allGoalsVsParent=int(goals),annualVsParent=int(all(float(met(k,c)['cagr'])>=float(met(parent,c)['cagr'])for c in cost)),**{i:a[i]for i in ['groups','signals','bothAmounts','less20','preGain','JLR96','both','noHits']}))
    return out
lines=['# JLR96 资金占用和深回撤复核','2026 年 12 月 28 日　｜　52 条新路径，3 个独立对照，1 条原版对账路径。结论只适用于已见历史。','## 一　占用降下来了，深回撤仍在',
 '没有一个版本同时改善无 HYPE 段、保住年化和半导体深跌收益、减少两档 20% 回撤且不加深最大回撤。仅 JLS33 同时把两类第三仓均值降到 10% 至 12% 且提高前段两档年化。它可以用作资金分配对照。正式 JYP06 保留，JLR96 继续作为精简母版。没有可晋升方案。',
 '2021-10-06 至 2026-12-10，共 1300 个共同收益期。固定 75000 U 执行，每期扣费收益按比例复合为指数。指数年化和终值倍数不代表按不断增长的账户下单。现金单独累计。主／压成本沿用 10／30 基点和原资金费、调拨费用、成交及结算模型。决策等纽约收盘与 UTC 20 时加密信号均完成，既有北京时间 08 时流程和第三仓次开。分钟数据只用于成交，未引入小时买卖点。长窗沿用冻结上游，含半导体代理，94 期原生另起账。']
def buildtext():
    t=lines.copy();add=t.append
    keys=refs+['JLS02','JLS06','JLS20','JLS21','JLS33','JLS40','JLS41']
    core=refs+targetlist
    def units(k):
        u={base:'40／71',anchor:'38／65',parent:'20／32'}
        return u[k]if k in u else '{groups}／{signals}'.format(**units3(allparams[k]))
    def grid(keys,ph='all'):
        return tbl('版本|组／项|指数年化|日历最大回撤|超过20%次数|至少20%天数|第三仓持仓名义|预留本金|总名义',[[k,units(k),*[cell(k,m,p=ph,fmt=str if m in ['n20','deep']else pc)for m in ['cagr','dd','n20','deep','thirdUsed','reserve','gross']]]for k in keys])
    add(grid(keys))
    add('左主右压。深度按自然日估值，从前高回到前高算一段，反复跨线只记一次。持仓名义按实际模拟持有的第三仓市值，预留本金含未支用承诺和未退出旧仓，两者分开观察，不相加。它们都不是交易所保证金。原第三仓可用上限为实际闲余空间与 50% 上限的较小值，开仓先 2.5 点、后续最多 5 点，未卖出资金不可动用。')
    add('## 二　五行和周期如何转成可检验的约束')
    add('水看可动用资金。JLS02 给原可用上限固定乘 55%。JLS20 和 JLS33 先看两核心与旧仓占用后的当日净空，再将上限乘以 min(1, 净空 / 50%) 的 2 次方或 2.5 次方。空间达到一半沿用原上限。这里只调整同一供给公式，原第三仓月度选强和 1.5 倍许可保留。11% 是事前核查区间中心，不把全窗均值反馈给当日交易。')
    add('木和火看趋势许可及延续。保留 JLR96 加密状态和半导体原 DEEP 进攻。土和金看风险承载与限制。JLS06 取消增强投票，账户回撤从 5% 到 15% 时对 V7 渐进收紧至 25%，与仓龄取严。JLS21 在 JLS20 上把每日半导体方向敏感度上限设为 2。JLS40 和 JLS41 只在普通反弹 ATTACK 期间把这一上限设为 1.5 和 1。以负三倍 SOXS、正三倍 SOXL、正一倍 SPY 的有符号名义合计取绝对值，再除以账户金额。与原压力约束取严，共用一次审批和恢复，第一步 6.25 点、续步 12.5 点。旧仓仍计风险。')
    add('JLS21 相对 JLS20 的主成本半导体净现金损失主要来自普通趋势 NORMAL。持续压低所有状态会丢失强趋势。只在 ATTACK 限额能保留后段大部分趋势，但当年深跌后的反弹也参与了盈利。解除后的分步恢复可能延续到 DEEP。')
    add('## 三　分段检验')
    for ph,title in [('pre','无 HYPE，2021-10-06 至 2025-09-05，982 期'),('post','含 HYPE，2025-09-05 至 2026-12-10，318 期')]:
        add(title);add(grid(core,ph))
    add('延用连续库存，只在统计时重置分段峰值。前后时期同时改变了行情和篮子，不能把前后差归因给 HYPE。JLS33 对 JLR96 的前段相对终值 +3.98%／+6.30%，仍低于 JPL37 的前段年化。后段相对终值 −2.08%／−1.69%。后段没有 ATTACK 和 DEEP，三个版本后段相同，不能当作三份独立支持。')
    add(tbl('版本|指数终值倍数|Calmar|Sharpe|Sortino|尾损|上涨捕获|年换手|费用 U|资金费 U',[[k,*[cell(k,m,fmt=pc if m in ['es','capture']else integer if m in ['fees','fund']else num)for m in ['multiple','calmar','sharpe','sortino','es','capture','turn','fees','fund']]] for k in core]))
    add('Calmar 分母采用共同收盘回撤，和表中日历最大回撤分开。尾损、捕获和成本口径沿用原三仓账本。')
    add('## 四　深跌收益和回撤代价')
    add(tbl('版本|深跌期 V7 净额 U|普通反弹期 V7 净额 U|相对原版加密 U|V7 U|第三仓 U|组合净差 U|同预留下第三仓相对现金终值',[[k,*[pair(lambda c:integer(one('role',key=k,phase='all',state=v,cost=c)['V']))for v in ['DEEP','ATTACK']],*[cell(k,m,fmt=integer)for m in ['crypto','v7','third','cashDelta']],cell(k,'thirdVsCash')]for k in core]))
    add('半导体净现金含对应调拨费用，按母版状态归集整仓当期损益，不能解释为只移除一个方向分支的因果收益。同预留现金固定实际核心仓与调拨费，只将第三仓净交易替换成无息现金。')
    add(tbl('DEEP 决策至结算|期数|JLR96 净额 U|JLS33|JLS40|JLS41',[[q['first']+' 至 '+q['last'],q['n'],*[pair(lambda c:integer(one('deep',key=k,cost=c,first=q['first'])['v7']))for k in [parent,*targetlist]]]for q in sel('deep',key=parent,cost='main')]))
    add('20 个决策日全部集中在 2022 年秋季，四段有共同冲击。这里最多支持保留原规则，无法证实换一个深跌周期仍然占优。')
    add(tbl('版本|超过18%|超过19%|超过20%|超过21%|超过22%|至少15%天数|最长水下跨度',[[k,*[pair(lambda c:one('depth',key=k,cost=c,phase='all')['N'+str(x)])for x in range(18,23)],cell(k,'time15',fmt=str),cell(k,'duration',fmt=str)]for k in core]))
    add('JLS41 两档均少一次超过 20% 的回撤，但主／压水下至少 20% 的天数为 15／29，原版是 10／26。只减少跨线次数可能掩盖了更久的重亏。JLS33 在 2024 年底另有一段主成本峰谷跌幅约 19.97%，对次数的判断尤其要看邻线。')
    add(tbl('主成本|峰值日|低点日|恢复日|深度|加密 U|V7 U|第三仓 U',[[k,q['peak'],q['low'],q['recover'],pc(q['depth']),*[integer(q[v])for v in ['C','V','T']]]for k in [parent,'JLS33','JLS41']for q in sel('drawdowns',phase='all',key=k,cost='main')if float(q['depth'])>.20]))
    add('自然日峰谷含周末。分仓现金按包住峰谷的共同收盘范围折算，跨周末时可能多含相邻时段。累计现金和复合峰谷比例不能直接相加。')
    return t
def review(gs):
    t=buildtext();add=t.append
    add('## 五　等敞口和执行反证')
    add(tbl('候选|对照|实际重演终值差|Calmar 差|回撤差|匹配后次数|对照次数|恒定现金配平终值差',[[k,r,*[pair(lambda c:fmt(one('matches',newdir(k),key=k,ref=r,cost=c)[n]))for n,fmt in [('relative',pc),('cm',num),('dd',pc),('events',str),('baseEvents',str)]],pair(lambda c:pc(one('cash_match',key=k,ref=r,cost=c,phase='all')['relative']))]for k in targetlist for r in refs]))
    add('实际重演缩小原平均总名义更高一侧的两核心申请，每次均从头成交，平均敞口差不超过 0.10 个百分点。第三仓会重新争用额度。JLS33 对缩小后的 JLR96 终值差很大，同时最大回撤更深且 Calmar 较低。现金配平则按原成交收益与无息现金恒定混合，避免改变内部调拨。两种配平下 JLS33 都未跑赢 JPL37。终值差为相对比例，回撤差为两个回撤率之差。')
    add(tbl('候选|相对原版终值|延迟一期|换仓阻塞|核心减仓半量|第三仓半量|剔除布油|原生 94 期',[[k,*[cell(k,'relative',s=s)for s in ['normal',*tests]],pair(lambda c:pc(one('native',key=k,ref=parent,cost=c)['relative']))]for k in retest]))
    add('均和同情景 JLR96 比。JLS33 常态主压审批和收盘无 100% 缺口。延迟一期最大回撤 30.72%／32.83%。2024-02-29 核心减仓半量时两档审批压力约 100.54%，2025-09-12 延迟一期压力成本约 100.03%。原版同样出现。压力越线是损失模型警报，不能解释成真实强平概率或实际爆仓记录。原生段使用合约历史模拟，未取得独立实盘成交。')
    add('## 六　抗过拟合')
    add(tbl('版本|126 首|126 尾|252 首|252 尾|最大正段|前三占比|修正 DSR|扩窗终值差',[[k,*[pair(lambda c:pc(one('robust',key=k,cost=c,ref=parent)[z]))for z in ['126H','126T','252H','252T','top1','top3','adjusted']],pair(lambda c:pc(one('wf',target=k,ref=parent,cost=c)['relative']))]for k in retest]))
    add('相对原 JLR96。非重叠窗口以共同收盘 Calmar 计胜，分头尾两个方向。504 期后每 126 期验证，选择只看前缀且隔离一期。DSR 针对绝对收益流，不能证明相对增益。在 55 条本轮路径中八块 PBO 为 12.86%，合并旧研究共 349 条，去重 345 条，六／八块 PBO 升至 30.00%／61.43%。不因局部过关忽略累计选择偏差。')
    add(tbl('与原版比较|撤最佳后终值差|撤前三后终值差|邻域通过|结论',[[k,*[pair(lambda c:pc(one('omit',cutbook(k),cost=c,count=n)['relative']))for n in [1,3]],*[str(r['neighborsPassed'])+'/'+str(r['neighborsTotal']) if r['neighborsTotal'] else '未预设' for r in gs if r['key']==k and r['ref']==parent],'不通过']for k in targetlist]))
    add('13 个预先合并的历史区段。最佳段是 2021-10-06 至 2022-10-25。仅在指定区段恢复 JLR96 资金公式和审批，跨段保留库存，实际重演。JLS33 撤回最佳后两档均落后。该段也包含最重要的半导体深跌样本。另对各版本与每个基准逐年扣账、分段计算现金配平、重放代表版本的异常成交。')
    add('## 七　研究决定')
    add('保持 JYP06 和原 JLR96 各自用途。资金紧张时让第三仓让位能改善前段资金效率，但会把部分波动转回双核心。JLS33 主成本第三仓少赚约 7676 U，双核心分别多赚约 5089 和 6374 U。下一步只在新增独立恢复期核查提前还款和反弹亏损，优先分清归还现金与允许双核心立刻再放大的影响。停止在 2022 年一个周期上继续择线。')
    add('核验采用 z2-robustness@1.0.0，要求 PBO 至多 20%、DSR 至少 95%、126 与 252 首尾胜率各至少 60%、单段与前三正贡献至多 30% 与 60%、邻域至少 70%，另查延迟、等敞口、撤最佳、扩窗及独立前瞻。所有轮次都看过相同历史，独立前瞻为零。')
    add('JLS00 在两档对齐 JLR96 的净值、自然日曲线、持仓账本、目标和压力路径。JLS38 预检查需 36 项，未运行。JLS33 首次阻塞压力在序号 1247 遇到正预留低于数值零的断言。原失败包留存。重算只将未承诺现金向上取整，最多 0.000075 U，目标和原校验不变，常态及已成功的 3 条压力路径关键数组逐项相同。')
    add('## 八　已冻结版本')
    add(tbl('对照策略|版本',[[k,version(k)]for k in refs]))
    add(tbl('研究策略|版本|组|项|完整参数见 variants.json',[[k,version(k),units3(v)['groups'],units3(v)['signals'],dirs[k].name]for k,v in allparams.items()]))
    return '\n\n'.join(t)+'\n'
def run():
    links=paths0+[auditdir];f=reportdir
    seals={p.name:verified(p)for p in links}
    gs=gates();compare0=compare();assert not any(r['allGoalsVsParent']for r in compare0)
    assert all(r['verdict']!='通过'for r in gs)
    report=review(gs)
    body=page.replace('REPORT',render(report)).replace('PACK',json.dumps(panel(),separators=(',',':'),ensure_ascii=False,allow_nan=False))
    seal3(f,'report',allparams,dict(checks=retest,bindings=seals.copy(),neighbors=near3,precision=note3),links)
    rowsave(f,'gates.csv',gs);rowsave(f,'goals.csv',compare0)
    atomic_write(f/'report.md',report.encode())
    atomic_write(f/'state.json',canonical(dict(goal='第三仓两类均值10%至12%和降低超过20%次数，保留半导体深跌与无HYPE段收益',status='已见历史，无晋升',observations=['JLS33','JLS40','JLS41'],controls=bench,completed=seals.copy(),negative='统一上限牺牲普通趋势，分阶段限制丢掉反弹。动态供给未减少深回撤，原生落后。',next='隔离回收现金与双核再放大。等待另一个独立行业深跌和修复期。',orders=False,forward=0)))
    atomic_write(f/'variants.json',canonical(dict(models={version(k):dict(params=v,description=cfg2(v),count=units3(v))for k,v in allparams.items()},bench=bench,omitted=['JLS38'],live=False)))
    finish(f,dict(orders=False,qualified=[],forward=0));seals[f.name]=verified(f)
    path=cat(f);atomic_write(path/'JLS.html',body.encode())
    atomic_write(path/'JLS.binding.json',canonical(dict(seals=seals,report=digest(f/'report.md'),state=digest(f/'state.json'),config=digest(f/'variants.json'),html=digest(path/'JLS.html'))))
    print(seals[f.name],len(report),len(body),flush=True)
def panel():
    curves={}
    for k in refs+trialkeys:
        for c in cost:curves[k+c]=[round(n/size,7)for n in look(c,k)['cal']]
    data0=[{key:a[key]for key in ('key','cost','phase','cagr','dd','n20','deep','thirdUsed','reserve','calmar','turn','relative')}for a in sel('metrics',case='normal',ref=parent)]
    return dict(curves=curves,rows=data0,models=refs+trialkeys,bounds={ph:[int(funds.core.days[x]-funds.core.days[0]) for x in (l,h)]for ph,l,h in spans})
page="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>JLS 三仓资金与深回撤</title><style>
body{background:#f2f5f4;color:#172e35;font:16px/1.7 system-ui,"Microsoft Yahei";margin:0}main{margin:auto;max-width:1130px;padding:24px}article,header{background:white;padding:24px;border-radius:16px;margin-bottom:20px}header{background:#153e46;color:white}h1{margin:8px 0}h3{color:#086451;font-size:21px}select{padding:7px 10px;margin:5px;border:1px solid #b6cdca;border-radius:6px;font-size:15px}table{border-collapse:collapse;font-variant-numeric:tabular-nums;width:100%;font-size:14px}section{overflow:auto}td{white-space:nowrap;text-align:right;border-bottom:1px solid #e8eeee;padding:7px 10px}tr:first-child{background:#ddeeea;font-weight:bold;position:sticky;top:0}td:first-child{text-align:left}small{color:#586b73}b{color:#047e66}i{color:#b55126}#pool{max-height:375px}svg{width:100%}text{fill:#567;font-size:15px}p{max-width:920px}tr:hover{background:#edf8f5}@media(max-width:600px){article,main,header{padding:12px}h1{font-size:24px}}</style>
<main><header>三仓研究　／　2026.12.28　／　已见历史<h1>减少资金占用后，风险去了哪里？</h1>52 个候选中，JLS33 改善了前段收益，仍有四次深回撤。没有通过全部要求的版本。</header>
<article><label>候选<select id="k"></select></label><label>对照<select id="r"></select></label><label>成本<select id="c"><option value="main">主成本</option><option value="stress">压力成本</option></select></label><label>期间<select id="p"><option value="all">完整历史</option><option value="pre">无 HYPE</option><option value="post">含 HYPE</option></select></label>
<div id="title"></div><div id="svg"></div><section id="pair"></section>
<small>图中虚线标记 20% 回撤。相对终值以所选对照为准。日历峰值按所选期间重新计算。</small>
<details><summary>全部路径按所选期间的年化排序</summary><section id="pool"></section></details></article><article>REPORT</article></main>
<script>
const d=PACK,$=n=>document.getElementById(n),pc=n=>(100*n).toFixed(2)+'%',table=a=>'<table>'+a.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</table>';
for(let n of ['k','r'])$(n).innerHTML=(n=='r'?d.models.slice(0,3):d.models.slice(3)).map(t=>'<option>'+t+'</option>').join('');
$('k').value='JLS33';$('r').value='JLR96';
function draw(){
const [k,r,c,p]=['k','r','c','p'].map(n=>$(n).value),[l,h]=d.bounds[p],rows=d.rows.filter(m=>m.phase==p&&m.cost==c),a=rows.find(x=>x.key==k),b=rows.find(x=>x.key==r);
const dd=[k,r].map(n=>{let top=0;return d.curves[n+c].slice(l,h+1).map(v=>{top=Math.max(top,v);return 1-v/top})}),z=Math.max(.24,...dd.flat()),y=v=>20+175*v/z;
$('title').innerHTML='<h3>日历回撤　<b>'+k+'</b>　<i>'+r+'</i></h3>';
$('svg').innerHTML='<svg viewBox="0 0 1040 232"><path d="M70 20H1020" stroke="#d6dedf"/><path d="M70 '+y(.2)+'H1020" stroke="#b76239" stroke-dasharray="5 5"/><text x="5" y="24">0%</text><text x="5" y="'+(y(.2)+4)+'">−20%</text>'+dd.map((ar,i)=>'<polyline fill="none" stroke="'+['#047e66','#b55126'][i]+'" stroke-width="1.6" points="'+ar.map((v,t)=>[70+t*950/(h-l),y(v)].join(',')).join(' ')+'"/>').reverse().join('')+'<text x="70" y="224">'+(p=='post'?'2025-09-05':'2021-10-06')+'</text><text x="915" y="224">'+(p=='pre'?'2025-09-05':'2026-12-10')+'</text></svg>';
let head=['策略','年化','相对终值','最大回撤','超过20%次数','至少20%天数','第三仓名义','预留本金','Calmar','年换手'],line=x=>[x.key,pc(x.cagr),pc((1+Number(x.relative))/(1+Number(b.relative))-1),pc(x.dd),x.n20,x.deep,pc(x.thirdUsed),pc(x.reserve),Number(x.calmar).toFixed(2),Number(x.turn).toFixed(2)];
$('pair').innerHTML=table([head,line(b),line(a)]);$('pool').innerHTML=table([head,...rows.sort((m,n)=>n.cagr-m.cagr).map(line)])}
for(let n of ['k','r','c','p'])$(n).onchange=draw;draw()</script></html>"""
if __name__=='__main__':run()

