"""Directional volatility diagnostics, read-only."""
from .z8_jv_events import *
from .z8_jv_clock import diag
from .z8_jv_transfer_r2 import omitpath,previous
dest=cat(assessment)
labels=dict(zip(probe,['J01 标准','JV01 本金·下行','JV01 本金·上行','JV02 三币·下行','JV02 三币·上行','JV03 投票·下行','JV03 投票·上行','JV04 联合·下行','JV04 联合·上行']))
notes=[
'维持正式 J01。本轮主检验是 252 日双核心资本分配。只改该层，上行版主 / 压终值增加 2.55% / 1.00%，下行版减少 26.02% / 24.75%。两种上行改法均未降低主成本最大回撤。没有新独立前瞻，没有改动登记、报价或委托。',
'三者开账均为加密 35%、V7 65%。主成本期间平均加密本金份额依次为原版 47.99%、倒下行 52.19%、倒上行 46.99%。末期分别为 60.37%、42.34%、59.04%。上下限只约束调拨目标，持有期允许漂移。实际名义敞口还取决于目标、预算、现金预留与成交。',
'下行口径的损失集中在低频调拨。主成本原版和上行版信号日相同，下行版将 2024 年 1 月改为 11 月，2026 年 7 月改为 5 月。压力成本下 2026 年 5 月与 7 月均触发。把原目标放到下行信号日期，主 / 压终值落后 19.47% / 15.82%。固定原信号日期只换下行目标，落后 7.73% / 6.55%。两组是事后反事实，不能相加。',
'本金下行版主成本加密多赚 6,676 U，V7 少赚 41,463 U，第三仓多赚 7,388 U。J01 上涨期捕获率为 94.89%。平均组合敞口由 77.36% 降至 74.81%，匹配后仍落后 8.07%。超过 15% 的回撤由 11 次降为 9 次，峰值压力由 88.65% 降至 84.61%。这项比较只替换配额尺度，不否定原有下行预算保护。',
'本金上行版的 5 次调拨中，2025 年 9 月目标同为 35%。2026 年 1 月 5 日至下次调拨前的信号改回原版并重放，终值增量缩为主 +0.72%、压 −0.72%。按 13 个固定历史区间撤销是另一种分组，不能混用。上行本金版 126 期双成本首尾均为 5/10，252 期均为 3/5。原生 94 期主成本累计 48.97%，低于 J01 的 49.46%。',
'三币层只有有 HYPE 段生效，重建了每月系数、HYPE 初始上限、优先减弱币、314 和 355。入篮首月及后续总共 16 期，HYPE 系数均值原版 28.12%、倒下行 29.32%、倒上行 27.87%。是系数，不代表实际仓位。两版在入篮前均逐日与基线相同。上行三币层全期主成本终值仅高 0.45%，10 万起连续复利反而低 0.21%。',
'351 的投票按较低风险者得票，替换的是投票尺度。单独换成上行后主 / 压终值增加 0.49% / 1.19%。三层同向上行 JV04 在有 HYPE 段相对 +4.12% / +4.27%，无 HYPE 段 −0.32% / −1.47%。主成本超过 20% 回撤从 3 次降到 2 次，但压力指标超过 85% 从 2 天增到 3 天。峰值压力是既定冲击下的风险估计，不是强平概率。',
'八个方案均未通过。上行本金版两个邻档通过，在相同平均组合敞口下仍高 2.68% / 1.14%。但前三段占正贡献 84.96% / 88.64%，撤回后 −0.76% / −1.97%。上行联合版去前三为 −0.52% / −1.85%。本轮 25 个配置八块 PBO 为 62.86%，累计可复核的 79 个配置为 77.14%。扩展及滚动 504 期重选后，拼接的主 / 压终值分别落后 0.50% / 1.68% 及 1.37% / 2.60%。',
'后续保留上行波动率作研究观察。优先用新的独立调拨与行情阶段复核，多次入篮前历史不能为三币 HYPE 系数提供验证。不据此调整 25 点门槛。']
method=[
'波动率定义。正式版用样本标准差。倒下行按 sqrt(Σmin(r,0)²/N)，倒上行按 sqrt(Σmax(r,0)²/N)，其他方向收益记零，分母用完整窗口。下限 0.000001。双核心目标为 V7 的风险尺度除以两侧尺度之和。90%、75% 邻档在方差层保留 10%、25% 标准方差，单侧二阶矩先乘二归一。无新增交易触发阈值。',
'JV01 用两个子策略截至纽约共同收盘的 252 个简单净收益，开账用前一收盘预热。目标限于 35% 至 65%，每个奇数月首个共同收盘偏离严格超过 25 点时锁定下一共同收盘归位。JV02 仅改 UTC 月首 20:00 的 60 日对数收益系数，单币 25% 至 38%，HYPE 初分最多三分之一。JV03 仅改 63、126、252 期投票。JV04 同向联合。保留原 21 日下行风险预算、趋势和报价规则。',
'复用冻结日级子仓收益、单腿信号及预授权路径。按新份额重算组合层权重、风险约束、V7 日净收益和第三仓可用空间。在已保护总量内测试币种分配，保持原 15 日优先减仓和 314、355，再按实际模拟库存、345 和分档上限成交。币种变化不会回写上游标准子仓净值与风险输入，联合方案是固定上游的组合对照。费用按原 J01 成交和资金费入账，调拨参考费不重复计入。长窗 V7 为日收益代理，第三仓有开盘代理。分钟仅模拟成交。',
'2021-10-06 至 2026-12-10 共 1300 个共同收益期，2025-09-05 收盘分 982 与 318 期。有无 HYPE 同时包含市场差异。固定执行 75,000 U，每个共同收盘仅现金归位，库存连续，按净收益复合指数年化。主压单边 10/30 基点，参与率 1%/0.5%。最大回撤为日历日口径，Calmar 按共同收盘。分段只重置峰值，不重启账户。10 万起连续复利与原生窗另列。',
'按双成本较低 Calmar 检验，遵循 z2-robustness@1.0.0 和原大增量门槛。158 条主体路径、420 条审计、18 条原生、4 条时点分离与 10 条调拨撤回。另含 5 种第三仓替换。逐段撤销与滚动选择在独立并行的已知目标间切换，实际模拟库存连续。79 组仅覆盖可复核同窗历史，未覆盖全部历史探索，DSR 是绝对表现诊断。审计脚本初次在冻结前误引旧策略字典，已改正。撤回表首版份额列误指下行邻档，修订版按策略编号重新取值并逐日核对两次净值完全相同。']
def render():
    sources={q.name:verified(q)for q in (runpath,checks,nativepath,assessment,inp,diag,previous,omitpath)}
    assert all(v['local']['status']==gate.FAIL for v in read_json(checks/'results.json')['results']['diagnostics'].values())
    rr=data(assessment,'summary');sel={(q['key'],q['phase'],q['cost'],q['scenario']):q for q in rr}
    z=dict(np.load(runpath/'paths.npz'));ix={(q['key'],q['cost']):i for i,q in enumerate(data(runpath,'metrics'))if q['scenario']=='normal'}
    traces={c:{k:np.round(z['nav'][ix[k,c]]/z['nav'][ix[j1,c]],9).tolist() for k in probe}for c in cost}
    obj=dict(labels=labels,keys=probe,rows=[r for r in rr if r['key']in probe],robust=data(checks,'summary'),native=data(nativepath,'native'),traces=traces,dates=z['dates'].tolist(),
       allocation=data(inp,'allocation'),transfers=data(inp,'transfers'),omit=data(omitpath,'interval'),w=data(assessment,'windows'),effect=data(assessment,'decomp'))
    md=['# JV01–04 · 双核心与三币倒波动率对照','',notes[0],'','主 / 压成本。相对终值均与同窗 J01 比。','','|阶段|方案|指数年化|日历最大回撤|相对终值|主成本超过10% / 15% / 20%次数|','|---|---|---:|---:|---:|---:|']
    for ph,title in [('all','全期'),('pre','无 HYPE'),('post','有 HYPE')]:
        for k in probe:
            v=[sel[k,ph,c,'normal']for c in cost]
            pair=lambda n:' / '.join(f'{float(t[n]):.2%}'for t in v)
            md+=['|'+title+'|'+labels[k]+'|'+'|'.join(pair(n)for n in ('cagr','dd','relative'))+'|'+' / '.join(v[0][n]for n in ('n10','n15','n20'))+'|']
    md+=['','## 解释与证据','']+sum(([v,''] for v in notes[1:]+method),[])
    md+=['## 反证与风险','', '|主成本|匹配组合敞口|延迟一日|去前三|最大正贡献占比|前三占比|126首尾胜出|252首尾胜出|','|---|---:|---:|---:|---:|---:|---:|---:|']
    for q in obj['robust']:
        if q['cost']=='main':
            md+=['|'+labels[q['key']]+'|'+'|'.join(f'{float(q[t]):.2%}' if q[t] else '不足三段' for t in ['matched','delay','after3','top1','top3'])+'|'+q['126-head']+'/10、'+q['126-tail']+'/10|'+q['252-head']+'/5、'+q['252-tail']+'/5|']
    for n,rows0,columns in [('主成本本金层',obj['allocation'],'side phase opening average ending mean_target votes'),('主成本调拨',obj['transfers'],'side signal day prior target'),('上行逐次撤回',obj['omit'],'cost first until share base after')]:
        head=columns.split()
        trans=dict(side='口径',phase='阶段',opening='起始',average='平均',ending='末期',mean_target='平均目标',votes='加密获票占比',signal='锁定',day='执行',prior='信号日原份额',target='归位目标',cost='成本',first='起点',until='终点',share='上行份额',base='基线份额',after='撤回后相对终值')
        md+=['','## '+n,'','|'+'|'.join(trans[h]for h in head)+'|','|'+'---|'*len(head)]
        for row in rows0:
            if 'mix' in row and (row['cost']!='main' or row['mix']not in ['0','100']):continue
            md+=['|'+'|'.join(row[h]if h in ('side','phase','signal','day','first','until','cost')else f"{float(row[h]):.2%}"for h in head)+'|']
    md+=['','## 版本与复核','']+['- '+k for k in [*allkeys,*read_json(diag/'protocol.json')['variants'],*read_json(omitpath/'protocol.json')['variants']]]
    md+=['','冻结工作区依次以 python -B -m tools.soxs_template.模块运行 z8_jv_inputs、z8_jv_run、z8_jv_native、z8_jv_events、z8_jv_audit、z8_jv_clock、z8_jv_transfer、z8_jv_transfer_r2、z8_jv_report。独立复核见 verify_jv.py。']
    doc=HEAD+'<article>'+''.join('<p>'+q+'</p>'for q in notes)+'<h2>口径与边界</h2>'+''.join('<p>'+q+'</p>'for q in method)+'</article><script>const D='+json.dumps(obj,ensure_ascii=False,separators=(',',':'))+';'+JS+'</script></html>'
    atomic_write(assessment/'report.md',('\n'.join(md)+'\n').encode())
    atomic_write(assessment/'state.json',canonical(dict(goal='检验双核心资本、三币与增强的单边波动率信息',decision='八组均未通过，保留J01',keep=j1,versions=specs,evidence=notes,limits=method,next=notes[-1],orders_enabled=False,forward=0)))
    atomic_write(dest/'JV04.html',doc.encode())
    atomic_write(dest/'JV04.binding.json',canonical(dict(sources=sources,html=digest(dest/'JV04.html'),report=digest(assessment/'report.md'),state=digest(assessment/'state.json'),renderer=digest(Path(__file__)))))
    print(dest/'JV04.html')
HEAD="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>JV01–04 · 倒波动率</title>
<style>body{font:16px/1.65 system-ui;color:#183544;background:#f4f7f8;max-width:1190px;margin:auto;padding:3vw}header{background:#143b46;color:white;padding:24px;border-radius:14px}header b{color:#ffdc94}h1{font-size:clamp(22px,4vw,36px);margin:8px 0}h2{font-size:20px;margin:25px 0 9px}section{overflow:auto}table{width:100%;font-size:14px;font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap;border-collapse:collapse;background:white}td,th{padding:8px;border-bottom:1px solid #dce8ed}td:first-child,th:first-child{text-align:left}th{background:#dce9ee}tr.focus{background:#dff3ec;font-weight:600}tr:hover{background:#fff1da}select{font:inherit;border:1px solid #719aa3;border-radius:7px;background:white;padding:6px;margin:5px}#menu{position:sticky;top:0;background:#f4f7f8;z-index:2;padding:6px 0}small{color:#456273}.good{color:#056951}.bad{color:#a23d1a}article{max-width:950px}summary{cursor:pointer;margin:14px 0}svg{width:100%;background:white;max-height:250px}svg text{font:15px system-ui;fill:#213942}</style><header>J01　/　JV01 — JV04　·　2021.10 — 2026.12<h1>用哪一侧的波动率分配本金？</h1><b>主成本相对终值　倒下行 −26.02%　·　倒上行 +2.55%</b><br>历史模拟　·　保留正式 J01　·　独立前瞻 0</header>
<div id="menu"><select id="c"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="p"><option value="all">全期</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select><select id="k"><option value="0">J01 标准</option><option value="1">JV01 本金·下行</option><option value="2" selected>JV01 本金·上行</option><option value="3">JV02 三币·下行</option><option value="4">JV02 三币·上行</option><option value="5">JV03 投票·下行</option><option value="6">JV03 投票·上行</option><option value="7">JV04 联合·下行</option><option value="8">JV04 联合·上行</option></select></div>
<h2>01　所选方案相对 J01 的复合终值变化</h2>正常执行。起点归零，正值代表领先。<div id="chart"></div><section id="phase"></section>
<h2>02　完整三仓组合</h2>执行情景仅作用于本节。<select id="x"><option value="normal">原执行</option><option value="delay">晚一天</option><option value="half">部分成交</option><option value="stuck">旧仓受阻</option><option value="thin">薄成交</option><option value="cross5">穿价 5 基点</option><option value="compound">连续复利</option></select>
<section id="main"></section><section id="risk"></section>
<h2>03　正常执行的差额来源</h2>现金差额单位为 U，正值表示比 J01 多赚或少亏。下表列全期本金上行版按调拨区间逐一撤回的结果。<section id="parts"></section><section id="attr"></section>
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
table('phase','本金口径 期初加密 平均加密 期末加密 平均目标 低波票占比',D.allocation.filter(r=>where(r)&&['0','100'].includes(r.mix)).map(r=>[({std:'原版',down:'倒下行',up:'倒上行'})[r.side],...['opening','average','ending','mean_target','votes'].map(v=>pc(r[v]))]));
table('parts','组合 加密净差 V7净差 第三仓净差 上涨期差 下跌期差 平均加密名义 平均V7名义',D.effect.filter(r=>where(r)&&D.keys.includes(r.key)).map(r=>[lab[r.key],...['crypto','v7','third','in_up','in_down'].map(v=>num(r[v])),pc(r.crypto_gross),pc(r.v7_gross)]));
table('attr','调拨日 下次调拨或期末 原版加密 上行加密 区间相对收益 撤回后全期相对终值',D.omit.filter(r=>r.cost===c).map(r=>[r.first,r.until,pc(r.base),pc(r.share),pc(r.period),pc(r.after)]));
table('wins','组合 126首 126尾 252首 252尾',D.keys.slice(1).map(j=>[lab[j],...D.w.filter(r=>where(r)&&r.key===j).map(r=>r.wins+'/'+r.count+' '+r.status)]));
let q=D.rows.filter(r=>r.cost===c&&r.phase===p&&r.scenario===x);
table('main','组合 年化 终值倍数 相对终值 日历回撤 超5/10/15/20%次数 最长水下日 ≥20%日 Calmar 夏普 索提诺',q.map(r=>[lab[r.key],pc(r.cagr),num(1+Number(r.total)),pc(r.relative),pc(r.dd),[r.n5,r.n10,r.n15,r.n20].join(' / '),r.duration,r.days20,num(r.calmar),num(r.sharpe),num(r.sortino)]));
table('risk','组合 尾损 上涨捕获 平均敞口 年换手 预留 峰值压力 加密成交 加密手续费 资金费净额 现金差额',q.map(r=>[lab[r.key],pc(r.cvar95),pc(r.capture),pc(r.gross),num(r.turn),pc(r.reserve),pc(r.peak_pressure),pc(r.fill),num(r.fees),num(r.funding),num(r.cash_diff)]));
table('rob','方案 匹配后 延迟后 去前三 最大占比 前三占比 126胜出 252胜出 邻档 DSR',D.robust.filter(r=>r.cost===c).map(r=>[lab[r.key],pc(r.matched),pc(r.delay),pc(r.after3),pc(r.top1),pc(r.top3),r['126-head']+'/10',r['252-head']+'/5',r.near+'/2',pc(r.dsr)]));
table('native','方案 原生累计 日历回撤 加密成交 V7成交 第三仓成交',D.native.filter(r=>r.cost===c).map(r=>[lab[r.key],pc(r.total),pc(r.dd),pc(r.crypto_fill),pc(r.v7_fill),pc(r.third_fill)]));
}
for(let k of ['c','p','k','x'])$(k).onchange=render;render();"""
if __name__=='__main__':render()
