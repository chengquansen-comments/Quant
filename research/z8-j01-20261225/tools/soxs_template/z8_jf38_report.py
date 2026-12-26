"""Standalone Chinese dashboard. Reads only frozen simulations and public price diagnostics."""
import sys
sys.setrecursionlimit(max(sys.getrecursionlimit(),5000))
from .z8_jf38_effects import *
from . import z8_jf33_eligible as resp,z8_jf34p_inputs_r2 as ext
from .z8_jf33_lift_r2 import lift
dest=cat(assessment)
tested=probe+[ext.focus]
labels=dict(zip(tested,["J01 正式","JV01 上行","JF33 净主动差","JF34 承接回补","JF35 抛压减仓","JF36 方向反转","JF37 联合","JF38 市场广度","JF34P 概率追加"]))
notes=[
'保留正式 J01。六个主方案和追加的 JF34P 均未通过。净主动买卖差包含一部分下跌后止跌信息，实际降低新增买入或削减持仓却损害了复合收益。上游规则、账户、JF01 前瞻和委托均未修改。',
'JF33 定义。主动买入量取永续合约成交中主动买入的基础币数量，主动卖出量为总量减去主动买入。过去 3 个 UTC 日的买入减卖出为净主动量，除以此前 42 个三日净量窗口的均方根得 q。三日对数变动同法标准化得 z。过去 21 日趋势截至这 3 日开始前。衡量的是已成交买卖压力与收盘变化的关联，无法直接识别挂单墙、交易主体或撤单。',
'净量口径要求上升后 q≥1 且 z≤0.5q，下降后 q≤−1 且 z≥0.5q。更直观的单侧量口径要求对应主动买入或卖出日均量达到此前 42 日的 1.25 倍，且 |z|≤0.5。四币均使用相同公式。单侧高买量和单侧高卖量往往同时发生，因此另测只看量、只看价格、要求净量同向、合约价和净量阈值。1、5 日窗口和 1.1 配 0.4、1.4 配 0.6 做扰动。',
'JF34 底部。21 日跌而最近 5 日涨，先按两次共同决策推迟当时净买入缺口的 50%、25%，然后或条件消失时解除。当天或前五次共同决策有承接、目前收盘不低于该承接日最近 6 根的低点，则少推迟 25 点。不额外开新方向，不能卖出旧仓。JF35 顶部。初次减允许目标 2.5%，连续再减 5 点，最多 7.5%。若无新信号且三日与最新一日上涨，或五次有效决策后，每次恢复 2.5 点。原目标归零则清除此层。',
'JF33 用净量信号替换上下两端。JF37 将 JF34 与 JF35 合并，承接也可解除一档额外限制，目标和买入缺口限制取较严者。JF36 增加近五次信号及净量反转确认，JF38 要求至少半数其他在篮币同向转弱或修复。减仓不提前释放预留。JF34 对照中固定分步不确认承接，JF35 独立不延缓买入，JF36 和 JF38 都与 JF37 同窗配对。',
'顶部信号在 69 个不同日期出现，5 期后平均 +2.26%、中位 +0.80%，约 94.20% 同时有主动卖出放量。固定这些事件后只保留正净买量，有 23 个日期，随后平均 +3.95%。限制到 J01 当时有正目标的 33 个日期，随后平均 +4.41%。因此把大量买入但滞涨直接当成出货有较高的机会成本。严格净量顶部有正目标的决策仅 3 个币日，证据不足。',
'底部承接组后 5 期均值 +1.76%，但按 10 期独立去重后均值 −0.93%，止跌确认 34.72%，58.06% 再破。固定起点后只看净卖出占优的 38 个日期，10 期均值 +1.66%、中位 −0.16%，35.53% 确认。严格净卖量定义下确认率仅 26.27%。信号、持仓许可与实际新增买入需要分开核对。',
'JF34 实际推迟新增的主成本决策有 101 天，承接信号相对固定分步只在 14 天实际提前释放，按当期同一缺口合计约 5,838 U 目标名义，不是新增成交额。相距不超过 5 个共同期合并为 8 轮。相对固定分步，主 / 压终值多 5.15 / 5.09 个基点，主成本现金多约 40 U。单独撤回 2023 年 9 月或 2024 年 4 月那轮，主成本只剩 2.18 或 1.98 个基点。相对直接执行 J01，仍少 3.37% / 2.98%。',
'JF35 下跌期间相对 J01 少亏约 936 U，上涨期间少赚约 3,858 U，净现金差 −2,922 U。JF38 相对 JF37 主成本终值改善 1.88%，但仍落后原版 4.73%。主成本超过 15% 回撤次数从 J01 的 11 次降至 JF35、JF37、JF38 的 10 次；超过 20% 的仍然为 3 次。JF34、36、37、38 最长水下期由 173 延至 251 天。',
'止跌定义为随后 10 个共同期内每个加密日收盘守住信号时最近 6 根低点，并且期末高于信号价。先前下跌样本中，价格和总量对照 AUC 0.649，加主动特征为 0.680，两阶段 Brier 误差相对下降 1.63% / 2.52%；再加入滞涨滞跌和广度，误差反而增加 0.94%。在价格对照中补入距低点、近期涨幅、效率与波动，加入主动特征后 AUC 0.672 升到 0.696，误差下降 2.02%。扩展训练分别剔除四币均为正，首次进入该下跌状态的 63 期块区间却跨零。',
'事后只看 J01 有净新增需求的 183 个测试日，增强后的 AUC 从 0.637 升到 0.689，Brier 误差下降 3.37%，63 期块区间为 +1.27% 到 +5.70%。这里是同一条历史的进一步筛选，不能当作独立验证。止跌概率低于训练期发生率的组，按同日等权确认率 19.78%，未来 10 期价格中位 −2.03%，均值却为 +2.20%。其余组确认率 47.62%，均值 +3.97%。概率判断没有刻画错失大涨的代价。',
'因此追加独立编号 JF34P。使用统一岭线性概率模型，前 504 期保持原规则，以后每 126 期更新，训练只用预测期已结束数据。预测低于当期训练发生率时，延后比例为 0.5 × (1−预测值/训练发生率)，上下界为 0 和 50%，每次最多移动 25 点。只处理已有净买入缺口。相对同结构纯价格版，主 / 压终值 +0.21% / +0.23%，但有 HYPE 段分别约 −0.14% / −0.14%。原生 94 期主成本累计 49.63%，略高于 J01 的 49.46%；长窗主 / 压终值相对 J01 为 −1.49% / −1.30%，相对 JV01 上行为 −3.94% / −2.27%。',
'全部主方案邻域相对 J01 均无通过。主成本从头切分时 JF33、34、35 的 126 和 252 期 Calmar 各赢 2/10 和 1/5。JF35 只出现两个正贡献历史区间。JF34、35、37 匹配实际平均加密名义后主成本分别落后 4.58%、4.74%、6.57%。全族 40 个配置八块 PBO 为 20%，并入可复核同窗历史 201 组后为 82.86%。扩展和滚动 504 期重选后的主 / 压终值相对 J01 分别为 −0.84% / −2.03% 和 −0.96% / −2.17%。追加 JF34P 后累计 207 组 PBO 为 84.29%。',
'保留可验证的假设。下一步如有独立新行情，应同时记录原策略需要增加的名义、下单后实际成交、止跌概率与未参与上涨的金额。优先检验预期净盈亏和尾部风险，停止围绕本次放量阈值微调。']
method=[
'统一使用 BTC、ETH、SOL、HYPE。2021-10-06 至 2026-12-10 共 1,300 个共同收益期。2025-09-05 收盘分前 982、后 318 期，分段重设峰值，库存延续。HYPE 入篮前不干预，数据预热不够时维持原目标。纽约共同日只用当时已完成的 UTC 20 时加密日线，休市不独立买卖。分钟行情只用于聚合与成交。分组观察按每币每类状态首日去重，跨段标签剔除，同日同组等权，不同组和跨度可能重叠。',
'固定执行规模 75,000 U，共同收盘仅用现金恢复本金。累计终值与年化按含成本的收益复合指数；实际净现金差另报。主压单边 10 / 30 基点，参与率 1% / 0.5%，含资金费和旧仓库存。J01 维持 345、351、195 与原仓条件；JV01 只替换本金层上行配额。V7 长窗为日级净损益，第三仓有开盘代理。另测 10 万起连续复利、94 期原生及执行扰动。日历最大回撤和非重叠共同收盘 Calmar 口径分列。',
'全部同一历史，未获独立前瞻。主检验按双成本较低 Calmar、z2-robustness@1.0.0 和原大增量门槛。相同平均敞口对照只作事后诊断。188 条主路径和 54 条追加路径，366 加 82 条审计重放，22 条原生，另做 34 次归因与匹配。首次固定组诊断因日期索引类型中止，追加模型首次组装在逐项校验时发现符号差异。两次均保留中止协议并按原定义修订；JF34P 已逐条复核预测一致性。']
def render():
    sources={q.name:verified(q)for q in (runpath,checks,nativepath,assessment,inp,detail,scan,resp.lift,resp.real,ext.inp,ext.runpath,ext.checks,ext.nativepath,ext.assessment)}
    for path in [checks,ext.checks]:assert all(r['local']['status']==gate.FAIL for r in read_json(path/'results.json')['results']['diagnostics'].values())
    def combine(n,q,m):
        return data(n,m)+[r for r in data(q,m)if r['key'] not in controls]
    rr=combine(assessment,ext.assessment,'summary');sel={(q['key'],q['phase'],q['cost'],q['scenario']):q for q in rr}
    traces={c:{}for c in cost}
    for src,ks in [(runpath,probe),(ext.runpath,[ext.focus])]:
        ix={(q['key'],q['cost']):i for i,q in enumerate(data(src,'metrics'))if q['scenario']=='normal'}
        with np.load(src/'paths.npz')as z:
            ds=z['dates'].tolist();v=z['nav']
            for c,k in product(cost,ks):traces[c][k]=np.round(v[ix[k,c]]/v[ix[j1,c]],8).tolist()
    mirror={**paired,**ext.paired}
    counterparts=[dict(key=k,cost=c,phase=ph,normal=sel[k,ph,c,'normal']['relative'],migrated=sel[mirror[k],ph,c,'normal']['vs_up'])for k,c,ph in product(mirror,cost,['all','pre','post'])]
    obj=dict(labels=labels,keys=tested,rows=[r for r in rr if r['key'] in tested],robust=combine(checks,ext.checks,'summary'),native=combine(nativepath,ext.nativepath,'native'),
        traces=traces,dates=ds,vsup=combine(checks,ext.checks,'vs_up'),w=combine(assessment,ext.assessment,'windows'),effect=combine(assessment,ext.assessment,'decomp'),
        paired=counterparts,counts=data(detail,'summary'),release=data(detail,'events'),signal=data(resp.lift,'fixed'),
        validation=[r for r in data(resp.real,'results')if r['omit']=='all'and r['model']=='flow'])
    md=['# JF33–38 · 主动买卖差与价格响应','',notes[0],'','主 / 压成本。相对终值与两条同窗基线比较。','','|阶段|方案|指数年化|日历最大回撤|相对 J01|相对 JV01 上行|主成本超过10% / 15% / 20%次数|','|---|---|---:|---:|---:|---:|---:|']
    for ph,title in [('all','全期'),('pre','无 HYPE'),('post','有 HYPE')]:
        for k in tested:
            v=[sel[k,ph,c,'normal']for c in cost]
            pair=lambda n:' / '.join(f'{float(t[n]):.2%}'for t in v)
            md+=['|'+title+'|'+labels[k]+'|'+'|'.join(pair(n)for n in ('cagr','dd','relative','vs_up'))+'|'+' / '.join(v[0][n]for n in ('n10','n15','n20'))+'|']
    md+=['','## 解释与证据','']+sum(([v,''] for v in notes[1:]+method),[])
    md+=['## 反证与风险','', '|主成本|匹配组合敞口|延迟一日|去前三|最大正贡献占比|前三占比|126首尾胜出|252首尾胜出|','|---|---:|---:|---:|---:|---:|---:|---:|']
    for q in obj['robust']:
        if q['cost']=='main':
            md+=['|'+labels[q['key']]+'|'+'|'.join(f'{float(q[t]):.2%}' if q[t] and (t!='after3'or int(q['positive'])>=3) else '证据不足' for t in ['matched','delay','after3','top1','top3'])+'|'+q['126-head']+'/10、'+q['126-tail']+'/10|'+q['252-head']+'/5、'+q['252-tail']+'/5|']
    md+=['','## 相对 JV01 上行的额外检验','','|方案|成本|同平均敞口|延迟一天|撤最大段|撤前三段|','|---|---|---:|---:|---:|---:|']
    for q in obj['vsup']:
        md+=['|'+labels[q['key']]+'|'+('主'if q['cost']=='main'else '压')+'|'+'|'.join(f'{float(q[n]):.2%}'if q[n]else '证据不足'for n in ['matched','delay','after1','after3'])+'|']
    md+=['','## 按原资本配额及上行资本配额分别测试','','|方案|成本|对 J01|移植后对 JV01 上行|','|---|---|---:|---:|']
    for row in counterparts:
        if row['phase']=='all':md.append(f"|{labels[row['key']]}|{row['cost']}|{float(row['normal']):+.2%}|{float(row['migrated']):+.2%}|")
    md+=['','## 版本和复核','']+['- '+k for k in [*allkeys,*attr,*ext.new,*ext.attr,*read_json(detail/'protocol.json')['variants'],*read_json(resp.lift/'protocol.json')['variants'],'Z8.JF33-eligibility@0.1.0']]
    md+=['','冻结环境运行 python -B -m tools.soxs_template.模块名。依次为 z8_jf33_inputs、z8_jf33_response、z8_jf33_lift_r2、z8_jf33_run、z8_jf33_native、z8_jf33_events、z8_jf33_audit、z8_jf38_effects、z8_jf33_eligible、z8_jf34p_inputs_r2、z8_jf34p_run、z8_jf34p_native、z8_jf34p_events、z8_jf34p_audit、z8_jf38_report。保留两份中止协议和上游市场缓存。离线复核请使用 verify_jf38.py。']
    doc=HEAD+'<article>'+''.join('<p>'+q+'</p>'for q in notes)+'<h2>口径与边界</h2>'+''.join('<p>'+q+'</p>'for q in method)+'</article><script>const D='+json.dumps(obj,ensure_ascii=False,separators=(',',':'))+';'+JS+'</script></html>'
    atomic_write(assessment/'report.md',('\n'.join(md)+'\n').encode())
    atomic_write(assessment/'state.json',canonical(dict(goal='主动买卖差与价格响应',decision='七组均未通过，保留J01',keep=j1,versions={**specs,**ext.specs},evidence=notes,limits=method,next=notes[-1],orders_enabled=False,forward=0)))
    atomic_write(dest/'JF38.html',doc.encode())
    atomic_write(dest/'JF38.binding.json',canonical(dict(sources=sources,html=digest(dest/'JF38.html'),report=digest(assessment/'report.md'),state=digest(assessment/'state.json'),renderer=digest(Path(__file__)))))
    print(dest/'JF38.html')
HEAD="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>JF33–38 · 主动买卖与价格响应</title>
<style>body{font:16px/1.65 system-ui;color:#183544;background:#f4f7f8;max-width:1190px;margin:auto;padding:3vw}header{background:#143b46;color:white;padding:24px;border-radius:14px}header b{color:#ffdc94}h1{font-size:clamp(22px,4vw,36px);margin:8px 0}h2{font-size:20px;margin:25px 0 9px}section{overflow:auto}table{width:100%;font-size:14px;font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap;border-collapse:collapse;background:white}td,th{padding:8px;border-bottom:1px solid #dce8ed}td:first-child,th:first-child{text-align:left}th{background:#dce9ee}tr.focus{background:#dff3ec;font-weight:600}tr:hover{background:#fff1da}select{font:inherit;border:1px solid #719aa3;border-radius:7px;background:white;padding:6px;margin:5px}#menu{position:sticky;top:0;background:#f4f7f8;z-index:2;padding:6px 0}small{color:#456273}.good{color:#056951}.bad{color:#a23d1a}article{max-width:950px}summary{cursor:pointer;margin:14px 0}svg{width:100%;background:white;max-height:250px}svg text{font:15px system-ui;fill:#213942}</style><header>J01　/　JF33 — JF38　·　2021.10 — 2026.12<h1>买量激增却涨不动，应该减仓吗？</h1><b>JF35 减少一次超过 15% 的回撤，主成本终值落后 J01 3.21%。</b><br>历史模拟　·　保留正式 J01　·　独立前瞻 0</header>
<div id="menu"><select id="c"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="p"><option value="all">全期</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select><select id="k"><option value="0">J01 正式</option><option value="1">JV01 上行</option><option value="2">JF33 净主动差</option><option value="3">JF34 承接回补</option><option value="4" selected>JF35 抛压减仓</option><option value="5">JF36 方向反转</option><option value="6">JF37 联合</option><option value="7">JF38 市场广度</option><option value="8">JF34P 概率追加</option></select></div>
<h2>01　所选方案相对 J01 的复合终值变化</h2>正常执行。下方对照同一方案在两条本金基线上的相对终值。<div id="chart"></div><section id="phase"></section>
<h2>02　完整三仓组合</h2>执行情景仅作用于本节。<select id="x"><option value="normal">原执行</option><option value="delay">晚一天</option><option value="half">部分成交</option><option value="stuck">旧仓受阻</option><option value="thin">薄成交</option><option value="cross5">穿价 5 基点</option><option value="compound">连续复利</option></select>
<section id="main"></section><section id="risk"></section>
<h2>03　正常执行的差额来源</h2>现金差额单位为 U，限额表为目标变化，非已成交金额，释放只对 JF34 与 JF37 测算，正值表示比 J01 多赚或少亏。逐仓归属含实际模拟库存延续。另列同一规则移植到 JV01 后相对其自身的变化。<section id="parts"></section><section id="attr"></section>
<h2>04　按所选阶段统计非重叠 Calmar 胜出次数</h2>每档至少 4 个完整窗，首尾两种切法单独核对。表中依次为胜过 J01、胜过 JV01 的次数及总窗数。<section id="wins"></section><h2>05　稳健性及原生窗口</h2>随成本切换。全期非重叠窗口从头计算。第一表相对 J01，第二表相对 JV01 上行，原生期 2026-07-29 至 12-10。<section id="rob"></section><section id="uprob"></section><section id="native"></section>
<h2>06　成交量与价格错位</h2>同币同类取首日且不重叠，同日按事件等权。可切换未来共同期与按固定事件筛出的子组。<select id="n"><option>5</option><option>10</option></select><select id="f"><option value="all">全部</option><option value="aligned">净量同向</option><option value="against">净量未同向</option><option value="both">双向放量</option><option value="single">非双向放量</option><option value="held">J01 主成本正目标</option></select><section id="signals"></section><h2>07　止跌识别与实际回补</h2>强价格对照加入主动买卖特征，四币共享训练。概率表按阶段切换，撤回按成本、全历史展示。<section id="valid"></section><section id="omit"></section><h2>解释和证据</h2>"""
JS="""
const $=s=>document.getElementById(s), num=x=>x==null||x===''?'—':Number(x).toFixed(2),pc=x=>x==null||x===''?'—':(x*100).toFixed(2)+'%',ratio=(u,v)=>Number(v)?pc(u/v):'—';
function table(id,h,rows){$(id).innerHTML='<table><tr>'+h.split(' ').map(x=>'<th>'+x+'</th>').join('')+'</tr>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table>'}
function render(){
let [c,p,k,x]=['c','p','k','x'].map(n=>$(n).value),lab=D.labels, key=D.keys[Number(k)], where=r=>r.cost===c&&r.phase===p;
const l=p==='post'?982:0,h=p==='pre'?982:1300,base=D.keys[0];
function plot(id,curves,unit,title) {
 const ys=curves.flat(),lo=Math.min(unit-0.03,...ys),hi=Math.max(unit+0.03,...ys),Y=v=>34+147*(hi-v)/(hi-lo);
 let svg='<svg viewBox="0 0 980 225" role="img" aria-label="'+title+'"><text x="8" y="19">'+title+'</text>';
 for(let v of [hi,unit,lo])svg+='<path d="M90 '+Y(v)+'H950" stroke="#c2cdd2"/><text x="8" y="'+(Y(v)+4)+'">'+pc(v)+'</text>';
 curves.forEach((y,b)=>{svg+='<polyline fill="none" stroke="'+(b===0?'#08796f':'#c96c28')+'" stroke-width="'+(b===0?'2':'1.4')+'" stroke-dasharray="'+(b===0?'none':'5 3')+'" points="'+y.map((v,i)=>(90+i*860/(h-l))+','+Y(v)).join(' ')+'"/>'});
 if(p==='all')svg+='<path d="M739.6 12V190" stroke="#788f94" stroke-dasharray="5 5"/><text x="709" y="211">HYPE 入篮</text>';
 $(id).innerHTML=svg+'<text x="90" y="211">'+D.dates[l]+'</text><text x="860" y="211">'+D.dates[h]+'</text></svg>';
}
const slice=(name,j)=>D[name][c][j].slice(l,h+1),a=slice('traces',key),b=slice('traces',base);
plot('chart',[a.map((v,i)=>v/a[0]/b[i]*b[0]-1),a.map(()=>0)],0,'相对 J01 终值变化');
table('phase','策略 对J01 移植后对JV01',D.paired.filter(where).map(r=>[lab[r.key],pc(r.normal),pc(r.migrated)]));
table('parts','组合 加密净差 V7净差 第三仓净差 上涨期差 下跌期差 平均加密名义 平均V7名义',D.effect.filter(r=>where(r)&&D.keys.includes(r.key)).map(r=>[lab[r.key],...['crypto','v7','third','in_up','in_down'].map(v=>num(r[v])),pc(r.crypto_gross),pc(r.v7_gross)]));
table('attr','组合 额外减存量日 缩减额 推迟净新增日 推迟额 确认释放日 释放名义',D.counts.filter(where).map(r=>[lab[r.key],r.reduce_days,num(r.reduce),r.defer_days,num(r.defer),r.release_days,num(r.release)]));
table('wins','组合 126首 126尾 252首 252尾',D.keys.slice(1).map(j=>[lab[j],...D.w.filter(r=>where(r)&&r.key===j).map(r=>r.wins+'、'+r.upwins+' / '+r.count)]));
let q=D.rows.filter(r=>r.cost===c&&r.phase===p&&r.scenario===x);
table('main','组合 年化 终值倍数 对J01 对JV01 日历回撤 超5/10/15/20%次数 最长水下日 ≥20%日 Calmar 夏普 索提诺',q.map(r=>[lab[r.key],pc(r.cagr),num(1+Number(r.total)),pc(r.relative),pc(r.vs_up),pc(r.dd),[r.n5,r.n10,r.n15,r.n20].join(' / '),r.duration,r.days20,num(r.calmar),num(r.sharpe),num(r.sortino)]));
table('risk','组合 尾损 上涨捕获 平均敞口 年换手 预留 峰值压力 加密成交 加密手续费 资金费净额 现金差额',q.map(r=>[lab[r.key],pc(r.cvar95),pc(r.capture),pc(r.gross),num(r.turn),pc(r.reserve),pc(r.peak_pressure),pc(r.fill),num(r.fees),num(r.funding),num(r.cash_diff)]));
table('rob','方案 匹配后 延迟后 去前三 最大占比 前三占比 126胜出 252胜出 邻档 DSR',D.robust.filter(r=>r.cost===c).map(r=>[lab[r.key],pc(r.matched),pc(r.delay),Number(r.positive)<3?'—':pc(r.after3),pc(r.top1),pc(r.top3),r['126-head']+'/10',r['252-head']+'/5',r.near+(r.key.includes('34P')?'/2':'/4'),pc(r.dsr)]));
table('uprob','方案 对JV01终值 匹配后 延迟后 去最佳 去前三 最大占比 前三占比 邻档',D.vsup.filter(r=>r.cost===c).map(r=>[lab[r.key],pc(r.rel),pc(r.matched),pc(r.delay),pc(r.after1),pc(r.after3),pc(r.top1),pc(r.top3),r.near+(r.key.includes('34P')?'/2':'/4')]));
let title={top:'买量高且走平',bottom:'卖量高且走平',net_top:'净买量大、响应弱',net_bottom:'净卖量大、响应弱'};
table('signals','信号 事件 日期 均值 中位 上涨率 破低比例 止跌比例 双向放量',D.signal.filter(r=>r.phase===p&&r.h===$('n').value&&r.filter===$('f').value).map(r=>[title[r.signal],r.count,r.days,pc(r.mean),pc(r.median),pc(r.positive),pc(r.broken),pc(r.stop),pc(r.joint)]));
table('valid','样本 训练 日期 价格AUC 主动量AUC 概率误差改善',D.validation.filter(r=>r.phase===p&&(['all','first','J01-'+c,'JV01-'+c].includes(r.test))).map(r=>[({all:'下跌背景',first:'状态首日'})[r.test]||r.test.split('-')[0]+' 有需求',r.train==='0'?'扩展':'滚动504',r.days,num(r.a0),num(r.a1),pc(r.improve)]));
table('omit','承接首日 末日 完整对固定分步基点 撤回后基点 该次影响基点',D.release.filter(r=>r.cost===c).map(r=>[r.start,r.end,num(10000*r.base),num(10000*r.removed),num(10000*r.impact)]));
table('native','方案 原生累计 日历回撤 加密成交 V7成交 第三仓成交',D.native.filter(r=>r.cost===c).map(r=>[lab[r.key],pc(r.total),pc(r.dd),pc(r.crypto_fill),pc(r.v7_fill),pc(r.third_fill)]));
}
for(let k of ['c','p','k','x','n','f'])$(k).onchange=render;render();"""
if __name__=='__main__':render()
