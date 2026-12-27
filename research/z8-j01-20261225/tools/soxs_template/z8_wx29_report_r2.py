"""WX29-WX32 evidence and standalone report."""
from .z8_wx29_combined import *
from html import escape
from tools.data_center.storage import atomic_write,canonical
import json
NOTES=r'''# WX29 至 WX32　成交额背离、周期确认与守低防守

## 研究决定

保留正式 J01。全部方案已经转成可重复执行的研究规则，回放原三仓组合。没有修改正式策略、检阅、前瞻或委托。先前发现的高位背离能筛出部分风险，但没有产生足够高的净收益。独立守低版未能限制深回撤次数，联合取严反而损失更多收益。全期双成本均没有通过替换门槛的候选。

## 交易规则

各仓独立按原 J01 当日允许目标乘限制比例。加密四币同一比例，V7 同时缩放各工具，不改变原方向；原策略已空仓时不新开仓。调低的目标不主动转给第三仓，原预留、库存、未完成义务和保证金判断继续运行。加密仍按 345 分钟成交回放；V7 计原日收益与缩放费用，第三仓沿用开盘代理。所有新判断仅在纽约共同收盘，使用当时已完成的日线。分钟数据仅判断成交。历史代理无法保证实盘成交。

WX29（E）要求近 63 个共同期上涨、近 5 期累计未跌、此前 5 期上涨、五期前处于当时 63 期区间上半部。另要求近 5 个原生日均成交额大于此前 21 日均值，前一份等额推进为正，最新一份已转负。每腿按近 63 原生日均成交额的 5 倍取一份，按成交占比分配边界日对数涨跌并按波动标准化，仓内等权。加密按入篮时间加入 HYPE，V7 行情代理为 SOXX、SMH。P3 和 P4 用相同高位和量条件，最后一步换成三日或四日价格转负。F3 和 F4 去掉成交量门槛。均用各腿标准化原生日价格比较。

WX31（M）要求 E 成立，且 1 或 21 份日均额的推进也转负。用成交额尺度近似日、周、月，不拿未结束的周月收盘作信号。首报只减允许目标的 5 个百分点，此后 5 个共同决策内，若再次触发或五期累计跌且该尺度仍弱，每日可再减 5 点，累计不超过 20 点。再报刷新期限。否则连续两次三日价格回正或过期后，每日恢复 5 点。仅恢复到原目标。邻档按步长和上限同时乘 0.5／1.5。主版最大减幅 20% 作用于当日允许名义，不是账户本金的 20%。

WX32（R）在 M 保护仍有效时，若最近两个五期都跌、两份等额推进也都为负且跌幅收窄，先暂停恢复 5 个收盘。期间守住信号日及之前四个收盘最低值即可按原条件恢复，失守再等 5 个收盘。整段只有加密 1 次与 V7 两次冻结，不能单凭此差异确认回补规律。

WX30（B）为追加独立试验。相同底部背景只开启观察，随后五期内首次失守才减 5 点，接下来四期仍失守才逐步追加，最多 20 点。连续两天重回低点上方或到期，每日恢复 5 点。L 去掉成交额条件。WX32B（U）同时运行 M 和 B，逐仓取更严格者，避免重复相乘。第二轮单独冻结，没有替换首轮验收结果。

## 收益与代价

从 2021-10-06 至 2026-12-10，共 1,300 个纽约共同收益期。固定 7.5 万 U 执行尺度，保持库存连续，收益复合成指数。主压分别为单边 10／30 基点、原成交容量、分档与资金费假设。年化按真实日历天数，最大回撤和次数按日历净值、各自前高重算，每档严格超过才计入，回到前高结束。Calmar 按共同收盘最大回撤，不能直接用表中的日历回撤相除。下表各项依次为主成本和压力成本，终值差是累计值。

TABLE

收益损失首先来自上涨日。以 WX31 为例，主成本在 J01 负收益及持平日相对少亏 13.87 个净对数百分点，正收益日少赚 21.33 个点，合计折算终值约 −7.19%。按 J01 共同收盘触及 10% 的各轮回撤对齐，下降段净改善合计 2.97 个相对对数点，谷底后最初三期损失 1.74 个点，整个恢复阶段损失 2.17 个点。其余时段仍有机会成本。2023-06-14 至 06-26 的下降阶段多保住 0.61 个点，但前三期恢复少赚 1.01 个点。

WX29 的加密与 V7 分开做时，主成本终值各落后 4.45% 和 4.42%。P4 的终值比 E 更接近基线。F4 完全去掉量条件后也没有跑赢 J01。多周期过滤只缩小了单尺度的代价。主成本两核心合计从 59 个预警仓次降至 40 个，不能视为独立危机数。

## 分期、压力与反证

2025-09-05 收盘前后分 982 和 318 期，分期重置表现统计的高水位，不重开策略。HYPE 入篮之前 E、M、R 主成本终值分别落后 8.87%、7.44%、7.13%；之后分别领先 0.20%、0.27%、0.27%。M 的固定三币信号对照保留实际交易篮子，后段相对 J01 约 −0.03%。时期差异不能直接归因于 HYPE。B 两段均落后。

预热期没有新保护。主成本最大回撤从 2021-11-08 起，早于新规则可用日。WX29 与 WX31 第一次限制目标在 2023-01-24 和 01-25。另从预热结束和首次可用信号共同日期起算，不以全期最深回撤作为唯一结论。V7 量数据到 2026-11-30，此后不增加量价信号，已有保护按原规则到期解除。固定三币仅改变预警信号。所有结果来自已见历史，没有独立前瞻。

等平均敞口通过各自恒定缩放加密及 V7 目标并重放原组合来比较。WX31 对匹配对照的终值差约 −0.71%／−0.001%，R 为 +0.13%／+0.86%。幅度很小且无法抵消对正式 J01 的落后。WX31 延迟一期相对同样延迟的 J01 落后 4.26%／3.95%，换仓受阻落后 12.12%／8.29%。延迟情景的共同 Calmar 改善不等于终值改善。

首轮 16 路径和追加后 25 路径，八块 PBO 分别为 27.14% 与 44.29%，均高于 20%。两轮六块均为 30%。DSR 较高反映原组合的历史表现，无法抵消其他失败项。WX31 主成本 126 期首尾 Calmar 胜率为 40%／30%，252 期为 20%／20%。撤销自身贡献最高三个阶段后，WX29、WX31、WX32 的主成本终值分别落后 10.22%、7.53%、7.59%。原 13 个时间段中各方案有效正向阶段不足，撤回作为压力诊断。扩窗隔一日每 126 期择优，两轮六次均选择 J01。固定篮子、等敞口、延迟与额外执行压力各自保留，不当作独立市场。

首版审核和汇总分别在输出、读取撤回表时字段重名，已保留失败记录并按同一口径重跑。原有 J01 常态、延迟、半成交、换仓受阻双成本净值和分仓账本逐日核回。研究规则只作用于隔离回放，未接入正式执行。当前停止继续微调减幅。后续价值在于核查上游资金份额和行业方向同步增长是否形成独立风险，另等新的量价背离事件。'''
HTML=r'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>WX29—32 · J01 完整组合对照</title><style>
*{box-sizing:border-box}body{margin:0;background:#f4f5f1;color:#16383a;font:15px/1.72 system-ui;font-variant-numeric:tabular-nums}main{max-width:1180px;margin:auto;padding:16px}header{background:#10383e;color:white;padding:24px max(4vw,calc((100% - 1150px)/2));border-bottom:4px solid #daae64}h1{font-size:clamp(23px,4vw,34px);margin:5px 0}h2{font-size:20px}section,article{background:white;border-radius:10px;overflow:auto;margin:10px 0}article{padding:20px}select{font:inherit;padding:6px;border-radius:6px;margin:3px 8px 3px 0}td,th{white-space:nowrap;text-align:right;padding:7px 10px;border-bottom:1px solid #e4ebe5}th{background:#deebe7}table{width:100%;border-collapse:collapse;font-size:14px}td:first-child,th:first-child{text-align:left}tr.focus{background:#def2e8}tr:hover{background:#f6eddc}small{color:#536b6a}.cards{display:flex;flex-wrap:wrap;gap:9px}.cards div{background:white;border-radius:8px;padding:12px;flex:1;min-width:140px}.cards b{display:block;font-size:21px;color:#086e61}svg{min-width:690px;width:100%}nav{position:sticky;top:0;background:#f4f5f1fa;padding:6px 0}.lead{padding:12px;background:#ebf0ea;border-left:4px solid #087362}</style>
<header>QUANT　/　J01　/　WX29—32<h1>量价预警落到仓位后，保护是否值得？</h1>双成本　·　7.5 万 U 固定执行规模　·　历史模拟至 2026-12-10</header><main>
<div class="lead">保留 J01。两轮扩窗选择均回到基线。量价保护减少了部分深跌，但上涨日的机会成本更高。</div>
<nav><select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="ph"><option value="all">全部历史</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select><select id="k"><option>M</option></select><select id="sc"><option value="normal">常态</option><option value="delay">迟一决策</option><option value="half">半成交</option><option value="stuck">换仓受阻</option></select></nav>
<div class="cards" id="cards"></div><section id="table"></section><small>与同场景 J01 对比。最大回撤与次数按日历，Calmar 按共同收盘。常态显示所有变体。E 是 WX29，M 是 WX31，R 是 WX32，B 是 WX30，U 是追加联合版。</small>
<h2>常态相对 J01 的累计终值变化</h2><section id="graph"></section><small>以本段起点归零。以下诊断固定为正常成交，执行场景只改变上表。</small>
<h2>减仓的收益和代价</h2><section id="costs"></section>
<small>各分仓与涨跌日分别为相对净对数百分点。两种分解不能重复相加。预警次数按仓、按共同日记录。U 的触发标记只计底部条件，限制比例已综合两条规则。</small>
<h2>重大回撤归因</h2><section id="eps"></section><small>与 J01 的共同收盘峰谷对齐，按谷底归属阶段。正数表示候选相对多赚或少亏。前三期已包含在恢复段内，未收复时计至截止日。</small>
<h2>全期抗过拟合</h2><section id="gates"></section><small>主方案的窗口胜率按首端和末端分别切分。等敞口为两核心恒定比例重放。独立前瞻为零。</small><article>NOTES</article></main>
<script>
const d=PACK,$=n=>document.getElementById(n),v=k=>$(k).value,set=(n,t)=>$(n).innerHTML=t,p=x=>x==null?'—':(+x*100).toFixed(2)+'%',f=x=>(x*1).toFixed(2),pt=x=>(x*100).toFixed(2);
const sel=(a,q)=>a.filter(r=>Object.keys(q).every(k=>r[k]===q[k])),tab=(h,a)=>'<table><tr>'+h.split('|').map(k=>'<th>'+k+'</th>').join('')+'</tr>'+a.map(r=>'<tr class="'+(r[0]===d.labels[v('k')]?'focus':'')+'">'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table>';
set('k',d.centers.map(k=>'<option value="'+k+'">'+d.labels[k]+'</option>').join(''));$('k').value='M';
function show(){
 let cost=v('cost'),phase=v('ph'),key=v('k'),s=v('sc'),t=sel(d.metrics,{cost,phase,case:s}),r=t.find(q=>q.key===key);
 set('cards',[['年化',p(r.cagr)],['日历回撤',p(r.dd)],['超过15%次数',r.n15],['相对终值',p(r.relative)],['上涨捕获',p(r.capture)]].map(a=>'<div>'+a[0]+'<b>'+a[1]+'</b></div>').join(''))
 set('table',tab('方案|年化|最大回撤|超10%|超15%|超20%|相对终值|Calmar|夏普|平均名义',t.map(a=>[d.labels[a.key],p(a.cagr),p(a.dd),a.n10,a.n15,a.n20,p(a.relative),f(a.calmar),f(a.sharpe),p(a.gross)])))
 let [l,h]=phase==='pre'?[0,982]:phase==='post'?[982,1300]:[0,1300],x=d.line[cost][key].slice(l,h+1),y=x.map(t=>t/x[0]-1),m=Math.max(...y.map(Math.abs),.001);
 set('graph','<svg viewBox="0 0 950 225"><path stroke="#8b9b96" d="M86 100H918"/><text x="10" y="24">'+p(m)+'</text><text x="10" y="184">'+p(-m)+'</text><polyline fill="none" stroke="#00776a" stroke-width="2" points="'+y.map((q,i)=>(86+832*i/(h-l))+','+(100-80*q/m)).join(' ')+'"/><text x="86" y="210">'+d.dates[l]+'</text><text x="815" y="210">'+d.dates[h]+'</text></svg>')
 set('costs',tab('方案|加密受限期|V7受限期|上涨日|下跌及平盘日|加密|V7|第三仓',sel(d.stages,{cost,phase}).filter(a=>d.centers.includes(a.key)).map(a=>[d.labels[a.key],a.activeC,a.activeV,...[a.onUp,a.onDown,a.crypto,a.v7,a.third].map(pt)])))
 set('eps',tab('峰值|谷底|原回撤|受限期|下跌段|恢复前三期|恢复段合计',sel(d.episodes,{cost,key}).filter(a=>phase==='all'||a.phase===phase).map(a=>[a.peak,a.trough,p(a.depth),a.active,pt(a.dropped),pt(a.back3),pt(a.back)])))
 set('gates',tab('方案|126首|126尾|252首|252尾|等敞口终值差|去前三段|结论',sel(d.summary,{cost}).map(a=>[d.labels[a.key],...['126-head','126-tail','252-head','252-tail','match','omit'].map(k=>p(a[k])),a.status])))
}
for(let n of ['ph','k','cost','sc'])$(n).onchange=show;show()</script></html>'''
labels=dict(J='J01',P3='3日同门',P4='4日同门',E='WX29 等额',M='WX31 共振',R='WX32 延缓恢复',B='WX30 失守',U='WX32B 联合',L='无量守低',C='仅加密',S='仅V7',F3='纯价格3日',F4='纯价格4日',BC='WX30 仅加密',BS='WX30 仅V7')
for name in keys:
    if name not in labels:labels[name]=labels[name[-1]if name.startswith('fixed')else name[0]]+(' 固定三币'if name.startswith('fixed')else ' 半档'if name.endswith('lo')else ' 增强')
firstReport=last29
last29=out29('review-r2')
def run():
    if not (firstReport/'failed_run.json').exists():write_frozen(firstReport/'failed_run.json',dict(error='审核汇总取数参数重名，未生成表格。',protocol_sha256=w.digest(firstReport/'protocol.json')))
    last29.mkdir(exist_ok=True);parent=[run29,out29('audit-r2'),bottom29,check29]
    seals={q.name:w.verified(q)for q in parent}
    p=w.read_json(check29/'protocol.json');p.update(strategy_id='Z8.WX29-32-review-r2',strategy_version='1.0.1',data_visibility=dict(failure=w.digest(firstReport/'failed_run.json'),seals=seals.copy(),code=w.digest(Path(__file__))))
    p['parameters']['review']='验收汇总及预热后、首次预警后、历史研究窗起点重置风险高水位，原连续路径不重新开仓。'
    w.freeze(last29,p)
    metrics=w.data(check29,'metrics');summary=[];mores=[];cards=[];slices=[]
    keyset=['J','F3','F4','P3','P4','E','M','R','L','B','U']
    def select(r,**kw):return [s for s in r if all(s[k]==str(v)for k,v in kw.items())]
    for c in w.cost:
        b=path(c,'J')
        for k in keys:
            x=path(c,k)
            for l in [68,326,504]:
                slices.append(dict(cost=c,key=k,start=ds[l],**core.stats(x,b,l,1300)))
            if k not in ['E','M','R','B','U']:continue
            pack=check29 if k in ['B','U']else out29('audit-r2')
            one=lambda tableName,**kw:select(w.data(pack,tableName),key=k,cost=c,**kw)[0]
            summary.append(dict(**one('summary'),match=one('matched',kind='constant')['delta'],omit=one('omissions',rank=c,n=3)['relative'],status=select(w.data(pack,'gates'),key=k)[0]['status']))
    w.rowsave(last29,'reset.csv',slices);w.rowsave(last29,'summary.csv',summary)
    w.finish(last29,dict(qualified=[],forward=0));seals[last29.name]=w.verified(last29)
    table='|策略|年化|日历回撤|超15%次数|相对终值|\n|---|---:|---:|---:|---:|\n'
    for k in keyset:
        r=[select(metrics,cost=c,case='normal',phase='all',key=k)[0]for c in w.cost]
        table+='|'+labels[k]+'|'+'|'.join(' / '.join(q[t]if t=='n15'else format(float(q[t]),'.2%')for q in r)for t in ['cagr','dd','n15','relative'])+'|\n'
    notes=NOTES+'\n\n## 版本与配置\n\n'+'\n\n'.join(labels[k]+'　'+p['variants'][k]for k in keys)
    state=dict(goal='验证价格背离、多周期保护、失守及回补的组合净增量',base=j,evidence=seals,versions=p['variants'],decision='保留J01，全部主候选未通过',negative='常规收益损失和成交压力代价超过部分回撤次数收益。',limits='历史复用，V7代理，后段信号短，独立前瞻未完成。',watch=[],next='优先检查资本份额与仓内方向的共同放大，不继续微调本族。',forward=0,orders_enabled=False)
    atomic_write(last29/'report.md',notes.replace('TABLE',table).encode());atomic_write(last29/'state.json',canonical(state))
    body=''.join('<h3>'+escape(t.lstrip('# '))+'</h3>'if t.startswith('#')else'<p>'+escape(t)+'</p>'for t in notes.replace('TABLE','详见上方交互表。').split('\n\n'))
    obj=dict(metrics=metrics,stages=w.data(check29,'stages'),episodes=w.data(check29,'episodes'),summary=summary,labels=labels,centers=centers,dates=ds,line={c:{k:(path(c,k)['nav']/path(c,'J')['nav']).tolist()for k in centers}for c in w.cost})
    doc=HTML.replace('NOTES',body).replace('PACK',json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    folder=w.cat(last29);atomic_write(folder/'WX29-32.html',doc.encode())
    atomic_write(folder/'WX29-32.binding.json',canonical(dict(seals=seals,html=w.digest(folder/'WX29-32.html'),state=w.digest(last29/'state.json'),report=w.digest(last29/'report.md'),code=w.digest(Path(__file__)))))
    print(folder,len(doc))
if __name__=='__main__':run()
