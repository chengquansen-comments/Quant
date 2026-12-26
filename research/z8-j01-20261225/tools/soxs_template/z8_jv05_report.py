"""JV05–12 historical comparison dashboard."""
from .z8_jv05_effects import *
dest=cat(assessment)
labels=dict(zip(probe,["J01 正式","JV01 上行","JV05 本金126","JV06 下行10","JV07 下行42","JV08 分步","JV09 本金126分步","JV10 下行10/126分步","JV11 双仓下行分步","JV12 下行10分步"]))
notes=[
'保留正式 J01，JV01 上行继续观察。8 个新主规格和 16 个邻档在双成本全期终值上均低于两个对照。15 笔调拨只来自 5 轮信号。分步处理改变本金漂移，随后改变是否跨过归位门槛。独立前瞻为零，未改变正式策略或下单。',
'双核心本金基准。J01 用 252 期样本标准差倒数，JV01 上行只把这一处换成正收益半波动率倒数。两者本已按加密 21 / 252 期下行风险调敞口。JV05 只把上行窗口改为 126；JV06、JV07 分别把加密短期改为 10、42。JV08 主验只改为三步归位，JV09 是 JV05 分步版。JV12 为 JV06 分步版，JV10 进一步把长期降至 126。JV11 在 JV08 上增加独立的 V7 下行限幅。币种系数及 351 投票均沿用 J01。',
'为何分三步。5 次触发分散在 31 个复核日中。按原偏离门槛锁定，下一共同收盘先调当时差距的 25%。第 5、10 个共同收盘重新确认，随后一收盘分别调剩余差距的 50% 和 100%。后两步只向原目标和更新目标中较近者前进，若方向不再支持则取消。第一轮加密份额从 29.82% 到 36.26%，再从漂移后的 37.43% 到 46.50%，最后从 47.81% 到 55.57%。调拨参考账户已计费用，执行账户按真实模拟成交扣费，不重复收费。',
'分步改变了未来调拨日期。2025-05-01 的 JV08 主成本加密份额 60.23%，目标 35%，偏差 25.23 点，刚过 25 点门槛。压力成本的偏差只有 22.44 点，因此继续等待。主成本到 2026-07-01 又差 24.83 点，没有触发。成本改变了判断路径，不能把双成本结果相减当成手续费。三步之间改隔 3、5、7 期时，相对 J01 主成本终值分别为 −5.93%、−40.88%、−34.88%。',
'以 JV01 上行为比较对象。保持其调拨日期、分步执行，主 / 压成本终值为 −7.43% / −5.11%。只换成 JV08 的调拨日期、一次执行为 −37.13% / 0.00%。两项合并为 −42.35% / −5.11%。压力成本两种日期恰好重合。固定日期对照仅作归因。固定日期分步在有 HYPE 段为 +3.39% / +3.47%，前段为 −10.47% / −8.30%。后段从连续库存起算，含入篮前已启动而未结束的调拨，不能单独认作 HYPE 效果。',
'缩短配额周期也有代价。JV05 在 2026-05-01 将目标锁到 65%，JV01 上行在 7 月才触发。按 JV01 的调拨区间计，2026-01-05 至 07-02 这段 JV05 相对终值 −22.99%，其间 V7 现金少 25,751 U。按期间归属，不代表单次调拨的净因果贡献。',
'敞口响应。10 期下行的 JV06 平均加密倍率 1.0846，低于 1 的期数为 343。JV01 上行为 1.0620 和 448，42 期 JV07 为 1.0502 和 460。快、慢两种改变的主成本最大回撤都加深，最长水下天数从 173 天增至 252、251 天。10 期版有 HYPE 段仅相对 J01 主成本领先 0.20%，压力成本落后 0.20%，两档均落后 JV01 上行。',
'V7 加下行保护的代价。JV11 主成本超过 10% / 15% / 20% 的回撤由 J01 的 27 / 11 / 3 次降到 22 / 7 / 1 次，但最大回撤为 22.37%，上涨捕获率仅 90.09%。相对没有该层的 JV08，主成本复合终值低 38.91%，对照下跌期多保留约 74,032 U，上涨期少赚约 119,957 U。未减少 V7 时的保守预留不直接转给第三仓。原生 94 期 V7 限幅没有触发，不能用这个窗口验证该机制。',
'主验 JV08 的 10 万起连续复利年化 249.98%，J01 为 276.22%，JV01 上行为 279.15%。固定 7.5 万主成本下，延迟一日、薄成交、半成交、旧仓受阻、额外穿价五基点的 JV08 相对同场景 J01 终值分别为 −34.31%、−40.47%、−36.40%、−36.14%、−39.94%。主成本原生窗口累计 31.02%、最大回撤 10.94%，同期 JV01 上行为 48.97%、14.28%。',
'8 组均未过线，邻档各 0/2。主验 JV08 相对 JV01 上行匹配平均敞口后为 −44.50% / −4.93%，撤回前三段后 −43.15% / −9.04%。主成本 5 种第三仓篮子替换均落后同篮子 JV01 上行，差距 42.24% 至 43.43%。本轮 26 个配置八块 PBO 为 64.29%，可复核同窗累计 103 个配置为 80.00%，不覆盖所有历史搜索。隔一日每 126 期重选，扩展训练与 504 期滚动拼接终值相对 J01 分别为 −27.00% / −25.73% 和 −3.82% / −3.29%。有 HYPE 段只有 2 个完整 126 期窗和 1 个 252 期窗，证据不足。176 条主体及固定日期对照、478 条审计、20 条原生重放。正贡献少于三段时不报去前三。',
'停止在这批历史上继续调整调拨间隔。下一项值得独立检验的是让触发判断使用不受分批成交影响的参考份额，实际风险约束仍以未平库存和在途为准。固定原日期对照全期仍亏损，不能直接采用。等待独立的偏离和归位事件。']
method=[
'历史区间 2021-10-06 至 2026-12-10，共 1300 个共同收益期。以 2025-09-05 收盘切分 982 / 318 期。分段重设回撤峰值，延续库存和本金。主压成本单边 10 / 30 基点，7.5 万 U 固定成交规模，外部现金归位，指数按净收益复合，另报 10 万起连续复利。V7 长窗采用日净损益，第三仓有开盘代理。日历回撤与共同收盘 Calmar 分开。场景压力估计不是强平概率。',
'所有开账使用此前 252 个配对收益，加密 35%，V7 65%。本金上行尺度取正简单收益平方的全窗平均再开方，负收益记零，取倒数归一。加密目标夹在 35% 至 65%，实际份额可漂移。奇数月首个纽约共同收盘，严格偏离超过 25 点才启动。周末没有独立样本，涨跌并入下一期。只有共同日产生决策，分钟只用于成交。',
'下行尺度取本仓对数净收益负部均方根。记长期为 L，短期为 S，目标增量为 0.60 × clip(2 × (L−S) / max(L+S, 1e−12), −1, 1)。内部倍率每期最多移动 0.05，下一期使用。加密实际范围 0.4 至 1.2。JV11 的 V7 独立按 21 / 252 期限制，正增量截为零，范围 0.4 至 1。所有候选仍受原核心信号、库存和分档压力约束。',
'主检验 JV08，双成本较低 Calmar，预设年化增 20 点且回撤不增或回撤降 5 点且年化不降。按 z2-robustness@1.0.0，相对 J01 完整审计，另对 JV01 做等平均敞口、延迟、事件撤回和窗口核对。时序切换在各自当时可见的目标流间进行，成交库存连续。没有回填独立前瞻。累计试验仅为可复核的同窗子集。']
def render():
    sources={q.name:verified(q)for q in (runpath,checks,nativepath,assessment,inp,effects)}
    assert all(v['local']['status']==gate.FAIL for v in read_json(checks/'results.json')['results']['diagnostics'].values())
    rr=data(assessment,'summary');sel={(q['key'],q['phase'],q['cost'],q['scenario']):q for q in rr}
    z=dict(np.load(runpath/'paths.npz'));ix={(q['key'],q['cost']):i for i,q in enumerate(data(runpath,'metrics'))if q['scenario']=='normal'}
    traces={c:{k:np.round(z['nav'][ix[k,c]]/z['nav'][ix[j1,c]],9).tolist() for k in probe}for c in cost}
    def loadcurves(name):
        out={}
        for c in cost:
            with np.load(inp/(c+'.npz'))as a:
                v=a[name]
                if name=='share':v=v[:,:,0]
                out[c]={k:np.round(v[allkeys.index(k)],5).tolist()for k in probe}
        return out
    obj=dict(labels=labels,keys=probe,rows=[r for r in rr if r['key']in probe],robust=data(checks,'summary'),native=data(nativepath,'native'),traces=traces,dates=z['dates'].tolist(),
       allocation=data(inp,'allocation'),transfers=[r for r in data(inp,'transfers')if r['key'] in probe],capital=loadcurves('share'),budget=loadcurves('crypto'),vsup=data(checks,'vs_up'),w=data(assessment,'windows'),effect=data(assessment,'decomp'))
    md=['# JV05–12 · 倒上行配额、下行敞口与分步调拨','',notes[0],'','主 / 压成本。相对终值与两条同窗基线比较。','','|阶段|方案|指数年化|日历最大回撤|相对 J01|相对 JV01 上行|主成本超过10% / 15% / 20%次数|','|---|---|---:|---:|---:|---:|---:|']
    for ph,title in [('all','全期'),('pre','无 HYPE'),('post','有 HYPE')]:
        for k in probe:
            v=[sel[k,ph,c,'normal']for c in cost]
            pair=lambda n:' / '.join(f'{float(t[n]):.2%}'for t in v)
            md+=['|'+title+'|'+labels[k]+'|'+'|'.join(pair(n)for n in ('cagr','dd','relative','vs_up'))+'|'+' / '.join(v[0][n]for n in ('n10','n15','n20'))+'|']
    md+=['','## 解释与证据','']+sum(([v,''] for v in notes[1:]+method),[])
    md+=['## 反证与风险','', '|主成本|匹配组合敞口|延迟一日|去前三|最大正贡献占比|前三占比|126首尾胜出|252首尾胜出|','|---|---:|---:|---:|---:|---:|---:|---:|']
    for q in obj['robust']:
        if q['cost']=='main':
            md+=['|'+labels[q['key']]+'|'+'|'.join(f'{float(q[t]):.2%}' if q[t] and (t!='after3' or int(q['positive'])>=3) else '证据不足' for t in ['matched','delay','after3','top1','top3'])+'|'+q['126-head']+'/10、'+q['126-tail']+'/10|'+q['252-head']+'/5、'+q['252-tail']+'/5|']
    md+=['','## 相对 JV01 上行的额外检验','','|方案|成本|同平均敞口|延迟一天|撤最大段|撤前三段|','|---|---|---:|---:|---:|---:|']
    for q in obj['vsup']:
        md+=['|'+labels[q['key']]+'|'+('主'if q['cost']=='main'else '压')+'|'+'|'.join(f'{float(q[n]):.2%}'if q[n]else '证据不足'for n in ['matched','delay','after1','after3'])+'|']
    md+=['','## 版本与参数','','|版本|上行期数|加密下行短 / 长|分步间隔|V7 下行短期|','|---|---:|---|---|---|']
    for k,(n,short,long,gap,v)in specs.items():md+=[f"|{k}|{n}|{short} / {long}|{gap or '一次'}|{v or '不启用'}|"]
    md+=['','对照与归因']+['- '+k for k in controls+attr]
    md+=['','原冻结工作区按顺序运行 python -B -m tools.soxs_template.模块名。依次为 z8_jv05_inputs、z8_jv05_run、z8_jv05_native、z8_jv05_events、z8_jv05_audit、z8_jv05_effects、z8_jv05_report。离线核对使用 verify_jv12.py。']
    doc=HEAD+'<article>'+''.join('<p>'+q+'</p>'for q in notes)+'<h2>口径与边界</h2>'+''.join('<p>'+q+'</p>'for q in method)+'</article><script>const D='+json.dumps(obj,ensure_ascii=False,separators=(',',':'))+';'+JS+'</script></html>'
    atomic_write(assessment/'report.md',('\n'.join(md)+'\n').encode())
    atomic_write(assessment/'state.json',canonical(dict(goal='分离上行资本配额、下行风险敞口和分步调拨',decision='八组均未通过，保留J01',keep=j1,versions=specs,evidence=notes,limits=method,next=notes[-1],orders_enabled=False,forward=0)))
    atomic_write(dest/'JV12.html',doc.encode())
    atomic_write(dest/'JV12.binding.json',canonical(dict(sources=sources,html=digest(dest/'JV12.html'),report=digest(assessment/'report.md'),state=digest(assessment/'state.json'),renderer=digest(Path(__file__)))))
    print(dest/'JV12.html')
HEAD="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>JV05–12 · 资本与风险周期</title>
<style>body{font:16px/1.65 system-ui;color:#183544;background:#f4f7f8;max-width:1190px;margin:auto;padding:3vw}header{background:#143b46;color:white;padding:24px;border-radius:14px}header b{color:#ffdc94}h1{font-size:clamp(22px,4vw,36px);margin:8px 0}h2{font-size:20px;margin:25px 0 9px}section{overflow:auto}table{width:100%;font-size:14px;font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap;border-collapse:collapse;background:white}td,th{padding:8px;border-bottom:1px solid #dce8ed}td:first-child,th:first-child{text-align:left}th{background:#dce9ee}tr.focus{background:#dff3ec;font-weight:600}tr:hover{background:#fff1da}select{font:inherit;border:1px solid #719aa3;border-radius:7px;background:white;padding:6px;margin:5px}#menu{position:sticky;top:0;background:#f4f7f8;z-index:2;padding:6px 0}small{color:#456273}.good{color:#056951}.bad{color:#a23d1a}article{max-width:950px}summary{cursor:pointer;margin:14px 0}svg{width:100%;background:white;max-height:250px}svg text{font:15px system-ui;fill:#213942}</style><header>J01　/　JV05 — JV12　·　2021.10 — 2026.12<h1>分批调拨如何改变下一次调拨？</h1><b>JV08 主成本相对 JV01 上行版　固定日期 −7.43%　·　日期随份额变化 −42.35%</b><br>冻结历史模拟　·　保留正式 J01　·　独立前瞻 0</header>
<div id="menu"><select id="c"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="p"><option value="all">全期</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select><select id="k"><option value="0">J01 正式</option><option value="1">JV01 上行</option><option value="2">JV05 本金126</option><option value="3">JV06 下行10</option><option value="4">JV07 下行42</option><option value="5" selected>JV08 分步</option><option value="6">JV09 本金126分步</option><option value="7">JV10 下行10/126分步</option><option value="8">JV11 双仓下行分步</option><option value="9">JV12 下行10分步</option></select></div>
<h2>01　对照 JV01 上行版</h2>所选方案为绿色，JV01 为橙色。原执行下的相对财富从区间起点归零。第二张图是双核心中加密本金实际份额，第三张是加密预算倍率。<div id="chart"></div><div id="capital"></div><div id="budget"></div><section id="phase"></section>
<h2>02　完整三仓组合</h2>执行情景仅作用于本节。<select id="x"><option value="normal">原执行</option><option value="delay">晚一天</option><option value="half">部分成交</option><option value="stuck">旧仓受阻</option><option value="thin">薄成交</option><option value="cross5">穿价 5 基点</option><option value="compound">连续复利</option></select>
<section id="main"></section><section id="risk"></section>
<h2>03　正常执行的差额来源</h2>现金差额单位为 U，正值表示比 J01 多赚或少亏。下方列出所选方案在此阶段的调拨记录。J01 首列份额取锁定日，其他版本取实际调拨前。<section id="parts"></section><section id="attr"></section>
<h2>04　按所选阶段统计非重叠 Calmar 胜出次数</h2>每档至少 4 个完整窗，首尾两种切法单独核对。表中依次为胜过 J01、胜过 JV01 的次数及总窗数。<section id="wins"></section><h2>05　稳健性及原生窗口</h2>随成本切换。全期非重叠窗口从头计算。第一表相对 J01，第二表相对 JV01 上行，原生期 2026-07-29 至 12-10。<section id="rob"></section><section id="uprob"></section><section id="native"></section>
<h2>研究判断与边界</h2>"""
JS="""
const $=s=>document.getElementById(s), num=x=>x===''?'—':Number(x).toFixed(2),pc=x=>x===''?'—':(x*100).toFixed(2)+'%',ratio=(u,v)=>Number(v)?pc(u/v):'—';
function table(id,h,rows){$(id).innerHTML='<table><tr>'+h.split(' ').map(x=>'<th>'+x+'</th>').join('')+'</tr>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table>'}
function render(){
let [c,p,k,x]=['c','p','k','x'].map(n=>$(n).value),lab=D.labels, key=D.keys[Number(k)], where=r=>r.cost===c&&r.phase===p;
const l=p==='post'?982:0,h=p==='pre'?982:1300,base=D.keys[1];
function plot(id,curves,unit,title) {
 const ys=curves.flat(),lo=Math.min(unit-0.03,...ys),hi=Math.max(unit+0.03,...ys),Y=v=>34+147*(hi-v)/(hi-lo);
 let svg='<svg viewBox="0 0 980 225" role="img" aria-label="'+title+'"><text x="8" y="19">'+title+'</text>';
 for(let v of [hi,unit,lo])svg+='<path d="M90 '+Y(v)+'H950" stroke="#c2cdd2"/><text x="8" y="'+(Y(v)+4)+'">'+pc(v)+'</text>';
 curves.forEach((y,b)=>{svg+='<polyline fill="none" stroke="'+(b===0?'#08796f':'#c96c28')+'" stroke-width="'+(b===0?'2':'1.4')+'" stroke-dasharray="'+(b===0?'none':'5 3')+'" points="'+y.map((v,i)=>(90+i*860/(h-l))+','+Y(v)).join(' ')+'"/>'});
 if(p==='all')svg+='<path d="M739.6 12V190" stroke="#788f94" stroke-dasharray="5 5"/><text x="709" y="211">HYPE 入篮</text>';
 $(id).innerHTML=svg+'<text x="90" y="211">'+D.dates[l]+'</text><text x="860" y="211">'+D.dates[h]+'</text></svg>';
}
const slice=(name,j)=>D[name][c][j].slice(l,h+1),a=slice('traces',key),b=slice('traces',base);
plot('chart',[a.map((v,i)=>v/a[0]/b[i]*b[0]-1),a.map(()=>0)],0,'相对 JV01 终值变化');
for(let n of ['capital','budget'])plot(n,[slice(n,key),slice(n,base)],n==='capital'?.5:1,n==='capital'?'加密本金份额':'加密风险预算倍率');
table('phase','本金口径 期初加密 平均加密 期末加密 轮次 执行步数 加密倍率 V7额外倍率 加密倍率低于1期数',D.allocation.filter(r=>where(r)&&D.keys.includes(r.key)).map(r=>[lab[r.key],pc(r.opening),pc(r.average),pc(r.ending),r.rounds,r.steps,pc(r.budget),pc(r.v7),r.low]));
table('parts','组合 加密净差 V7净差 第三仓净差 上涨期差 下跌期差 平均加密名义 平均V7名义',D.effect.filter(r=>where(r)&&D.keys.includes(r.key)).map(r=>[lab[r.key],...['crypto','v7','third','in_up','in_down'].map(v=>num(r[v])),pc(r.crypto_gross),pc(r.v7_gross)]));
table('attr','锁定日 确认日 调拨日 步骤 调整前 允许目标 调整后',D.transfers.filter(r=>r.cost===c&&r.key===key&&r.day>=D.dates[l]&&r.day<D.dates[h]).map(r=>[r.signal,r.confirm,r.day,r.step,pc(r.prior),pc(r.goal),pc(r.actual)]));
table('wins','组合 126首 126尾 252首 252尾',D.keys.slice(1).map(j=>[lab[j],...D.w.filter(r=>where(r)&&r.key===j).map(r=>r.wins+'、'+r.upwins+' / '+r.count)]));
let q=D.rows.filter(r=>r.cost===c&&r.phase===p&&r.scenario===x);
table('main','组合 年化 终值倍数 对J01 对JV01 日历回撤 超5/10/15/20%次数 最长水下日 ≥20%日 Calmar 夏普 索提诺',q.map(r=>[lab[r.key],pc(r.cagr),num(1+Number(r.total)),pc(r.relative),pc(r.vs_up),pc(r.dd),[r.n5,r.n10,r.n15,r.n20].join(' / '),r.duration,r.days20,num(r.calmar),num(r.sharpe),num(r.sortino)]));
table('risk','组合 尾损 上涨捕获 平均敞口 年换手 预留 峰值压力 加密成交 加密手续费 资金费净额 现金差额',q.map(r=>[lab[r.key],pc(r.cvar95),pc(r.capture),pc(r.gross),num(r.turn),pc(r.reserve),pc(r.peak_pressure),pc(r.fill),num(r.fees),num(r.funding),num(r.cash_diff)]));
table('rob','方案 匹配后 延迟后 去前三 最大占比 前三占比 126胜出 252胜出 邻档 DSR',D.robust.filter(r=>r.cost===c).map(r=>[lab[r.key],pc(r.matched),pc(r.delay),Number(r.positive)<3?'—':pc(r.after3),pc(r.top1),pc(r.top3),r['126-head']+'/10',r['252-head']+'/5',r.near+'/2',pc(r.dsr)]));
table('uprob','方案 对JV01终值 匹配后 延迟后 去最佳 去前三 最大占比 前三占比 邻档',D.vsup.filter(r=>r.cost===c).map(r=>[lab[r.key],pc(r.rel),pc(r.matched),pc(r.delay),pc(r.after1),pc(r.after3),pc(r.top1),pc(r.top3),r.near+'/2']));
table('native','方案 原生累计 日历回撤 加密成交 V7成交 第三仓成交',D.native.filter(r=>r.cost===c).map(r=>[lab[r.key],pc(r.total),pc(r.dd),pc(r.crypto_fill),pc(r.v7_fill),pc(r.third_fill)]));
}
for(let k of ['c','p','k','x'])$(k).onchange=render;render();"""
if __name__=='__main__':render()
