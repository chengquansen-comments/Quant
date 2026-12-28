"""JLR promotion gates and offline report. No orders or switch of any registration."""
from .z8_jlr_audit import *
from .z8_wx38_report import render
from tools.data_center.storage import canonical,atomic_write
from functools import lru_cache
import json
@lru_cache(None)
def rows(f,n):return data(f,n)
def sel(n,folder=AU,**q):return [r for r in rows(folder,n)if all(r[k]==str(v)for k,v in q.items())]
def one(n,folder=AU,**q):
    a=sel(n,folder,**q);assert len(a)==1,(n,q,len(a));return a[0]
def met(k,c,r=anchor,s='normal',p='all'):return one('metrics',key=k,cost=c,ref=r,case=s,phase=p)
def pc(x):return format(float(x),'.2%')
def num(x):return format(float(x),'.2f')
def pair(fn):return '／'.join(str(fn(c))for c in cost)
def cell(k,n,r=anchor,s='normal',p='all',fmt=pc):return pair(lambda c:fmt(met(k,c,r,s,p)[n]))
def tbl(head,items):
    return '|'+head+'|\n|---|'+'---:|'*head.count('|')+'\n'+'\n'.join('|'+'|'.join(map(str,x))+'|'for x in items)
def gates():
    out=[]
    pbo=float(one('pbo',scope='unique',blocks=8)['pbo'])
    for k in retest:
        for ref in refs:
            win={};dsr={};ev={};om={};delay=match=wf=preserve=nohit=True
            for c in cost:
                head=dict(key=k,cost=c,ref=ref)
                win[c]={v['n']+('-tail'if v['tail']=='1'else'-head'):dict(status=v['status'])for v in sel('windows',phase='all',**head)}
                a=one('robust',**head);dsr[c]={v:float(a[v])for v in ['iid','adjusted']}
                ev[c]={v['start']:float(v['log'])for v in sel('events',**head)}
                if k==watchkey:
                    om[c]={}
                    for x in sel('omit',dropdir(ref),cost=c):
                        if x['mask'].startswith('1-'):
                            om[c][str(json.loads(x['groups'])[0][0])]=float(x['relative'])>0 and float(x['cm'])>0
                u=one('matches',checkdir(k),**head)
                match=match and u['ok']=='1' and float(u['relative'])>0 and float(u['cm'])>0
                w=one('wf',target=k,cost=c,ref=ref)
                wf=wf and float(w['calmar'])>float(w['base'])
                a=met(k,c,ref,'single');b=met(ref,c,ref,'single')
                delay=delay and float(a['relative'])>0 and float(a['calmar'])>float(b['calmar'])
                for q in sel('metrics',phase='all',**head):
                    nohit=nohit and sum(int(q[n]) for n in ['authHits','cutHits','closeHits'])==0
            cm=lambda key:all(float(met(key,c)['calmar'])>float(met(ref,c)['calmar'])for c in cost)
            near={'JLR54':['JLR77','JLR78','JLR79','JLR80'],'JLR65':['JLR67','JLR68','JLR69','JLR70'],'JLR90':['JLR89','JLR91'],'JLR96':['JLR95','JLR97'],'JLR80':['JLR54','JLR79']}.get(k,[])
            # Boundary settings have only one-sided controls. No passing neighborhood claimed.
            eligible=near if k in ('JLR54','JLR65')else []
            perf=one('screen',key=k)
            z=gate0.decide(win,dsr,pbo,[cm(t)for t in eligible],match,delay,cm(k),complete=True,independent_events=ev,omissions=om or None,walk_forward=wf,forward=None,original_limits=bool(int(perf['both']))and nohit)
            out.append(dict(key=k,ref=ref,verdict=z['status'],**z['gates'],zero_gap=nohit,local_only=True,qualified=False))
    return out
def run():
    linked_runs=paths0+[AU]
    seals={x.name:verified(x) for x in linked_runs}
    freeze0(OUT,'report',allspec,dict(bind=seals.copy(),note='旧版与新族不混为独立样本。上边界95%仅有单侧反证，邻域按证据不足。归档及手动复核。'),linked_runs)
    g=gates();rowsave(OUT,'gates.csv',g)
    assert not any(z['verdict']=='通过'for z in g)
    keys=refs+['JLR34','JLR54','JLR65','JLR80','JLR90','JLR95','JLR96']
    index={q['key']:q for q in rows(AU,'screen')}
    assert [k for k in index if index[k]['both']=='1']==['JLR80','JLR96']
    index.update({base:dict(groups=40,signals=71),anchor:dict(groups=38,signals=65)})
    table1=tbl('策略|结构／信号|年化|最大回撤|15%次数|20%次数|15%天数|年换手',[[k,str(index[k]['groups'])+'／'+str(index[k]['signals']),cell(k,'cagr'),cell(k,'dd'),*[cell(k,n,fmt=str)for n in ['n15','n20','time15']],cell(k,'turn',fmt=num)]for k in keys])
    table2=tbl('方案|无 HYPE 对 JYP06|无 HYPE 对 JPL37|有 HYPE 对 JYP06|有 HYPE 对 JPL37|原生对 JPL37',[[k]+[cell(k,'relative',ref,p=ph)for ph in ['pre','post']for ref in refs]+[pair(lambda c:pc(one('native',key=k,cost=c,ref=anchor)['relative']))]for k in retest])
    table3=tbl('方案|对 JYP06 配平|对 JPL37 配平|延迟一期|换仓阻塞|加密半量|第三仓半量|撤布油',[[k]+[pair(lambda c:pc(one('matches',checkdir(k),key=k,cost=c,ref=ref)['relative']))for ref in refs]+[cell(k,'relative',s=s)for s in tests]for k in retest])
    table4=tbl('方案|126 首|126 尾|252 首|252 尾|最大正段|前三正段|扣前三段',[[k]+[pair(lambda c:pc(one('robust',key=k,cost=c,ref=anchor)[f]))for f in ['126H','126T','252H','252T','top1','top3','ex3']]for k in retest])
    table5=tbl('情景|日线决策后峰值|订单审批后峰值|收盘峰值|不扣被拒申请时的峰值|审批后缺口天数',[[s]+[cell('JLR96',n,s=t)for n in ['cutMax','authMax','closeMax','uncutPeak']]+[cell('JLR96','authHits',s=t,fmt=str)]for t,s in labels.items()])
    report=memo.replace('OVERVIEW',table1).replace('STAGES',table2).replace('EXECUTION',table3).replace('ROBUST',table4).replace('SAFETY',table5)
    finish(OUT,dict(qualified=[],orders=False,forward=0));seals[OUT.name]=verified(OUT)
    versiontext='\n\n## 版本和组件索引\n\n'+'、'.join(dict.fromkeys([version(k)for k in [*refs,*trialkeys]]+ [n for p in linked_runs for n in read_json(p/'protocol.json')['variants'].values() if isinstance(n,str)]))+'\n\n'+'、'.join(read_json(p/'protocol.json')['strategy_id']+'@0.1.0'for p in linked_runs+[OUT])
    atomic_write(OUT/'report.md',(report+versiontext+'\n').encode())
    atomic_write(OUT/'state.json',canonical(dict(baselines=refs,scope='重构JPL37，20组35项以内，保持双成本年化与最大回撤',complete=seals,history_only=True,qualified=[],orders=False,forward=0,observations=['JLR96','JLR34'],negative='等敞口、非重叠窗口、撤最佳后及执行压力存在反证。收益主要集中于后段。',next='核对分腿成交与真实未退状态，优先验证第三仓预算改动的独立收益。')))
    mode=lambda k:'net'if k in netset else 'split' if k in pairs4 else 'settled'if k in recs else'raw'
    atomic_write(OUT/'variants.json',canonical(dict(models={version(k):dict(params=p,budget=mode(k),counts=complexity(p),run=locate(k).name)for k,p in allspec.items()},fields='正常趋势状态，行业模式，第三仓，双核投票，重启追价，仓龄中心，V7压力线，目标限额，强制限制',baseline=refs,live=False)))
    panel=dict(me=rows(AU,'metrics'),screen=rows(AU,'screen'),opts=retest,refs=refs,scenario=labels,curves={c+k:(ledger(c,k)['nav']/size).round(10).tolist()for k in refs+retest for c in cost},days=d34,span={n:[l,h]for n,l,h in spans})
    body=page.replace('REPORT',render(report)).replace('PACK',json.dumps(panel,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    path=cat(OUT);atomic_write(path/'JLR.html',body.encode())
    atomic_write(path/'JLR.binding.json',canonical(dict(seals=seals,report=digest(OUT/'report.md'),config=digest(OUT/'variants.json'),state=digest(OUT/'state.json'),html=digest(path/'JLR.html'))))
    print(path)
labels=dict(normal='原时钟',single='延迟一期',stuck='换仓阻塞',half='加密卖量减半',half3='第三仓半量',exOil='去布油')
memo="""# JPL37 重构 ｜ 20 组、32 项的代价

JLR96 在已见全窗同时守住了 JYP06 和 JPL37 两档年化与最大回撤。按原风险预留口径，JLR80 也达到四项数值门槛，但两档常态审批各有两个超线日。JLR96 在异常成交、分段、等敞口与撤回关键行情后均有明显反证。没有可靠晋升版本。正式 JYP06、并列 Z3 与默认仓位检阅保持原样。

## 一　同一账本的结果

OVERVIEW

116 个登记版本含 JPL37 原样复算和各项拆解，其中 89 个达到规模要求，2 个全窗同时达到两基线的双成本收益与最大回撤要求。没有精简版在无 HYPE 与有 HYPE 两段分别做到这一点。JLR34 只换加密正常趋势控制，在两段均保住双基线，但仍有 36 组、62 项，且去掉末端上限只改变了入篮前 3 个目标日，保留为小样本对照。

全窗为 2021-10-06 至 2026-12-10，共 1,300 个纽约共同收益期。表内双数依次为主成本和压力成本。按固定 75,000 U 还原执行规模，以逐期净收益指数复合并按实际日期年化，另列现金盈亏。最大回撤按日历净值至高水位计算，恢复前高后才计新事件。Calmar、Sharpe、Sortino 及最差 5% 平均损失按共同收盘。沿用两档 10／30 基点、原资金费、调拨、库存和部分成交。UTC20 已完成日线结合美股共同收盘，北京 08 时首挂，分钟仅模拟成交。

压力成本下，JLR96 全期额外净现金较 JPL37 多约 4,406 U。加密少 1,596 U，V7 多 6,529 U，第三仓少 527 U。主成本相应为少 1,679、多 6,969、多 893 U。改善主要来自半导体。以共同市场 21／63 期周期归因，主成本修复和扩张阶段相对 JPL37 各少 3.49、3.72 个净对数点，转弱与收缩阶段各多 5.25、6.34 个。阶段归因受持仓延续影响。

## 二　从三仓到统一风险评估

|决策范围|正式 JYP06 组／项|母版 JPL37 组／项|JLR96 组／项|
|---|---:|---:|---:|
|加密正常趋势状态|10／14|8／11|6／8|
|半导体|13／25|13／22|10／17|
|第三仓与资金归还|12／24|12／24|1／2|
|组合风险与执行附加项|5／8|5／8|3／5|
|合计|40／71|38／65|20／32|

沿用上轮独立功能组与规则计数，不按代码行或原始特征数计。加密的 BTC 周期、非正常档、HYPE 独立打分、底部防守、314／355、基础 345、上游保护和成交底座不在分母。原三仓和半导体三本分账都保留。20 组相对正式版减半，相对 38 组母版精简 47.37%。

**木与火，统一趋势状态。** ETH、SOL 正常档共用相同的状态规则。突破两倍标准差且带宽扩张后进攻，守住中线就续持。普通弱势或放量破位共用低额度，背离进入更严格的暂停与解除。保留原共同止险和 BTC 相对强度分位轮换。移除正常档两套影子尾损和高位 RSI 限制。把普通退档和完全暂停合为单一冷却的 JLR01 反而损失大量上涨。保留两种动作的 JLR34 与母版目标只差三个日子，现有历史不足以证明被删的低频保险无用。

**火与金，重建深跌恢复。** 两个短模块保留周度、急震、天气、相对弱势和模型保护，SMH 方向保留顶部及泡沫约束。长均线下回撤不足 15% 时等待。保留原牛市 20%、熊市 40% 深跌分界，普通恢复需回到 20 日线上方并满足弱势、斜率和等待限制。从防守首次进入普通反弹按方向分账 33%、66%、99% 推进。原深跌进攻资格仍保留，JLR49 另测深跌也分步。上调普通进攻至原先研究过的 1.4 倍、在日线破位时降至 0.5 倍，进攻需原许可和 95% 总名义触发。该杠杆变化单独计入归因。HYPE 入篮后低于长线且回撤达到 15% 的行情仅一个连续区间。

**水，第三仓只做月度选择和定额。** 使用 LLY、GLD、SLV、BNO 四个长期有数据的品种，月度在原 195 正分中选强，无合格对象留现。不再给短历史 SPCX、ANT 独立试仓。限额为原评分强度乘 1.5 倍可用额度并受硬上限约束，原成交及小步推进保留。取消单独的热度、盈利追加、条件退款、多周期让位和首次限价。没有主动提前释放被动预留，因而第三仓平均实际名义由主成本 10.73% 升至 15.32%。这不是等风险替换。

**土与金，共用承载口径。** 保留 12 期压力加权均龄、双核投票、1.075 倍基础请求。去掉 WXC15 和对加密原始目标的独立折扣，按同一组合压力限制新申请。第三仓及加密沿用 80% 约束。V7 的 95% 线来自既有 85／90／95 反证上界，容许连带缩减留存申请。原申请仍在资金预留中，跨日风险只扣明确被拒的 V7 新增，未成交卖单、仓龄预留、已持义务不提前释放。若无法核实拒绝，按原申请上界诊断。JLR80 计原请求，JLR90 保留资金预留但只计获准目标和实持，JLR96 只去掉被拒的 V7 部分。此差别是事后修订。

## 三　市场分段与执行压力

STAGES

以上均为累计终值差。2025-09-05 共同收盘分界，前 982、后 318 期。两个时间段同时包含市场环境变化，不能单独归因给 HYPE。入篮后 JLR96 最大回撤 21.90%／22.25%，同期 JPL37 为 19.75%／19.96%。入篮前最大回撤 21.66%／23.74%。全窗最大回撤较小掩盖了后段回撤恶化。原生 94 期为 2026-07-29 至 12-10 合约独立开账模拟，和长窗重叠。

SAFETY

决策后、订单审批后及收盘后按不同可见库存估算。按既有极端向量 1.3 倍、逐工具分档维持保证金、第三仓下跌 45% 和剩余名义 15% 保证金计价。峰值达到 100% 只表示压力缺口，不能换算为实际强平概率。不扣拒绝量一列是在当前路径上保留原申请的保守反证，不是可执行订单总额。JLR96 的加密半量场景在 2024-02-29 两档审批均超线，额外延迟一期的压力成本于 2025-09-12 再超线。JLR90 六情景审批和收盘均没有缺口，但压力回撤 24.14% 高于母版。

EXECUTION

前两列是等平均名义重做三仓订单后的相对终值。其余列均对同情景 JPL37。配平只按名义误差调整高侧双核基础申请，最多四次，容差 0.10 个百分点。保持上游时钟和资金约束，释放的额度也会影响第三仓。另以不改变成交路径、按平均总名义配入无息现金的整体归因复核，JLR96 对 JPL37 终值仍低 24.69%／24.76%。同预留现金对照保留双核调拨和成交，只把第三仓交易收益换为零。调拨费用归 V7。所有模型使用同一冻结历史，不能用于收益承诺。

## 四　过拟合与反证

ROBUST

相对 JPL37 的不重叠窗口按两端对齐，扣前三仅剥离同步对数差额。另从原始状态完整重放，最大正贡献来自 2026-07-09 起的末段，撤该段后相对 JPL37 为 −3.14%／−5.19%，撤前三为 −13.48%／−14.55%。对正式 JYP06 撤最佳段后为 +2.11%／−0.85%，撤前三为 −7.74%／−10.74%。仓内信号各自预热、账户按当时持仓和余量连续回放。全开和全关对照均已核对原账。

本轮含两对照去重后 116 条经济路径，八块 PBO 27.14%。合并历史去重 293 条为 67.14%，高于 20% 上限。历史搜索族不完整，均为局部诊断。第 504 期起每 126 期按已实现双成本中较低的 Calmar 扩窗重选，隔离一期。后段拼接 Calmar 26.98／23.94，低于母版 30.26／26.89。只看固定 JLR96 为 28.47／24.94。DSR 反映自身收益，无法单独验证相对价值。无独立前瞻，不改变登记。

## 五　证据边界

半导体日级代理与第三仓次开代理沿用原冻结口径。首次行业重建部分日期新工具没有原持仓，无法通过目标比值恢复许可。原始缺失未填零。补算先复现 Z3 全部 1,301 个当日目标，按前一收盘的许可、已有重合与限制因子核算新工具。补算仅当日使用，后续上游状态继续冻结。首轮结果属条件反事实。最终 JLR96 所用 guarded 行业路径两档均无缺失工具，未依赖补算。许可校验两次失败及跨日原申请日志两次失败均保留，修订后复算。所有版本只在独立研究目录。"""
page="""<!doctype html><html lang=zh-CN><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>JLR ｜ JPL37 重构</title>
<style>body{margin:auto;max-width:1180px;background:#f2f2ec;color:#133142;font:16px/1.75 system-ui;padding:15px}header,article{background:white;overflow:auto;border-radius:15px;padding:3%;margin:14px 0}header{background:#133345;color:white}h1{font-size:clamp(23px,4vw,36px);margin:.3em 0}h2,b{color:#087666}small{color:#476275}section{overflow:auto}select{padding:9px;margin:4px;border:1px solid #b1c3c5;background:white;border-radius:7px}table{border-collapse:collapse;width:100%;white-space:nowrap;text-align:right;font-size:14px}td,th{padding:7px 9px;border-bottom:1px solid #dbe7e3}td:first-child{text-align:left}tr:first-child{font-weight:600;background:#e6f3ee}svg{min-width:640px;width:100%}i{color:#b6532f;font-style:normal}#list{max-height:380px}#list tr:first-child{position:sticky;top:0}</style>
<header>QUANT　/　JLR　·　2021-10-06 — 2026-12-10<h1>三仓精简后，收益和回撤能否一起保住？</h1>116 个版本　·　89 个满足规模限制　·　2 个全窗达到双基线　·　0 个通过验收</header>
<article><select id=k><option>JLR96</option><option>JLR90</option><option>JLR80</option><option>JLR65</option><option>JLR54</option><option>JLR34</option></select>
<select id=r><option>JPL37</option><option>JYP06</option></select>
<select id=c><option value=main>主成本</option><option value=stress>压力成本</option></select>
<select id=p><option value=all>全部收益期</option><option value=pre>无 HYPE</option><option value=post>有 HYPE</option></select>
<div id=intro></div><section id=chart></section><section id=main></section>
<small>曲线按共同收盘重新定基，最大回撤和次数按日历核算。现金为 75,000 U 固定执行规模。</small>
<h3>执行压力与分仓现金差</h3><section id=cases></section>
<small>压力缺口是极端压力达到权益 100% 的模拟日期数。现金差已按相同场景和所选基线配平。</small>
<h3>全部登记版本</h3><select id=f><option value=all>全部</option><option value=inside>20 组 35 项以内</option><option value=both>全窗达到双基线且满足规模</option></select><section id=list></section>
<small>过滤条件按全窗双成本，显示数值随上方时期和成本选择变化。原组合对照保持独立。</small>
</article><article>REPORT</article><script>
const d=PACK,$=i=>document.getElementById(i),pc=x=>(100*x).toFixed(2)+'%',nu=x=>(+x).toFixed(2),tbl=(id,t)=>$(id).innerHTML='<table>'+t.map(v=>'<tr>'+v.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table>'
function draw(){
const [k,r,c,p,f]=['k','r','c','p','f'].map(t=>$(t).value),[l,h]=d.span[p];
const m=Object.fromEntries(d.me.filter(x=>x.ref===r&&x.cost===c&&x.phase===p).map(x=>[x.key+x.case,x])),get=(name,s='normal')=>m[name+s],u=d.screen.find(x=>x.key===k)
$('intro').innerHTML='<h3>共同收盘回撤　<b>'+k+'</b>　<i>'+r+'</i></h3>'+u.groups+' 组结构、'+u.signals+' 项信号　·　'+d.days[l]+' 至 '+d.days[h]
const a=[k,r].map(t=>{let b=0;return d.curves[c+t].slice(l,h+1).map(v=>{b=Math.max(b,v);return 1-v/b})}),z=Math.max(...a.flat());
$('chart').innerHTML='<svg viewBox="0 0 960 212"><text x="5" y="20">0%</text><text x="5" y="173">−'+pc(z)+'</text>'+a.map((v,j)=>'<polyline fill="none" stroke="'+['#087666','#b6532f'][j]+'" stroke-width="1.6" points="'+v.map((b,i)=>[85+855*i/(h-l),16+b*155/z].join(',')).join(' ')+'"/>').reverse().join('')+'<text x="85" y="202">'+d.days[l]+'</text><text x="843" y="202">'+d.days[h]+'</text></svg>'
const title=['版本','年化','累计终值差','最大回撤','15%次数','20%次数','15%天数','平均名义','年换手','Calmar'],line=b=>[b.key,pc(b.cagr),pc(b.relative),pc(b.dd),b.n15,b.n20,b.time15,pc(b.gross),nu(b.turn),nu(b.calmar)]
tbl('main',[title,line(get(r)),line(get(k))])
tbl('cases',[['场景','终值差','最大回撤','审批峰值','审批缺口','收盘缺口','加密 U','V7 U','第三仓 U'],...Object.entries(d.scenario).map(([s,n])=>{let x=get(k,s);return [n,pc(x.relative),pc(x.dd),pc(x.authMax),x.authHits,x.closeHits,...['crypto','v7','third'].map(t=>Math.round(x[t]))]})])
tbl('list',[['版本','组','项',...title.slice(1)],...d.screen.filter(t=>f==='all'||+t[f]===1).sort((a,b)=>get(b.key).relative-get(a.key).relative).map(x=>[x.key,x.groups,x.signals,...line(get(x.key)).slice(1)])])}
for(let i of ['k','r','p','c','f'])$(i).onchange=draw;draw()</script></html>"""
if __name__=='__main__':run()

