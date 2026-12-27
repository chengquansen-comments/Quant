"""WX25 Chinese interactive atlas."""
from .z8_wx25_episodes import *
from html import escape
from tools.data_center.storage import atomic_write,canonical
TEXT=r'''# WX25　五行、周期、势能与波动率

## 结论

保留正式 J01。五行适合分别描述流动性、部署、盈利、留存和收缩，不能假定它们按固定顺序接力。用 4 种来源周期、3 种后续周期和 10 个方向检验了 120 种关系，全部未通过预先设定的稳健门槛。不能据此认定所有关系不存在。最接近通过的是火生土，加入更完整的持仓控制后，增量接近零。

## 一　如何量化

数据为 2021-10-06 至 2026-12-10 的 1,300 个共同收益期。2025-09-05 收盘前后分别 982、318 期。主成本与压力成本沿用 J01 的 7.5 万 U 固定执行规模、10／30 基点与既有成交假设。账户衡量的是历史模拟，V7 长窗有目标代理，不能据此推断实际委托。交易时钟取纽约共同收盘，加密只读当时已完成的 UTC20 日线。没有新增小时买卖点。

每个仓分别使用 5、21、63、252 个共同收益期。它们近似短期、月度、季度和年度尺度，并非自然周月收线。每个周期同时保存五项功能和连续量，允许重叠与空白。水取窗口内已兑现净缩量且最近一期没有卖出缺口，第三仓用确认回收，V7 取名义缩量代理。水不代表全部可调拨现金，长窗容易饱和。木取窗口累计增加名义超过减少名义。火取分仓累计净对数贡献为正。土要求窗口中一度盈利且期末保留至少一半的正峰值。金取计划净缩量为正。净缩量以退出与新增差额衡量，计划、已成交与持仓分别保留。

以日对数收益 r 为基础，上行 U 和下行 D 分别为正半轴和负半轴的均方根，分母都用整个窗口长度。总波动为二者平方和开根。阴阳力量 B = (U−D)/(U+D)，价格推进效率 E = Σr/Σ|r|，分母为零时记零。变化速度比较本窗与前一个等长窗口的 B。势能由标准化累计涨跌、距高、B 和 E 的长短差共同描述。价格势能独立于账户五行，市场上涨不等于原仓盈利。

## 二　相生相克如何验证

按水、木、火、土、金的顺序，下一项为相生假设，跨过一项为相克假设。对照已经知道市场动量、波动、仓别、当前名义和目标功能是否活跃。额外加入来源功能，预测从下一共同收盘起算的全新窗口中，目标功能是否出现。方向要求相生为正，相克为负。单纯同日发生不算流转。每个日期先对三仓平均，避免同一天算三次独立证据。

从第 504 期起每 126 期更新，训练标签严格早于预测起点。跨入篮的未来路径剔除，历史状态连续。主检验看过去 21 期到随后 5 期，共 786 个起点。双成本均分期验证，并检查等间隔去重、剔除三个最大误差改善块、63 与 126 期成块翻转及 120 项 Holm 多重校正。误差为预测概率与实际二元结果之差的平方均值。这里的改善只表示预测误差减少，不等于账户回报。

120 种关系中，48 种在双成本全期及两个分段均符合预期系数方向，14 种在这些窗口均减少预测误差。叠加方向、误差、去重和去前三块要求，剩下 5→5 与 21→5 两条火生土。两者都未通过统计校正。每个周期的无信号和负面结果全部存档。入篮后 318 期只有两个相距 252 期的状态起点，不能把它们理解成两段完整的新年度行情。

火生土 21→5 在主成本下，过去盈利组随后保住正峰值至少一半的比例为 47.32%，未盈利组为 31.88%。在简化对照上增加火，误差下降 1.11%，63 期块原始 p 约 0.0054，校正后约 0.645。再控制是否有仓、过去 21 期持仓频率和平均敞口、过去土状态及留存比例，误差只下降 0.04%，无 HYPE 段恶化 0.06%，有 HYPE 段改善 0.22%。压力成本全期只改善 0.09%。过去盈利并不自动意味着更安全，随后五期平均最低分仓贡献反而为 −1.23% 对 −0.60%。

水生木的原始发生率为 41.84% 对 30.37%，但 21→5 的误差改善仅约 0.30%。金生水为 70.48% 对 74.35%，两段关系变号。火克金在全窗的条件系数方向甚至相反。需要把成交回收、原有任务和风险状态拆开解释，不能从这些关联直接推出因果关系。

## 三　旺火与虚火

只在 63 期上涨且 5 期也上涨时比较。旺火要求 B5 为正、B5 高于 B21，E5 同时高于 E21。虚火要求 B5、E5 均低于各自的 21 期读数。其余保持未定。这是需要检验的事前定义，不能用后续涨跌重命名。

从下一共同收盘开始计 21 期，以上下各一倍过去 63 期日对数收益样本标准差乘根号 21 作为对称边界。上界先达且期末仍盈利算延续。只用收盘，不假定能在边界成交。加密、SOXX 与 SMH 合成市场、第三仓外部篮子合并后的延续率为 32.70% 对 43.16%。差异主要来自第三仓的 25.94% 对 51.35%。去掉第三仓，双核心只有 36.97% 对 37.93%。固定三币及第三仓固定四老资产时，三市场仍为 32.56% 对 43.23%。

双核心无 HYPE 段为 40.23% 对 36.78%，有 HYPE 段为 31.93% 对 41.38%。同市场同阶段匹配距高、波动、动量和上涨时长后，双核心旺火延续率高约 4.63 个百分点，但 21 种去重起点仅 10 种支持旺火。加密后段的虚火仅 8 个起点。不能据此买虚火或卖旺火。当前力量占优与还剩多少上涨空间是两个不同问题。

## 四　正常回调与趋势反转

在 63 期仍向上、5 期向下时，若 B 与 E 均比此前 5 期改善，称为缓和，均恶化称为加压。回调修复要求先站回信号当时的 21 期高点且期末盈利。反转代理要求先碰下界，未先修复且期末亏损。未达到任何一类的样本保留。它们只是固定期限的结果标签，不能证明长趋势永久逆转。

双核心 48 个缓和起点和 283 个加压起点，反转比例 22.92% 对 23.32%，修复比例 31.25% 对 40.28%。无 HYPE 段反转比例 7.69% 对 22.29%，有 HYPE 段变为 40.91% 对 24.79%。临近收盘的缓和信号没有可靠跨段优势。

有一个定义上的偏差。当前 5 期下跌意味着 E5 为负，若 E5 较前窗改善，前窗必定也下跌。因此首次回落不可能被标成缓和。限制在两个连续下跌窗口里，双核心缓和组反转 22.92%，继续加压组 34.55%，但修复率仅 31.25% 对 34.55%。换成对称边界，先跌且期末负的比例为 25.00% 对 36.36%。这条线索来自事后调整，不能作为回补规则。

## 五　连续回落要看哪一个仓

两个相邻五期窗口累计都跌，不要求每一天都跌。用同一观察起点、上下等距目标，入篮后加密的首次回落和连续回落，先跌且期末仍负分别为 43.59% 与 75.00%，随后市场平均收益为 −6.26% 与 −17.74%。V7 外部市场是 15.52% 与 16.13%，平均收益分别 +5.35% 与 +5.55%。同期固定三币重建连续回落仍然偏弱，不能简单归因于 HYPE。

加密后段 24 个连续回落起点只有 3 组相互连通的行情，19 个起点来自 2026-09-15 至 12-10 这一组。撤掉平均结果最差的一组，余下 5 个起点的均值转为 +0.93%。每组只取第一次，原先 −17.74% 变为 −1.70%，原模拟加密仓对组合的平均净对数贡献则为 +1.47%。因此不能把市场跌幅解释成实际能避开的亏损。不同状态的行情组分别计算，不保证彼此独立。

## 六　独立增量与下一步

以已知名义、动量、波动、距高、仓别为基准。加入五行、上下行波动率平衡和价格效率后，主成本全窗对延续、反转和修复的预测误差分别增加 10.54%、3.10%、10.51%。压力成本分别增加 10.16%、3.83%、11.87%。补充控制走势时长和此前 5 期动量后，单加上下行力量变化，双核心回落后先跌的误差主成本全窗增加 0.03%。无证据支持用更复杂的合成分数调整风险预算。

WX25A 至 C 为初始研究与检验，D 至 F 是看过结果后的反证。所有回放都是已见历史，观察日和行情组不等同独立试验。没有新策略、交易点、实盘交易或风险预算调整，没有新净值可用于策略 PBO、DSR、等敞口晋级。独立前瞻为零。下一步保留两项观察，分别记录首个回落与再次下探时的下行冲击是否被吸收，以及退出后是否真正出现可用资金和独立盈利机会。不要继续在这三轮行情里寻找新切点。'''
HTML=r'''<!doctype html><html lang="zh-CN"><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>WX25 · 五行与周期</title><style>
*{box-sizing:border-box}body{margin:0;background:#f4f5f1;color:#143339;font:15px/1.7 system-ui,"Microsoft YaHei";font-variant-numeric:tabular-nums}header{background:#10363a;color:#fff;padding:28px max(4vw,calc((100% - 1160px)/2));border-bottom:4px solid #d9ae64}header small{color:#a4dfd3;letter-spacing:2px}main{max-width:1200px;margin:auto;padding:0 18px 40px}h1{font-size:clamp(23px,4vw,37px);margin:6px 0}h2{font-size:20px;margin:25px 0 6px}nav{position:sticky;top:0;background:#f4f5f1f7;padding:10px 0;border-bottom:1px solid #c6d6d4;z-index:3}label{display:inline-block;margin:4px 14px 4px 0}select{padding:5px;border:1px solid #a7bbb3;border-radius:5px;font:inherit;color:inherit;background:#fff}section,details{background:white;border-radius:10px;overflow:auto;margin:10px 0}details{padding:15px}summary{cursor:pointer;font-weight:650}article{max-width:910px}p{margin:6px 0 12px}.muted{color:#516b6e;font-size:14px}table{border-collapse:collapse;white-space:nowrap;text-align:right;width:100%;font-size:14px}td,th{padding:8px 11px;border-bottom:1px solid #e1e9e5}td:first-child,th:first-child{text-align:left}th{background:#e3eeea}tr:hover{background:#f9f2e7}.good{color:#00796d}.bad{color:#ac4c21}.hint{padding:12px;background:#e1efeb;border-left:4px solid #057568}.split{display:grid;grid-template-columns:340px minmax(0,1fr);gap:15px}.split>section:first-child{align-content:center}svg{width:100%;display:block}svg text{font-family:system-ui}input{accent-color:#067965;width:min(550px,65%)}.tag{display:inline-block;border-radius:50%;padding:0 5px;color:white;margin:1px}.stripe{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:8px;margin:14px 0}.stripe span{background:white;padding:12px;border-radius:7px}.stripe b{font-size:22px;display:block;color:#00796d}@media(max-width:800px){.split{display:block}.split svg{max-width:330px;margin:auto}nav{position:static}}
</style><header><small>QUANT　 /　 J01　 /　 WX25</small><h1>五行流转与多周期势能</h1>历史观察至 2026-12-10　·　五行可并存　·　只读研究</header>
<main><nav><label>时期 <select id="ph"><option value="all">全窗</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select></label><label>成本 <select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select></label><label>市场 <select id="asset"><option value="crypto">加密</option><option value="v7">半导体</option><option value="third">第三仓</option></select></label></nav>
<div class="stripe"><span>流转方向<b>10</b></span><span>周期组合<b>12</b></span><span>通过全部检验<b>0 / 120</b></span><span>独立前瞻<b>0</b></span></div>
<p class="hint">“旺火”描述当下的力量，未能稳定识别后续的上涨。跌势缓和只会出现在连续回落里。当前先保留 J01。</p>
<h2>01　同一收盘的四个尺度</h2>
<input type="range" id="day" min="504" max="1300" value="1300">　<strong id="date"></strong><section id="state"></section>
<p class="muted">彩色为当期已出现的功能，水木火土金依次表示退出兑现、净增、盈利、留存、计划收缩。半波动为日均方根，B 衡量上下行平衡，E 表示推进效率。B 变化相对前一个等长窗口。价格与账户分别计量。</p>
<h2>02　相生相克有没有额外信息</h2>
<label>已知周期 <select id="L"><option>5</option><option selected>21</option><option>63</option><option>252</option></select></label><label>未来周期 <select id="H"><option>5</option><option>21</option><option>63</option></select></label>
<div class="split"><section id="graph"></section><section id="flow"></section></div>
<p class="muted">三仓合并。外圈为相生假设，内圈为相克假设。绿色表示方向相符且误差下降，灰色表示未同时满足。两列概率表示来源功能有或无时，目标功能在未来出现的频率。校正 p 取全期 63 期块，分段不重新选优。图中绿色不代表通过验收。</p>
<h2>03　旺火、虚火与回调</h2>
<label>统计方式 <select id="sample"><option value="daily">全部起点</option><option value="spaced">相隔至少21期</option><option value="cluster">每组第一次</option><option value="drop1">撤掉最差一组</option><option value="drop3">撤掉最差三组</option></select></label>
<section id="results"></section>
<p class="muted">该表使用主成本。市场收益从下一收盘开始计 21 期。延续和先跌采用上下等距边界，修复与反转采用原 21 期高点和下行边界，不能跨口径相加。每行按自己的事件拆组，空白样本不展示。</p>
<section id="clusters"></section>
<h2>04　强基准与完整模型</h2>
<section id="scores"></section>
<p class="muted">三市场按同一日期合并，基准已知价格趋势、波动、名义和距高。正改善代表 Brier 下降，不是投资收益。完整历史包含开发期，不能视作独立前瞻。</p>
<details open><summary>研究正文与反证</summary><article>NOTES</article></details></main><script>
const z=PACK,$=n=>document.getElementById(n),v=n=>$(n).value,set=(n,x)=>$(n).innerHTML=x;
const names=['crypto','v7','third'],words='水木火土金',colors=['#226da2','#358663','#c34e34','#a57d3d','#655d8c'];
const choose=(a,q)=>a.filter(r=>Object.keys(q).every(k=>r[k]===q[k])),p=x=>x===''||x==null?'—':(100*x).toFixed(2)+'%',f=x=>x===''||x==null?'—':(+x).toFixed(3),gain=x=>'<b class="'+(x>0?'good':'bad')+'">'+p(x)+'</b>';
function table(h,r){return r.length?'<table><tr>'+h.split('|').map(x=>'<th>'+x+'</th>').join('')+'</tr>'+r.map(a=>'<tr>'+a.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table>':'<p>此组暂无样本</p>'}
function state(){let i=+v('day')-504,j=names.indexOf(v('asset'));set('date',z.days[i]);set('state',table('周期|五行|上行 U|下行 D|B|E|B 变化|累计涨跌|盈利留存率',z.scale.map((t,k)=>{let a=z.price[k][i][j],b=z[v('cost')][k][i][j];return [t+' 期',[...words].map((s,m)=>'<span class="tag" style="background:'+(b[0]&(1<<m)?colors[m]:'#b4bfbe')+'">'+s+'</span>').join(''),p(a[0]),p(a[1]),f(a[2]),f(a[3]),f(a[4]),p(Math.expm1(a[5])),p(b[1])]})))}
function draw(){
const phase=v('ph'),cost=v('cost'),name=v('asset'),L=v('L'),H=v('H'),s=choose(z.flow,{phase,cost,L,H});
let pts=Array.from(words,(w,i)=>[165+128*Math.sin(i*2*Math.PI/5),165-128*Math.cos(i*2*Math.PI/5)]);
let svg='<svg viewBox="0 0 330 330">';
for(let r of s){let a=pts[words.indexOf(r.edge[0])],b=pts[words.indexOf(r.edge[1])],col=r.gain>0&&r.slope*r.expect>0?'#04836e':'#b8c4c1',angle=Math.atan2(b[1]-a[1],b[0]-a[0]);
svg+='<g transform="translate('+a.join(' ')+') rotate('+angle*180/Math.PI+')"><path d="M24 0H'+(Math.hypot(b[0]-a[0],b[1]-a[1])-31)+'" stroke="'+col+'" stroke-width="2.5"/><path transform="translate('+(Math.hypot(b[0]-a[0],b[1]-a[1])-24)+' 0)" d="M0 0L-11 -5V5Z" fill="'+col+'"/></g>'}
pts.forEach(([x,y],i)=>svg+='<circle cx="'+x+'" cy="'+y+'" r="22" fill="'+colors[i]+'"/><text x="'+x+'" y="'+(y+6)+'" font-size="18" text-anchor="middle" fill="white">'+words[i]+'</text>');set('graph',svg+'</svg>');
set('flow',table('假设|来源有|来源无|方向|误差改善|校正 p',s.sort((a,b)=>b.expect-a.expect).map(r=>[r.edge[0]+(r.expect>0?'生':'克')+r.edge[1],p(r.yes),p(r.no),r.slope>0?'正':'负',gain(r.gain/r.base),f(r.adjusted)])));
let label={strong:'旺火',weak:'虚火',first:'首次回落',continued:'连续回落',easing:'连续 · 缓和',pushed:'连续 · 加压'};
set('results',table('状态|起点|组数|延续|先跌且收负|修复|反转|市场收益|平均最低值|分仓对数贡献',choose(z.results,{name,phase,sample:v('sample')}).map(r=>[label[r.kind],r.n,r.groups,...[r.up,r.down,r.repair,r.bear,r.ret,r.low,r.log].map(p)])));
set('clusters',table('连续回落分组|区间结束|起点|先跌且收负|市场收益|分仓对数贡献',choose(z.clusters,{name}).filter(r=>phase==='all'||phase===r.phase).map(r=>[r.start,r.end,r.n,p(r.down),p(r.ret),p(r.log)])));
let tags={turn:'反转',repair:'修复',fire:'延续'},md={base:'基准',force:'加波动力量',roles:'加五行',joint:'完整组'};
set('scores',table('任务|模型|交易日|误差|改善|AUC',choose(z.scores,{cost,phase}).map(r=>[tags[r.task],md[r.model],r.days,f(r.error),gain(r.improve),f(r.auc)])));
let d=$('day');d.min=phase==='post'?982:504;d.max=phase==='pre'?981:1300;d.value=Math.max(+d.min,Math.min(+d.max,+d.value));state()}
for(let k of ['cost','ph','asset','L','H','sample'])$(k).onchange=draw;$('day').oninput=state;draw()
</script></html>'''
def run():
    packs=[A25,B25,C25,D25,E25,F25]
    seals={q.name:verified(q)for q in packs}
    ids=[read_json(q/'protocol.json')for q in packs]
    notes=TEXT+'\n\n## 研究版本\n\n基线 '+j1+'。\n\n'+'\n\n'.join(q['strategy_id']+'@'+q['strategy_version']+'　'+'、'.join(q['variants'])for q in ids)
    O=dict(np.load(A25/'state.npz'));ds=O['dates']
    fields=['cost','edge','L','H']
    score={tuple(q[k]for k in fields):q['adjusted']for q in data(B25,'inference')}
    links=data(B25,'summary')
    for r in links:r.update(adjusted=score[tuple(r[k]for k in fields)])
    d=dict(days=ds[504:].tolist(),scale=cycles,price=[O['v'+str(L)][504:,:3][:,:,[0,1,3,4,8,7]].round(8).tolist()for L in cycles],
        flow=links,results=[r for r in data(F25,'summary')if r['q']=='0'],clusters=[r for r in data(F25,'clusters')if r['kind']=='continued'],
        scores=[r for r in data(C25,'forecast')if r['alt']=='0'and r['apart']=='0'and r['q']=='0'])
    for c in cost:
        d[c]=[]
        for L in cycles:
            a=O[c+str(L)][504:]
            d[c].append([[[int(v[:5]@np.array([1,2,4,8,16])),round(float(v[9]),6)]for v in q]for q in a])
    assert sum(int(r['passed'])for r in data(B25,'gates'))==0
    body=''.join('<h3>'+escape(t.lstrip('# '))+'</h3>'if t.startswith('#')else'<p>'+escape(t)+'</p>'for t in notes.split('\n\n'))
    doc=HTML.replace('NOTES',body).replace('PACK',json.dumps(d,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    state0=dict(goal='多周期五行、势能和上下行波动的独立价值',baseline=j1,completed=[p['strategy_id']for p in ids],evidence=seals,
      result='120项流转0项通过；持仓持续性解释火生土大部分改善。',negative='旺火未稳定延续，缓和与首次回调的定义不相容。',candidates=[],watch=['火土','连续回落'],
      limit='历史行情重用。后段加密连续回落24个窗口实际仅3组。V7名义代理。',next='新行情中跟踪回落后冲击吸收与资金回收。避免使用重复重叠的回落窗口选阈值。',forward=0,orders_enabled=False)
    atomic_write(F25/'state.json',canonical(state0));atomic_write(F25/'report.md',notes.encode())
    folder=cat(F25);atomic_write(folder/'WX25.html',doc.encode())
    atomic_write(folder/'WX25.binding.json',canonical(dict(seals=seals,html=digest(folder/'WX25.html'),report=digest(F25/'report.md'),state=digest(F25/'state.json'),code=digest(Path(__file__)))))
    print(folder,len(doc))
if __name__=='__main__':run()
