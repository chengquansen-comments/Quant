"""Offline JT report; no account access or order capabilities."""
from .z8_jt03_events import *
from .z8_jt06_inspect import detail
from .z8_jt06_dose import dosepath
from .z8_jt08_withdraw import isolated
dest=cat(assessment)
labels=dict(zip(probe,["J01 正式","JV01 上行","JT03 仅防守","JT04 波动比","JT05 上行变化","JT06 比值与速度","JT07 中期确认","JT08 暂停调拨","JT08C 联合"]))
labels.update(dict(zip(new[-5:],['动量','均线','涨跌天数差','固定增强上限','立即分步'])))
notes=[
'保留正式 J01。基于上下行波动率比的增强能够补回纯防守失去的一部分收益。与 JV01 上行相比，单用比值、再加入速度、强势暂停调拨均降低全期终值，未降低主成本全期最大回撤。没有独立前瞻，未修改策略、检阅或委托。',
'JT01 使用各自子仓未分配前的净值，按纽约共同收盘计算日对数收益。U、D 分别是正部、负部按完整窗口计算的均方根。X=(U−D)/(U+D)，双零记零。只要 D 大于零，X 就是 U/D 的单调变换。21 期下主成本加密 1,300 个决策中，695 期上行占优，483 期下行占优，122 期双零，单侧只有上行的为 15 期。故未把分母为零直接解释为异常强势。短窗还观察了 5、16、26 期，中长窗看 63、252 期。',
'JT02 取每个条件连续出现的首日，组内按预测期去重叠。21 期 X 为正且比 5 期前提高时，若 U 同时增加，58 个样本随后 5 期加密子仓净值平均 +4.17%，中位 +1.05%，正收益率 55.17%，盈亏比 2.14。若 U 未增加，25 个样本均值 −0.60%，中位 −0.83%，正收益率 28%，盈亏比 1.47。零收益分别有 1、5 个，均计入正收益率分母。不同组窗口可重叠，不能据此作入场收益承诺。',
'5 期条件均值差从无 HYPE 的 +4.89% 对 −1.31%，缩到有 HYPE 的 +2.87% 对 +1.24%，后段只有 13 与 7 个样本。跨段不重开账户，条件样本按分段截断且重新去重。时序回归以动量、63 期累计和均线位置、涨跌日差、总波动、非零收益天数占比为对照，加入 X、变化和上行变化率。主成本加密 5 期预测均方误差在前段下降 3.05%，后段上升 21.74%，合计上升 1.85%。1、5、10、21、63 期加密和 V7 全期均未得到正向误差改善。扩展回归从 504 起每 126 期更新，剔除训练标签跨界和跨入篮期的测试标签。时序外推使用已见历史，重叠标签未作独立显著性推断。',
'JT03 只保留原加密下行限制，将正向目标增量归零。下行短期大于长期时原公式优先，负向最多 60 个倍率点。JT04 以正 X 增强，JT05 用 g=(U−U₋₅)/(U+U₋₅) 的正部。JT06 在 X 正时对 X、正 g、正的五期 X 变化除以二取均值。JT07 同时要求本仓 63 期净收益为正、净值高于 63 期均线、63 期 X 为正。新增增强信号乘短窗非零收益天数占比，上限 20 点。每次目标倍率最多移动 5 点，下一期使用。向下过渡仍可能短暂高于 1。实际持仓另受原规则约束。351 投票单独保留，JT03 未关闭整套组合增强。',
'对照结果。JT04、JT06 相对 JT03 主成本终值分别增加 12.11%、7.54%，有 HYPE 段分别只有 0.61%、0.43%。但相对 JV01 全期分别落后 29.95%、32.80%。保持相同的净值输入和防守，改用普通动量、63 期均线、涨跌日差和固定增强上限的主成本年化为 296.05%、296.10%、286.67%、302.30%。均未胜过 JV01。固定增强上限仍受非零收益覆盖和下行限制。',
'对齐平均实际加密名义后，相对 JV01 的 JT04 主 / 压终值差为 −15.88% / −17.42%，JT06 为 −19.50% / −26.77%。JT04 对简单动量为 +1.31% / −0.32%，JT06 为 −2.56% / −10.66%。分段按较低者匹配，加密目标只向下缩放，最多三轮重放，最大名义差不到权益 0.07 个百分点。此为事后敞口对照，不能用于实时择优，非加密损益及预留可能随库存变化。',
'风险限幅解释了部分反直觉现象。JT04 的主成本预算倍率从未低于 JT03，最终加密目标却有 19 期低于 JT03，19 期在上游风险审批后已经出现这一变化。2025-05-22，JT04 倍率为 1.109，JT03 为 1.000；前者审批后加密目标归零，后者约为预留后核心可用本金的 1.865 倍。目标归零不代表当日全部成交。低目标日期从该次决策至下一收盘的现金差合计 −1,176 U，不能据此把整体落后都归因于保护。',
'JT08 单独保留 JV01 本金和增强规则，以不受实际分步影响的 JV01 参考份额决定触发日。拟转出方满足 JT07 的 63 期确认、短期净收益和 X 均正，才暂停。连续两次不再强或 X 与 U 都不再提高，或满 5 期，重新确认方向。下一收盘先调差距 25%，隔 5 和 10 期再确认，分别调剩余一半和全部，新旧目标取较保守者。方向失效取消。JT08C 另叠加 JT06。未暂停的参考信号按原一次归位。',
'JT08 主成本 5 轮中 4 次暂停，实际分 12 步，事件单位只有 4 次。转出 V7 的 2023-07-03 和 2026-07-01 分别等 5、2 期，转出加密的 2024-01-02 和 2025-09-02 分别等 2、5 期。2026-01-02 未暂停。逐次撤回整个干预只有 2026 年 7 月一次有利，单次影响不能相加。保持同组强势事件但不等待、直接分步，相对 JV01 主 / 压终值为 −4.63% / −1.79%。暂停后相对立即分步再损失 19.00% / 18.73%。',
'稳健性。八块 PBO 在本轮 28 个配置中为 12.86%，合并可核对同窗 129 个配置为 72.86%。前者不能证明任何新候选有增量。七个主规格的邻域通过率均为 0/2。主成本 JT04、JT06、JT08 相对 J01 与 JV01 的非重叠首端 126、252 期 Calmar 胜出均为 3/10、1/5。有 HYPE 段仅有 2 个和 1 个完整窗口。扩展训练主 / 压相对 J01 为 −0.84% / −2.03%，滚动 504 期为 −0.96% / −2.17%。历史探索全集仍不完备。',
'停止调节比值阈值和固定等待天数。若继续研究，优先检验在不改原调拨时钟和风险审批的前提下，趋势信号是否只能作为新增额度的辅助判断。独立记录强趋势调拨与兑现的损益，未证实前不改 J01。']
method=[
'样本为 2021-10-06 至 2026-12-10 共 1300 个共同收益期，以 2025-09-05 收盘切分 982 / 318 期。周末与假日并入下一共同期，分钟只判成交。J01 用 252 期标准倒波动；JV01 和所有候选仅本金层用 252 期倒上行，开账加密 35%，余下 V7。奇数月首个共同收盘偏离严格超过 25 点才锁定，目标限 35% 至 65%。保留三币原权重、314、355、345、195 和第三仓库存优先规则。',
'7.5 万 U 固定执行规模，共同收盘只把现金归位，库存连续。年化和相对终值基于净收益复合指数，最大回撤按日历日，Calmar 按共同收盘。主压单边 10/30 基点，含资金费。V7 长窗用日净收益，第三仓有开盘代理。另核 10 万起连续复利和 94 期原生合约。时序切换采用当时已知的并行目标，库存连续。样本阶段差异不能直接归因于 HYPE。',
'JT06 为主检验，主审计对 J01，另比较 JV01 上行。冻结 21 期及 16、26 期邻域，除 JT03 外加密下行仍用 21 / 252。采用双成本较低 Calmar，要求年化增 20 点且回撤不升或回撤降 5 点且年化不降，另需 z2-robustness@1.0.0 全部通过。164 条主体与对照路径、416 条审计、18 条原生、8 条调拨撤回、39 次加密敞口匹配重放。初版输入生成因参数顺序错误中止，保留失败记录。修订版同时修正长度变量，未改信号和验收口径。']
def render():
    sources={q.name:verified(q)for q in (runpath,checks,nativepath,assessment,inp,scan,isolated,detail,dosepath)}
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
       allocation=data(inp,'allocation'),transfers=[r for r in data(inp,'transfers')if r['key'] in probe],capital=loadcurves('share'),budget=loadcurves('crypto'),vsup=data(checks,'vs_up'),w=data(assessment,'windows'),effect=data(assessment,'decomp'),ind=data(isolated,'individual'),dose=data(dosepath,'summary'),oos=data(detail,'prediction'),signal=[q for q in data(scan,'outcomes')if q['market']=='crypto'and q['n']=='21' and q['label']in ('cross','risingU','Donly','weakening','momentum','ma','breadth')])
    md=['# JT01–08 · 波动比、趋势增强与暂停调拨','',notes[0],'','主 / 压成本。相对终值与两条同窗基线比较。','','|阶段|方案|指数年化|日历最大回撤|相对 J01|相对 JV01 上行|主成本超过10% / 15% / 20%次数|','|---|---|---:|---:|---:|---:|---:|']
    for ph,title in [('all','全期'),('pre','无 HYPE'),('post','有 HYPE')]:
        for k in probe:
            v=[sel[k,ph,c,'normal']for c in cost]
            pair=lambda n:' / '.join(f'{float(t[n]):.2%}'for t in v)
            md+=['|'+title+'|'+labels[k]+'|'+'|'.join(pair(n)for n in ('cagr','dd','relative','vs_up'))+'|'+' / '.join(v[0][n]for n in ('n10','n15','n20'))+'|']
    md+=['','## 解释与证据','']+sum(([v,''] for v in notes[1:]+method),[])
    md+=['## 反证与风险','', '|主成本|匹配组合敞口|延迟一日|去前三|最大正贡献占比|前三占比|126首尾胜出|252首尾胜出|','|---|---:|---:|---:|---:|---:|---:|---:|']
    for q in obj['robust']:
        if q['cost']=='main':
            md+=['|'+labels[q['key']]+'|'+'|'.join(f'{float(q[t]):.2%}' if q[t] and (t!='after3'or int(q['positive'])>=3) else '不足三段' for t in ['matched','delay','after3','top1','top3'])+'|'+q['126-head']+'/10、'+q['126-tail']+'/10|'+q['252-head']+'/5、'+q['252-tail']+'/5|']
    md+=['','## 相对 JV01 上行的额外检验','','|方案|成本|同平均敞口|延迟一天|撤最大段|撤前三段|','|---|---|---:|---:|---:|---:|']
    for q in obj['vsup']:
        md+=['|'+labels[q['key']]+'|'+('主'if q['cost']=='main'else '压')+'|'+'|'.join(f'{float(q[n]):.2%}'if q[n]else '证据不足'for n in ['matched','delay','after1','after3'])+'|']
    md+=['','## 暂停调拨逐次撤回','','|成本|锁定日|拟转出方|撤回后相对 JV01|保留本次干预的相对效果|','|---|---|---|---:|---:|']
    for q in obj['ind']:
        md.append('|'+('主' if q['cost']=='main'else '压')+'|'+q['day']+'|'+('加密' if q['donor']=='0'else 'V7')+'|'+f"{float(q['removed']):.2%}|{float(q['impact']):.2%}|")
    md+=['','## 条件统计与增强对照','','|方案|同加密平均敞口对照|主成本终值差|压力成本终值差|','|---|---|---:|---:|']
    for q in obj['dose']:
        if q['phase']=='all'and q['cost']=='main':
            m=next(e for e in obj['dose']if e['key']==q['key']and e['phase']=='all'and e['ref']==q['ref'] and e['cost']=='stress')
            md.append('|'+labels[q['key']]+'|'+q['ref']+'|'+f"{float(q['relative']):.2%}|{float(m['relative']):.2%}|")
    md+=['','## 版本与复核','']+['- '+k for k in [*allkeys,'Z8.JT01-support@0.1.0','Z8.JT02-forward@0.1.0',*read_json(dosepath/'protocol.json')['variants'],*read_json(isolated/'protocol.json')['variants']]]
    md+=['','冻结环境运行 python -B -m tools.soxs_template.模块名。原始输入生成中止的证据需保留。依次运行 z8_jt01_scan、z8_jt03_inputs_r2、z8_jt03_run、z8_jt03_native、z8_jt03_events、z8_jt03_audit、z8_jt06_inspect、z8_jt06_dose、z8_jt08_withdraw、z8_jt08_report。离线复核使用 verify_jt08.py。']
    doc=HEAD+'<article>'+''.join('<p>'+q+'</p>'for q in notes)+'<h2>口径与边界</h2>'+''.join('<p>'+q+'</p>'for q in method)+'</article><script>const D='+json.dumps(obj,ensure_ascii=False,separators=(',',':'))+';'+JS+'</script></html>'
    atomic_write(assessment/'report.md',('\n'.join(md)+'\n').encode())
    atomic_write(assessment/'state.json',canonical(dict(goal='检验波动比和速度与强势暂停调拨',decision='七组均未通过，保留J01',keep=j1,versions=specs,evidence=notes,limits=method,next=notes[-1],orders_enabled=False,forward=0)))
    atomic_write(dest/'JT08.html',doc.encode())
    atomic_write(dest/'JT08.binding.json',canonical(dict(sources=sources,html=digest(dest/'JT08.html'),report=digest(assessment/'report.md'),state=digest(assessment/'state.json'),renderer=digest(Path(__file__)))))
    print(dest/'JT08.html')
HEAD="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>JT01—08 · 趋势与调拨</title>
<style>body{font:16px/1.65 system-ui;color:#183544;background:#f4f7f8;max-width:1190px;margin:auto;padding:3vw}header{background:#143b46;color:white;padding:24px;border-radius:14px}header b{color:#ffdc94}h1{font-size:clamp(22px,4vw,36px);margin:8px 0}h2{font-size:20px;margin:25px 0 9px}section{overflow:auto}table{width:100%;font-size:14px;font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap;border-collapse:collapse;background:white}td,th{padding:8px;border-bottom:1px solid #dce8ed}td:first-child,th:first-child{text-align:left}th{background:#dce9ee}tr.focus{background:#dff3ec;font-weight:600}tr:hover{background:#fff1da}select{font:inherit;border:1px solid #719aa3;border-radius:7px;background:white;padding:6px;margin:5px}#menu{position:sticky;top:0;background:#f4f7f8;z-index:2;padding:6px 0}small{color:#456273}.good{color:#056951}.bad{color:#a23d1a}article{max-width:950px}summary{cursor:pointer;margin:14px 0}svg{width:100%;background:white;max-height:250px}svg text{font:15px system-ui;fill:#213942}</style><header>J01　/　JT01 — JT08　·　2021.10 — 2026.12<h1>波动率比能否识别值得增仓的上涨？</h1><b>JT04 比仅防守的 JT03 多 12.11%，比 JV01 少 29.95%。四次暂停中一次有利。</b><br>主成本相对终值　·　保留 J01　·　独立前瞻 0</header>
<div id="menu"><select id="c"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="p"><option value="all">全期</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select><select id="k"><option value="0">J01 正式</option><option value="1">JV01 上行</option><option value="2">JT03 仅防守</option><option value="3">JT04 波动比</option><option value="4">JT05 上行变化</option><option value="5" selected>JT06 比值与速度</option><option value="6">JT07 中期确认</option><option value="7">JT08 暂停调拨</option><option value="8">JT08C 联合</option></select></div>
<h2>01　对照 JV01 上行版</h2>所选方案为绿色，JV01 为橙色。原执行下的相对财富从区间起点归零。第二张图是双核心中加密本金实际份额，第三张是加密预算倍率。<div id="chart"></div><div id="capital"></div><div id="budget"></div><section id="phase"></section>
<h2>02　完整三仓组合</h2>执行情景仅作用于本节。<select id="x"><option value="normal">原执行</option><option value="delay">晚一天</option><option value="half">部分成交</option><option value="stuck">旧仓受阻</option><option value="thin">薄成交</option><option value="cross5">穿价 5 基点</option><option value="compound">连续复利</option></select>
<section id="main"></section><section id="risk"></section>
<h2>03　正常执行的差额来源</h2>现金差额单位为 U，正值表示比 J01 多赚或少亏。下方列出所选方案在此阶段的调拨记录。J01 首列份额取锁定日，其他版本取实际调拨前。<section id="parts"></section><section id="attr"></section>
<h2>04　按所选阶段统计非重叠 Calmar 胜出次数</h2>每档至少 4 个完整窗，首尾两种切法单独核对。表中依次为胜过 J01、胜过 JV01 的次数及总窗数。<section id="wins"></section><h2>05　稳健性及原生窗口</h2>随成本切换。全期非重叠窗口从头计算。第一表相对 J01，第二表相对 JV01 上行，原生期 2026-07-29 至 12-10。<section id="rob"></section><section id="uprob"></section><section id="native"></section>
<h2>06　JT02 条件统计与时序检验</h2>21 期状态 · 加密子仓净值，未叠加候选。组内按区间首日取互不重叠样本。<select id="n"><option value="1">未来 1 期</option><option value="5" selected>未来 5 期</option><option value="10">未来 10 期</option><option value="21">未来 21 期</option><option value="63">未来 63 期</option></select><section id="signals"></section><section id="error"></section><h2>07　调拨与增强的独立贡献</h2>逐次撤回覆盖全期。下表以同一阶段实际平均加密敞口做事后对照。<section id="calls"></section><section id="dose"></section><h2>研究判断与边界</h2>"""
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
table('phase','本金口径 期初加密 平均加密 期末加密 轮次 执行步数 加密倍率 倍率高于1期数 加密倍率低于1期数',D.allocation.filter(r=>where(r)&&D.keys.includes(r.key)).map(r=>[lab[r.key],pc(r.opening),pc(r.average),pc(r.ending),r.rounds,r.steps,pc(r.budget),r.enhanced,r.low]));
table('parts','组合 加密净差 V7净差 第三仓净差 上涨期差 下跌期差 平均加密名义 平均V7名义',D.effect.filter(r=>where(r)&&D.keys.includes(r.key)).map(r=>[lab[r.key],...['crypto','v7','third','in_up','in_down'].map(v=>num(r[v])),pc(r.crypto_gross),pc(r.v7_gross)]));
table('attr','锁定日 确认日 调拨日 步骤 调整前 允许目标 调整后',D.transfers.filter(r=>r.cost===c&&r.key===key&&r.day>=D.dates[l]&&r.day<D.dates[h]).map(r=>[r.signal,r.confirm,r.day,r.step,pc(r.prior),pc(r.goal),pc(r.actual)]));
table('wins','组合 126首 126尾 252首 252尾',D.keys.slice(1).map(j=>[lab[j],...D.w.filter(r=>where(r)&&r.key===j).map(r=>r.wins+'、'+r.upwins+' / '+r.count)]));
let q=D.rows.filter(r=>r.cost===c&&r.phase===p&&r.scenario===x);
table('main','组合 年化 终值倍数 对J01 对JV01 日历回撤 超5/10/15/20%次数 最长水下日 ≥20%日 Calmar 夏普 索提诺',q.map(r=>[lab[r.key],pc(r.cagr),num(1+Number(r.total)),pc(r.relative),pc(r.vs_up),pc(r.dd),[r.n5,r.n10,r.n15,r.n20].join(' / '),r.duration,r.days20,num(r.calmar),num(r.sharpe),num(r.sortino)]));
table('risk','组合 尾损 上涨捕获 平均敞口 年换手 预留 峰值压力 加密成交 加密手续费 资金费净额 现金差额',q.map(r=>[lab[r.key],pc(r.cvar95),pc(r.capture),pc(r.gross),num(r.turn),pc(r.reserve),pc(r.peak_pressure),pc(r.fill),num(r.fees),num(r.funding),num(r.cash_diff)]));
table('rob','方案 匹配后 延迟后 去前三 最大占比 前三占比 126胜出 252胜出 邻档 DSR',D.robust.filter(r=>r.cost===c).map(r=>[lab[r.key],pc(r.matched),pc(r.delay),Number(r.positive)<3?'—':pc(r.after3),pc(r.top1),pc(r.top3),r['126-head']+'/10',r['252-head']+'/5',r.near+'/2',pc(r.dsr)]));
table('uprob','方案 对JV01终值 匹配后 延迟后 去最佳 去前三 最大占比 前三占比 邻档',D.vsup.filter(r=>r.cost===c).map(r=>[lab[r.key],pc(r.rel),pc(r.matched),pc(r.delay),pc(r.after1),pc(r.after3),pc(r.top1),pc(r.top3),r.near+'/2']));
let names={cross:'首次转正',risingU:'强且改善 · 上行增大',Donly:'强且改善 · 上行未增',weakening:'下行占优且恶化',momentum:'动量为正',ma:'均线上方',breadth:'上涨日较多'};
table('signals','信号 样本 平均 中位 正收益率 盈亏比 平均最差 平均最好 去最大后',D.signal.filter(r=>where(r)&&r.period===$('n').value).map(r=>[names[r.label],r.samples,pc(r.mean),pc(r.median),pc(r.win),num(r.payoff),pc(r.low),pc(r.high),pc(r.exbest)]));
table('error','子仓 时序测试样本 加入趋势特征后均方误差下降幅度',D.oos.filter(r=>where(r)&&r.step===$('n').value).map(r=>[r.market==='crypto'?'加密':'V7',r.count,pc(r.gain)]));
table('calls','原信号日 拟转出方 相对JV01 撤回后对JV01 单次影响',D.ind.filter(r=>r.cost===c).map(r=>[r.day,r.donor==='0'?'加密':'V7',pc(r.base),pc(r.removed),pc(r.impact)]));
table('dose','方案 对照 终值差 Calmar差 加密名义偏差',D.dose.filter(where).map(r=>[lab[r.key],lab[r.ref]||r.ref,pc(r.relative),num(r.calmar),pc(r.gap)]));
table('native','方案 原生累计 日历回撤 加密成交 V7成交 第三仓成交',D.native.filter(r=>r.cost===c).map(r=>[lab[r.key],pc(r.total),pc(r.dd),pc(r.crypto_fill),pc(r.v7_fill),pc(r.third_fill)]));
}
for(let k of ['c','p','k','x','n'])$(k).onchange=render;render();"""
if __name__=='__main__':render()
