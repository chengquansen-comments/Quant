"""J48-J54 offline dashboard and Markdown. Only frozen aggregate simulation evidence."""
from .z8_j54_events import *
from .z8_j54_dose import matchedpath
from .z8_j54_locked import lockpath
from .z8_j54_breakdown import diagpath
dest=cat(assessment)
labels=dict(zip(probe,['J01 正式','J48 金水减仓','J49 放慢买入','J50 守稳回补','J51 突破加速','J52 再破再减','J53 周月调节','J54 联合']))
notes=[
'保留 J01。主验 J54 降低了最深回撤和深度回撤时间，但主成本全期少了 9.53% 的复合终值。J48 在有 HYPE 段领先的部分来自资金分配变化。没有任何一组同时保住长期收益并通过稳健性检验。未改正式策略、检阅、JF01 或委托。',
'J48 金与水。加密等权对数指数收破此前 5 根完整日线的最低收盘时，冻结原支撑和阻力，跟踪其后 10 根，不重叠开窗。支撑下刷新本轮低点为金，未刷新为水。收复为木，守在区间为土，超过阻力优先为火。市场可以跳转或反复。周月线用 J38 的各自完整收盘状态。上轮“前 5 根内收复”的事后标签不参与决策。',
'J48 在可见金时首次限制当前逐币目标的 5%，同轮持续弱且再现金时可再减 10 个百分点，最多 15%。水保持已有减幅。回到支撑上或观察期满后逐次恢复 5 点。若已有限制，下一轮不会把减幅相加。只恢复到当期允许目标，期间原目标归零仍执行退出。市场状态独立延续，零仓时不会叠加实际卖出。',
'J49 单独测试新增需求。在金水时限制剩余净买入量的 25%，连续确认后升至 50%、75%，上限内仍可买入。收复或到期后逐次解限 25 点。每币按当期目标 T 和实际模拟前收库存 H 算正差。若目标限制为 d、买入限制为 b，则新目标为 min(T × (1−d), T−b × max(T−H,0))。两项取严，不叠乘。例如目标 100、已有 80、d 为 15%、b 为 75%，目标为 85。若只有 J49，已有仓不因这一条被迫卖出。',
'J50 合并两项，收复即释放一档新增买入限制，整体减幅等连续两根日线守住支撑后才开始恢复。J51 在 J50 上对已连续收复且突破阻力的情况双速回补。J52 在 J50 上把同一轮收复后再度失守的水也按金处理。J53 在 J50 上按周月线是否木火，每多一层强势，新减仓上限减少 5 点，最低 5%，不强制恢复旧限制。J54 合并 J51、J52、J53。观察期到期统一按常速恢复，下一轮风险仍可再次收紧。不同信号档位的计算均以新可见的共同决策为单位。',
'主成本 J54 的 271 个决策涉及额外削减存量，391 个限制了新增，逐币计算后两类可在同日出现。按 J01 正负期分解，组合在下跌期多保留 20,077 U，上涨期少赚 29,265 U。固定原 J01 超过 15% 的水下区间，峰谷段相对对数收益改善 3.82 点，谷底至修复或样本末损失 3.68 点，其他期间损失 10.15 点。代价并不只在深跌后的反弹。',
'J54 主成本超过 20% 的回撤从 3 次减至 2 次，至少 20% 水下天数由 19 减至 13，最长水下期由 173 天缩到 143 天。但超过 10% 的次数从 27 增至 28，超过 15% 的仍为 11 次。峰值压力从 88.65% 增至 89.32%，超过 85% 从 2 天增至 3 天。压力来自既有冲击情景与保证金估计，不能解释为强平概率。',
'J54 主成本累计现金差 −9,188 U，其中加密 −11,094 U，V7 +1,017 U，第三仓 +889 U。加密内 BTC +732、ETH −5,280、SOL −5,497、HYPE −1,049 U。按决策时点观察，首次收复前的金及收复后再破两组至下一共同收盘分别少 6,104 U、3,960 U。已有库存会跨组延续，按时段归属无法单独证明某笔减仓的因果效果。',
'以 J50 为共同对照，主成本突破加速 J51 相对终值 +0.45%，周月调节 J53 +0.77%，再破再减 J52 −4.04%。其中 J52 在前后段分别为 −2.85% 和 −1.22%。再失守不一定适合进一步砍仓。J51 前段 +0.57%、后段 −0.12%，J53 前段 +0.62%、后段 +0.15%。都不足以扭转相对正式 J01 的劣势。',
'J48 是 5 日主规格中唯一全期双成本共同收盘 Calmar 均提高的方案。主成本 14.433 升至 14.458。年化由 317.57% 降至 315.30%。后段相对终值 +1.72%，但加密实际少赚 573 U，V7 多赚 844 U、第三仓多赚 876 U。锁定 J01 前收库存输入给预留分配器，逐日核对预留、倍率、V7 和第三仓损益一致后，重跑加密成交，后段相对终值变成 −0.61% / −0.45%。该反事实仅用于归因，不能据此释放未成交资金。',
'当比较对象换成分段恒定降低加密目标、实际加密平均敞口相同的 J01，J48 全期主压相对终值为 +4.35% / +4.72%，J54 为 +4.13% / +5.18%。但 J54 在有 HYPE 段落后该对照 2.15% / 1.27%。这组对照通过事后平均仓位反算，不能替代对正式基线的直接检验。',
'J49 在 94 期原生窗累计 +51.64%，J01 +49.46%，全期主成本终值却低 5.99%。整体晚一天执行时 J54 比同样延迟的 J01 终值高 8.81%，两者年化为 255.89% 与 250.14%，都显著低于正常 J01。半成交、薄成交、穿价 5 基点和旧仓受阻时 J54 分别落后 10.82%、8.91%、8.48%、7.46%。10 万起连续复利主成本 J54 年化 273.62%、日历回撤 21.75%，J01 为 276.22%、22.38%。',
'七个主规格的邻档均为 0/2 通过。J54 主成本非重叠 126 期从头和从尾胜出 3/10、4/10，252 期为 1/5、2/5。J48 分别为 4/10、5/10 和 2/5、3/5。撤销前三个贡献区间后，J48 主压落后 4.55% / 4.53%，J54 落后 12.31% / 12.07%。有 HYPE 段仅有 2 个完整 126 期和 1 个 252 期，不能独立确认。',
'按双成本较低 Calmar 排序，22 个本轮配置的六块和八块 PBO 为 45.00%、81.43%，加入可复算同窗旧方案共 55 个后为 65.00%、68.57%。DSR 衡量绝对收益显著性，历史所有试验不能完全重建。扩展训练 6 折都选择 J01，滚动 504 期重选后拼接终值落后 8.15% / 8.38%。没有独立前瞻。五种第三仓替换均未令 J48、J54 在主成本下超过对应 J01。',
'停止继续微调统一减仓档位。下一步优先隔离资金预留与加密择时，针对统一时钟下的真实新增需求，检验赶不上反弹的损失能否通过只约束增强额度来降低。不得用本轮已知亏损日期或特定币种倒推规则。']
method=[
'2021-10-06 至 2026-12-10，2025-09-05 收盘按实际入篮分前 982 与后 318 个共同收益期。加密信号为 BTC、ETH、SOL 等权对数收益，入篮后才加入 HYPE。加密 UTC 20 时日切、周日和自然月末确认。历史 J01 在纽约共同收盘只看当时已完成的日线。休市推进市场状态，不产生额外买卖点，分钟只模拟成交。两个阶段还包含市场环境差异。',
'7.5 万 U 固定执行，现金归位但库存延续，净收益复合指数用于终值和年化。主压单边 10/30 基点，参与率 1%/0.5%，含资金费和模拟未平余量。沿用 J01 的 345、V7、195、351。长窗 V7 使用日净收益，第三仓有开盘代理。日历最大回撤和共同收盘 Calmar 分列。上涨捕获按 J01 正收益期。分段重置峰值，不重启账户。历史模拟不代表实盘可实现规模。',
'7 个主规格各有 4、6 根邻档，加 J01 共 22 组。主验 J54。140 条主体路径、366 条审计重放、16 条原生路径，另做 42 次同加密敞口对照和 16 条锁定资金的反事实路径。后两组只归因，不选优。按 z2-robustness@1.0.0 验收，并要求年化至少增 20 点且回撤不升，或日历回撤至少降 5 点且年化不降。所有结果为已见历史。']
def render():
    sources={q.name:verified(q)for q in (runpath,checks,nativepath,assessment,matchedpath,lockpath,diagpath)}
    assert all(v['local']['status']==gate.FAIL for v in read_json(checks/'results.json')['results']['diagnostics'].values())
    rr=data(assessment,'summary');sel={(q['key'],q['phase'],q['cost'],q['scenario']):q for q in rr}
    z=dict(np.load(runpath/'paths.npz'));ix={(q['key'],q['cost']):i for i,q in enumerate(data(runpath,'metrics'))if q['scenario']=='normal'}
    traces={c:{k:np.round(z['nav'][ix[k,c]]/z['nav'][ix[j1,c]],9).tolist() for k in probe}for c in cost}
    obj=dict(labels=labels,keys=probe,rows=[r for r in rr if r['key']in probe],robust=data(checks,'summary'),native=data(nativepath,'native'),traces=traces,dates=z['dates'].tolist(),
       dose=data(matchedpath,'summary'),paired=data(lockpath,'summary'),parts=data(diagpath,'parts'),stage=data(diagpath,'phase'),w=data(assessment,'windows'),effect=data(assessment,'decomp'))
    md=['# J48–J54 · 五行与周期下的分步减仓和回补','',notes[0],'','主 / 压成本。相对终值均与同窗 J01 比。','','|阶段|方案|指数年化|日历最大回撤|相对终值|主成本超过10% / 15% / 20%次数|','|---|---|---:|---:|---:|---:|']
    for ph,title in [('all','全期'),('pre','无 HYPE'),('post','有 HYPE')]:
        for k in probe:
            v=[sel[k,ph,c,'normal']for c in cost]
            pair=lambda n:' / '.join(f'{float(t[n]):.2%}'for t in v)
            md+=['|'+title+'|'+labels[k]+'|'+'|'.join(pair(n)for n in ('cagr','dd','relative'))+'|'+' / '.join(v[0][n]for n in ('n10','n15','n20'))+'|']
    md+=['','## 解释与证据','']+sum(([v,''] for v in notes[1:]+method),[])
    md+=['## 反证与风险','', '|主成本|匹配组合敞口|延迟一日|去前三|最大正贡献占比|前三占比|126首尾胜出|252首尾胜出|','|---|---:|---:|---:|---:|---:|---:|---:|']
    for q in obj['robust']:
        if q['cost']=='main':
            md+=['|'+labels[q['key']]+'|'+'|'.join(f'{float(q[t]):.2%}' for t in ['matched','delay','after3','top1','top3'])+'|'+q['126-head']+'/10、'+q['126-tail']+'/10|'+q['252-head']+'/5、'+q['252-tail']+'/5|']
    md+=['','## 版本与复核','']+['- '+k for k in [*allkeys,*read_json(matchedpath/'protocol.json')['variants'],*read_json(lockpath/'protocol.json')['variants'],'Z8.J54-mark@0.1.0','Z8.J54-crypto-dose@0.1.0','Z8.J54-locked@0.1.0']]
    md+=['','原冻结工作区按顺序用 python -B -m tools.soxs_template.模块名运行 z8_j54_run、z8_j54_audit、z8_j54_native、z8_j54_events、z8_j54_dose、z8_j54_breakdown、z8_j54_locked、z8_j54_report。复核冻结文件可独立使用 verify_j54.py。']
    doc=HEAD+'<article>'+''.join('<p>'+q+'</p>'for q in notes)+'<h2>口径与边界</h2>'+''.join('<p>'+q+'</p>'for q in method)+'</article><script>const D='+json.dumps(obj,ensure_ascii=False,separators=(',',':'))+';'+JS+'</script></html>'
    atomic_write(assessment/'report.md',('\n'.join(md)+'\n').encode())
    atomic_write(assessment/'state.json',canonical(dict(goal='检验五行周期与分步减仓和回补的组合价值',decision='七组均未通过，保留J01',keep=j1,versions=specs,evidence=notes,limits=method,next=notes[-1],orders_enabled=False,forward=0)))
    atomic_write(dest/'J54.html',doc.encode())
    atomic_write(dest/'J54.binding.json',canonical(dict(sources=sources,html=digest(dest/'J54.html'),report=digest(assessment/'report.md'),state=digest(assessment/'state.json'),renderer=digest(Path(__file__)))))
    print(dest/'J54.html')
HEAD="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>J48—J54 · 五行与周期</title>
<style>body{font:16px/1.65 system-ui;color:#183544;background:#f4f7f8;max-width:1190px;margin:auto;padding:3vw}header{background:#143b46;color:white;padding:24px;border-radius:14px}header b{color:#ffdc94}h1{font-size:clamp(22px,4vw,36px);margin:8px 0}h2{font-size:20px;margin:25px 0 9px}section{overflow:auto}table{width:100%;font-size:14px;font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap;border-collapse:collapse;background:white}td,th{padding:8px;border-bottom:1px solid #dce8ed}td:first-child,th:first-child{text-align:left}th{background:#dce9ee}tr.focus{background:#dff3ec;font-weight:600}tr:hover{background:#fff1da}select{font:inherit;border:1px solid #719aa3;border-radius:7px;background:white;padding:6px;margin:5px}#menu{position:sticky;top:0;background:#f4f7f8;z-index:2;padding:6px 0}small{color:#456273}.good{color:#056951}.bad{color:#a23d1a}article{max-width:950px}summary{cursor:pointer;margin:14px 0}svg{width:100%;background:white;max-height:250px}svg text{font:15px system-ui;fill:#213942}</style><header>J01　/　J48 — J54　·　2021.10 — 2026.12<h1>分步防守省下多少回撤？</h1><b>主验 J54 最大回撤改善 0.56 个百分点，主成本终值落后 9.53%。</b><br>历史模拟　·　保留正式 J01　·　独立前瞻 0</header>
<div id="menu"><select id="c"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="p"><option value="all">全期</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select><select id="k"><option value="0">J01 正式</option><option value="1">J48 金水减仓</option><option value="2">J49 放慢买入</option><option value="3">J50 守稳回补</option><option value="4">J51 突破加速</option><option value="5">J52 再破再减</option><option value="6">J53 周月调节</option><option value="7" selected>J54 联合</option></select></div>
<h2>01　所选方案相对 J01 的复合终值变化</h2>正常执行。起点归零，正值代表领先。<div id="chart"></div><section id="phase"></section>
<h2>02　完整三仓组合</h2>执行情景仅作用于本节。<select id="x"><option value="normal">原执行</option><option value="delay">晚一天</option><option value="half">部分成交</option><option value="stuck">旧仓受阻</option><option value="thin">薄成交</option><option value="cross5">穿价 5 基点</option><option value="compound">连续复利</option></select>
<section id="main"></section><section id="risk"></section>
<h2>03　正常执行的差额来源</h2>现金差额单位为 U，正值表示比 J01 多赚或少亏。两组对照在完整账本上重放。<section id="parts"></section><section id="attr"></section>
<h2>04　按所选阶段统计非重叠 Calmar 胜出次数</h2>每档至少 4 个完整窗，首尾两种切法单独核对。<section id="wins"></section><h2>05　稳健性及原生窗口</h2>随成本切换。全期非重叠窗口从头计算，原生期 2026-07-29 至 12-10。<section id="rob"></section><section id="native"></section>
<h2>研究判断与边界</h2>"""
JS="""
const $=s=>document.getElementById(s), num=x=>x===''?'—':Number(x).toFixed(2),pc=x=>x===''?'—':(x*100).toFixed(2)+'%',ratio=(u,v)=>Number(v)?pc(u/v):'—';
function table(id,h,rows){$(id).innerHTML='<table><tr>'+h.split(' ').map(x=>'<th>'+x+'</th>').join('')+'</tr>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table>'}
function render(){
let [c,p,k,x]=['c','p','k','x'].map(n=>$(n).value),lab=D.labels, key=D.keys[Number(k)], where=r=>r.cost===c&&r.phase===p;
const l=p==='post'?982:0,h=p==='pre'?982:1300,seq=D.traces[c][key].slice(l,h+1),y=seq.map(v=>v/seq[0]-1),lo=Math.min(-.01,...y),hi=Math.max(.01,...y),Y=v=>20+165*(hi-v)/(hi-lo);
let svg='<svg viewBox="0 0 980 230" role="img" aria-label="相对终值折线图">';
for(let v of [hi,0,lo])svg+='<path d="M90 '+Y(v)+'H950" stroke="#c2cdd2"/><text x="8" y="'+(Y(v)+4)+'">'+pc(v)+'</text>';
svg+='<polyline fill="none" stroke="#08796f" stroke-width="2.2" points="'+y.map((v,i)=>(90+i*860/(h-l))+','+Y(v)).join(' ')+'"/>';
if(p==='all')svg+='<path d="M739.6 12V190" stroke="#bd6a25" stroke-dasharray="5 5"/><text x="709" y="211">HYPE 入篮</text>';
$('chart').innerHTML=svg+'<text x="90" y="211">'+D.dates[l]+'</text><text x="860" y="211">'+D.dates[h]+'</text></svg>';
table('phase','决策状态 期数 限制生效期 现金差 加密差 相对对数收益 J01涨时差额 J01跌时差额',D.stage.filter(r=>where(r)&&r.key===key&&r.ref===D.keys[0]).map(r=>[r.state,r.days,r.exposed,num(r.cash),num(r.crypto),pc(r.log),num(r.up),num(r.down)]));
table('parts','组合 现金差 加密 V7 第三仓 BTC ETH SOL HYPE 加密费用差',D.parts.filter(r=>where(r)&&r.ref===D.keys[0]).map(r=>[lab[r.key],...['cash','crypto','v7','third','BTC','ETH','SOL','HYPE','fees'].map(j=>num(r[j]))]));
table('attr','组合 减存量日 限新增日 上涨期差 下跌期差 加密平均敞口 等加密敞口相对终值 锁定预留相对终值',D.dose.filter(where).map(r=>{let e=D.effect.find(v=>where(v)&&v.key===r.key),f=D.paired.find(v=>where(v)&&v.key===r.key);return [lab[r.key],e.reduced,e.deferred,num(e.in_up),num(e.in_down),pc(r.crypto),pc(r.relative),pc(f.locked)]}));
table('wins','组合 126首 126尾 252首 252尾',D.keys.slice(1).map(j=>[lab[j],...D.w.filter(r=>where(r)&&r.key===j).map(r=>r.wins+'/'+r.count+' '+r.status)]));
let q=D.rows.filter(r=>r.cost===c&&r.phase===p&&r.scenario===x);
table('main','组合 年化 终值倍数 相对终值 日历回撤 超5/10/15/20%次数 最长水下日 ≥20%日 Calmar 夏普 索提诺',q.map(r=>[lab[r.key],pc(r.cagr),num(1+Number(r.total)),pc(r.relative),pc(r.dd),[r.n5,r.n10,r.n15,r.n20].join(' / '),r.duration,r.days20,num(r.calmar),num(r.sharpe),num(r.sortino)]));
table('risk','组合 尾损 上涨捕获 平均敞口 年换手 预留 峰值压力 加密成交 加密手续费 资金费净额 现金差额',q.map(r=>[lab[r.key],pc(r.cvar95),pc(r.capture),pc(r.gross),num(r.turn),pc(r.reserve),pc(r.peak_pressure),pc(r.fill),num(r.fees),num(r.funding),num(r.cash_diff)]));
table('rob','方案 匹配后 延迟后 去前三 最大占比 前三占比 126胜出 252胜出 邻档 DSR',D.robust.filter(r=>r.cost===c).map(r=>[lab[r.key],pc(r.matched),pc(r.delay),pc(r.after3),pc(r.top1),pc(r.top3),r['126-head']+'/10',r['252-head']+'/5',r.near+'/2',pc(r.dsr)]));
table('native','方案 原生累计 日历回撤 加密成交 V7成交 第三仓成交',D.native.filter(r=>r.cost===c).map(r=>[lab[r.key],pc(r.total),pc(r.dd),pc(r.crypto_fill),pc(r.v7_fill),pc(r.third_fill)]));
}
for(let k of ['c','p','k','x'])$(k).onchange=render;render();"""
if __name__=='__main__':render()
