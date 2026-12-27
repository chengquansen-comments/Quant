"""WX27 and WX28 read-only Chinese report."""
from .z8_wx27_divergence import *
from html import escape
from tools.data_center.storage import atomic_write,canonical
NOTES=r'''# WX27 与 WX28　等额成交下的价格推进

## 结论

维持正式 J01。上涨时，同样成交额推得更快，没有稳定预示后续更强。高位放量后，价格仍涨但变慢与已经转负有明显区别。下跌时，同样成交额跌得更少也不能直接解释成底部承接。后续有无守低值得继续观察，尚无可用于调整仓位的稳定增量。

## 口径

已见历史 2021-10-06 至 2026-12-10，1,300 个纽约共同收益期。主窗判断日在 2023-10-09 至 2026-11-09，2025-09-05 收盘后进入有 HYPE 段。未来窗口跨界时剔除，历史信号连续。加密只看到当时已完成的 UTC20 原生日线，周末只进入历史，不新设交易点。每腿独立算完再等权合成，不同市场不混加成交额。SOXX 与 SMH 表征半导体行情，第三仓成交量用 LLY、GLD、SLV、BNO 四老资产代理。美股收盘价乘股数近似成交额，半导体截至 11 月 30 日，覆盖全部主窗起点。加密成交额采用冻结的币安永续日聚合近似，价格路径标签用 WX25 冻结指数。HYPE 入篮前无持仓贡献，只用入篮时已知数据预热。保留始终三币及第三仓四资产的反证。外部市场收益与 J01 分仓实际模拟损益分列。

每个收盘取各腿最近 63 个原生日的日均成交额乘 5，从该收盘向前累计两份相同成交额。跨越边界的日线按成交额比例分摊对数收益和时间，这是假设当日价格均匀推进的近似，不是盘中成交。两段共用 63 日收益均方根乘根号 5 作分母。当前推进减前段推进衡量变化。另一维度比较消耗等额所需的时间。两段在每个起点内等额，跨日期只比较相对成交投入，不声称不同年份的美元金额完全相同。市场状态、确认和未来评价仍只用共同日收盘。

主结果从信号 t 的下一共同收盘起观察 21 期，到 t+22。上下各一倍 63 期日对数收益样本标准差乘根号 21。上界先到且终点仍正为延续，下界先到且终点仍负为破坏。修复指先收回 t 已知的 21 期高点且期末为正。三者并非互斥分组，未决保留。市场累计收益是窗口简单收益均值。五行与原组合贡献来自原 J01 7.5 万 U 固定执行规模主压账本，主压 10／30 基点，V7 为日收益及名义代理。分仓净对数贡献不是可交易的市场回报。起点会重叠，不能把这些均值相加或年化。

## WX27　从旺火到推进转负

固定 63 和 5 期都上涨，两个成交额窗口都涨时，当前推进加快称为旺火，变慢归入虚火假设。两者均为事前观察名，和 WX25 按波动方向与效率划分的标签分开。双核心主窗 163 个旺火起点延续率 39.88%，173 个虚火起点为 43.35%。无 HYPE 段为 39.00% 与 49.02%，有 HYPE 段为 41.27% 与 35.21%。把同市场同阶段的相对成交额配到中位差约 1.19% 后，延续率差为 −1.23 个百分点，加上风险位置后为 +3.07 个点，再控制五期涨跌后为 −3.68 个点。对照允许重复使用，仅做事后归因。

另看高位放量。要求 63 期上涨、前一个五期窗口上涨、该窗口末位于当时 63 期高低区间上半部，近五个原生日平均成交额高于此前 21 日均值，前一等额段上涨。双核心推进加快、仍涨但减速、转为下跌分别有 64、83、99 个起点，随后破坏率 1.56%、7.23%、25.25%。减速组仍有 53.01% 达到上涨延续，随后市场均值 +8.80%。不能看到放量滞涨就清仓。

五行沿用 WX25，在 5 个共同期观察水的退出兑现、木的净增、火的盈利、土的正峰值保留过半、金的计划净缩，可同时出现。上述三组中火为 100.00%、85.54%、45.45%，土为 96.88%、71.08%、29.29%。金为 43.75%、54.22%、56.57%。这说明价格转负时收益和留存常已转弱，未证明原组合尚未防守。不同功能发生率是同期描述，不构成因果关系。

## 追加反证　日线仍强而等额价格已经转负

在同一高位放量样本中，再要求最近五个共同期累计未跌。等额已经转负的 45 个双核心起点里，14 个随后破坏，未转负的 141 个中仅 7 个。无 HYPE 段为 9/35 与 6/90，有 HYPE 段为 5/10 与 1/51。后段 10 个预警只有加密 7 个、V7 市场 3 个。分期与资产共同变化，不得据此推断 HYPE 的因果效应。

每个市场将两组一起按至少 21 期间隔取起点，只剩 5 次预警和 23 次对照。按同类重叠窗口合并，各留首日分别为 6/16 和 1/15。撤回任一年度，方向仍相同；多等一期为 24.44% 和 4.96%。但等额转负的二值 AUC 为 0.739，普通近 4 个原生日标准化价格转负为 0.746，近 3 日为 0.683。等额信号的 63 期块原始 p 约 0.010，组内校正后 0.078，126 期块约 0.063。3 日对照在十项组内校正后仍有差异，但对照本身在已按量筛选的行情中事后提出，不能直接用作交易条件。等额预警组随后市场均值仍为 +1.62%，原分仓平均净对数贡献 +6.38%。预测风险增加不等于减仓能赚钱。

## WX28　下跌中继与真正承接

最近两个五期窗口均下跌且两份等额推进均为负，才比较跌幅缩小与扩大。承接、中继只是原假设。双核心两组各 96 个起点。跌幅缩小组修复率 28.125%，扩大组 39.58%，市场均值 −1.88% 与 +5.07%，平均最低收益 −11.74% 与 −7.93%。无 HYPE 段修复率为 32.14% 与 38.78%，有 HYPE 段为 22.50% 与 40.43%。若按距高、成交额、历史波动、趋势和五期变化匹配，差为 −9.38 个百分点。只匹配相对量时中位量差约 2.14%，修复率差 −17.71 个点。加密单独换用等主动卖出币数后，两组为 17.02% 与 40.00%。买盘承接不能仅凭卖压下的跌幅缩小确认。

两组按每个市场至少间隔 21 期留首日，双核心只剩 13 与 27 个起点。此时修复率差 −5.98 个点，无 HYPE 段为 +3.33 个点，有 HYPE 段为 −41.67 个点，后段缩小组仅 3 个样本。两组平均市场收益差也从 −6.95 个点变为 +0.33 个点。不能倒过来把急跌当成抄底规则。

## 追加反证　守低是否比跌幅缩小更重要

对跌幅缩小的 96 个双核心起点，等 5 个共同收盘，期间每个收盘都不低于信号日及此前四个收盘的最低值，才算守低。第 6 个收盘至第 22 个收盘还剩 16 期，守低 41 次、失守 55 次，平均收益 +5.34% 与 −7.40%，期末为正占 68.29% 与 29.09%。从原观察起点到等待结束后的下一收盘，已经分别上涨 1.87% 与下跌 1.42%。这是按事后确认的状态比较，确认前无法知道所属组。

两段逐日均支持守低，去重后 16 与 17 个起点，剩余收益 +3.52% 与 +1.42%。有 HYPE 段只剩 5 与 7 个，收益 −0.23% 与 +3.02%，次序反转。全期撤回最有利三块后差距从 12.74 个点降为 2.68 个点。变换 21 个去重起始位置，19 个有两组样本，其中 17 个方向一致，这些重叠偏移不是 19 次独立验证。把同一守低条件用在原跌幅扩大组，均值 +4.03% 与 +2.42%，效果不一样。单纯等价格站回信号日且等额推进为正也不足，缩小组确认后余下收益平均 −0.19%。

## 稳健性与边界

从第 504 个共同期开始，每 126 期扩窗更新。第 252 期起训练，标签必须在下一折前全部成熟。强基准含持仓、四周期动量与波动、距高、五行、MACD、量比、近两段固定五期推进和量价效率，先加成交耗时，再测等额推进。三市场按日等权，主成本延续、顶部破坏、底部修复的 Brier 误差相对改善分别约 0.00%、−0.22%、+0.51%。底部修复两段为 +0.44% 与 +0.64%，压力成本全期 +0.50%。但五期结果变为 −0.46%，主窗多重校正后 p 为 0.139。没有一项通过原检验族。额外五行检验中压力成本的三市场底部修复一项校正后显著，但误差增加 4.81%，这是负面证据。

等额窗口采用 4、5、6 日均，另复核整日折算、股数币数、固定篮子、延后一收盘、滚动训练、时间块和去重。后验守低交互相对已有固定五期变化与守低的对照，双核心市场收正预测误差主成本下降 1.49%，实际分仓正贡献预测下降 2.15%，压力成本分仓仅改善 0.29%，去重后恶化 0.70%。不能用这些预测误差变化代替组合收益。

前三项为主研究，后续配对、守低、五行与价格对照和背离测试均为追加反证。守低首版出现三仓与五行情代理序列的维度错误，拦截后按相同参数仅保留三个主序列重跑，失败凭证保存。独立前瞻为零。未生成新策略净值，不作 PBO、DSR 或等敞口晋级声明。下一步只读记录新出现的高位量价背离和二次下探，分别验证普通价格转弱对照、卖出压力、收盘守低和原仓实际剩余风险，不在本批行情按收益挑阈值。'''
HTML=r'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>WX27 / WX28 · 等额成交与趋势</title>
<style>*{box-sizing:border-box}body{margin:0;background:#f4f5ef;color:#18353b;font:15px/1.7 system-ui,"Microsoft YaHei";font-variant-numeric:tabular-nums}main{max-width:1160px;margin:auto;padding:0 18px 34px}header{background:#103a3e;color:white;padding:25px max(4vw,calc((100% - 1124px)/2));border-bottom:4px solid #dba65c}h1{margin:4px 0;font-size:clamp(24px,4vw,36px)}h2{margin:24px 0 5px;font-size:21px}nav{position:sticky;top:0;padding:8px 0;background:#f4f5eff5;z-index:2}select{padding:6px;font:inherit;border:1px solid #a4bab8;border-radius:6px;margin:3px 8px 3px 0;color:inherit}section,article{overflow:auto;background:white;border-radius:10px;margin:9px 0}article{padding:20px}td,th{border-bottom:1px solid #dfebe8;text-align:right;white-space:nowrap;padding:8px 12px}th{background:#deebe7}td:first-child,th:first-child{text-align:left}table{width:100%;border-collapse:collapse;font-size:14px}.hint{color:#54696d;font-size:14px}.cards{display:flex;gap:10px;flex-wrap:wrap}.cards div{flex:1;min-width:140px;background:white;border-radius:10px;padding:12px}.cards b{display:block;color:#047968;font-size:22px}.accent{background:#e3efea;padding:12px;border-left:4px solid #007b6c}svg{min-width:580px;width:100%}tr:hover{background:#fff2dd}b{color:#006757}</style>
<header>J01　 /　 WX27 — WX28　 /　 已见历史<h1>相同成交额，能推动价格走多远？</h1>2021-10-06 至 2026-12-10　·　双核心与第三仓　·　无交易变更</header>
<main><nav><select id="market"><option value="core">双核心</option><option value="crypto">加密</option><option value="v7">半导体</option><option value="third">第三仓</option><option value="all">三市场</option></select><select id="ph"><option value="all">全期</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select><select id="mode"><option value="money">5 日均成交额</option><option value="small">4 日均成交额</option><option value="large">6 日均成交额</option><option value="units">股数或币数</option><option value="whole">整日折算</option><option value="fixed">固定篮子</option></select></nav>
<div id="cards" class="cards"></div>
<p class="accent">分辨放量后仍涨、变慢和转负。底部先看单位跌幅是否缩小，再检验低点能否守住。主表为市场路径，分仓贡献来自原 J01 的主成本模拟。</p>
<h2>01　火势与高位滞涨</h2><section id="fire"></section>
<h2>02　下跌减速与加速</h2><section id="bottom"></section>
<p class="hint">每腿从最近收盘向前取两份等额成交，推进以同一历史波动尺度计。延续和破坏为上、下界先达且期末同向。修复为先收复旧高且期末为正。单组去重仅说明该组的样本支持。高位与火势可重叠。</p>
<h2>03　五行在这些状态下的出现频率</h2><section id="roles"></section><p class="hint">过去五个共同期的账户状态可同时出现。水是净退出兑现，木是净增，火是盈利，土是留存，金是计划净缩。</p>
<h2>04　五期未跌，但等额推进已转负</h2><section id="cross"></section>
<p class="hint">已知高位、放量及前段等额上涨。首行是全部符合条件的起点，去重在分组之前完成。普通价格对照和其他成交口径请看正文。</p>
<h2>05　跌幅缩小后，等低点确认</h2>
<label>确认期 <select id="lag"><option>5</option><option>3</option><option>7</option></select></label><section id="hold"></section>
<p class="hint">本节始终用标准五日均成交额，确认后下一收盘至原第 22 期结束。3、7 期敏感性只覆盖双核心和加密。守低要求期间每个共同收盘都不低于信号时已知的五期最低收盘。</p>
<h2>06　逐次看价格和账户贡献</h2>
<select id="state"></select><select id="day"></select>
<section id="curve"></section><p class="hint">本节固定标准五日均额。自下一共同收盘归零，蓝绿色为外部市场累计收益，橙色为原分仓净对数贡献。曲线均不代表重新调仓收益。</p>
<h2>07　时间外推</h2><section id="tests"></section><p class="hint">先控制成交耗时再增加推进效率。改善值大于零才表示误差降低。部分变体只保存三市场与双核心。</p>
<article>NOTES</article></main>
<script>
const d=PACK,$=n=>document.getElementById(n),val=n=>$(n).value,set=(n,t)=>$(n).innerHTML=t;
const fmt=(v,k=2)=>v==null||v===''?'—':(+v).toFixed(k),p=v=>v==null||v===''?'—':fmt(100*v)+'%',filter=(a,f)=>a.filter(r=>Object.keys(f).every(k=>r[k]===f[k]));
const label={strong:'旺火假设',weak:'虚火假设',fireRest:'其余上涨',run:'高位 · 加速',stall:'高位 · 减速',broken:'高位 · 转负',topRest:'高位 · 其他',absorb:'跌幅缩小',relay:'跌幅扩大',other:'其余回落',fire:'延续',bottom:'修复',crypto:'加密',v7:'半导体',third:'第三仓'};
function table(head,rs){return rs.length?'<table><tr>'+head.split('|').map(t=>'<th>'+t+'</th>').join('')+'</tr>'+rs.map(r=>'<tr>'+r.map(t=>'<td>'+t+'</td>').join('')+'</tr>').join('')+'</table>':'<p>此组合暂无数据</p>'}
function show(key,rs){set(key,table('状态|起点|单组去重|前段推进|当前推进|延续|破坏|修复|21期收益|分仓贡献',rs.map(r=>[label[r.state],r.n,r.spaced,fmt(r.prior),fmt(r.current),...[r.up,r.down,r.repair,r.ret,r.pnl].map(p)])))}
let items=[]
function curve(){
 const r=items[+val('day')];if(!r){set('curve','暂无样本');return}
 let j=['crypto','v7','third'].indexOf(r.market),i=+r.i+1,L=[d.px,d.power].map((q,m)=>Array.from({length:22},(_,h)=>m?q[i+h][j]-q[i][j]:Math.expm1(q[i+h][j]-q[i][j])));
 let hi=Math.max(...L.flat(),.001),lo=Math.min(...L.flat(),-.001),y=x=>30+175*(hi-x)/(hi-lo)
 let z='<svg viewBox="0 0 880 250">';
 for(let t=0;t<5;t++){let a=lo+(hi-lo)*t/4;z+='<path d="M90 '+y(a)+'H850" stroke="#d6e7e3"/><text x="82" text-anchor="end" y="'+(y(a)+4)+'">'+p(a)+'</text>'}
 z+='<path d="M90 '+y(0)+'H850" stroke="#8b9d98"/>';
 L.forEach((a,k)=>z+='<polyline fill="none" stroke-width="2.5" stroke="'+['#007b70','#c26630'][k]+'" points="'+a.map((v,h)=>(90+760*h/21)+','+y(v)).join(' ')+'"/>')
 set('curve',z+'<text x="90" y="235">'+r.origin+'</text><text x="750" y="235">'+r.last+'</text></svg>'+table('信号|前段天数|本段天数|前推进|本推进|市场|账户贡献',[[r.day,fmt(r.priorDays),fmt(r.days),fmt(r.prior),fmt(r.current),p(r.ret),p(r.pnl)]]))
}
function events(){
 let scope=val('market');items=d.events.filter(r=>r.state===val('state')&&(val('ph')==='all'||r.phase===val('ph'))&&(scope==='all'||scope===r.market||(scope==='core'&&r.market!=='third')))
 set('day',items.map((r,i)=>'<option value="'+i+'">'+r.day+'　'+label[r.market]+'</option>').join(''));$('day').value='0';curve()
}
function draw(){
 let scope=val('market'),phase=val('ph'),mode=val('mode'),q={scope,phase,mode},a=filter(d.a,q),b=filter(d.b,q),c=filter(d.cross,{...q,sample:'daily'})[0]
 show('fire',a);show('bottom',b)
 set('cards',[['转负预警数',c?.n||'—'],['预警后破坏率',p(c?.rate)],['未转负组',p(c?.baseline)],['跌幅缩小后修复率',p(b.find(t=>t.state==='absorb')?.repair)]].map(r=>'<div>'+r[0]+'<b>'+r[1]+'</b></div>').join(''))
 set('roles',table('状态|水|木|火|土|金',[...a,...b].map(r=>[label[r.state],...[r.water,r.wood,r.fire,r.earth,r.metal].map(p)])))
 set('cross',table('取样|预警数|对照数|预警后破坏|对照破坏|预警后收益|对照收益',filter(d.cross,q).map(r=>[{daily:'全部',entry:'连续信号首日',cluster:'同类行情首日',spaced:'至少间隔21期'}[r.sample],r.n,r.ref,...[r.rate,r.baseline,r.ret,r.control].map(p)])))
 set('hold',table('起点|是否守低|样本|已走收益|余下收益|余下收正|期间最低|分仓贡献',filter(d.hold,{scope,phase,lag:val('lag')}).map(r=>[+r.apart?'去重':'全部',+r.held?'是':'否',r.n,...[r.already,r.ret,r.win,r.low,r.leg].map(p)])))
 set('tests',table('预测目标|有效日期|时钟基准误差|联合误差|改善',filter(d.tests,q).map(r=>[r.task==='stall'?'高位破坏':label[r.task],r.n,fmt(r.time,5),fmt(r.both,5),p(r.vsTime)])));events()
}
set('state',['broken','stall','run','strong','weak','absorb','relay'].map(k=>'<option value="'+k+'">'+label[k]+'</option>').join(''));
for(let k of ['market','ph','mode','lag'])$(k).onchange=draw;$('state').onchange=events;$('day').onchange=curve;draw()
</script></html>'''
def run():
    packs=[raw27,events27,events28,walk27,report27,extra27,end27,turn27]
    seals={p.name:verified(p)for p in packs}
    versions=[read_json(p/'protocol.json')for p in packs]
    notes=NOTES+'\n\n## 研究编号\n\n基线 '+j1+'。\n\n'+'\n\n'.join(p['strategy_id']+'@'+p['strategy_version']+'　'+'、'.join(p['variants'])for p in versions)
    O=dict(np.load(A25/'state.npz'))
    def select(d,n,**kw):return [r for r in data(d,n)if all(r[k]==str(v)for k,v in kw.items())]
    events=data(events27,'signals')+data(events28,'signals')
    raw=dict(px=O['px'][:,:3].tolist(),power=O['mainpower'].tolist(),a=select(events27,'states',q=0,part='all'),b=select(events28,'states',q=0,part='all'),
        cross=select(turn27,'summary',method='equal',q=0),hold=[r for r in select(extra27,'support',cost='main',state='absorb')if int(r['q'])<3],
        tests=select(walk27,'scores',q=0,target='price',apart=0),events=[{k:r[k]for k in 'i day market phase state days priorDays prior current ret pnl origin last'.split()}for r in events])
    state=dict(goal='在同等成交投入下识别趋势推进、破坏和低位承接',baseline=j1,evidence=seals,failed=[first27.name],completed=list(seals),
      result='旺火加速与滞涨未稳定识别反转。双核心五期未跌且高位等额转负后破坏比例更高，短价格窗口有近似效果。',negative='单位跌幅缩小组未获得更高修复率。守低优势在后段去重后逆转。',watch=['高位常规五期与成交额推进背离','二次守低与未退出库存'],limitations='标签与市场反复使用，后验筛选、日内边界近似，第三仓四资产量代理。',next='冻结新观察时点，核实普通价格与成交量的独立差异、守低与实仓剩余风险。',candidates=[],orders_enabled=False,forward=0)
    body=''.join('<h3>'+escape(t.lstrip('# '))+'</h3>'if t.startswith('#')else'<p>'+escape(t)+'</p>'for t in notes.split('\n\n'))
    doc=HTML.replace('NOTES',body).replace('PACK',json.dumps(raw,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    atomic_write(turn27/'state.json',canonical(state));atomic_write(turn27/'report.md',notes.encode())
    folder=cat(turn27);atomic_write(folder/'WX27-28.html',doc.encode())
    atomic_write(folder/'WX27-28.binding.json',canonical(dict(seals=seals,html=digest(folder/'WX27-28.html'),report=digest(turn27/'report.md'),state=digest(turn27/'state.json'),code=digest(Path(__file__)))))
    print(folder,len(doc))
if __name__=='__main__':run()
