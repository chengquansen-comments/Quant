"""J38–J47 local historical report. No account access."""
from .z8_j45_events import *
from .z8_j47_visible import visiblepath,memory
dest=cat(assessment)
labels=dict(zip(probe,['J01','A 日周防守','B 月线保护','C 增强转配','D 联合']))
notes=[
'保留 J01。日周同弱减仓拖累长期复利。月线强势时豁免一部分减仓能收回损失，但整体仍落后。单独转配的微小收益不能通过风险、时间和参数检验。独立前瞻为零，未改策略、检阅、JF01 或委托。',
'五行随周期观察。J38 对加密 BTC、ETH、SOL（入篮后加 HYPE）等权对数收益指数和半导体 SOXX、SMH 几何均价，分别看最近 5 根已完成日、周、月线。严格创新低为金，创新高为火，其余上涨为木，未涨但在前 5 根对数均值及以上为土，余为水。周月木火为强，金水为弱。强弱是价格描述，V7 可同时包含反向和正向工具。',
'J39–J41 在每个周期自己的收盘上统计长度和转移。日线金后加密 423 次中 211 次转木，195 次仍为金。半导体 277 次中 142 次转木，125 次仍为金。两者转水都是零，原因在标签本身，创新低后小涨便被记作木。不能据此否定低位蓄势。入篮后 125 种日周月组合中只有 11 / 10 种分别有至少 5 个分离区间。避免逐格择优。',
'J42–J43 将账户目标归零、收缩、剩余增强、扩张、其余依次记作水金火木土。和前收库存比较包含价格漂移，主成本两个市场的土均仅 1 天，零目标也可能持有未退出库存。加密日金、周月双弱的 21 次五期观察里，6 正、1 负、14 零。平均贡献 +0.76%，中位零。条件首日同格同跨度去重，跨组可能重叠。不能把价格下跌直接等同于账户需要再次减仓。',
'J44A 日周同为金水且原目标非零，先减原目标的 5%，连续确认再减 10%，合计最多 15%，解除后每次恢复原目标 5 个百分点，原目标归零即清除限制。B 在月线木火时豁免新限制。C 要求日线由非木火转为木火、周月至少一强且没有弱、该仓有目标。仅一侧符合时，在 351 原有可用增强请求内从另一侧转移倍率 2.5 个百分点，持续满足时最多 5 点，受对侧可用量限制。D 合并 B 与 C。邻档统一改为 4 或 6 根，主验 D。',
'主成本 A 触及 340 个决策日。按 J01 涨跌期归因，下跌期合计少亏 7,585 U，上涨期少赚 12,444 U。B 缩到 170 日，分别为 1,845 和 4,643 U。日历回撤超过 15% 的 J01 峰谷与修复区间内，A 累计相对对数收益分别为 +3.34、−6.69 个百分点。保护很容易延续到反弹。',
'C 主成本有 393 天提出转配，108 天同时出现相对 J01 增强倍率不同。主 / 压终值相对增加 1.29% / 1.01%，平均敞口匹配后仅 +0.28% / −0.04%，匹配后 Calmar 均落后。撤销前三段后 −0.44% / −0.70%。主成本超过 20% 的回撤由 3 次变 2 次，最大回撤却从 22.31% 增至 22.44%。完整连续复利主成本相对终值 +0.97%，原生窗口总收益 48.89%，低于 J01 的 49.46%。',
'J45 按 13 个时间块逐个撤销及撤销前三、逐年撤销、延迟一决策日、平均敞口、第三仓篮子替换、薄成交、穿价、受阻和复利核对。C 主成本从头切分的非重叠 126 / 252 期 Calmar 胜出 3/10、4/5，尾对齐为 5/10、2/5。两邻档通过 0/2。局部 13 组 PBO 六块 15%、八块 30%，合并可复核的 34 组后 55%、44.29%。高 DSR 反映绝对表现，不能证明相对增益。历史试验全集不完整。扩展 / 滚动 504 期每 126 期重选，主成本分别落后 0.23% / 0.70%。四组均未通过。',
'J46 另做事后观察。以首次收破前 n 根最低收盘为金，冻结原支撑与阻力。仍在支撑下，刷新事件低点为金，否则为水。收复为木，留在区间为土，超过阻力优先为火。允许跳转和反复。每轮跟踪 2n 根，不重叠。只统计前 n 根内首次收复以及其后 n 根再破。5 日档加密 117 轮中 75 次收复，51 次再次失守，前段 35/54，后段 15/20，另有跨界事件。半导体为 26/47。加密 4 日和 6 日档再破分别为 51/78 和 37/62。月级完整事件只有 4 与 3 个。',
'J47 对齐日线。首次收复 75 次中有 60 次正好是共同决策可见的最新加密日线，41 次有目标，23 次目标超过库存，只有 3 次从零新建。次日独立匹配，守住原支撑 40 次、失守 21 次，之后 5 个共同期加密净贡献均值为 +2.91% 和 +0.82%，中位 +0.22% 和 0%。后段分别只有 11 和 5 次。两次匹配样本不同，不能相减当作延迟交易收益。',
'再按目标超过库存事后细分，守住组 17 次中 13 次贡献为正，失守组 7 次中 4 次为正。均值 +4.25% / +0.80%，中位 +0.66% / +0.58%。平均差距大于中位差距，可能由少量大涨驱动。计量涵盖已有仓位且包含后续 J01 操作，不能归功于新增额度。下一步应锁定同一批新增请求，检验等额、等时钟下分步恢复的边际盈亏与错过反弹。']
method=[
'2021-10-06 至 2026-12-10 共 1300 个共同收益期，按 2025-09-05 收盘分 982 / 318 期。跨段不中断库存，分段回撤重设峰值。有无 HYPE 同时包含行情差异。HYPE 从入篮后的收益开始计入。加密每日 UTC 20 时、周日及自然月末，半导体取纽约实际收盘、周月最后交易日。按冻结的历史 J01 时钟，只取当时完整日线，提前收盘时沿用当时可见信号。历史回放不追溯套用新检阅时钟。',
'J01 复用 345、V7、195 与 351。主压力成本单边 10 / 30 基点，含资金费。固定执行规模 75,000 USDT，每个共同收盘仅通过现金归位本金，库存连续。年化与相对终值按净收益复合指数，非实际资金可扩张收益。最大回撤按日历日，Calmar、尾损和窗口按共同收盘。上涨捕获以 J01 正收益期为分母。压力指标并非强平概率。分钟仅模拟成交，长窗 V7 为日净损益，第三仓有开盘代理。10 万起连续复利、94 期原生合约为执行敏感性核对，沿用主账本参考信号。',
'先冻结 J38–43 观察，再冻结 J44 和 J45 验证。86 条组合路径、218 条重放和 10 条原生路径。按双成本较低 Calmar 评分，年化增加至少 20 个百分点且回撤不升，或回撤下降至少 5 个百分点且年化不降，同时通过 z2-robustness@1.0.0。J46–47 在看到前述结果后独立编号，仅观察。支撑守住与否均按收盘，价格指数收益与组合净贡献分列。']
def render():
    sources={q.name:verified(q)for q in (cycle_dir,runpath,checks,nativepath,assessment,memory,visiblepath)}
    assert all(v['local']['status']==gate.FAIL for v in read_json(checks/'results.json')['results']['diagnostics'].values())
    rr=data(assessment,'summary');sel={(q['key'],q['phase'],q['cost'],q['scenario']):q for q in rr}
    obj=dict(labels=labels,keys=probe,rows=[r for r in rr if r['key']in probe],robust=data(checks,'summary'),native=data(nativepath,'native'),memory=data(memory,'summary'),vis=data(visiblepath,'summary'),episodes=[r for r in data(memory,'episodes')if r['n']=='5'],trans=data(cycle_dir,'transitions'))
    md=['# J38–J47 · 五行、周期与 J01 风险预算','',notes[0],'','主 / 压成本。相对终值均与同窗 J01 比。','','|阶段|方案|指数年化|日历最大回撤|相对终值|主成本超过10% / 15% / 20%次数|','|---|---|---:|---:|---:|---:|']
    for ph,title in [('all','全期'),('pre','无 HYPE'),('post','有 HYPE')]:
        for k in probe:
            v=[sel[k,ph,c,'normal']for c in cost]
            pair=lambda n:' / '.join(f'{float(t[n]):.2%}'for t in v)
            md+=['|'+title+'|'+labels[k]+'|'+'|'.join(pair(n)for n in ('cagr','dd','relative'))+'|'+' / '.join(v[0][n]for n in ('n10','n15','n20'))+'|']
    md+=['','## 解释与证据','']+sum(([v,''] for v in notes[1:]+method),[])
    md+=['## 版本与复核','']+['- '+k for k in [*allkeys,*read_json(cycle_dir/'protocol.json')['variants'],*read_json(memory/'protocol.json')['variants'],*read_json(visiblepath/'protocol.json')['variants']]]
    md+=['','J45 为上述 J44 同版本审计。按顺序在保有冻结上游数据的 Quant 工作区用 python -B -m tools.soxs_template.模块名运行 z8_j38_cycles、z8_j44_run、z8_j45_audit、z8_j45_native、z8_j45_events、z8_j46_memory、z8_j47_visible、z8_j47_report。']
    doc=HEAD+'<article>'+''.join('<p>'+q+'</p>'for q in notes)+'<h2>口径与边界</h2>'+''.join('<p>'+q+'</p>'for q in method)+'</article><script>const D='+json.dumps(obj,ensure_ascii=False,separators=(',',':'))+';'+JS+'</script></html>'
    atomic_write(assessment/'report.md',('\n'.join(md)+'\n').encode())
    atomic_write(assessment/'state.json',canonical(dict(goal='五行与周期下区分首次修复、守稳与增强',decision='四组均未通过，保留J01',keep=j1,versions=specs,evidence=notes,limits=method,next=notes[-1],orders_enabled=False,forward=0)))
    atomic_write(dest/'J47.html',doc.encode())
    atomic_write(dest/'J47.binding.json',canonical(dict(sources=sources,html=digest(dest/'J47.html'),report=digest(assessment/'report.md'),state=digest(assessment/'state.json'),renderer=digest(Path(__file__)))))
    print(dest/'J47.html')
HEAD="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>J38—J47 · 五行与周期</title>
<style>body{font:16px/1.65 system-ui;color:#183544;background:#f4f7f8;max-width:1190px;margin:auto;padding:3vw}header{background:#143b46;color:white;padding:24px;border-radius:14px}header b{color:#ffdc94}h1{font-size:clamp(22px,4vw,36px);margin:8px 0}h2{font-size:20px;margin:25px 0 9px}section{overflow:auto}table{width:100%;font-size:14px;font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap;border-collapse:collapse;background:white}td,th{padding:8px;border-bottom:1px solid #dce8ed}td:first-child,th:first-child{text-align:left}th{background:#dce9ee}tr.focus{background:#dff3ec;font-weight:600}tr:hover{background:#fff1da}select{font:inherit;border:1px solid #719aa3;border-radius:7px;background:white;padding:6px;margin:5px}#menu{position:sticky;top:0;background:#f4f7f8;z-index:2;padding:6px 0}small{color:#456273}.good{color:#056951}.bad{color:#a23d1a}article{max-width:950px}summary{cursor:pointer;margin:14px 0}svg{width:100%;background:white;max-height:250px}svg text{font:15px system-ui;fill:#213942}</style><header>J01 / J38 – J47　·　2021.10 — 2026.12<h1>破位后，什么时候才算修复？</h1><b>加密 75 次收回支撑，51 次再破。四组交易方案未通过验证。</b><br>已见历史模拟　·　保留 J01　·　前瞻 0</header>
<div id="menu"><select id="c"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="p"><option value="all">全期</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select><select id="a"><option value="crypto">加密</option><option value="v7">半导体</option></select><select id="t"><option value="D">日</option><option value="W">周</option><option value="M">月</option></select></div>
<h2>01　五行如何转移</h2>J38 全期，行是当前，列是下一根。概率包括停留。<section id="matrix"></section>
<h2>02　固定支撑后再看修复</h2>J46 按市场、周期与阶段。只看已完整走完观察窗的事件。<section id="mem"></section>
<details><summary>查看 5 期档的逐轮路径</summary><section id="list" style="max-height:340px"></section></details>
<h2>03　J01 当时能否参与</h2>J47 只看日线。首次收复与次根分开对齐，均为 5 个共同期的子仓现金贡献。<section id="vis"></section>
<h2>04　完整三仓组合</h2>选择成本、阶段、执行情景。两项市场筛选仅影响上面的观察。<select id="x"><option value="normal">原执行</option><option value="delay">晚一天</option><option value="half">部分成交</option><option value="stuck">旧仓受阻</option><option value="thin">薄成交</option><option value="cross5">穿价 5 基点</option><option value="compound">连续复利</option></select>
<section id="main"></section><section id="risk"></section>
<h2>05　稳健性及原生窗口</h2>随成本切换。全期非重叠窗口从头计算，原生期 2026-07-29 至 12-10。<section id="rob"></section><section id="native"></section>
<h2>研究判断与边界</h2>"""
JS="""
const $=s=>document.getElementById(s), num=x=>x===''?'—':Number(x).toFixed(2),pc=x=>x===''?'—':(x*100).toFixed(2)+'%',ratio=(u,v)=>Number(v)?pc(u/v):'—';
function table(id,h,rows){$(id).innerHTML='<table><tr>'+h.split(' ').map(x=>'<th>'+x+'</th>').join('')+'</tr>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table>'}
function render(){
let [c,p,a,t,x]=['c','p','a','t','x'].map(k=>$(k).value),lab=D.labels, phase=r=>p==='all'||(p==='pre'?r.end<='2025-09-05':r.start>'2025-09-05'),m=r=>r.market===a&&r.clock===t;
const labels=Array.from('水木火土金'),colors={水:'#d8edf7',木:'#d3f1db',火:'#ffd9cc',土:'#f4e2bf',金:'#e2e2ee'};
table('matrix','起点 根数 水 木 火 土 金',labels.map(n=>{let q=D.trans.filter(r=>m(r)&&r.origin===n);return [n,q[0].denom,...labels.map(k=>{let v=q.find(r=>r.destination===k);return '<span style="display:block;background:'+colors[k]+'">'+pc(v.prob)+' · '+v.count+'</span>'})]}));
table('mem','回看 完整事件 收复 其中经历水 再破 再破率 收复后均值 中位数',D.memory.filter(r=>m(r)&&r.phase===p).map(r=>[r.n,r.events,r.recovered,r.with_water,r.again,ratio(r.again,r.recovered),pc(r.mean),pc(r.median)]));
table('list','破位 收复 路径 再破 收复后收益',D.episodes.filter(r=>m(r)&&phase(r)&&r.complete==='1').map(r=>[r.start,r.recovered||'—',Array.from(r.sequence).map(k=>'<span style="background:'+colors[k]+';padding:3px">'+k+'</span>').join(''),r.again===''?'—':r.again==='1'?'是':'否',pc(r.ret)]));
table('vis','回看 观察 样本 正目标 需增加 从零开始 正贡献 均值 中位数',D.vis.filter(r=>r.market===a&&r.cost===c&&r.phase===p).map(r=>[r.n,({first:'首次收复',lost:'次根失守',held:'次根守住'})[r.label],r.count,r.positive_target,r.increase,r.new,r.positive,pc(r.mean),pc(r.median)]));
let q=D.rows.filter(r=>r.cost===c&&r.phase===p&&r.scenario===x);
table('main','组合 年化 终值倍数 相对终值 日历回撤 超5/10/15/20%次数 最长水下日 ≥20%日 Calmar 夏普 索提诺',q.map(r=>[lab[r.key],pc(r.cagr),num(1+Number(r.total)),pc(r.relative),pc(r.dd),[r.n5,r.n10,r.n15,r.n20].join(' / '),r.duration,r.days20,num(r.calmar),num(r.sharpe),num(r.sortino)]));
table('risk','组合 尾损 上涨捕获 平均敞口 年换手 预留 峰值压力 加密成交 加密手续费 资金费净额 现金差额',q.map(r=>[lab[r.key],pc(r.cvar95),pc(r.capture),pc(r.gross),num(r.turn),pc(r.reserve),pc(r.peak_pressure),pc(r.fill),num(r.fees),num(r.funding),num(r.cash_diff)]));
table('rob','方案 匹配后 延迟后 去前三 最大占比 前三占比 126胜出 252胜出 邻档 DSR',D.robust.filter(r=>r.cost===c).map(r=>[lab[r.key],pc(r.matched),pc(r.delay),pc(r.after3),pc(r.top1),pc(r.top3),r['126-head']+'/10',r['252-head']+'/5',r.near+'/2',pc(r.dsr)]));
table('native','方案 原生累计 日历回撤 加密成交 V7成交 第三仓成交',D.native.filter(r=>r.cost===c).map(r=>[lab[r.key],pc(r.total),pc(r.dd),pc(r.crypto_fill),pc(r.v7_fill),pc(r.third_fill)]));
}
for(let k of ['c','p','a','t','x'])$(k).onchange=render;render();"""
if __name__=='__main__':render()
