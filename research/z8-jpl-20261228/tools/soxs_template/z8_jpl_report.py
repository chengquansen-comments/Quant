"""JPL decision inventory and frozen report."""
from .z8_jpl_audit import *
import html
reportdir=folder('delivery')
def table(head,items):
    return '|'+head+'|\n|---|'+'---:|'*head.count('|')+'\n'+'\n'.join('|'+'|'.join(str(y)for y in x)+'|' for x in items)
def percent(x):return format(float(x),'.2%')
def pair(fn):return '／'.join(str(fn(c))for c in cost)
@lru_cache(None)
def info(n):return data(summary,n)
def select(n,**kw):return [r for r in info(n)if all(r[k]==str(v)for k,v in kw.items())]
def val(k,c,ph='all',s='normal'):return select('metrics',key=k,cost=c,phase=ph,case=s)[0]
def pv(k,name,ph='all',s='normal'):
    return pair(lambda c:(str if name in ['n15','time15','n20','requests']else percent)(val(k,c,ph,s)[name]))
def audit_result(k):
    match=data(sid(k),'match')
    both=all(float(z['relative'])>0 and float(z['cm'])>0 and int(z['ok']) for z in match)
    delay=all(float(val(k,c,s='single')['calmar'])>float(val(base,c,s='single')['calmar']) for c in cost)
    full0=all(float(val(k,c)['calmar'])>float(val(base,c)['calmar'])for c in cost)
    fw=all(float(z['calmar'])>float(z['reference'])for z in select('walk',group=k))
    wins={};scores={};g={};om={}
    for c in cost:
        w=select('windows',cost=c,key=k,phase='all')
        wins[c]={r['width']+('-tail' if int(r['tail'])else '-head'):dict(status=r['gate'])for r in w}
        scores[c]={f:float(select('robust',key=k,cost=c)[0][f])for f in ['iid','adjusted']}
        g[c]={z['start']:float(z['log'])for z in select('events',cost=c,key=k)}
        if k in ablated:om[c]={r['label']:float(r['relative'])>0 and float(r['cm'])>0 for r in data(dropped(k),'results')if r['cost']==c and r['label'].isdigit()}
    near={'JPL24':['JPL62','JPL63'],'JPL79':['JPL61','JPL80']}.get(k,[])
    neighbors=[all(float(val(q,c)['calmar'])>float(val(base,c)['calmar']) for c in cost)for q in near]
    v=gate0.decide(wins,scores,float(select('pbo',family='unique',blocks=8)[0]['pbo']),neighbors,both,delay,full0,complete=True,independent_events=g,omissions=om or None,walk_forward=fw,forward=None,original_limits=bool(int(select('screen',key=k)[0]['joint'])))
    return dict(key=k,status=v['status'],**v['gates'],historical_only=True,scope='局部族，扩展分支未全收录')
def make():
    allruns=[*special,summary]
    seals={p.name:verified(p)for p in allruns}
    seal(reportdir,'delivery',plans,dict(seals=seals.copy(),notes='独立计数，不把等价实现重复当作成功。只对已跑情景给数值。邻域缺口视作证据不足。历史没有升级授权。'))
    rows=info('screen');assert len(rows)==89 and sum(int(z['half'])for z in rows)==31 and not any(int(z['joint'])for z in rows)
    gates=[audit_result(k)for k in validated]
    rowsave(reportdir,'gates.csv',gates)
    measure=[]
    for m in 'CVTR':
        for name,a in booklet[m].items():
            items=a if isinstance(a,list)else a.split()
            if m=='V':items=[data(SVD,'inventory')[i-1]['signal']for i in items]
            measure.append(dict(layer=m,block=name,count=len(items),rules='、'.join(items)))
    assert len(measure)==40 and sum(r['count']for r in measure)==71
    rowsave(reportdir,'inventory.csv',measure)
    finish(reportdir,dict(orders=False,qualified=[],experiment_count=89,forward=0))
    seals[reportdir.name]=verified(reportdir)
    inv={x['key']:x for x in rows};inv[base]=dict(structures=40,signals=71)
    keys=[base,'JPL00','JPL37','JPL48','JPL49','JPL79','JPL87','JPL24','JPL62','JPL64']
    head=table('版本|结构组|信号项|指数年化|最大回撤|≥15% 次数|≥15% 天数',[[k,inv[k]['structures'],inv[k]['signals']]+[pv(k,n)for n in ['cagr','dd','n15','time15']]for k in keys])
    parts=table('版本|无 HYPE|有 HYPE|原生 94 期|加密请求数|年换手',[[k,pv(k,'relative','pre'),pv(k,'relative','post'),pair(lambda c:percent(select('native',key=k,cost=c)[0]['relative'])),pv(k,'requests'),pair(lambda c:format(float(val(k,c)['turn']),'.2f'))]for k in [base,*validated]])
    def altrow(k):
        p=data(sid(k),'match')
        def event(c,t):
            if k not in ablated:return '未测'
            a=[r for r in data(dropped(k),'results')if r['cost']==c and (r['label'].isdigit() if t==1 else r['label'].startswith('top3'))]
            return percent(min(float(z['relative']) for z in a))
        return [k,pair(lambda c:percent(next(z['relative']for z in p if z['cost']==c))),pv(k,'relative',s='single'),pv(k,'relative',s='stuck'),pv(k,'relative',s='half3'),pair(lambda c:event(c,1)),pair(lambda c:event(c,3))]
    cmp=table('版本|等平均名义|延迟一期|换仓阻塞|第三仓半量|撤最佳|撤前三',list(map(altrow,validated)))
    rb=table('版本|126 首|126 尾|252 首|252 尾|最大正段|前三正段',[[k]+[pair(lambda c:percent(select('robust',key=k,cost=c)[0][n]))for n in ['126H','126T','252H','252T','top1','top3']]for k in validated])
    msg=memo.replace('RUNS',head).replace('PHASES',parts).replace('TESTS',cmp).replace('GATES',rb)
    ids='\n\n## 版本索引\n\n'+'、'.join([official.ID]+[pid(k)for k in plans])+'\n\n'+'、'.join(read_json(f/'protocol.json')['strategy_id']+'@0.1.0'for f in allruns+[reportdir])
    atomic_write(reportdir/'report.md',(msg+ids+'\n').encode())
    atomic_write(reportdir/'candidates.json',canonical(dict(baseline=official.ID,candidates={pid(k):spec for k,spec in plans.items()},sector=stages|{'middle':'SV39-middle'},structure=booklet,observations=validated,qualified=[],orders_enabled=False)))
    atomic_write(reportdir/'state.json',canonical(dict(goal='结构与信号分别减半，主压年化与最大回撤不退',complete=seals,official=official.ID,success=[],forward=0,reject='严格减半31项均未保收益。回撤下降不能替代净收益，JPL87机会成本依赖仓龄与名义。',watch='JPL37与JPL48仅研究，移除前三段后均落后。',next='保持三仓资本和退出边界，先验证少数状态引起的V7深跌恢复损失与第三仓浮盈扩张，不按日期或阈值补丁。',orders=False)))
    panel=dict(rows=rows,base=base,keys=keys,cost=list(cost),me=[r for r in info('metrics') if r['case']=='normal'],rb=info('robust'))
    text=page.replace('REPORT',render(msg)).replace('PACK',json.dumps(panel,ensure_ascii=False,separators=(',',':'),allow_nan=False))
    dst=cat(reportdir);atomic_write(dst/'JPL.html',text.encode())
    atomic_write(dst/'JPL.binding.json',canonical(dict(seals=seals,html=digest(dst/'JPL.html'),report=digest(reportdir/'report.md'),state=digest(reportdir/'state.json'),configuration=digest(reportdir/'candidates.json'))))
    print(dst)
memo="""# JYP06 精简实验 · 结构和信号能否同时减半

没有找到同时满足两项减半、两档年化不降和两档最大回撤不加深的版本。89 个版本中有 31 个达到两项减半，8 个同时守住两档最大回撤，却都损失收益。21 个版本守住了两档年化和最大回撤，其中包含一条母版同轨控制。JPL87 删减最多，JPL37 表现更稳定，JPL48 适合观察进一步删减资金流转。正式 JYP06 保持不变。

## 一　范围与计法

在有冻结上游数据支持的决策层，按 40 个可独立删除或替代的功能组、71 项独立决策规则计数。结构不超过 20 组，信号不超过 35 项才算减半。门槛对主、压成本分别使用原始净年化和日历最大回撤，浮点误差上限 1e−10。相同经济路径不重复作为支持。规则数与实际发单数分开。

| 计数范围 | 母版组／项 | JPL37 | JPL48 | JPL87 | JPL62 |
|---|---|---|---|---|---|
| 加密正常趋势档 | 10／14 | 8／11 | 8／11 | 8／11 | 7／7 |
| 半导体决策 | 13／25 | 13／22 | 13／22 | 13／22 | 9／12 |
| 第三仓与让位 | 12／24 | 12／24 | 8／18 | 4／7 | 1／2 |
| 组合风险与追价 | 5／8 | 5／8 | 5／8 | 5／8 | 3／5 |
| 合计 | 40／71 | 38／65 | 34／59 | 30／48 | 20／26 |

原三仓、半导体三分账和持仓核对不合并。共同冻结的 BTC 周期、非正常档、HYPE 独立打分、上游保护时钟、资本份额、314、355、345 基础报价、保证金及撮合底座未计入分母。部分版本沿用 directM 的底部简化，也不为此额外加删减分。因而减半只对上表清单成立，不能宣称整套系统代码、全部输入或交易次数减半。功能是按经济决策划分，账本持续保留未成交库存，内部指标、报价辅助计算和固定常数不单独计票。细目见 inventory.csv、screen.csv 与冻结协议。

## 二　同一组合账本

RUNS

以下双数均按主成本／压力成本。2021-10-06 至 2026-12-10 共 1,300 个共同收益期。固定执行名义 75,000 U，按逐期净收益指数复合和实际日数年化，日历最大回撤按高水位计，恢复前高后另计一次。现金差分开累计。原主压单边成本 10／30 基点，计资金费、调拨与部分成交。共同日线决策，已完成的加密 UTC20 日线、北京 08 时首挂，分钟只判成交。V7 以各候选独立仓开收与净收益，按冻结上游时点和许可传导。第三仓沿用次开代理。所有历史已经研究使用。

JPL00 只用 SV42 历史同轨三删，对 JYP06 两档逐期核对了核心目标、资金、压力、净值与日历回撤。低频恢复、衰退复核在现有历史无影响，不能据此确认未来也无用。JPL37 采用 JMS10-simpleM，取消 SOL 单腿独立退档和 BTC 轮换的最低名义、绝对涨幅限制，合并相对弱势与放量破位的上限。底部沿用 directM 的共用保底、当日跌压。V7 采用 SV37-restore，取消两项专用恢复和深跌时 252 日回撤二次复核，保留模型预警。

JPL48 在 JPL37 上改为 JX93 核心回收与盈利扩张，保留首次限价，超过原缓冲且未承诺的预留直接归还。取消 V7 单独增量回流、多周期修复优先及单独的需求释放时钟。JPL49 进一步取消浮盈扩张。JPL79 只留 195、盈利与速度增强和退闲置，JPL87 只留 195 与退闲置，二者均取消首开限价，连续仓龄中心改成 14 期。这两项是看到先前损失后的对照。JPL87 的压力年化仅高约 0.05 个百分点，≥20% 回撤从 1／2 增至 3／4 次。

JPL62 为同时保住两档回撤的减半组中年化最高者。加密用 JMS19-dualM，V7 用 SV37-half，第三仓只在四个长历史品种中按月选正分最强并按强度定额，不再执行过热、单独退款或增强。替换投票为两核均分增强，去掉 WXC15，保留 80%／90% 限额。相对 JYP06 主成本固定现金少约 33,039 U，其中加密、V7、第三仓各少 6,967、18,990、7,082 U，主要损失来自 V7。JPL64 属于另一种失败，额外提高进攻后，压力回撤扩大且出现审批压力缺口。

## 三　市场阶段与交易负担

PHASES

阶段收益为相对同窗正式版的累计终值差。以 2025-09-05 收盘为分界，982／318 期。后段可分的 126／252 期完整窗口为 2／1，证据不足。不能将时间差全部解释为 HYPE。原生 94 期为 2026-07-29 至 12-10 另行开账的合约成交模拟，与长窗重叠。移除首开限价的四条原生路径单独修正了旧适配器的默认开关，原始错误结果一并保留，仅用 native 目录的修订值。

主成本 JPL37 相对正式版净现金多 6,350 U，约 4,866 U 来自加密，1,383 U 来自 V7，101 U 来自第三仓。JPL87 加密和 V7 增加的现金被第三仓少赚约 6,199 U 抵消一部分。订单数只统计加密下单请求，不能解释为整个账户的真实成交笔数。相同预留现金对照逐期保持双核成交和调拨成本，以第三仓交易损益换现金，不假设资金再投。

## 四　执行和反证

TESTS

各列为相对同情景正式版的累计终值差。等名义按实际平均总名义降低较高侧的双核申请，重算全部库存和费用，允许误差 0.10 个百分点。额外延迟一期、加密卖量减半、第三仓半量、旧仓阻塞和去布油均分列。撤回按原 13 个阶段，在贡献最大的一段或前三段切回原规则后从头重算，双成本排序不同时交叉撤回并列最弱值。双核上游独立预热轨迹固定，持仓、成交和资金在同一账户中延续。全开和全关路径都与对应账本核对。

JPL37 与 JPL48 保留等敞口和撤最佳段优势，撤前三段后均落后。JPL79、JPL87 的等名义终值均明显落后，不能把名义差解释为择时收益。半量场景中部分版本仍有收盘决策压力达到 100% 的日期，审批后和成交后口径分列。即使零缺口也不能推断真实强平概率为零。

GATES

各项为相对正式 JYP06 的不重叠 Calmar 窗口胜率与正对数增量份额。按相同历史经济路径扣重，新族 88 条路径八块 PBO 为 35.71%，叠加可重建历史族后 179 条为 70.00%。上限为 20%。此前其他分支不能全部重建，按局部诊断处理。DSR 只衡量单条收益。504 期后隔离一期、每 126 期重选的严格减半组，后段终值比正式版低 32.92%／31.15%。拼接不含跨模型换仓成本。首轮参数与第二轮候选均在各轮回测前单独编号冻结，后轮已见前轮结果。缺邻域、独立前瞻和未完成反证均保留不足。没有候选通过验收，未改实盘和检阅。

## 五　复现

首次汇总遗漏 V7 诊断列，随后删除周期信号时未初始化启用状态，均在 screen-r2 修复，保留失败记录。JPL00 至 02 的已成路径由原归档续接。复现时从空的本轮输出目录直接运行修订版即可。完整历史重放依赖原 Quant 冻结输入和上游模块。"""
page="""<!doctype html><html lang=zh-CN><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>JPL ｜ 三仓删减的代价</title>
<style>body{max-width:1140px;margin:auto;padding:18px;background:#f2f1eb;color:#193449;font:16px/1.8 system-ui}header,article{padding:3%;margin:12px 0;border-radius:15px;background:white;overflow:auto}header{background:#173347;color:white}h1{font-size:clamp(24px,4vw,36px);margin:.2em 0}h2,b{color:#006953}section{overflow:auto}select{padding:9px;margin:5px;background:white;border:1px solid #859eac;border-radius:6px}table{white-space:nowrap;width:100%;text-align:right;border-collapse:collapse;font-size:14px}td,th{padding:8px 10px;border-bottom:1px solid #d8e1e0}td:first-child{text-align:left}tr:first-child{background:#e8efe9;font-weight:650}svg{display:block;width:100%;min-width:590px}circle{cursor:pointer}small{color:#536875}#all{max-height:380px}#all tr{cursor:pointer}#all tr:first-child{position:sticky;top:0}</style>
<header>QUANT　/　三仓决策研究　·　JYP06　·　固定 75,000 U<h1>删掉一半后，还能守住收益吗？</h1>89 个试验版本　·　31 个双减半　·　0 个同时守住两档收益与最大回撤</header>
<article><select id=k></select><select id=c><option value=main>主成本</option><option value=stress>压力成本</option></select><select id=p><option value=all>全部 1,300 期</option><option value=pre>无 HYPE</option><option value=post>有 HYPE</option></select><select id=f><option value=all>全部方案</option><option value=half>结构和信号双减半</option><option value=preserve>全窗主压年化与回撤达标</option></select>
<p id=desc></p><section id=focus></section><h3>信号数与累计终值差</h3><small>纵轴为相对正式 JYP06 的累计终值差。点击圆点切换方案。绿色表示结构和信号同时减半，棕色表示其他方案。列表过滤和达标判定按全窗双成本。</small><section id=graph></section><section id=all></section><p id=tag></p></article><article>REPORT</article>
<script>
const d=PACK,$=k=>document.getElementById(k),pc=x=>(100*x).toFixed(2)+'%',num=x=>(+x).toFixed(2),tbl=(k,rows)=>$(k).innerHTML='<table>'+rows.map((r,i)=>'<tr '+(i&&k==='all'?'onclick="show(this.cells[0].innerText)"':'')+'>'+r.map(s=>'<td>'+s+'</td>').join('')+'</tr>').join('')+'</table>';
function show(k){$('k').value=k;draw()}
$('k').innerHTML=d.rows.map(r=>'<option>'+r.key+'</option>').join('');$('k').value='JPL37'
function draw(){
let k=$('k').value,c=$('c').value,p=$('p').value,f=$('f').value,a=d.rows.find(t=>t.key===k),r=d.rows.filter(t=>f==='all'||+t[f]===1),m=Object.fromEntries(d.me.filter(t=>t.cost===c&&t.phase===p).map(t=>[t.key,t]));
let v=r.map(t=>100*m[t.key].relative),lo=Math.min(-5,...v),hi=Math.max(4,...v),y=b=>25+(hi-b)/(hi-lo)*210,x=n=>90+(n-20)/55*840;
$('tag').innerHTML='筛选后 '+r.length+' 个版本。切换成本或时期，只更新表内收益和风险。';
$('desc').innerHTML='<b>'+k+'　'+a.structures+' 组结构　'+a.signals+' 项信号</b>　'+a.spec+'<br>顺序为加密、半导体、第三仓、重启追价、仓龄、投票、首次买入限价，开关 1 为启用。';
let comp=['版本','结构','信号','年化','终值差','最大回撤','≥15% 次数','深回撤天数','Calmar','年换手','加密请求数','尾损'],row=t=>{let u=m[t.key];return [t.key,t.structures,t.signals,pc(u.cagr),pc(u.relative),pc(u.dd),u.n15,u.time15,num(u.calmar),num(u.turn),u.requests,pc(u.es)]};
tbl('focus',[comp,row({key:d.base,structures:40,signals:71}),row(a)]);
$('graph').innerHTML='<svg viewBox="0 0 960 290"><rect x="90" y="16" width="'+(x(35)-90)+'" height="231" fill="#f1f7f3"/>'+[lo,0,hi].map(w=>'<path stroke="#bccac6" d="M90 '+y(w)+'H938"/><text x="4" y="'+(y(w)+5)+'">'+w.toFixed(1)+'%</text>').join('')+[20,25,30,35,40,45,50,55,60,65,70].map(n=>'<text x="'+x(n)+'" y="271">'+n+'</text>').join('')+r.slice().sort((u,b)=>(u.key===k)-(b.key===k)).map(t=>'<circle cx="'+x(+t.signals)+'" cy="'+y(100*m[t.key].relative)+'" r="'+(t.key===k?8:5)+'" fill="'+(+t.half?'#007465':'#b76439')+'" stroke="'+(t.key===k?'#112d44':'#fff')+'" stroke-width="1.5" onclick="show(this.dataset.k)" data-k="'+t.key+'"><title>'+t.key+'　'+pc(m[t.key].relative)+'</title></circle>').join('')+'</svg>';
tbl('all',[comp,...r.sort((a,b)=>+m[b.key].relative-m[a.key].relative).map(row)])}
for(let id of ['c','p','f','k'])$(id).onchange=draw;draw()</script></html>"""
if __name__=='__main__':make()

