"""WX40–41. Bound evidence, offline decision dashboard and forward observation schema."""
from .z8_wx40_assets import *
from tools.data_center.storage import atomic_write,canonical
from .z8_wx38_report import render,sel
TEXT="""# WX40 与 WX41　让价的代价与五行评价的用途

保留正式 J01。最有用的结论是把退出能力和让价的净收益拆开。水可以提示旧仓积压，不能单独决定卖价。五行用于审核一项干预的代价，未取得自动择时资格。

## WX40A　换仓时能兑现多少

观察窗从 2021-10-06 到 2026-12-10。以 2025-09-05 共同收盘为界，无 HYPE 982 期，有 HYPE 318 期。账户沿用 75,000 U 固定执行规模，三仓和余量连续，收益指数逐期复合。主压单边费用 10／30 基点，参与率上限 1%／0.5%，含模拟资金费。纽约共同收盘和已完成的 UTC20 日线决策，加密按北京时间 08 时首挂及原 345 规则处理后续阶段。分钟只估成交。V7 用日收益与目标代理，第三仓用开盘代理。均为历史模拟。

同日同时有加密买入与减仓任务，固定原始卖单，对比原价与向该报价阶段开始价上方一跳靠近 25% 或 100%，按整跳截断。100% 是边界检验。未模拟真实队列或保证挂单一定可被接受。下表只算这些换仓卖单到下一共同收盘的名义兑现率，不能与所有减仓的配平口径混用。

|主成本，J01 原单|兑现率|补上原缺口|共同成交价差 U|多成交损益 U|资金费差 U|合计 U|三仓重跑终值差|
|---|---:|---:|---:|---:|---:|---:|---:|
|原价|86.87%|0|0|0|0|0|0|
|D25|92.85%|45.50%|−1,391|+2,932|+23|+1,564|+2.23%|
|最近一跳|98.09%|85.44%|−4,949|+2,613|+35|−2,301|−3.54%|

357 个换仓决策日中 83 天有余量，D25 让其中 30 天多成交。逐日合并后有 25 天净赚、184 天净亏，其余近零。以两方案各自卖出均价分配共同成交和增量，按收盘估值并扣手续费。U 数是固定原单的跨期加总，用于解释来源。组合终值则按新路径重新计算，二者不能相加。压力成本下 D25 为 +1,226 U、+1.71%，最近一跳为 −2,586 U、−3.86%。J01、JV04、JD03 及后两者合用的四种底座，都出现了兑现提高而边界方案净值更低的现象。

## WX40B　能否提前知道什么时候值得让价

从 2023-10-09 共同收盘起，向后检验 796 期。每 126 期用切点前已成熟的同一底座原单记录重估，以净差除以请求额作为标签，按请求额加权，取主压预测的较低值，正值才允许 D25。周期用加密和半导体等权对数价格形成的指数和 21／63 均线。增强模型另加滞后一期的短中长波动、上下行不对称、价格推进效率、标准化动量和 J01 已结算的五项状态。岭惩罚 0.2，两个成本共用开关。表中数字为该检验期相对同一底座原价的终值变化，延迟与同样延迟的原价比较。

|J01 方案|覆盖原换仓日|主／压|无 HYPE 主／压|有 HYPE 主／压|晚一期 主／压|
|---|---:|---:|---:|---:|---:|
|固定 D25 或历史均值|227|+1.42%／+1.06%|+0.71%／+0.44%|+0.70%／+0.61%|−0.99%／−1.26%|
|仅周期|158|+1.68%／+1.37%|+1.16%／+0.88%|+0.52%／+0.48%|−0.56%／−0.84%|
|周期加五行与势能|118|+1.30%／+1.10%|+0.79%／+0.61%|+0.50%／+0.49%|−0.25%／−0.51%|

周期相对固定 D25 全段仅多 0.26%／0.31%，后段反而少 0.19%／0.13%。六个完整 126 期中，周期方案只有三个窗口在双成本下相对原价明显为正。JV04 底座上仅周期为 +1.74%／+1.43%，加五行与势能后为 +1.24%／+1.04%，延迟也都转负。未见复杂模型有稳定增量。主压两模型使用的原单均属已见历史。延迟重放只平移开关，不重新学习。分块最后 40 期不足计算 63 期分位数，首轮失败存档，修订版分块仅列净差，尾段仍计入总收益。延迟表的原单覆盖和影子损益仅供正常时点对照。

## WX41　撤销贡献和跨币验证

按两档成本原单日净差中较低一项排序。前三个决策日的主成本贡献分别是 2024-11-25 的 +872 U、2023-12-27 的 +553 U 和 2026-08-27 的 +315 U，均来自 SOL 普通减仓。撤销相应日期的让价后，从开账重放所有库存、费用和资金反馈。每项均相对同底座的原价。

|撤销方式|J01 主／压|JV04 主／压|
|---|---:|---:|
|不撤销 D25|+2.23%／+1.71%|+2.31%／+1.75%|
|撤销第一天|+0.99%／+0.65%|+1.12%／+0.74%|
|撤销前三天|−0.09%／−0.38%|−0.05%／−0.38%|
|撤销前三个 21 期块|−0.07%／−0.36%|−0.02%／−0.35%|
|仅周期，撤销前三天，796 期|−0.62%／−0.71%|−0.60%／−0.70%|
|SOL 保持原价，其他币 D25|+0.052%／−0.016%|+0.028%／−0.044%|

J01 仅撤前三日，前段 −0.38%／−0.60%，后段 +0.29%／+0.22%。主成本 SOL 同单贡献 1,473 U，占净增约 94%，压力成本约占全部。发现集中后追加四币逐一恢复原价的检验，资产仍在篮中。仅 SOL 恢复原价后，前段 −0.17%／−0.16%，后段 +0.22%／+0.15%。这是事后反证，不能反过来指定 SOL 特例。没有 HYPE 的早段和含 HYPE 的后段同时存在行情差异，不能把变化归因于 HYPE 本身。

## 主要候选的五项职责

TABLE

主／压并列。回撤按日历净值。相对终值指全窗末值比率减一，不是年化。W 为 D25，B 为 J49 限制新增，F 为 JV04 上行配额，T 为 WX34 广泛利润保护，E 为 JD03 多周期防守，字母连用代表组合。WF 是 JV04 加 D25，滚动训练另行标记。

水在固定指令上确有兑现价值，但全窗 D25 延迟时 −1.49%／−1.74%，半量成交时 +1.23%／+1.02%，换仓阻塞时没有增益。主成本下新仓先成的压力峰值与 J01 同为 96.98%，该数是压力代理，无法换算为真实强平概率。

木与火看修复和扩张日的每期平均相对对数收益。WF 主成本 21／63 周期，修复由前段 +0.71 基点变成后段 −1.16，扩张由 −0.32 变成 +5.02。改为 42／126，修复又变为 −0.61 和 +4.98。扩张时的增长优势不能直接解释为恢复能力。

土看水下负担，金看最差 5% 共同收益期的平均损失。主成本 T 的等平均名义尾损改善前后为 0.25 和 0.60 个百分点，但全窗终值少 36.71%。E 等名义后的尾损改善前段约 0.052 个百分点，后段恶化 0.20 个百分点。匹配采用同比缩放 J01 净收益的诊断，未模拟重新成交。不同干预的保护不能机械相加。

WX38 原 32 组八块 PBO 为 91.43%。WF 的前三正贡献阶段占 66.34%／73.92%，压力成本前段终值仍落后 0.44%。WF 的历史收益领先不足以替代可靠的抗过拟合证据。新滚动族未完成独立前瞻、全族准入与真实成交校验，不能沿用旧族统计量取得资格。

## 研究决策

保留 J01 和四币统一规则。停止从同一历史调让价比例。优先补充冻结后的独立换仓观察，保留原单和影子报价并核实成交、积压、资金费与新仓压力。前瞻样本为零，无真实委托，无新增正式候选。"""
GUIDE="""# 五行评价 v0.4　先确定可改变的部分

对每项措施依次记录现有能力、当时有权限改变的余量、实际兑现、净代价和跨期稳定性。任一项缺失时保留观察。各项分开评价，无统一加权，禁止用模拟多成交释放真实预算。

|职责|观察什么|可执行的研究意见|否决条件|
|---|---|---|---|
|水|同单退出、余量和可收回资金|优先核实未平和实际成交|让价侵蚀净收益或单币集中|
|木|修复期允许恢复与实际参与|分开记录首次参与、恢复失败、风险限制|对快慢周期敏感，不加快回补|
|火|扩张期有效敞口和净贡献|与同等名义和可用额度比|收益只在单一行情出现|
|土|水下负担、深回撤天数和恢复|估算保险代价，保留现有安全限制|为留存利润牺牲过多上涨|
|金|尾损和联合退出压力|先核实同敞口保护和重复防守|等名义失效或扩大其他关键风险|

判据按两成本、入篮前后和快中慢周期逐项检查。水另用原单与全路径双重归因。木火用阶段贡献作诊断，不把阶段收益当作可调仓余量。土金结合等名义与恢复期。允许把一个方向否决，不能仅凭某项改善推导下一项必然受益。职责证据不能代替正式验收。"""
HTML="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>WX40–41 · 同单兑现与五行诊断</title><style>body{margin:0 auto;max-width:1080px;background:#f5f6f2;color:#172e39;font:16px/1.7 system-ui;padding:20px}header,article{background:#fff;border-radius:14px;padding:3%;margin:12px 0}header{background:#133343;color:white}h1{font-size:clamp(22px,4vw,36px)}h3{margin-top:28px;color:#065c59}section{overflow:auto}select{padding:10px;margin:3px;border-radius:6px}table{width:100%;text-align:right;border-collapse:collapse;font-size:14px;white-space:nowrap}td{padding:7px;border-bottom:1px solid #d5e3df}tr:first-child{background:#dcece6;font-weight:bold}td:first-child{text-align:left}small{color:#5b716c}svg{width:100%;display:block}b{color:#0b796d}i{color:#ad492a;font-style:normal}</style><header>QUANT · WX40 / WX41　　历史研究　｜　只读<h1>多成交的钱，值不值得让价？</h1>通过同单比较、三仓重放和撤销贡献事件，判断流动性改善的实际价值。</header><article>
<select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select>
<select id="phase"><option value="all">全历史</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select>
<select id="base"><option value="J">J01 底座</option><option value="F">JV04 底座</option></select>
<select id="band"><option>21</option><option>5</option><option>42</option></select> 期快线（五行表）
<h3>换仓卖单相对原价的累计净差</h3><div id="line"></div><small>固定原始指令，单位 U。蓝绿为 D25，橙色为最近一跳。曲线不计后续仓位反馈。</small><section id="sales"></section><h3>撤销让价后的三仓相对终值</h3><section id="omit"></section><small>指定底座全程参与。各币撤销只改变该币的换仓卖价。</small><h3>从 2023-10-09 起的滚动检验</h3><section id="walk"></section><small>同一底座。无 HYPE 部分从第 504 期开始。回撤为本段日历最大回撤。延迟列按同样延迟的原价计算。</small>
<h3>候选与正式 J01 对照</h3><section id="cards"></section><small>本表始终相对 J01。水为配平减仓及时率差，木、火为相应阶段每期平均净对数差，土、金为水下均方根和尾损的改善，五项单位均为基点，正值有利。切换周期只改变木火归因。</small></article><article>NOTES</article><article>GUIDE</article><script>
const d=DATA,$=id=>document.getElementById(id),num=n=>Number(n).toFixed(2),pct=n=>num(100*n)+'%',delta=n=>Math.abs(n)<1e-9?'0':(n>0?'<b>+':'<i>')+pct(n)+(n>0?'</b>':'</i>'),tbl=(id,rows)=>$(id).innerHTML='<table>'+rows.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</table>';
function draw(){const c=$('cost').value,p=$('phase').value,k=$('base').value,b=$('band').value,ok=x=>x.phase===p&&x.cost===c,fit=x=>ok(x)&&x.base===k,[l,h]=p==='pre'?[0,982]:p==='post'?[982,1300]:[0,1300],s=d.series[c+k].map(r=>r.slice(l,h+1).map(x=>x-r[l])),lo=Math.min(...s.flat()),hi=Math.max(...s.flat()),y=x=>158-134*(x-lo)/(hi-lo);
$('line').innerHTML='<svg viewBox="0 0 850 190"><path stroke="#888" d="M60 '+y(0)+'H840"/>'+s.map((r,i)=>'<polyline fill="none" stroke-width="1.8" stroke="'+['#087068','#d76528'][i]+'" points="'+r.map((v,j)=>[60+775*j/(h-l),y(v)].join(',')).join(' ')+'"/>').join('')+'<text x="0" y="24">'+Math.ceil(hi)+'</text><text x="0" y="162">'+Math.floor(lo)+'</text><text x="60" y="184">'+d.ds[l]+'</text><text x="740" y="184">'+d.ds[h]+'</text></svg>';
tbl('sales',[['方案','原兑现','新兑现','让价 U','多成交 U','资金费 U','净差 U','组合终值差'],...d.sales.filter(fit).map(x=>[x.step=='25'?'D25':'最近一跳',pct(x.before/x.request),pct(x.after/x.request),...['price','extra','funding','net'].map(t=>num(x[t])),delta(+x.relative)])]);
tbl('omit',[['撤回对象','撤回前','撤回后','撤回后回撤'],...[...d.omit,...d.asset].filter(x=>fit(x)&&x.test!='cycle3').map(x=>[x.omit||({best1:'最大一天',best3:'前三天',best3block:'前三块'})[x.test],delta(+x.original),delta(+x.relative),pct(x.dd)])]);
tbl('walk',[['方案','覆盖换仓日','终值差','相对固定','延迟','回撤'],...d.walk.filter(x=>fit(x)&&x.case=='normal'&&x.mode!='never').map(x=>[({always:'固定 D25',mean:'均值',cycle:'周期',full:'周期与五行势能'})[x.mode],x.mandates,delta(+x.relative),delta(+x.vsAlways),delta(+d.walk.find(v=>fit(v)&&v.case=='delay'&&v.mode===x.mode).relative),pct(x.dd)])]);
tbl('cards',[['版本','年化','终值差','最大回撤','≥15% 次数','水','木','火','土','金'],...d.cards.filter(x=>ok(x)&&x.band===b&&x.base==='J').map(x=>{let a=d.stats.find(t=>ok(t)&&t.key===x.key);return [x.key,pct(a.cagr),delta(+a.relative),pct(a.dd),a.n15,...['water','wood','fire','earth','metal'].map(t=>num(1e4*x[t]))]})])}
for(let id of ['cost','phase','base','band'])$(id).onchange=draw;draw()</script></html>"""
def run():
    packs=[U,V,Y,L41]
    seals={t.name:verified(t)for t in packs};metrics=sel(data(B,'metrics'),case='normal')
    Z.mkdir(exist_ok=True);p=read_json(Y/'protocol.json')
    p.update(strategy_id='Z8.WX40-41-guide',strategy_version='0.4.0',data_visibility=dict(parent=seals.copy(),previous=verified(B),script=digest(Path(__file__))))
    freeze(Z,p)
    rowsave(Z,'observation.csv',[dict(schema='WX41-observe@0.1.0',unit='daily decision x asset x task',scope='no private identifiers',fields='decision,coin,flat,phase,request,first_limit,passive25,actual_fill,actual_vwap,remaining,shadow_fill,fee,funding,net_shadow,next_mark,old_pending,new_first,verified',forward=0)])
    rowsave(Z,'reference.csv',[v for v in metrics if v['key']in [label(k)for k in subset]])
    rowsave(Z,'robustness.csv',data(B,'check'))
    rowsave(Z,'execution.csv',data(X,'summary'))
    finish(Z,dict(orders=False,forward=0,qualified=0));seals[Z.name]=verified(Z)
    table='|版本|年化主／压|日历最大回撤|15% 回撤次数|相对 J01 终值|\n|---|---:|---:|---:|---:|\n'
    for i in subset:
        pair=[sel(metrics,cost=c,phase='all',key=label(i))[0]for c in cost]
        table+='|'+label(i)+'|'+'|'.join('／'.join(q[t]if t=='n15'else format(float(q[t]),'.2%')for q in pair)for t in ['cagr','dd','n15','relative'])+'|\n'
    note=TEXT.replace('TABLE',table.rstrip())
    report=note+'\n\n## 冻结版本与配置\n\n基线 '+j1+'。\n\n'
    for f in [U,dest('wx40-value'),V,Y,L41,Z]:
        u=read_json(f/'protocol.json');report+=u['strategy_id']+'@'+u['strategy_version']+'　'+'、'.join(k+' = '+v if isinstance(v,str)else k for k,v in u['variants'].items())+'\n\n'
    state=dict(goal='检验同一任务实际能影响的边际收益和可迁移性',baseline=j1,completed=list(seals),evidence=seals,orders_enabled=False,forward=0,qualified=[],
      verified='原价逐单复现。让价25%提高历史兑现。最近一跳让价侵蚀净值。',negative='周期与五行预测未稳胜固定版，前三日撤回翻负，SOL贡献集中。',watch=['WX06-D25','WX38-WF'],standard='v0.4',
      limits='独立事件少，前瞻零，成交为历史模拟。',next='按 observation.csv 保存新换仓事件，核实旧仓退出、让价成本、资金费和新增压力。暂不改价。')
    atomic_write(Z/'report.md',report.encode());atomic_write(Z/'standard.md',GUIDE.encode());atomic_write(Z/'state.json',canonical(state))
    ds=np.load(study/'clock.npz')['dates'].tolist();r=data(U,'daily')
    lines={c+k:[np.r_[0.,np.cumsum([float(x['net'])for x in sel(r,cost=c,base=k,step=n)])].round(6).tolist()for n in [25,100]]for c,k in product(cost,['J','F'])}
    bundle=dict(series=lines,ds=ds,sales=data(U,'summary'),walk=data(V,'summary'),omit=data(Y,'replay'),asset=data(L41,'omission'),cards=data(Y,'roles'),stats=data(Z,'reference'))
    doc=HTML.replace('NOTES',render(note)).replace('GUIDE',render(GUIDE)).replace('DATA',json.dumps(bundle,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    root=cat(Z);atomic_write(root/'WX40-41.html',doc.encode());atomic_write(root/'WX40-41.binding.json',canonical(dict(seals=seals,code=digest(Path(__file__)),html=digest(root/'WX40-41.html'),report=digest(Z/'report.md'),state=digest(Z/'state.json'),standard=digest(Z/'standard.md'))))
    print(root,len(doc))
if __name__=='__main__':run()
