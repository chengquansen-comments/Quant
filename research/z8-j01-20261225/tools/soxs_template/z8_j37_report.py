"""J37 · Relationship map and episode-level historical evidence."""
from .z8_j37_links import *
from math import cos,sin,pi
dest=cat(rel)
relations=[
('水生木','退出后还有没有下一次机会','106 个完整周期后来又持有同一币。按首次重新出现正目标到建立收盘持仓对应的决策间隔计算，34 次有延迟。这个间隔还可能包含信号撤回，不等同于挂单排队时间。'),
('木生火','有趋势才值得加仓吗','入场前 21 期趋势为正的 55 轮中，37 轮有后续买入。趋势非正的 49 轮中也有 34 轮。前者盈亏比 5.79，后者 3.77。用 10、42 期分组时胜率次序改变，趋势强弱不能单独决定是否加仓。'),
('火生土','放大是否留下了净收益','主成本下 351 增强持续 60 段，39 段相对关闭增强的连续对照产生正现金差。增强期间合计多 28,057 U，其他期间少 533 U，整段多 27,524 U。去掉贡献最大的三段后，增强期间仍多 12,103 U。后段只有 13 轮，前三占正贡献 84.96%。'),
('土生金','什么情况下需要收紧','由前收持仓、当期许可目标和压力测试决定可新增空间。主成本 1,300 期中有 11 次提交受压力规则限制。它们不在 351 增强期内。压力检查、倍率限制、趋势卖出是三种不同动作。'),
('金生水','清仓信号兑现了吗','主成本 112 次加密清仓请求中，109 次到下一共同收盘已归零。另 3 次尚有旧仓，其中一次 SOL 约 49,839 U，随后在原有效期内成交。这里只能观察名义占用解除，无法从合约名义直接推得可用现金。'),
('木克土','增长会消耗多少风险空间','强趋势可能使批准名义、价格漂移和待成交义务同时上升。分别记录目标增量和库存，不能把价格上涨直接记为新增风险申请。'),
('土克水','留着的资金真的可动吗','主成本无增强的 847 个共同期，第三仓平均预留为统一权益 26.15%，平均持仓名义为 19.25%。两者口径和估值时间不同，差额不能直接加回可调拨现金。'),
('水克火','需要保留多大缓冲','既有 J36 换仓留现对照在主、压全期相对终值分别为 −0.04% 和 −1.30%。新旧仓重叠值得核查，尚无理由在所有轮换中扩大现金预留。'),
('火克金','风险扩张会不会压缩退出窗口','上一轮已见同向且有增强的日子，尾部损失较重。当前样本中增强日和非增强日的平均双核心压力约 52.93% 和 19.38%。这是事后分组，不能证明增强导致了某笔退出失败。'),
('金克木','回吐后是否该立刻退出','43 次在持仓期间由正累计净损益回到非正，30 次再度转正，其中 9 次又亏损离场。原路径从首次跌回非正到退出的分腿净损益合计仍为正。能否识别修复失败，值得优先检验。')]
notes=['结论以历史模拟为限。保留 J01，继续分开跟踪趋势、增强、盈利留存、退出和可用额度。五行用作观察相互作用的框架，不直接生成价格预测或交易指令。',
'2021-10-06 至 2026-12-10，固定执行本金 75,000 USDT，保留库存，主压单边 10 / 30 基点，计入资金费。日级决策，复用 J30、J32、J33 及 J34—J36 已见账本。本次没有新增策略、阈值选优或独立前瞻。未改正式检阅及委托权限。',
'币种周期从前收无仓到首次收盘归零，含期间加减仓及退出费用。每档 113 个观测，剔除样本首日已有的两段、期末仍持有的三段和一个仅当期发生损益的片段，剩 107 轮。不同币种可以同时持有。入篮分界为 2025-09-05，整轮按开始日归段；盈亏转折分组按实际转折日归段。每日最大累计净损益是收盘路径高点，包含已实现和未实现部分，不代表可成交最高利润。',
'主成本 85 轮一度盈利，其中 23 轮最终亏损，1 轮到退出时才首次转为非正。另有 43 次持仓中触及非正，分布于 41 个不同日期。首次回到非正后的 21 个最终盈利周期增加 140,182 U，22 个最终亏损周期减少 21,348 U，净增加 118,834 U。去最大正贡献后仍增加 93,784 U。压力成本对应 47 轮，25 胜、22 负，随后净增加 121,629 U。净变化不等于实施止损后必然会错过的收益。',
'主成本下，入篮前触及非正的 32 轮中 18 轮最终盈利；后段 11 轮仅 3 轮盈利，后续净增加 13,975 U，其中一轮贡献 10,729 U。不能从前后差异推断 HYPE 的因果影响。',
'351 以任一双核心倍率大于一的连续区间计。只比较同一日历区间内开启与关闭增强的完整路径，区间内可能含此前库存效应。用两种开启顺序平均分配交互项。第三仓预留和减仓后的旧仓均有独立资金义务，跟踪下一次同币入场不能证明是同一笔资金重新投入。',
'反证分析为看过历史后的追加诊断。21 期趋势不正且 J01 目标已下降的 20 轮，10 轮最终盈利，14 轮曾再次转正。10、42 期长度及双成本同列。一轮缺少 21 期预热。小组、重叠行情、去极值变号均限制可推广性。',
'下一个问题是金克木的时机。候选应在相同起点、相同库存与风险许可下比较原路径、分步退出、退出后确认再入，扣除真实模拟成本。检验同时看避免追加亏损、错失反弹和退出后能否及时重建。当前研究没有给这些规则发放交易权限。']
def diagram():
    positions=[(300+205*cos(-pi/2+i*2*pi/5),258+205*sin(-pi/2+i*2*pi/5)) for i in range(5)]
    svg='<svg viewBox="0 0 600 485" role="img" aria-label="木火土金水，外环相生，内星相克">'
    for d,color in [(1,'#247c70'),(2,'#b46c43')]:
        svg+=f'<defs><marker id="arrow{d}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5L0 10Z" fill="{color}"/></marker></defs>'
        for i,(x,y) in enumerate(positions):
            a,b=positions[(i+d)%5];w=np.hypot(a-x,b-y);u,v=(a-x)/w,(b-y)/w
            svg+=f'<line x1="{x+u*52}" y1="{y+v*52}" x2="{a-u*55}" y2="{b-v*55}" stroke="{color}" stroke-width="3" marker-end="url(#arrow{d})"/>'
    for (x,y),tag,title,color in zip(positions,'木火土金水',['趋势','增强','承载','退出','流动性'],['#207555','#b74827','#946514','#515e71','#176597']):
        svg+=f'<circle cx="{x}" cy="{y}" r="49" fill="{color}"/><text x="{x}" y="{y-1}" font-size="29">{tag}</text><text x="{x}" y="{y+25}" font-size="16">{title}</text>'
    return svg+'</svg>'
def render():
    src={q.name:verified(q)for q in (path,follow,rel,runpath,ablation)}
    assert official.configuration()['strategy']==j1
    r=data(follow,'cases');raw=data(follow,'path')
    items=[]
    for row in r:
        key=lambda t:(t['asset'],t['cost'],t['number'])
        trace=[[q['end'],round(float(q['net']),3),round(float(q['held']),3)]for q in raw if key(q)==key(row)]
        items.append(dict(row,trace=trace))
    payload=dict(cases=items,summary=data(follow,'summary'),boost=data(path,'boost_stats'),states=data(rel,'groups'))
    index=''.join(f'<details {"open" if i==9 else ""}><summary>{t} · {name}</summary><p>{body}</p></details>' for i,(t,name,body)in enumerate(relations))
    html=HEAD+diagram()+'<small>绿色外环表示相生，棕色内星表示相克。右侧各项可展开。</small></div><div>'+index+'</div></div>'+BODY+''.join('<p>'+t+'</p>'for t in notes)+'</article><script>const D='+json.dumps(payload,ensure_ascii=False,separators=(',',':'))+';'+JS+'</script></html>'
    md=['# J37 · J01 的五行相生相克','',notes[0],'','基线 Z8.J01-vote-style25@0.1.0，观察版本 Z8.J37-cycle、Z8.J37-inventory、Z8.J37-repair、Z8.J37-relations 均为 @0.1.0。复用 Z8.J33-no351、Z8.J33-crypto351、Z8.J33-v7351 各 @0.1.0 的冻结对照。','']
    for t,n,s in relations:md+=['## '+t+' · '+n,'',s,'']
    md+=['## 盈利回吐后的修复','', '|成本|阶段|完整轮次|曾盈利|盈转亏离场|持仓中首次回落至非正|再度转正|最终盈利|触及后净损益 U|','|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for v in payload['summary']:
        if v['asset']=='ALL':
            md.append('|'+'|'.join(v[k]for k in ['cost','phase','n','once','to_loss','alert','again','won'])+f"|{float(v['after']):,.0f}|")
    md+=['','## 口径与反证','']+sum(([n,'']for n in notes[1:]),[])
    atomic_write(rel/'report.md',('\n'.join(md)+'\n').encode())
    atomic_write(rel/'state.json',canonical(dict(goal='围绕五行研究相生相克和持仓修复',version='Z8.J37-links@0.1.0',links=relations,findings=notes,decision='保留J01，仅作观察',next=notes[-1],orders_enabled=False,forward=0)))
    atomic_write(dest/'J37.html',html.encode())
    atomic_write(dest/'J37.binding.json',canonical(dict(sources=src,html=digest(dest/'J37.html'),renderer=digest(Path(__file__)),report=digest(rel/'report.md'),state=digest(rel/'state.json'))))
    print(dest/'J37.html')
HEAD="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>J37 · J01 五行相生相克</title><style>
body{max-width:1160px;margin:auto;padding:3vw;font:16px/1.65 system-ui;color:#233a3a;background:#f7f5f0}h1{font-size:clamp(24px,4vw,38px);margin:8px 0}h2{font-size:21px;margin:24px 0 10px}header{padding:24px;border-radius:15px;background:#143b3c;color:white}header b{color:#ffdb91}.map{display:grid;grid-template-columns:1fr 1fr;gap:25px;margin:18px 0}.map svg{max-width:600px}.map text{fill:white;text-anchor:middle}svg{width:100%}details{background:#fff;border-bottom:1px solid #d3dfdb;padding:10px 15px}summary{cursor:pointer;font-weight:bold}details p{margin:10px 0}table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums;white-space:nowrap;text-align:right;background:white}td,th{padding:8px;border-bottom:1px solid #dce3e1}th{background:#e3efea}tr:hover{background:#fff4dc}section{overflow:auto}select,button{padding:7px;margin:4px;border:1px solid #93ada3;border-radius:6px;color:#163835;background:white;font:inherit;cursor:pointer}#chart{background:white}article{max-width:950px}small{color:#536665}#trace{max-width:100%}@media(max-width:760px){.map{grid-template-columns:1fr}}</style>
<header>J37　·　固定执行 7.5 万 U　·　2021-10-06 至 2026-12-10<h1>盈利回吐后，木还能不能再生？</h1><b>主成本下 43 次持仓中回到非正，30 次重新转正，21 次最终盈利。</b>　历史诊断，无新交易规则。</header>
<div class="map"><div>"""
BODY="""<h2>一轮持仓里的生与克</h2>
<label>成本<select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select></label>
<label>阶段<select id="phase"><option value="all">全期</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select></label>
<section id="repair"></section><small>分币行可能重叠。累计净损益含加减仓和交易成本。触及后的损益按原路径累计，不能当作提前止损的收益。</small>
<h2>逐次查看 · 收盘累计净损益</h2><select id="trace"></select><div id="chart"></div><p id="desc"></p>
<h2>木与火 · 盈利回吐时的趋势和仓位</h2><label>观察窗口<select id="width"><option>10</option><option selected>21</option><option>42</option></select> 期</label><section id="matrix"></section><small>入组依首次回到非正的日期，表中同日多币可能重叠。预热不足不参加分组。去最大正贡献仅作集中度检查。</small>
<h2>火生土 · 351 增强期间的现金差</h2><section id="boost"></section>
<article><h2>研究判断与限制</h2>"""
JS=r"""
const $=x=>document.getElementById(x),money=v=>v===''?'—':Number(v).toLocaleString('en-US',{maximumFractionDigits:0}),pct=v=>v===''?'—':(100*+v).toFixed(1)+'%';
function tbl(id,cols,rows){$(id).innerHTML='<table><thead><tr>'+cols.split(' ').map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table>'}
let list=[];
const key=r=>r.cost===$('cost').value&&r.phase===$('phase').value;
function cross(){
 tbl('matrix','趋势 原目标 样本 日期数 再转正 最终盈利 后续损益U 中位数U 去最大后U',D.states.filter(r=>key(r)&&r.n===$('width').value).map(r=>[+r.weak?'非正':'为正',+r.cut?'下调':'未下调',r.count,r.distinct_days,r.again,r.wins,...[r.after,r.median,r.ex_best].map(money)]))
}
function draw(){
 let q=list[+$('trace').value],s=[0,...q.trace.map(x=>x[1])],d=[q.start,...q.trace.map(x=>x[0])],h=Math.max(1,...s),l=Math.min(-1,...s),X=i=>68+i*780/(s.length-1),Y=v=>26+156*(h-v)/(h-l);
 let svg='<svg viewBox="0 0 920 225" role="img" aria-label="单币累计净损益U"><path stroke="#94a4a4" stroke-dasharray="4 4" d="M68 '+Y(0)+'H848"/><text x="4" y="28">'+money(h)+'</text><text x="4" y="180">'+money(l)+'</text>';
 svg+='<polyline stroke="#177463" fill="none" stroke-width="2.4" points="'+s.map((v,i)=>X(i)+','+Y(v)).join(' ')+'"/>';
 for(let i=0;i<s.length;i++)svg+='<circle cx="'+X(i)+'" cy="'+Y(s[i])+'" r="'+(d[i]===q.failure?6:2)+'" fill="'+(d[i]===q.failure?'#be442d':'#226c61')+'"><title>'+d[i]+' '+money(s[i])+' U</title></circle>';
 $('chart').innerHTML=svg+'<text x="68" y="211">'+q.start+'</text><text x="755" y="211">'+q.end+'</text></svg>';
 $('desc').textContent=q.asset+'　期内累计净损益峰值 '+money(q.peak)+' U，退出时 '+money(q.net)+' U。'+(q.failure?'红点为 '+q.failure+' 首次跌回非正，之后净变化 '+money(q.after)+' U。':'未在持仓中由正转为非正。')+(q.first_target?'归零后下一次正目标为 '+q.first_target+'，再等 '+q.wait+' 个共同决策间隔才出现建仓对应信号。':'样本内无完整后续观测。')
}
function show(){
 tbl('repair','资产 完整轮次 曾盈利 最终盈转亏 持仓中回到非正 再转正 最终盈利 触及后净损益U',D.summary.filter(key).map(r=>[r.asset==='ALL'?'合计':r.asset,r.n,r.once,r.to_loss,r.alert,r.again,r.won,money(r.after)]))
 list=D.cases.filter(r=>r.cost===$('cost').value&&($('phase').value==='all'||r.phase===$('phase').value)).sort((a,b)=>a.start.localeCompare(b.start));
 $('trace').innerHTML=list.map((q,i)=>'<option value="'+i+'">'+q.asset+' · '+q.start+' 至 '+q.end+' · '+money(q.net)+' U</option>').join('');
 $('trace').value=String(Math.max(0,list.findIndex(r=>r.asset==='ETH'&&r.start==='2025-06-13'||r.asset==='SOL'&&r.start==='2026-07-13')));
 draw();cross();
 tbl('boost','增强起点趋势 轮次 正增量轮次 增量中位数U 合计U 前三正贡献 去前三后U',D.boost.filter(key).map(r=>[{all:'全部',positive:'正',other:'非正'}[r.group],r.n,r.wins,money(r.median),money(r.sum),pct(r.top3),money(r.ex3)]))
}
$('cost').onchange=show;$('phase').onchange=show;$('width').onchange=cross;$('trace').onchange=draw;show();"""
if __name__=='__main__':render()
