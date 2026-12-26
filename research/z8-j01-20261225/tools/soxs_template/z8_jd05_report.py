"""Divergence research dashboard, no accounts or orders."""
from .z8_jd05_match import *
from .z8_jd05_hype import special
dest=cat(assessment)
labels=dict(zip(probe,["J01 正式","JV01 上行","JD01 右侧恢复","JD02 提前恢复","JD03 多周期加密","JD04 多周期V7","JD05 两仓联动","JH01 单币背离","JH02 下行波动","JH03 上行波动","JH04 相对波动","JH05 下跌加速"]))
notes=[
'保留 J01。加密仓三组周期至少两组出现背离时，超过 15% 的回撤从 11 次减少到 8 次，但 JD03 主 / 压终值比 J01 低 4.96% / 4.80%。HYPE 的短周期背离有局部信息，月度收益集中且时间样本有限。没有变更正式策略、检阅、JF01 或委托。',
'定义。对收盘价计算两条简单均线，对日对数收益分别求正、负部的全窗均方根 U、D，记 X=(U−D)/(U+D)，双零为零。短均线在长均线之上、短窗 X 低于长窗 X 且低于一个短窗前，记作顶部背离。三项反向为底部背离。信号是当日风险提示，不使用未来高低点。主规格 5/21、10/42、21/63 日，邻域 4/16、8/32、16/48 和 6/26、12/52、26/78。',
'五行与周期。多头趋势延续但下行动能相对上升，检验火衰转金时减仓。空头趋势仍在而上行动能开始修复，检验水转木时提前回补。右侧确认要求短均线重回长线上方、价格不低于短均线且短 X 不低于长 X。多周期同步要求至少两组满足同一条件。半导体按 −SOXS 权重加 SOXL 权重判断净方向；净空时交换上、下行判断。价格用 SOXX 和 SMH 几何平均，方向信号不等于 V7 损益。',
'JD01 只在最短周期背离时减仓，等待右侧恢复。JD02 增加底部提前恢复。JD03 为加密多周期，JD04 只管 V7，JD05 两仓并用。第一次减少当前许可目标 5%，连续确认再减最多 10 点，合计不超过 15%。每个恢复信号解除 5 点，21 个共同决策未再见不利信号后逐次解除。目标为零或方向反转时重置，不能开新方向。股票休市不增加决策。单币版步长和上限减半。加密参考额度按未缩减的目标保守预留，未平仓继续占用。',
'加密指数的 5/21 单周期顶部背离后，下一段 5 个共同期有 85 个不重叠样本，平均 +0.85%；多周期顶部背离有 54 个，平均 −0.66%。对应底部为 −0.39% 和 −1.01%。价格统计按每组状态首日、组内不重叠；跨组和相邻周期并不独立。提前恢复能否获利还取决于此前是否已经减过、当时的目标及成交。',
'逐项关闭提前恢复，仅保留右侧和到期恢复。JD03 提前回补相对只等右侧主 / 压终值高 1.55% / 1.27%，JD04 高 3.47% / 3.47%，JH01 低 0.32% / 0.16%。JD03 主成本有 34 个分离限制区间、63 次下调、22 次提前回补。相对 J01，下跌期少亏 17,855 U，上涨期少赚 23,527 U。JD05 虽把最长水下期从 173 天降到 143 天，终值却损失 21.07%。',
'事后匹配实际加密平均名义，把 J01 加密目标分前后段各乘恒定系数。JD03 相对该对照全期 +6.46% / +6.50%，前段 +9.27% / +9.20%，后段 −2.57% / −2.47%。改善无法跨段复制。完整组合平均名义匹配另列。短周期均线回落对照主成本相对 J01 −3.86%，加入短周期波动背离的 JD02 为 −10.25%。原生 94 期 JD02 累计 +48.18%、回撤 13.49%，J01 +49.46%、14.37%。',
'HYPE 专项。入篮以后 461 个原生日收益中，HYPE 日对数标准差 4.70%、U 3.43%、D 3.21%，单日涨跌绝对值达到 10% 共 25 次，价格累计 +28.70%，最大回撤 63.49%。同期 BTC、ETH、SOL 价格累计为 −57.45%、−66.02%、−71.13%。HYPE 的高波动同时包含较强上涨和较深下跌。60 日滚动相关系数相对 ETH 与 SOL 等权收益中位数约 0.66。',
'HYPE 的 5/21 顶部背离后 5 个共同期平均 −1.41%，中位 −1.87%，上涨 4/16；剔除绝对幅度最大一次后均值变成 +0.26%。底部平均 +3.89%，中位 +1.38%，上涨 12/19，剔除最大后 +2.18%。只取当日 J01 有 HYPE 正目标的条件首日，两组分别 11 个样本，均值 −2.05% 与 +3.79%。10/42 顶部和底部均值反而为 +2.69%、−1.50%。在 21/63 下底部只有 6 次，均值 +6.27%，中位 −3.87%。',
'JH01 只对 HYPE 使用短周期背离。JH05 在短期下行均方根高于长期、X 为负且继续下降时减仓，正向对称恢复。JH02、03、04 只改变 HYPE 月度波动量，分别将原 60 期方差以一半权重混入两倍负部二阶矩、两倍正部二阶矩、相对 ETH/SOL 等权对数收益差的方差。后者没有估计回归残差。邻档混合 25% 或 75%。保留系数 25% 至 38%、初始 HYPE 上限三分之一、15 日优先减弱币和 314、355。相对原系数偏移首步 1 点，持续最多再加 2 点，反向先回原值。短窗对照把一半方差换成 21 日方差。',
'HYPE 初始系数在 16 次月度观察中平均从 28.12% 升至 JH04 的 29.98%，实际平均 HYPE 名义由权益 5.95% 增至 6.26%。主成本 HYPE 多约 556 U，SOL 少约 619 U，ETH 多约 102 U，组合净现金差仅 +53 U。移除最佳月后终值 −0.21%。JH01 在 10 个限制区间内下调 19 次，提前回补 13 次。相对 J01 主压终值均约 +0.17%，撤销 2025 年 9 月、2026 年 7 月和 11 月干预后均约 −0.12%。HYPE 相对 ETH/SOL 的背离对照 +0.55% / +0.38%，去前三月后 −0.0047% / +0.0029%。短波动对照 +0.33% / +0.32%，去前三月后均约 −0.06%。',
'主验 JD03 在主成本从首端和尾端切 126 期各赢 7/10 和 4/10，252 期各赢 2/5 和 3/5。撤销前三历史区间后主 / 压终值 −8.06% / −7.94%，晚一个共同决策后 −7.09% / −7.30%。5 个第三仓篮子替换均落后同篮子 J01。扩展及 504 期滚动训练重选后，拼接终值相对 J01 为 −0.91% / −2.09% 和 −6.52% / −6.68%。八块 PBO 本轮 36 组为 81.43%，累计可复核同窗 163 组为 77.14%，HYPE 仅入篮后 18 组为 55.71%。',
'不再按这组样本微调阈值。保留两项独立观察，已减仓加密篮子的恢复时机，以及 HYPE 上行波动和相对强度能否预测后续实际持仓损益。须等待独立强弱转换与新月份，不能据此要求提高 HYPE 上限。']
method=[
'2021-10-06 至 2026-12-10 共 1300 个共同收益期，以 2025-09-05 收盘分前 982、后 318 期，连续记账且分段重置回撤峰值。加密篮子为 BTC、ETH、SOL 等权对数收益，入篮收盘后增加 HYPE。加密指标按完整 UTC 20 时日线含周末更新。纽约共同收盘仅用当时可见的最后日线，周末盈亏并入下一共同期。HYPE 入篮前不回填，入篮后的价格对照按同一时段。只有两个完整 126 期和一个 252 期窗口可检验单币规则，无独立前瞻。',
'正式 J01 与 JV01 上行均用 252 期配对预热。候选第一组在 J01 上执行；第二组只换 JV01 本金基线并移植相同规则，另列相对各自基线的结果。使用原仓信号、预授权、第三仓 195、351 增强和 345 执行。固定 7.5 万 U 规模，库存延续、现金归位，报净收益复合指数，另做 10 万起连续复利。主压单边 10/30 基点，含资金费，分钟仅估成交。V7 长窗为日损益代理，第三仓含开盘代理。最大回撤按日历日，Calmar 按共同收盘。单币名义按实际模拟收盘库存。',
'入篮前后平均敞口匹配只作事后诊断，最多三次反推。按 13 个历史区间分别撤回，HYPE 另按共同决策月重放。月度分组不等于独立行情。全部按 z2-robustness@1.0.0 与原大增量门槛，保留失败与证据不足。236 条主体和移植路径、584 条稳健性重放、24 条原生。首轮前缀检验长度不一致，归因脚本首次禁用提前恢复时字符串缺空格，两次均保留中止协议并按原冻结规则修复重跑。']
def render():
    sources={q.name:verified(q)for q in (runpath,checks,nativepath,assessment,inp,effects,scan,special,fair)}
    assert all(v['local']['status']==gate.FAIL for v in read_json(checks/'results.json')['results']['diagnostics'].values())
    rr=data(assessment,'summary');sel={(q['key'],q['phase'],q['cost'],q['scenario']):q for q in rr}
    z=dict(np.load(runpath/'paths.npz'));ix={(q['key'],q['cost']):i for i,q in enumerate(data(runpath,'metrics'))if q['scenario']=='normal'}
    traces={c:{k:np.round(z['nav'][ix[k,c]]/z['nav'][ix[j1,c]],9).tolist() for k in probe}for c in cost}
    omitted=data(effects,'counter')
    paired0=data(effects,'pairs')
    hype=[]
    for q in paired0:
        if q['ref']!=j1 or q['phase']!='post' or q['key']not in primary[5:]:continue
        same=lambda r:r['key']==q['key']and r['cost']==q['cost']
        after=lambda n:min([float(r['relative'])for r in omitted if same(r)and r['tag'].startswith('omit')and r['tag'].count('_')==n],default='')
        y=next(r for r in data(effects,'exposure')if same(r))
        hype.append(dict(q,one=after(1),three=after(3),matched=y['relative']if y['ok']=='1'else ''))
    obj=dict(labels=labels,keys=probe,rows=[r for r in rr if r['key']in probe],robust=data(checks,'summary'),native=data(nativepath,'native'),traces=traces,dates=z['dates'].tolist(),vsup=data(checks,'vs_up'),w=data(assessment,'windows'),effect=data(assessment,'decomp'),
        counts=[r for r in data(inp,'counts')if r['key'] in primary],pairs=paired0,peers=data(special,'peers'),hype=hype,restore=[r for r in omitted if r['tag']=='right'],
        signal=[q for q in data(special,'groups')if q['kind']in ('top','bottom','accel','hot','otherbull','otherbear')])
    md=['# JD01–05 / JH01–05 · 双均线背离与 HYPE 波动','',notes[0],'','主 / 压成本。相对终值与两条同窗基线比较。','','|阶段|方案|指数年化|日历最大回撤|相对 J01|相对 JV01 上行|主成本超过10% / 15% / 20%次数|','|---|---|---:|---:|---:|---:|---:|']
    for ph,title in [('all','全期'),('pre','无 HYPE'),('post','有 HYPE')]:
        for k in probe:
            v=[sel[k,ph,c,'normal']for c in cost]
            pair=lambda n:' / '.join(f'{float(t[n]):.2%}'for t in v)
            md+=['|'+title+'|'+labels[k]+'|'+'|'.join(pair(n)for n in ('cagr','dd','relative','vs_up'))+'|'+' / '.join(v[0][n]for n in ('n10','n15','n20'))+'|']
    md+=['','## 解释与证据','']+sum(([v,''] for v in notes[1:]+method),[])
    md+=['## 反证与风险','', '|主成本|匹配组合敞口|延迟一日|去前三|最大正贡献占比|前三占比|126首尾胜出|252首尾胜出|','|---|---:|---:|---:|---:|---:|---:|---:|']
    for q in obj['robust']:
        if q['cost']=='main':
            md+=['|'+labels[q['key']]+'|'+'|'.join(f'{float(q[t]):.2%}' if q[t] and (t!='after3' or int(q['positive'])>=3) else '不足三段' for t in ['matched','delay','after3','top1','top3'])+'|'+q['126-head']+'/10、'+q['126-tail']+'/10|'+q['252-head']+'/5、'+q['252-tail']+'/5|']
    md+=['','## 相对 JV01 上行的额外检验','','|方案|成本|同平均敞口|延迟一天|撤最大段|撤前三段|','|---|---|---:|---:|---:|---:|']
    for q in obj['vsup']:
        md+=['|'+labels[q['key']]+'|'+('主'if q['cost']=='main'else '压')+'|'+'|'.join(f'{float(q[n]):.2%}'if q[n]else '证据不足'for n in ['matched','delay','after1','after3'])+'|']
    md+=['','## HYPE 入篮后专项','','|方案|成本|相对 J01|HYPE 同名义|撤最佳月|撤前三月|HYPE 现金差|SOL 现金差|','|---|---|---:|---:|---:|---:|---:|---:|']
    for q in hype:
        md+=['|'+labels[q['key']]+'|'+('主'if q['cost']=='main'else '压')+'|'+'|'.join(f'{float(q[n]):.3%}' if q[n]!=''else '不足' for n in ['relative','matched','one','three'])+f"|{float(q['HYPE']):.1f}|{float(q['SOL']):.1f}|"]
    md+=['','## 双基线逐一应用（全期）','','|方案|成本|在 J01 上的增量|在 JV01 上的增量|','|---|---|---:|---:|']
    for c,k in product(cost,primary):
        md+=['|'+labels[k]+'|'+('主'if c=='main'else '压')+'|'+'|'.join(f"{float(next(q['relative']for q in paired0 if q['cost']==c and q['key']==k and q['ref']==h and q['phase']=='all')):.2%}" for h in controls)+'|']
    md+=['','## 版本与复核','']+['- '+k for k in [*allkeys,*attr,*read_json(special/'protocol.json')['variants'],*read_json(effects/'protocol.json')['variants'],*read_json(fair/'protocol.json')['variants']]]
    md+=['','冻结工作区执行 python -B -m tools.soxs_template.模块。次序为 z8_jd00_scan、z8_jd01_inputs_r2、z8_jd01_run、z8_jd01_native、z8_jd01_events、z8_jd01_audit、z8_jd05_effects_r2、z8_jd05_match、z8_jd05_hype、z8_jd05_report。首次中止留档，重跑修订版需保留中止协议。独立验证见 verify_jd05.py。']
    doc=HEAD+'<article>'+''.join('<p>'+q+'</p>'for q in notes)+'<h2>口径与边界</h2>'+''.join('<p>'+q+'</p>'for q in method)+'</article><script>const D='+json.dumps(obj,ensure_ascii=False,separators=(',',':'))+';'+JS+'</script></html>'
    atomic_write(assessment/'report.md',('\n'.join(md)+'\n').encode())
    atomic_write(assessment/'state.json',canonical(dict(goal='双均线背离、顶部减仓和底部回补，HYPE专项',decision='十组均未通过，保留J01',keep=j1,versions=specs,evidence=notes,limits=method,next=notes[-1],orders_enabled=False,forward=0)))
    atomic_write(dest/'JD05.html',doc.encode())
    atomic_write(dest/'JD05.binding.json',canonical(dict(sources=sources,html=digest(dest/'JD05.html'),report=digest(assessment/'report.md'),state=digest(assessment/'state.json'),renderer=digest(Path(__file__)))))
    print(dest/'JD05.html')
HEAD="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>JD 与 JH · 双均线背离与 HYPE</title>
<style>body{font:16px/1.65 system-ui;color:#183544;background:#f4f7f8;max-width:1190px;margin:auto;padding:3vw}header{background:#143b46;color:white;padding:24px;border-radius:14px}header b{color:#ffdc94}h1{font-size:clamp(22px,4vw,36px);margin:8px 0}h2{font-size:20px;margin:25px 0 9px}section{overflow:auto}table{width:100%;font-size:14px;font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap;border-collapse:collapse;background:white}td,th{padding:8px;border-bottom:1px solid #dce8ed}td:first-child,th:first-child{text-align:left}th{background:#dce9ee}tr.focus{background:#dff3ec;font-weight:600}tr:hover{background:#fff1da}select{font:inherit;border:1px solid #719aa3;border-radius:7px;background:white;padding:6px;margin:5px}#menu{position:sticky;top:0;background:#f4f7f8;z-index:2;padding:6px 0}small{color:#456273}.good{color:#056951}.bad{color:#a23d1a}article{max-width:950px}summary{cursor:pointer;margin:14px 0}svg{width:100%;background:white;max-height:250px}svg text{font:15px system-ui;fill:#213942}</style><header>J01　/　JD01–05　·　JH01–05<h1>背离出现时，减仓和加回是否值得？</h1><b>加密篮子提前恢复有利，HYPE 单币方向相反。正式 J01 维持原规则。</b><br>2021.10 — 2026.12　·　历史模拟　·　独立前瞻 0</header>
<div id="menu"><select id="c"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="p"><option value="all">全期</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select><select id="k"><option value="0">J01 正式</option><option value="1">JV01 上行</option><option value="2">JD01 右侧恢复</option><option value="3">JD02 提前恢复</option><option value="4" selected>JD03 多周期加密</option><option value="5">JD04 多周期V7</option><option value="6">JD05 两仓联动</option><option value="7">JH01 单币背离</option><option value="8">JH02 下行波动</option><option value="9">JH03 上行波动</option><option value="10">JH04 相对波动</option><option value="11">JH05 下跌加速</option></select></div>
<h2>01　所选方案相对 J01 的复合终值变化</h2>正常执行。下方对照同一方案在两条本金基线上的相对终值。<div id="chart"></div><section id="phase"></section>
<h2>02　完整三仓组合</h2>执行情景仅作用于本节。<select id="x"><option value="normal">原执行</option><option value="delay">晚一天</option><option value="half">部分成交</option><option value="stuck">旧仓受阻</option><option value="thin">薄成交</option><option value="cross5">穿价 5 基点</option><option value="compound">连续复利</option></select>
<section id="main"></section><section id="risk"></section>
<h2>03　正常执行的差额来源</h2>现金差额单位为 U，正值表示比 J01 多赚或少亏。逐仓归属含实际模拟库存延续。另列同一规则移植到 JV01 后相对其自身的变化。<section id="parts"></section><section id="attr"></section>
<h2>04　按所选阶段统计非重叠 Calmar 胜出次数</h2>每档至少 4 个完整窗，首尾两种切法单独核对。表中依次为胜过 J01、胜过 JV01 的次数及总窗数。<section id="wins"></section><h2>05　稳健性及原生窗口</h2>随成本切换。全期非重叠窗口从头计算。第一表相对 J01，第二表相对 JV01 上行，原生期 2026-07-29 至 12-10。<section id="rob"></section><section id="uprob"></section><section id="native"></section>
<h2>06　HYPE 同窗比较</h2>2025-09-05 收盘至 2026-12-10 共 461 个原生日收益。价格变动与三仓收益分列。<section id="prices"></section><select id="g"><option value="0">5 / 21 日</option><option value="1">10 / 42 日</option><option value="2">21 / 63 日</option></select><select id="n"><option>5</option><option>10</option><option>21</option></select> 个共同期 <select id="held"><option value="0">全部</option><option value="1">仅有目标时</option></select><section id="signal"></section>
<h2>07　HYPE 风险预算与机会成本</h2>以下展示入篮后按成本切换的完整观察，现金差为 USDT，月度撤回按主压各自排名交叉取较弱者。<section id="hype"></section><section id="restore"></section><h2>研究判断与边界</h2>"""
JS="""
const $=s=>document.getElementById(s), num=x=>x===''?'—':Number(x).toFixed(2),pc=x=>x===''?'—':(x*100).toFixed(2)+'%',ratio=(u,v)=>Number(v)?pc(u/v):'—';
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
table('phase','方案 对J01 移植后对JV01 J01加密差额 J01第三仓差额',D.keys.slice(2).map(j=>{let a=D.pairs.find(r=>where(r)&&r.key===j&&r.ref===base),b=D.pairs.find(r=>where(r)&&r.key===j&&r.ref!==base);return [lab[j],pc(a.relative),pc(b.relative),num(a.crypto),num(a.third)]}));
table('parts','组合 加密净差 V7净差 第三仓净差 上涨期差 下跌期差 平均加密名义 平均V7名义',D.effect.filter(r=>where(r)&&D.keys.includes(r.key)).map(r=>[lab[r.key],...['crypto','v7','third','in_up','in_down'].map(v=>num(r[v])),pc(r.crypto_gross),pc(r.v7_gross)]));
table('attr','方案 作用仓 限制期数 分离区间 实际调低目标 右侧回补 提前回补 到期解除',D.counts.filter(where).map(r=>[lab[r.key],({crypto:'加密',v7:'V7',hype:'HYPE'})[r.market],r.limited,r.groups,r.cuts,r.right,r.left,r.expired]));
table('wins','组合 126首 126尾 252首 252尾',D.keys.slice(1).map(j=>[lab[j],...D.w.filter(r=>where(r)&&r.key===j).map(r=>r.wins+'、'+r.upwins+' / '+r.count)]));
let q=D.rows.filter(r=>r.cost===c&&r.phase===p&&r.scenario===x);
table('main','组合 年化 终值倍数 对J01 对JV01 日历回撤 超5/10/15/20%次数 最长水下日 ≥20%日 Calmar 夏普 索提诺',q.map(r=>[lab[r.key],pc(r.cagr),num(1+Number(r.total)),pc(r.relative),pc(r.vs_up),pc(r.dd),[r.n5,r.n10,r.n15,r.n20].join(' / '),r.duration,r.days20,num(r.calmar),num(r.sharpe),num(r.sortino)]));
table('risk','组合 尾损 上涨捕获 平均敞口 年换手 预留 峰值压力 加密成交 加密手续费 资金费净额 现金差额',q.map(r=>[lab[r.key],pc(r.cvar95),pc(r.capture),pc(r.gross),num(r.turn),pc(r.reserve),pc(r.peak_pressure),pc(r.fill),num(r.fees),num(r.funding),num(r.cash_diff)]));
table('rob','方案 匹配后 延迟后 去前三 最大占比 前三占比 126胜出 252胜出 邻档 DSR',D.robust.filter(r=>r.cost===c).map(r=>[lab[r.key],pc(r.matched),pc(r.delay),Number(r.positive)<3?'—':pc(r.after3),pc(r.top1),pc(r.top3),r['126-head']+'/10',r['252-head']+'/5',r.near+'/2',pc(r.dsr)]));
table('uprob','方案 对JV01终值 匹配后 延迟后 去最佳 去前三 最大占比 前三占比 邻档',D.vsup.filter(r=>r.cost===c).map(r=>[lab[r.key],pc(r.rel),pc(r.matched),pc(r.delay),pc(r.after1),pc(r.after3),pc(r.top1),pc(r.top3),r.near+'/2']));
table('prices','标的 价格累计 日标准差 上行 下行 最大回撤 单日绝对涨跌≥10%次数',D.peers.map(r=>[r.asset,pc(r.total),pc(r.std),pc(r.u),pc(r.d),pc(r.dd),r.big]));
let signals={top:'顶背离',bottom:'底背离',hot:'上涨加速',accel:'下跌加速',otherbull:'多头无顶背离',otherbear:'空头无底背离'};
table('signal','标的 信号 样本 价格均值 中位数 正收益率 去绝对最大后 J01该腿净贡献',D.signal.filter(r=>r.cost===c&&r.n===$('n').value&&r.scale===$('g').value&&r.nonzero===$('held').value).map(r=>[r.asset,signals[r.kind],r.count,pc(r.mean),pc(r.median),pc(r.win),pc(r.exbest),pc(r.net)]));
table('hype','方案 平均名义 对J01 等HYPE名义后 HYPE损益差 SOL损益差 组合差 撤最大月 撤前三月',D.hype.filter(r=>r.cost===c).map(r=>[lab[r.key],pc(r.hype),pc(r.relative),pc(r.matched),num(r.HYPE),num(r.SOL),num(r.cash),pc(r.one),pc(r.three)]));
table('restore','方案 提前恢复相对只等右侧',D.restore.filter(r=>r.cost===c).map(r=>[lab[r.key],pc(1/(1+Number(r.relative))-1)]));
table('native','方案 原生累计 日历回撤 加密成交 V7成交 第三仓成交',D.native.filter(r=>r.cost===c).map(r=>[lab[r.key],pc(r.total),pc(r.dd),pc(r.crypto_fill),pc(r.v7_fill),pc(r.third_fill)]));
}
for(let k of ['c','p','k','x','n','g','held'])$(k).onchange=render;render();"""
if __name__=='__main__':render()
