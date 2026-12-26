"""Read-only state report, historical evidence, no trading signal changes."""
import json
from .z8_jf23_follow import *
dest=cat(result)
notes=[
'JF22 与 JF23 都未通过事前判据。维持 J01，JV01 上行继续作为观察对照。未启动 JF24–28 交易设计，也没有改变 JF01、正式策略、检阅或委托。',
'JF21 价格推进效率 E 等于窗口对数收益之和除以逐日对数收益绝对值之和。若路径为零则记 0。分子带方向，分母度量总路径。U 与 D 分别是正部、负部按全窗口计算的均方根。21 日 E 与上下行偏向 (U−D)/(U+D) 的相关系数在四币上为 0.941 至 0.956，信息高度重叠。',
'比较当前与 5 个原生日收盘前的两个 21 日窗口，要求两窗累计涨跌同向。上涨且 U 增大时，E 提高、D 不增为旺火；E 降低、D 也增为虚火。下跌且 D 增大时，−E 提高、U 不增为强金；−E 降低、U 也增为弱金。其余不定性。只有一根旧收益滚出、另一根滚入时，U 与 D 不可能同时上升，不能用相邻一期识别两种弱状态。',
'JF22 预期旺火优于虚火。全期后 5 个共同期平均价差为 +0.77 个百分点。按 63 期日历块重采样的 95% 区间为 −1.43 至 +3.00 点。剔除 SOL 后为 −0.05 点。把比较间隔改为 3 或 7 根，差值分别为 −2.44 和 −0.31 点。逐年撤回 6 次仍为正，但不足以抵消这些反证。旺火最差 5% 样本平均 −19.33%，虚火为 −14.63%，较高的均值不等于较低的尾部风险。',
'JF23 预期弱金后反弹更强，结果相反。弱金减强金为 −1.82 个百分点，63 期块区间为 −3.51 至 −0.17 点。逐币、逐年剔除后都为负，但 3 期、7 期比较间隔变为正。入篮后两类的未来均值均负。原假设被否定，也不能由此推出反向交易有效。',
'事后检查市场共同波动。弱金后触发币平均 −1.00%，同日其他在篮币平均 −1.40%；强金后触发币平均 +0.82%，其他币平均 +1.01%。扣掉同日其他币后，弱金减强金约 +0.59 点。两者处于不同市场环境。按方向把所有币的重叠日期进一步去重，旺火减虚火缩为 +0.25 点。SOXX、SMH 几何均价的火、金差分别为 +0.82 和 −2.34 点；该代理不代表 V7 的多空收益。',
'时序外推。先用动量、涨跌天数、均线、总波动、上下行偏向及其变化作对照，再加 E 和变化，最后加四种状态。按日期等权，首次训练从 504 期后评估，扩展和滚动 504 期每 126 期更新。仅训练预测目标在测试起点之前已经完整可见的数据。加密全体 5 期测试均方误差相对基础模型分别增加 0.34% 和 0.06%；有信号的日期样本分别增加 1.44% 和 1.39%。无 HYPE 段和有 HYPE 段的扩展模型在全部样本上分别改善 1.45% 和恶化 3.45%。',
'追问效率变化来自哪里。把 E 的变化拆成先移除最早 5 根、再加入最近 5 根。后一步绝对贡献更大时，旺火与虚火主样本各 63 和 59 个日期，均值 +2.21% 与 +0.13%。先加入再移除、对两种次序取平均，差值为 +2.06 和 +2.09 点。原顺序下剔除任一币或任一年均为正；加入近期动量及波动后，扩展测试样本的实际对数收益差为 +2.01 点，基础模型预期为 −0.71 点，残差差异 +2.72 点。残差分组不等于模型预测能力提高。',
'这条线索来自看到初步结果后的分组。63 期块区间为 −1.18 至 +5.55 点；剔除最有利的 3 个日期后全期仅余 +0.74 点，有 HYPE 段由 +2.60 点变成 −1.39 点。入篮后仅看 J01 主成本当日正目标，旺火和虚火各 8 与 7 个日期，对应币价平均 −1.78% 和 −1.85%。未获得可靠增量。',
'保留统一公式，不按单币例外调整。下一步只跟踪预先定义的新行情主导样本，独立记录同日其他资产表现及当时可执行的正目标。没有独立验证前不用于放大、清仓或提前回补。']
method=[
'2021-10-06 至 2026-12-10，1300 个共同收益期。纽约共同决策时只使用当时已完成的 UTC 20 时加密日线，周末进入日线历史，收益按共同收盘取样。半导体用纽约实际常规收盘。2025-09-05 收盘起 HYPE 纳入，之前真实价格只作预热。前段 982 期、后段 318 期，未来标签不得跨段。无 HYPE 与有 HYPE 时段也包含不同市场环境。',
'状态以第一次连续出现为起点。每个币、状态、预测期内不重复取重叠样本；同日同类先在各币等权，再对日期等权。不同类或不同币的前向区间仍可能重叠。分块检验把同一天全部信息保留，用 63 和 126 期循环块各抽 5000 次，剔除无任一组的重采样。置信区间未校正多重比较。价格结果是累计简单变动，非年化。盈亏比为平均正收益除以平均亏损绝对值。',
'主检验为 21 期、间隔 5 根、未来 5 个共同期。提前冻结了均值与中位、分段、16/26 期和 3/7 间隔、逐币、逐年、区间下界和时序增量要求。原判断保留。JF23-R、R2、R3 是事后反证与机制检查，R2 首次执行因局部函数不可见中止，保留了协议与失败记录，修复后按同一公式重跑。',
'双成本贡献来自冻结的 J01 和 JV01 上行模拟。按当日已有正目标筛选，同日触发分腿后续原账本净现金相加，除以 75,000 U 后按日期平均。含既有持仓、未成交和后续原策略操作，不能当作新增买入的收益。没有新增交易路径，策略 PBO、DSR、成交压力和晋级不适用于本轮状态检验。独立前瞻为 0。']
def render():
    sources={q.name:verified(q)for q in (study,events,proof,extra,speed,result)}
    assert not any(read_json(proof/'results.json')['results']['gates'].values())
    get=jd.data
    stats=get(events,'summary')
    def panel(ph):
        return [r for r in stats if r['scope']=='basket'and r['phase']==ph and r['mode']=='strict' and (r['n'],r['g'],r['horizon'])==('21','5','5')]
    md=['# JF21–JF23 · 五行状态与价格推进效率','',notes[0],'','## 主检验 · 未来 5 个共同期','','|阶段|状态|日期数|均值|中位数|上涨比例|盈亏比|尾部均值|','|---|---|---:|---:|---:|---:|---:|---:|']
    for ph,name in [('all','全期'),('pre','入篮前'),('post','入篮后')]:
        for r in panel(ph):
            pc=lambda k:f"{float(r[k]):.2%}"
            md.append(f"|{name}|{r['kind']}|{r['count']}|{pc('mean')}|{pc('median')}|{pc('win')}|{float(r['payoff']):.2f}|{pc('tail')}|")
    md+=['','## 结论与反证','']+sum(([s,'']for s in notes[1:]),[])+['## 口径与局限','']+sum(([s,'']for s in method),[])
    md+=['## 研究版本','']+['- '+k for k in [j1,up,*read_json(study/'protocol.json')['variants'],'Z8.JF23-R@0.1.0','Z8.JF23-R2@0.1.0','Z8.JF23-R3@0.1.0']]
    md+=['','原冻结环境用 python -B -m tools.soxs_template.模块名。顺序为 z8_jf21_efficiency、z8_jf22_outcomes、z8_jf23_evidence、z8_jf23_mechanism、z8_jf23_refresh_r2、z8_jf23_follow、z8_jf23_report。重跑修订入口需保留首次中止协议。独立核对见 verify_jf23.py。']
    atomic_write(result/'report.md',('\n'.join(md)+'\n').encode())
    atomic_write(result/'state.json',canonical(dict(goal='统一验证价格推进效率与波动方向',hypotheses=notes[2:3],results=notes[3:-1],decision=notes[0],next=notes[-1],limits=method,forward=0,orders_enabled=False)))
    obj=dict(stats=[r for r in stats if r['mode']=='strict' or (r['scope']=='basket'and r['n']=='21'and r['g']=='5')],blocks=get(proof,'bootstrap'),omit=get(proof,'omissions'),obs=get(events,'contributions'),
        oos=get(proof,'walk'),gates=get(proof,'gates'),recent=get(result,'robust'),summary=get(extra,'summary'),distribution=get(study,'distribution'))
    html=HEAD+''.join('<p>'+s+'</p>'for s in notes)+'<h2>口径与局限</h2>'+''.join('<p>'+s+'</p>'for s in method)+'</article><script>const D='+json.dumps(obj,ensure_ascii=False,separators=(',',':'))+';'+JS+'</script></html>'
    atomic_write(dest/'JF23.html',html.encode())
    atomic_write(dest/'JF23.binding.json',canonical(dict(sources=sources,html=digest(dest/'JF23.html'),report=digest(result/'report.md'),state=digest(result/'state.json'),renderer=digest(Path(__file__)))))
    print(dest/'JF23.html')
HEAD="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>JF21–23 · 趋势力度与效率</title><style>body{font:16px/1.65 system-ui;color:#183544;background:#f4f7f8;max-width:1190px;margin:auto;padding:3vw}header{background:#143b46;color:white;padding:24px;border-radius:14px}header b{color:#ffdc94}h1{font-size:clamp(22px,4vw,36px);margin:8px 0}h2{font-size:20px;margin:25px 0 9px}section{overflow:auto}table{width:100%;font-size:14px;font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap;border-collapse:collapse;background:white}td,th{padding:8px;border-bottom:1px solid #dce8ed}td:first-child,th:first-child{text-align:left}th{background:#dce9ee}tr.focus{background:#dff3ec;font-weight:600}tr:hover{background:#fff1da}select{font:inherit;border:1px solid #719aa3;border-radius:7px;background:white;padding:6px;margin:5px}#menu{position:sticky;top:0;background:#f4f7f8;z-index:2;padding:6px 0}small{color:#456273}.good{color:#056951}.bad{color:#a23d1a}article{max-width:950px}summary{cursor:pointer;margin:14px 0}svg{width:100%;background:white;max-height:250px}svg text{font:15px system-ui;fill:#213942}
header{background:#112f39;border-left:7px solid #cc9450}header b{color:#f4d19d}#menu{padding:6px}select{font-size:14px}.tag{font-size:12px;letter-spacing:2px;color:#a6dad7}h1{letter-spacing:1px}#bars{overflow:auto}svg{min-width:650px;display:block}p{margin:12px 0}td{font-variant-numeric:tabular-nums}article{max-width:930px}small{display:block;margin:6px auto}h2{border-top:1px solid #bdcccd;padding-top:16px}
</style><header><div class="tag">JF21 — JF23　 /　 2021.10 — 2026.12</div><h1>价格走得更有效，趋势就能延续吗？</h1><b>主检验未通过　·　旺火相对虚火 +0.77 个百分点，弱金相对强金 −1.82 个百分点</b><br>标的价格观察　 /　 统一四币规则　 /　 没有交易变更</header>
<div id="menu"><select id="p"><option value="all">全期</option><option value="pre">HYPE 入篮前</option><option value="post">HYPE 入篮后</option></select><select id="s"><option value="basket">当期在篮币</option><option value="legacy">固定前三币</option><option>BTC</option><option>ETH</option><option>SOL</option><option>HYPE</option><option value="SOXX-SMH">半导体价格代理</option></select><select id="n"><option value="21,5">21 / 5 日</option><option value="5,5">5 / 5 日</option><option value="10,5">10 / 5 日</option><option value="16,5">16 / 5 日</option><option value="26,5">26 / 5 日</option><option value="63,5">63 / 5 日</option><option value="21,3">21 / 3 日</option><option value="21,7">21 / 7 日</option></select><select id="h"><option value="1">未来 1 期</option><option value="5" selected>未来 5 期</option><option value="10">未来 10 期</option><option value="21">未来 21 期</option><option value="63">未来 63 期</option></select></div>
<small>上方从左至右为阶段、标的、窗口 / 比较间隔、前向共同收益期。第 1 和第 2 节随标的及窗口更新。后续对照按各节说明切换。</small>
<h2>01　四种状态与随后价格变化</h2><div id="bars"></div><section id="table"></section>
<small>正收益率是价格上涨的日期占比。最差尾部为收益最低 5% 的均值。均值、高低点和尾部差异均不等于组合增量。HYPE 入篮前无样本。</small>
<h2>02　周期敏感性</h2><section id="matrix"></section><small>每格为旺火减虚火 / 弱金减强金，单位为百分点。正数符合原假设，负数为相反方向。</small>
<h2>03　结论能否复现？</h2>当期在篮币，21 日窗口、比较 5 日、未来 5 期。随阶段切换。<section id="blocks"></section><section id="omit"></section>
<h2>04　新增行情还是旧数据移出？</h2>同一组 21 / 5 / 5 信号，事后拆分。<section id="mech"></section><section id="recent"></section>
<h2>05　已有仓位与时序预测</h2><select id="c"><option value="main">主成本</option><option value="stress">压力成本</option></select>固定 21 / 5 / 5，按当时有正目标的触发币合计原仓贡献。<section id="cash"></section><small>原仓贡献以固定 75,000 U 为分母。模型预测表以币价为对象，正数表示降低了均方误差。</small><section id="model"></section><h2>06　全部门槛</h2>两组均须逐项满足。<section id="gates"></section><h2>研究解释</h2><article>"""
JS="""
const $=k=>document.getElementById(k), pct=v=>v===''||v==null?'—':(100*v).toFixed(2)+'%',num=v=>v===''||v==null?'—':Number(v).toFixed(2),pp=v=>(v>0?'+':'')+(100*v).toFixed(2);
const table=(id,cols,rows)=>$(id).innerHTML='<table><tr>'+cols.split(' ').map(v=>'<th>'+v+'</th>').join('')+'</tr>'+rows.map(row=>'<tr>'+row.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</table>';
const fmt=t=>t==='fire'?'旺火 − 虚火':'弱金 − 强金';
function render(){
 const p=$('p').value,s=$('s').value,h=$('h').value,c=$('c').value,[n,g]=$('n').value.split(',');
 const stats=D.stats.filter(t=>t.phase===p&&t.scope===s&&t.mode==='strict'),get=(a,b,d)=>stats.filter(t=>t.n===a&&t.g===b&&t.horizon===d),q=get(n,g,h);
 let chart='<svg viewBox="0 0 900 198"><path d="M430 6V190" stroke="#94acaf"/>';
 let scale=306/Math.max(.01,...q.map(r=>Math.abs(r.mean)));
 q.forEach((r,i)=>{let w=scale*Number(r.mean);chart+='<text x="18" y="'+(34+i*45)+'">'+r.kind+'</text><rect x="'+(430+Math.min(0,w))+'" y="'+(14+i*45)+'" width="'+Math.abs(w)+'" height="28" rx="4" fill="'+['#c34f28','#dc9a57','#23637a','#6a9eac'][i]+'"/><text x="790" y="'+(34+i*45)+'">'+pct(r.mean)+'</text>'});
 $('bars').innerHTML=q.some(t=>Number(t.count))?chart+'</svg>':'无可用样本';
 table('table','状态 日期数 均值 中位 正收益率 盈亏比 平均最低 平均最高 最差尾部 去绝对最大',q.map(t=>[t.kind,t.count,pct(t.mean),pct(t.median),pct(t.win),num(t.payoff),pct(t.low),pct(t.high),pct(t.tail),pct(t.exlargest)]));
 let periods=['1','5','10','21','63'];
 table('matrix','窗口/间隔 1期 5期 10期 21期 63期',Array.from($('n').options).map(o=>{let [a,b]=o.value.split(',');return [a+'/'+b,...periods.map(d=>{let r=get(a,b,d);if(r.length!==4||r.some(t=>!Number(t.count)))return '—';return pp(r[0].mean-r[1].mean)+' / '+pp(r[3].mean-r[2].mean)})]}));
 let main=r=>r.phase===p&&r.n==='21'&&r.g==='5';
 table('blocks','比较 日历块 差值 下界 上界 有效抽样',D.blocks.filter(main).map(r=>[fmt(r.test),r.block,pp(r.gap),pp(r.p025),pp(r.p975),r.valid]));
 table('omit','剔除对象 旺火减虚火 弱金减强金',Array.from(new Set(D.omit.filter(t=>main(t)&&t.unit).map(t=>t.unit))).map(v=>[v,...['fire','metal'].map(k=>{let t=D.omit.find(r=>main(r)&&r.unit===v&&r.test===k);return t.gap===''?'—':pp(t.gap)})]));
 table('mech','样本 状态 日期数 随后均值 同期其他币 差额',D.summary.filter(r=>r.phase===p).map(r=>[({default:'全组',regular:'同日收盘',incoming:'新行情主导',outgoing:'数据移出主导',nonoverlap:'跨币去重叠'})[r.mode],r.kind,r.count,pct(r.change),pct(r.peer),pct(r.excess)]));
 table('recent','新行情主导 块长 差值 下界 上界 剔除最有利3日',D.recent.filter(r=>r.phase===p).map(r=>[fmt(r.test),r.block,pp(r.gap),pp(r.lower),pp(r.upper),pp(r.after3)]));
 table('cash','基线 状态 日期数 平均净贡献 中位净贡献 正贡献率',D.obs.filter(r=>r.phase===p&&r.cost===c&&r.positive_target==='1'&&r.horizon==='5'&&r.scope==='basket').map(t=>[t.baseline.includes('JV01')?'JV01 上行':'J01',t.kind,t.dates,pct(t.mean),pct(t.median),pct(t.win)]));
 table('model','训练 预测5期 日期数 加入效率 再加入分型 总改善',D.oos.filter(t=>t.phase===p&&t.period==='5'&&t.scope==='basket').map(t=>[t.train==='0'?'扩展':'滚动504',({all:'全部',signal:'有分型',fire:'火',metal:'金'})[t.subset],t.days,pct(t.gain_eff),pct(t.gain_state),pct(t.gain)]));
 table('gates','假设 检验 正向/总计 结果',D.gates.map(t=>[fmt(t.test),({mean_median:'均值和中位数',phases:'分段',neighbors:'邻域',asset:'逐币',year:'逐年',lower95:'区间下界',incremental:'时序增量'})[t.gate],t.wins+'/'+t.count,t.passed==='True'?'通过':'未通过']));
}
for(let k of ['p','s','n','h','c'])$(k).onchange=render;render();"""
if __name__=='__main__':render()
