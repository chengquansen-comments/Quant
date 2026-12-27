"""Local status, independent gates and offline report. All values taken from sealed research."""
from .z8_jy_cyclefund_separate import *
import html as safe
E34=loc34('review')
pieces=[base34,fr34,ab34,eq34,diag34,paired34,A34]
meta34=v34|{k:pid(k)for k in arms34}
@lru_cache(None)
def table34(f,n):return data(f,n)
def rows34(n,folder=A34,**q):return [y for y in table34(folder,n)if all(y[m]==str(u) for m,u in q.items())]
def take(n,folder=A34,**q):
    a=rows34(n,folder,**q);assert len(a)==1,(n,q,len(a));return a[0]
def fmt34(x):return format(float(x),'.2%')
def met34(k,c,ph='all',s='normal'):return take('metrics',key=k,cost=c,case=s,phase=ph)
def press34(k,c,t,s='normal',ph='all'):return take('risk',key=k,cost=c,case=s,phase=ph,clock=t,test='extreme')
def gates34():
    gates=[];summary=[];p=float(take('pbo',family='all',blocks=8)['pbo'])
    def both(k,r,s='normal'):
        return all(float(met34(k,c,s=s)['calmar'])>float(met34(r,c,s=s)['calmar'])for c in cost)
    for k,r in product(branches,refs):
        w={};d0={};g={};omit={};match=True;forward=True;orig=True
        for c in cost:
            a=met34(k,c);b=met34(r,c)
            gap=float(a['cagr'])-float(b['cagr']);red=float(b['dd'])-float(a['dd'])
            orig=orig and ((gap>=.20 and red>=0)or(gap>=0 and red>=.05))
            tag=dict(key=k,cost=c,ref=r)
            w[c]={str(x['n'])+('-tail'if int(x['tail'])else '-head'):x for x in rows34('windows',phase='all',**tag)}
            z=take('robust',**tag);d0[c]={v:float(z[v])for v in ('iid','adjusted')}
            g[c]={x['start']:float(x['log'])for x in rows34('events',**tag)}
            e=take('index',eq34,phase='all',**tag)
            match=match and int(e['ok'])==1 and float(e['calmarDelta'])>0 and float(e['relative'])>0
            for name in (k,'choice'):
                f=take('forward',target=name,cost=c,ref=r)
                forward=forward and float(f['calmar'])>float(f['base'])
            if r in ('JY33L','J01'):
                drop=rows34('index',ab34,cost=c,key=k);assert len(drop)==13
                pn='parent'if r=='JY33L'else 'base';rn='vs33'if r=='JY33L'else 'relative'
                omit[c]={x['start']:float(x['calmar'])>float(x[pn])and float(x[rn])>0 for x in drop}
                best=next(x for x in drop if x['start']==z['best'])
                summary.append(dict(**tag,best=z['best'],first=d34[int(z['best'])],last=d34[int(best['end'])],changed=best[rn],cm=float(best['calmar'])-float(best[pn]),minimum=min(float(x[rn])for x in drop),positive=sum(float(x[rn])>0 for x in drop),passboth=sum(omit[c].values())))
        adj=[both(k+suffix,r)for suffix in ['s','f']]
        delayed=both(k,r,'single')and all(float(met34(k,c,s='single')['multiple'])>float(met34(r,c,s='single')['multiple']) for c in cost)
        result=robust34.decide(w,d0,p,adj,match,delayed,both(k,r),complete=True,independent_events=g,omissions=omit or None,walk_forward=forward,forward=None,original_limits=orig)
        gates.append(dict(key=k,ref=r,neighborsPct=sum(adj)/len(adj),status=result['status'],**result['gates'],history='仅当地60条路径，跨分支总族不完整',scope='撤回本轮覆盖到JY33L，不回退全部父机制'))
    return gates,summary
def tbl34(head,rows):
    return '|'+head+'|\n|---|'+'---:|'*head.count('|')+'\n'+'\n'.join('|'+'|'.join(row)+'|'for row in rows)
def pair34(fn):return '／'.join(str(fn(c))for c in cost)
def fmtrow(k,n,ph='all',s='normal'):
    return pair34(lambda c:(fmt34 if n not in ['time15','n15','n20','auth'] else str)(met34(k,c,ph,s)[n]))
def riskrow(k,n):return pair34(lambda c:press34(k,c,n)['hits'])
def make34(gates,omit):
    focus=['JY33L',*branches]
    tab=tbl34('策略|指数年化|日历最大回撤|≥15% 次数|≥15% 天数|≥20% 次数|相对 J01 终值',[[k]+[fmtrow(k,n)for n in ['cagr','dd','n15','time15','n20','relative']]for k in views34])
    st=tbl34('策略|极端收盘|审批后|重叠上界|延迟最大回撤|原生 94 期相对 J01',[[k,riskrow(k,'close'),fmtrow(k,'auth') if k in focus else '未归档',riskrow(k,'overlap'),fmtrow(k,'dd',s='single'),pair34(lambda c:fmt34(take('native',key=k,cost=c)['relative']))] for k in views34])
    by=tbl34('策略|无 HYPE 相对 J01|有 HYPE 相对 J01|对 JY33L 全期|等敞口对 JY33L|去布油相对 J01',[[k,fmtrow(k,'relative','pre'),fmtrow(k,'relative','post'),fmtrow(k,'vs33'),pair34(lambda c:fmt34(take('index',eq34,key=k,cost=c,ref='JY33L',phase='all')['relative']))if k in branches else '—',fmtrow(k,'relative',s='exOil')]for k in views34[1:]])
    def rb0(k,n):return pair34(lambda c:fmt34(take('robust',key=k,cost=c,ref='J01')[n]))
    gate=tbl34('策略|126 首端|126 尾端|252 首端|252 尾端|前三正贡献段|扣前三段相对 J01',[[k]+[rb0(k,n) for n in '126H 126T 252H 252T top3 ex3'.split()]for k in views34[1:]])
    breaks=tbl34('事后拆解|保留动作|相对 JY33L 终值|审批后|重叠上界|延迟相对 JY33L',[[k,arms34[k],fmtrow(k,'vs33'),fmtrow(k,'auth'),riskrow(k,'overlap'),fmtrow(k,'vs33',s='single')]for k in arms34])
    erase=tbl34('策略|撤同期对 J01 最佳贡献段后相对 J01|撤相对 JY33L 最佳段后相对 JY33L|逐一撤销仍胜 JY33L 段数',[[k]+[pair34(lambda c:fmt34(next(x for x in omit if x['key']==k and x['cost']==c and x['ref']==r)['changed']))for r in ['J01','JY33L']]+[pair34(lambda c:str(next(x for x in omit if x['key']==k and x['cost']==c and x['ref']=='JY33L')['positive'])+'/13')]for k in branches])
    return memo34.replace('MAIN34',tab).replace('RISK34',st).replace('STAGE34',by).replace('ROB34',gate).replace('ARMS34',breaks).replace('ERASE34',erase)
memo34="""# 三仓风险共用与五行流转复核

J01 继续正式检阅，JY31D 保留收益参照，JY33L 继续作为风险研究参照。新方案中 JY36 的常态收益最高，缩短了深回撤时间，仍无法同时保住 JY33L 的收益和最大回撤。事后单项 JY34-C 用较小机会成本保留了部分保护，适合下一批独立观察。没有通过验收的版本。

## 一　账户能否承受旧新仓同时占用

RISK34

表内均为主／压力成本。前三列是模拟压力达到权益 100% 的天数。冲击是既有逐腿极端向量的 1.3 倍，采用上一轮固化的分档保证金，第三仓损失 45%，另加剩余名义 15% 保证金及成本。测得的是情景缺口，无法推断真实强平概率。审批后按模拟持仓及已许可新增计算。JY34～37 加入按工具记账的第三仓新旧重合和 V7 实仓估价，审批口径比原版更保守。收盘按模拟成交后持仓评估。重叠上界把核心反向仓绝对量合并、第三仓旧仓加新目标，包含未获批目标，可能重复计同向仓。

JY36 在正常、延迟一期、换仓阻塞、加密减仓半量、第三仓半量和移除布油的两档成本下，审批后和收盘均为零缺口。最高审批压力仍有 96.98%／97.97%。未成交旧仓与目标重叠上界在换仓阻塞时有 15／14 天超线。JY33L 对应为 26／24 天。更严格的 JY37A 把正常重叠上界降至 10／9 天，收益牺牲更大。80% 只用于限制新增与形成目标折扣，历史持仓、价格变动和分步执行仍会使压力超过该水平。

## 二　收益与回撤

MAIN34

共同历史为 2021-10-06 至 2026-12-10，1,300 期。执行本金固定 75,000 U，年化取净收益指数逐期复合后按实际日期折算，固定规模净现金单列。日历净值统计最大回撤、次数与水下时间，Calmar、Sharpe、Sortino、最差 5% 平均损失和周期归因按共同收盘。主压单边 10／30 基点，另记资金费、调拨及成交。JY36 全期固定规模现金相对 J01 多 15,673／14,156 U，相对 JY33L 少 9,183／7,650 U。

保留每日共同收盘、已完成的 UTC20 加密信号和北京时间 08 时首挂。小时不决定买卖点，分钟行情只模拟成交。长窗保留上游 V7 保护时钟和日收益代理，第三仓按次开代理。原生 94 期从 2026-07-29 到 12-10 单独开账，沿用原目标预置核心和空第三仓，模拟七合约及第三仓成交。原生期与长窗重叠，尚无独立前瞻或本轮真实委托。单移沿用历史一次性信号与报价延迟，V7 的逐笔排队延迟无法由长窗还原。

## 三　五行、周期和势能

风险权利和资金权利分开。加密与 V7 仍为核心，第三仓承接可收回的余额。保留 345、WXC15、SV12、JX109、双核心 1.075 倍请求、10 期仓龄分步与加密新增审批规则。新增折扣和原仓龄限制逐腿取严。默认折扣首次移动最多 6.25 点，同向持续后每次 12.5 点，恢复同速，邻域 s 和 f 分别用半速与 1.5 倍速度。

**土生金，JY34。** 先用已持、在途和核心请求估算第三仓新增空间，再按第三仓旧新实际目标重合、双核原始请求与 80% 承载线的差额形成共同折扣。审批后尾部压力下降。相对 JY33L，主成本修复、扩张阶段分别少 5.34、6.52 个净对数百分点，转弱仅多 0.99 个。直接按申请收缩两核，会提前压低仍在盈利的仓位。

**金生水，JY35。** 上期目标与本期仍持有的超额部分、在途买入按情景计价，流动性缓冲取近五次压力峰值逐期衰减。它是按名义估算的退出压力，包含价格漂移。主成本有 936 期缓冲非零，实际共同折扣非零 178 期。相对 JY34 无 HYPE 段终值低 10.50%／9.44%，重复预留代价大。

**水生木，JY36。** 两核心分别看 5／21、21／63、42／126 期快慢均线。价格高于快线且快线尚未高于慢线时视为修复。按三档修复占比，对本次新增请求与实际库存缺口的交集让位。退被动预留并留 2.5 点缓冲，约束第三仓新增首次最多 2.5 点，后续 5 点。旧仓未退仍占用。相对 JY34 全期终值仅多 0.85%／0.96%，入篮后为 −0.02%／+0.07%。主成本多赚 658 U，其中加密 26、V7 490、第三仓 142 U。前三正贡献段占单项正贡献 84.38%／78.88%。同类减仓任务配平后基本没有更快兑现。

**火生土，JY37。** 价格弱于或等于快线、快线仍高于慢线时视为转弱。当前剩余持仓的最高浮盈按回吐比例和转弱周期占比形成缓冲，回吐一半时达到这一部分最大权重。相对 JY34 主压都付出额外收益，最深回撤未改善。JY37A 联合版将水火缓冲取大再合并修复让位，仍有较多预留。四阶段按独立合成市场时钟事后归因，信号使用各核心自己的周期，不能把同日市场分组当作触发原因。

## 四　跨市场与资金配平

STAGE34

按 2025-09-05 收盘分界，前 982、后 318 期。两段是时间切分，不能单独识别 HYPE 的因果影响。JY36 的深回撤天数较 JY33L 少 23／25 天，全部发生在前段，后段两者均为 9／9 天。去布油从第一期剔除 BNO 重新排名与成交。按实际平均总名义同比降低较高一侧的两核申请并重算交易，差异均在 0.10 个百分点内。配平后 JY36 对 JY33L 终值低 5.42%／2.65%，最大回撤深 0.21／0.26 点。匹配系数只用于事后解释。当期同预留现金对照保留原核心成交与调拨成本，把第三仓交易净损益剥离，按对数恒等式计算。

## 五　拆分后的反证

ARMS34

对 JY33L 的固定现金损失中，JY36 主成本加密少 2,925 U、V7 少 6,400 U、第三仓多 142 U。2025 与 2026 两个年度相对终值分别低 7.95% 和 4.19%。事后单项 JY34-C 在六情景双成本下审批及收盘无缺口，但重叠上界仍有风险。JY34-V 在部分情景继续出现审批缺口。JY36-R 让位单项没有消除缺口，第三仓半量主成本落后 0.42%。这些拆分只解释因果机制，不能按结果重新定义主项或替代正式策略。

## 六　抗过拟合

ROB34

126／252 期分别从两端切分，按窗内重置高点的 Calmar 计胜。后段仅有 2 个完整 126 期和 1 个 252 期窗口，不能单独验收。扣前三采用同步对数差额。另逐段撤回本轮新机制并以原始开账重算，13 段包含同一危机与恢复过程，沿用上轮边界。撤回期间沿用 JY33L 的决策与自身已持库存，未把上游机制一并退回 J01。

ERASE34

八块 PBO 上轮 40 条为 52.86%，加上本轮预设 15 条为 65.71%，再含五个事后对照的 60 条为 68.57%，六块为 70%。只反映可复核的局部族。按 60 条的 DSR 度量整条策略自身的收益，不能单独解释新增价值。第 504 期后按双成本较低 Calmar 扩窗选取，留一期隔离，首折 JY37A、随后六折 JY36。诊断拼接的后段 Calmar 为 26.37／23.46，低于 J01 的 28.25／25.17。未模拟跨策略切换的额外成交。JY36 相对 J01 的 63 期分段循环重采样 95% 终值差区间为 −5.77% 至 +80.40%／−8.26% 至 +76.32%，均跨零。

保留负面结论。三仓应共用风险核算，触发后分仓承担多少减仓仍待验证。下一批优先核对真实旧仓未退出、V7 和加密同时成交以及核心恢复撞上第三仓换仓的独立事件。检验按各仓能实际释放的压力和收益代价决定减仓顺序。暂停五期退出压力和浮盈回吐的机械叠加，暂不改登记或执行。"""
page34="""<!doctype html><html lang="zh-CN"><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>JY34–37 · 三仓与五行</title>
<style>
body{background:#f3f1eb;color:#163447;font:16px/1.8 system-ui;margin:auto;max-width:1130px;padding:16px}header,article{background:white;border-radius:14px;padding:3%;margin:16px 0}header{background:#173349;color:#fcfbf6}h1{font-size:clamp(24px,4vw,33px)}h2{font-size:22px;padding-top:10px;color:#106859}h3{margin-bottom:4px}section,article{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px;white-space:nowrap;text-align:right}td,th{padding:8px;border-bottom:1px solid #dae2e2}td:first-child{text-align:left}tr:first-child{background:#e5efeb;font-weight:bold}select{margin:5px 8px 0 0;min-width:95px;padding:9px;border-radius:6px;border:1px solid #b9c9c5;font-size:15px;background:white}svg{width:100%;display:block}b{color:#08725d}i{color:#ba4b25;font-style:normal}small{color:#566974}label{white-space:nowrap}summary{cursor:pointer}p{max-width:98%}
</style><header>QUANT　/　JY34–37　　研究观察　·　无委托权<h1>风险共用后，三仓付出了多少收益</h1>2021-10-06 至 2026-12-10　·　1,300 期　·　固定执行 75,000 U　·　无独立前瞻</header>
<article>
<label>候选 <select id=k>OPTS</select></label>
<label>对照 <select id=r><option>JY33L</option><option>J01</option><option>JY31D</option><option>JY34</option></select></label>
<select id=c><option value=main>主成本</option><option value=stress>压力成本</option></select>
<select id=p><option value=all>全窗</option><option value=pre>无 HYPE</option><option value=post>有 HYPE</option></select>
<h3>共同收盘回撤</h3><b id=ca></b>　<i id=cb></i>　<small>曲线按所选区间重置，表格列日历最大回撤。</small>
<div id=chart></div><section id=topline></section>
<h3>五行变化与三仓净现金差</h3><section id=elem></section>
<small>水按可比减仓任务配平。水土金为改善基点，木火为累计净对数百分点。现金差单位 U。</small>
<h3>执行情景与极端冲击</h3><section id=risk></section>
<small>缺口天数依次为审批后、收盘、旧新重叠上界。空缺表示没有同期审批日志。终值差按同情景计算。</small>
<h3>全窗稳健性</h3><section id=checks></section>
<small>每个窗口看 Calmar，按首尾分别对齐。95% 区间见证据表。自比时不显示相对验证。</small>
</article><article>REPORT</article><script>
const d=PACK,$=x=>document.getElementById(x),pct=x=>(100*x).toFixed(2)+'%',bp=x=>(10000*x).toFixed(2),num=x=>(+x).toFixed(2),tbl=(id,rows)=>$(id).innerHTML='<table>'+rows.map(row=>'<tr>'+row.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table>';
function draw(){
const [k,r,c,p]=['k','r','c','p'].map(z=>$(z).value),[l,h]=d.span[p],pick=(x,key)=>x.cost===c&&x.key===key&&x.phase===p,
m=(key,s='normal')=>d.me.find(x=>pick(x,key)&&x.case===s),lanes=[k,r].map(s=>{let high=0;return d.nav[c+s].slice(l,h+1).map(a=>{high=Math.max(high,a);return 1-a/high})}),z=Math.max(...lanes.flat());
$('ca').innerHTML=k;$('cb').innerHTML=r;
$('chart').innerHTML='<svg viewBox="0 0 940 210"><text x="0" y="20">0%</text><text x="0" y="171">−'+pct(z)+'</text>'+lanes.map((a,t)=>'<polyline stroke="'+['#08725d','#ba4b25'][t]+'" stroke-width="1.85" fill="none" points="'+a.map((b,i)=>[85+i*840/(h-l),14+154*b/z].join(',')).join(' ')+'"/>').reverse().join('')+'<text x="85" y="201">'+d.dates[l]+'</text><text x="835" y="201">'+d.dates[h]+'</text></svg>';
tbl('topline',[['方案','指数年化','终值倍数','最大回撤','≥15%次数','≥15%天数','最差5%损失','平均名义','年换手','Calmar'],...[k,r].map(t=>{let a=m(t);return [t,pct(a.cagr),num(a.multiple),pct(a.dd),a.n15,a.time15,pct(a.es),pct(a.gross),num(a.turn),num(a.calmar)]})]);
let a=d.el.find(x=>pick(x,k)&&x.ref===r);
tbl('elem',a?[['水 · 兑现','木 · 修复','火 · 扩张','土 · 水下负担','金 · 尾损','加密','V7','第三仓','合计'],[bp(a.water),num(a.wood*100),num(a.fire*100),bp(a.earth),bp(a.metal),...['crypto','v7','third','cash'].map(t=>Math.round(a[t]))]]:[['相同方案']]);
tbl('risk',[['场景','相对终值','回撤','对照回撤','候选缺口天数','对照缺口天数'],...Object.entries(d.cases).map(([s,name])=>{let a=m(k,s),b=m(r,s),hit=x=>[x.auth||'—',x.closeN,x.overN].join(' / ');return [name,pct(a.multiple/b.multiple-1),pct(a.dd),pct(b.dd),hit(a),hit(b)]})]);
let g=d.rb.find(x=>x.cost===c&&x.key===k&&x.ref===r);
tbl('checks',g?[['126 首尾','252 首尾','最大正段','前三正段','扣前三段后','有效正段'],...[g].map(x=>[pct(x['126H'])+' / '+pct(x['126T']),pct(x['252H'])+' / '+pct(x['252T']),pct(x.top1),pct(x.top3),pct(x.ex3),num(x.effective)])]:[['相同方案']])}
for(let k of ['k','r','c','p'])$(k).onchange=draw;draw()</script></html>"""
def publish34():
    seals={x.name:verified(x)for x in pieces}
    d.locally(begin34,v34=meta34)(E34,'review',dict(inputs=seals.copy(),conclusion='保留J01。研究结果非前瞻，单独拆解只作事后证据。'))
    gates,omit=gates34()
    msg=make34(gates,omit)
    rowsave(E34,'gates.csv',gates);rowsave(E34,'omissions.csv',omit)
    me=[];curves={}
    for k,c in product(views34,cost):
        curves[c+k]=(read34(c,k)['nav']/size).round(10).tolist()
        for x in rows34('metrics',key=k,cost=c):
            ph,s=x['phase'],x['case']
            me.append(dict(**x,closeN=press34(k,c,'close',s,ph)['hits'],overN=press34(k,c,'overlap',s,ph)['hits']))
    rowsave(E34,'comparison.csv',me)
    finish(E34,dict(paths=len(me),orders=False,qualified=[],forward=0));seals[E34.name]=verified(E34)
    report=msg+'\n\n## 版本与复现\n\n'+'　'.join(k+' = '+v for k,v in meta34.items())+'\n\n'+ '　'.join(read_json(x/'protocol.json')['strategy_id']+'@0.1.0'for x in [*pieces,E34])+'\n\n第一次汇总时周期计数与表名用了同一参数名，保留失败记录，audit-r1 使用原已冻结路径修正导出。完整重放依赖 Quant 上游冻结快照和历史模块。审批与限额均指模拟。'
    atomic_write(E34/'report.md',report.encode())
    atomic_write(E34/'state.json',canonical(dict(goal='统一预算与周期变化对三仓增量',baseline=j1,forward=0,qualified=[],watch=['JY31D','JY33L'],diagnostic=['JY36','JY34-C'],orders=False,completed=list(seals),verified='额外加密减仓在既有六种场景减少审批缺口。双核联减损害趋势收益。',negative='JY35的五期流动性缓冲与37A联合版代价高，37未压低最深回撤。',bottleneck='原生94期，未有独立前瞻事件。',next='新旧重叠时，按可释放压力与机会成本确定分仓顺序。',hashes=seals)))
    atomic_write(E34/'candidates.json',canonical(dict(ids=meta34,parameters=read_json(base34/'protocol.json')['parameters'],parent=read_json(E/'candidates.json'),posthoc=arms34,orders=False,qualified=[])))
    sect=cat(E34);panel=dict(me=me,el=data(A34,'roles'),rb=data(A34,'robust'),nav=curves,span={ph:[l,h]for ph,l,h in spans},dates=d34,cases=dict(normal='正常',single='延迟一期',stuck='换仓阻塞',half='加密减半',half3='第三仓半量',exOil='去布油'))
    text=page34.replace('OPTS',''.join('<option>'+k+'</option>'for k in ['JY36','JY34','JY35','JY37','JY37A'])).replace('REPORT',render(msg)).replace('PACK',json.dumps(panel,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    atomic_write(sect/'JY34-37.html',text.encode())
    binding=dict(html=digest(sect/'JY34-37.html'),report=digest(E34/'report.md'),config=digest(E34/'candidates.json'),state=digest(E34/'state.json'),seals=seals)
    atomic_write(sect/'JY34-37.binding.json',canonical(binding));print(sect,flush=True)
if __name__=='__main__':publish34()

