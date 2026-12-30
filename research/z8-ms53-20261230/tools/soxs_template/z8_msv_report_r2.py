"""MS53–62. Read-only evidence, reproducible charts and decision register."""
from .z8_msv_recheck import *
from .z8_msv_post_r2 import V
from html import escape
def write(path,text):
    raw=text.encode()
    if path.exists():assert path.read_bytes()==raw
    else:atomic_write(path,raw)
def nm(k):
    return {'D':'MS02','A':'MS01','41':'MS02','R':'正式 R','JLR96':'JLR96'}.get(k,'MS'+k)
def figure(tags):
    page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>MS53–62 V7 分腿审批十轮复核</title><style>body{font:16px/1.75 system-ui,sans-serif;margin:auto;max-width:1160px;padding:24px 5% 66px;background:#f3f6f6;color:#122f42}h1{font-size:clamp(22px,4vw,36px)}h2{font-size:22px;margin-top:32px}.card{background:white;padding:15px 18px;border-radius:10px;overflow:auto;border:1px solid #d8e6e6}table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}td,th{padding:8px 10px;white-space:nowrap;text-align:right;border-bottom:1px solid #e2ebeb}td:first-child,th:first-child{position:sticky;left:0;background:white;text-align:left;color:#006b65}select{font-size:15px;border-radius:6px;border:1px solid #acbfbd;padding:7px;color:#214b51;margin:3px}small{color:#557282}#s{font-weight:650;color:#006f68;margin:13px 2px}svg{min-width:640px;width:100%}</style><body>
    <small>MS53–62　／　历史模拟　／　2026-12-10 截点</small><h1>V7 分腿限额有没有保住收益？</h1><div class="card">
    <select id="k" aria-label="策略">"""
    keys=['61','D','29','44','51','46b','R','JLR96',*[k for k in centers if k!='61'],'62b']
    choices=''.join('<option value="'+k+'">'+nm(k)+'</option>'for k in keys)
    page+=choices+"""</select><select id="ref" aria-label="参照"><option value="D">对 MS02</option><option value="29">对 MS29</option><option value="44">对 MS44</option><option value="51">对 MS51</option><option value="R">对 R</option><option value="JLR96">对 JLR96</option></select><select id="cost" aria-label="成本"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="win" aria-label="区间"><option value="full">主窗</option><option value="pre">入篮前</option><option value="post">入篮后</option></select>
    <select id="mode" aria-label="曲线"><option value="rel">相对收益</option><option value="dd">共同收盘回撤</option></select><div id="s"></div><div id="plot"></div><small>绿色为所选策略。相对收益在零线上方代表领先。切换回撤后，橙线表示对照。图按共同收盘重新计算，表内最大回撤另含周末。</small></div>"""
    curves={c:{k:np.round(np.log(get(c,k)['nav']),9).tolist()for k in keys}for c in COST}
    js="""const $=id=>document.getElementById(id);
    function draw(){
      const c=raw[$('cost').value],v=c[$('k').value],w=c[$('ref').value],[l,h]=spans[$('win').value];
      let base=$('mode').value=='rel';function underwater(a){let peak=a[l];return a.slice(l,h+1).map(z=>{peak=Math.max(peak,z);return 100*Math.expm1(z-peak)})}
      let ref=base?[]:underwater(w);
      const r=base?v.slice(l,h+1).map((t,i)=>100*Math.expm1(t-w[i+l]-v[l]+w[l])):underwater(v);
      const lo=Math.min(-1,...r,...ref),hi=Math.max(1,...r),X=i=>64+865*i/(h-l),Y=t=>20+208*(hi-t)/(hi-lo);
      $('s').textContent=dates[l]+' 至 '+dates[h]+(base?'　相对终值 '+(r.at(-1)>0?'+':'')+r.at(-1).toFixed(2)+'%':'　收盘最大回撤 '+(-Math.min(...r)).toFixed(2)+'% 与 '+(-Math.min(...ref)).toFixed(2)+'%');
      let g='<svg viewBox="0 0 990 276" role="img" aria-label="相对财富曲线">';
      for(const t of [lo,0,hi])g+='<path stroke="'+(t===0?'#8ba4ae':'#e4eeee')+'" d="M64 '+Y(t)+'H929"/><text x="2" y="'+(Y(t)+4)+'" font-size="12">'+t.toFixed(1)+'%</text>';
      for(let i=0;i<=4;i++){let d=Math.round(i*(h-l)/4);g+='<text x="'+X(d)+'" y="258" text-anchor="middle" font-size="13">'+dates[l+d]+'</text>'}
      if(!base)g+='<polyline fill="none" stroke="#c57431" stroke-width="1.8" points="'+ref.map((t,i)=>X(i).toFixed(1)+','+Y(t).toFixed(1)).join(' ')+'"/>';
      $('plot').innerHTML=g+'<polyline fill="none" stroke="#007b73" stroke-width="2" points="'+r.map((t,i)=>X(i).toFixed(1)+','+Y(t).toFixed(1)).join(' ')+'"/></svg>'}
    for(const k of ['k','ref','cost','win','mode'])$(k).onchange=draw;draw()"""
    return page+''.join(tags)+'<script>const raw='+json.dumps(curves)+',dates='+json.dumps(dates)+',spans='+json.dumps(spans)+';'+js+'</script></body></html>'

def report():
    seals={q.name:valid(q)for q in [B,C,Y,*map(folder,centers),G,E,U,T,Q,Z,V]}
    assert len(seals)==20
    CAT.mkdir(parents=True,exist_ok=True)
    md=['# MS53–62　三仓分腿限额的十轮回测与复核'];sheet=[]
    def say(x):md.append(x);sheet.append('<p>'+escape(x)+'</p>')
    def head(x):md.append('## '+x);sheet.append('<h2>'+escape(x)+'</h2>')
    def tbl(cols,lines):md.append(h.prev.tablemd(cols,lines));sheet.append(h.prev.tablehtml(cols,lines))
    def dual(items,column,fmt='.2%',**conditions):
        x=[next(v[column]for v in items if v['cost']==c and all(v[n]==w for n,w in conditions.items()))for c in COST]
        return '／'.join(format(float(r),fmt)if r else '—'for r in x)
    values=rec(Q/'metrics.csv')
    def display(k,field,ph='full',fmt='.2%'):return dual(values,field,fmt,key=k,phase=ph)
    def lower(k,ph):
        return f"{min(float(v['calmar'])for v in values if v['key']==k and v['phase']==ph):.3f}"
    def readat(sub,stem):return [r for c in COST for r in rec(sub/f'{stem}-{c}.csv')]
    main=['D','29','44','51','46b','R','JLR96',*centers,'62b']
    line=['D','29','44','51','R','JLR96','53','54','61','62','62b']
    deep=picks()
    perf=rec(T/'performance.csv')+rec(Z/'performance.csv')+pick(readat(V,'performance'),ref='D')
    stress=rec(T/'pressure.csv')+rec(Z/'pressure.csv')+[v|dict(stress=v['mult'])for v in pick(readat(V,'pressure'),ref='D')]
    def cp(k,n='relative',case='stuck',fmt='+.2%'):return dual(perf,n,fmt,key=k,case=case)
    def risk(k,n='peak',stage='fixed',case='stuck',power='1.3',fmt='.2%'):return dual(stress,n,fmt,key=k,case=case,stage=stage,stress=power)
    say('预先指定的十轮中，MS61 的较低 Calmar 最高，仍低于 MS29 和 MS51。MS54 更能抵御旧仓阻塞，趋势收益损失也更大。没有方案通过晋升验收。保留 MS02 为研究母版。')
    say('2021-05-03 至 2026-12-10 共 1,409 个共同收益期。固定 75,000 U 执行，收益指数复合。双数依次为主／压力成本，单边 10／30 基点。Calmar 用共同收盘，比较两档中较低的值。回撤按含周末的日历净值统计。以下均为历史模拟。')
    head('一　十轮逐项复核')
    tbl(['轮次','版本','改动','较低 Calmar','全窗终值差','无 HYPE','有 HYPE','延迟一期'],[
       [str(i+1),nm(k),roles[k],lower(k,'full'),*[display(k,'relative',ph,'+.2%')for ph in ('full','pre','post')],cp(k,case='single')]for i,k in enumerate(centers)])
    say('每轮从同一 MS02 出发，先冻结方案，再跑两档成本的正常成交、换仓阻塞和延迟一期，复核净值、调拨与压力，写入独立 review.md 后开始下一轮。表中终值差均相对同一情景的 MS02。只有最后两轮叠加 MS29。')
    head('二　与原候选及正式版本的同窗比较')
    tbl(['组合','历史净年化','最大回撤','主／压 Calmar','较低值','≥20% 次数','≥20% 天数','平均名义','年换手'],[
       [nm(k),display(k,'cagr'),display(k,'dd'),display(k,'calmar',fmt='.3f'),lower(k,'full'),display(k,'n20',fmt='.0f'),display(k,'d20',fmt='.0f'),display(k,'gross'),display(k,'turn',fmt='.2f')]for k in main])
    for ph,name in [('pre','入篮前 1,091 期'),('post','入篮后 318 期')]:
        tbl([name,'净年化','最大回撤','较低 Calmar','相对 MS02 终值','相对 MS29','相对 MS51','相对 R','相对 JLR96'],[
           [nm(k),display(k,'cagr',ph),display(k,'dd',ph),lower(k,ph),*[display(k,b,ph,'+.2%')for b in ['relative','29','51','R','JLR96']]]for k in line])
    say('按 2025-09-05 共同收盘拆分，仓位、仓龄和义务连续。首段含 109 期历史代理。时间分段混合了市场环境和成分变化。入篮后 MS61 主成本终值比 MS02 低 1.03%，压力成本高 0.23%，两档均低于 MS29。MS62b 为原邻域中的事后观察项，独立列示。')
    head('三　V7 分腿后的钱去了哪里')
    say('重放两本各 30% 的做空 SOXS 模块与一本 40% 的方向模块。按上期收盘和次期开盘的实际模拟单位重建隔夜及日内损益。融资、组合覆盖和调拨单列，逐日加总与 MS02 原 V7 毛收益差低于十亿分之一 U。关闭新规则后，两档完整组合逐字段相同。')
    say('做空 SOXS 与做多 SOXL 都可能增加半导体上涨敞口。同一工具按有符号名义合并，V7 外层按工具批准，内部三本账用于归因。已完成日线决定倍率，后续只用实际交易工具归属收益。当前目标为零的工具保持原倍率。公共融资及调拨按原申请绝对名义分摊。重算外层逐工具调拨费用，内层原始模拟订单不重新排队，内部换手沿用原口径，表中换手是估计值。')
    say('加密在途、V7 结转和第三仓未平义务持续占用风险额度。保留原 V7 95% 和加密申报 80% 审批，主档共用 90% 新增上限。基础与增强按原批准前的倍率分解。增强恢复和主动压缩存量分别试验首次约 2.5 个压力点、连续 5 点的步长，未成交的减仓不释放预算。')
    cash=rec(T/'cash.csv')
    tbl(['后段净差 U','加密','V7 合计','SOXS','SOXL','V7 调拨费净差','第三仓','全组合'],[
        [nm(k),*[dual(cash,n,'+,.0f',key=k,phase='post',case='normal')for n in ['coin','semi','soxs','soxl','fee','third','net']]]for k in ['29','44','51',*centers]])
    say('SOXS、SOXL 和调拨费已在 V7 合计中。固定规模金额可相加，指数终值按复合路径另计。MS61 后段主成本 V7 多赚约 120 U，同期加密与第三仓分别少赚约 231 和 462 U。')
    head('四　新仓先成交与旧仓积压')
    tbl(['换仓阻塞','申报后峰值','决策峰值','固定收盘峰值','调出盈亏前峰值','1.3 倍超限期','1.5 倍超限期','阻塞终值差'],[
        [nm(k),risk(k,stage='submission'),risk(k,stage='decision'),risk(k),risk(k,stage='equity'),risk(k,'hits',fmt='.0f'),risk(k,'hits',power='1.5',fmt='.0f'),cp(k)]for k in main])
    say('按原严重冲击向量的 1.3 倍模拟两核同步受损。加密 52%、半导体杠杆工具 58.5%、SPY 19.5%，冲击后按冻结分档计算 1.05 倍维持保证金。第三仓假设下跌 45%、维持率 15%。不同倍数只改变双核心冲击。达到 100% 表示此模型的风险余量耗尽，并非实盘强平概率。')
    say('阻塞场景允许加密新买而不卖出正在轮换的旧仓。所有中心方案在正常与阻塞的固定规模收盘均未超限。但在 2024-02-29 减仓半量情景下，MS61 决策时已有义务为 100.21%／100.30%，MS54 约为 98.43%／98.40%。相同日期跨情景不能重复算成独立危机。')
    op=rec(Z/'order.csv')
    tbl(['同批成交 · 阻塞','同时买入及申请减仓','减单未完或先买','有买入的峰值','全部时点峰值','买入时超限期'],[
       [nm(k),*[dual(op,v,fmt,key=k,case='stuck')for v,fmt in [('swap','.0f'),('overlap','.0f'),('buyPeak','.4%'),('peak','.2%'),('onBuys','.0f')]]]for k in deep])
    say('顺序检验固定同一申报价格，把同批已模拟成交买入移到卖出前，保留第三仓义务和 V7 名义。未卖完与已卖完但买入时间更早分开记录，同分钟无法排序另计。这一上界不复原分时权益。')
    tbl(['相对 MS02 终值','晚一期','换仓阻塞','加密减半','第三仓减半','去布油','原生 94 期'],[
       [nm(k),*[cp(k,case=v)for v in ('single','stuck','half','half3','exOil','native')]]for k in ['29','44','51','R','JLR96',*deep,'62b']])
    say('执行情景取 2021-10-06 后 1,300 期。独立原生重开从 2026-07-29 开始，合约成交仍为模拟，只有 94 期。前两轮和按已冻结风险门槛筛出的主档首名接受加测，其他中心的常规、阻塞、延迟与未完成验证单列。')
    head('五　收益代价与五行复核')
    cyc=rec(Q/'cycle.csv');five=rec(Q/'five.csv')
    tbl(['后段相对 MS02','木 · 修复','火 · 扩张','衰减','下行','土 · 水下均方根差','金 · 尾损差','水 · 减仓及时率差'],[
       [nm(k),*[dual(cyc,n,'+.3%',key=k,phase='post',band='21')for n in ['wood','fire','fade','decline']],*[dual(five,n,'+.3%',key=k,phase='post')for n in ['earthDiff','metalDiff','waterDiff']]]for k in ['29','44','51',*centers]])
    say('前四列以事前完成的 21／63 期市场状态归属下一期对数超额，另存 5／21 和 42／126。土与金以负值为好。水按共同减仓任务配平。MS53 入篮后在扩张期累计少约 1.99%／1.75% 的对数收益；MS61 在修复、衰减阶段弥补了一部分，扩张和下行仍损失。')
    head('六　等敞口与关键时段撤回')
    eq=readat(U,'matched')+pick(readat(V,'matched'),ref='D')
    legs=rec(Q/'legs.csv')
    cut=readat(U,'withdraw')+readat(V,'withdraw')
    def removed(k,code):
        return '／'.join(next((format(float(v['relative']),'+.2%')for v in cut if v['key']==k and v['cost']==c and v['case']==(code if code=='crisis'else c+code)and v['phase']=='full'),'不足')for c in COST)
    tbl(['对 MS02','平均名义差','等总名义终值差','匹配后左侧 Calmar','匹配后母版 Calmar','原份额内逐仓配平'],[
        [nm(k),*[dual(eq,q,fmt,key=k,phase='full')for q,fmt in [('gap','.3%'),('relative','+.2%'),('cm','.3f'),('otherCM','.3f')]],dual(legs,'relative','+.2%',key=k,ref='D',phase='full')if k in centers else '另列总额'] for k in deep+['62b']])
    say('先缩减平均名义较高一方的申请再完整审批与成交，最多迭代四次，平均名义差的目标为 0.1 个百分点。逐仓匹配是按原各仓净贡献重标的归因。总名义相同未必意味着风险相同，缩减母版也会改变触发、调拨与成交。')
    con=rec(Q/'concentration.csv')
    tbl(['对 MS02','最大段占比','前三段占比','有效正段','撤最大段','撤前三段','撤 2024 年 11 月'],[
       [nm(k),*[dual(con,q,fmt,key=k,ref='D',group='block')for q,fmt in [('top1','.2%'),('top3','.2%'),('effective','.2f')]],*[removed(k,t)for t in ('1','3','crisis')]]for k in deep]+[['MS62b','事后诊断','事后诊断','事后诊断',*[removed('62b',t)for t in ('1','3','crisis')]]])
    say('沿用 109 期代理段与 13 个历史区段。按两档成本分别排序正对数贡献，指定区间切回 MS02 后重演后续路径。库存和义务不清零，未使用的恢复计数暂停。最大和前三段门槛为 30% 和 60%。MS61 的最大段是 2026-04-08 至 07-09。63 与 126 期移动区块配对重抽样各 2,000 次，MS61 的 126 期口径主成本相对终值 95% 区间约为 −6.05% 至 +6.63%，压力成本为 −4.00% 至 +8.72%。')
    head('七　跨窗口与反复试验')
    win=rec(Q/'windows.csv')+[v|{'key':'62b'} for v in readat(V,'windows')]
    def rate(k,b,n,t):
        return '／'.join(str(v['wins'])+'/'+str(v['n'])for v in win if v['key']==k and v['ref']==b and v['phase']=='full' and v['width']==str(n) and v['tail']==str(t))
    tbl(['不重叠 Calmar 胜窗','126 首端','126 尾端','252 首端','252 尾端'],[
        [nm(k)+' 对 '+nm(b),*[rate(k,b,n,t)for n in [126,252]for t in [0,1]]]for k,b in [('D','R'),('D','JLR96'),*[(k,'D')for k in centers],('61','29'),('61','51'),('62b','D'),('62b','29')]])
    pbo=rec(Q/'pbo.csv')
    def ratio(scope,ph,n):
        p=pick(pbo,scope=scope,phase=ph,blocks=str(n))[0]
        return p['unique']+' 条 · '+format(float(p['pbo']),'.2%')
    tbl(['去重路径和 PBO','全窗六块','全窗八块','入篮前八块','入篮后八块'],[[name,ratio(tag,'full',6),*[ratio(tag,v,8)for v in ('full','pre','post')]]for tag,name in [('local','本轮'),('history','合并已见历史')]])
    say('同窗累计 364 条试验记录，主压联合去重后 339 条。全窗八块 PBO 为 48.57%，高于 20% 门槛。仅看这次十轮及相邻版本会低估重复选模的风险。HYPE 段只有两个完整 126 期和一个 252 期窗口，不能独立验收。DSR 衡量策略整体夏普率，不能单独证明新增规则的效果。')
    walk=readat(U,'walk')
    tbl(['连续选模','对 MS02 终值差','选模 Calmar','同期 MS02'],[[lab,dual(walk,'relative','+.2%',ref='D',key='combined',method=k),dual(walk,'calmar','.3f',ref='D',key='combined',method=k),dual(walk,'otherCM','.3f',ref='D',key='combined',method=k)]for k,lab in [('expand','扩展'),('roll','滚动')]])
    say('首 504 期后每 126 期用双成本较低 Calmar 在 10 个主档及 MS02 间选择，隔离最新一期。选中版本从原库存连续接管。选择器只说明历史内的时序稳定性。')
    head('八　晋升判断和相邻方案')
    tbl(['95% 邻档专项','全窗终值差','无 HYPE 终值差','有 HYPE 终值差','延迟一期','原生短窗'],[
       [nm('62b')+' 对 '+nm(b),*[display('62b','relative' if b=='D'else b,ph,'+.2%')for ph in ('full','pre','post')],
       *[dual(readat(V,'performance'),'relative','+.2%',ref=b,case=s)for s in ('single','native')]]for b in ('D','29','51')])
    say('MS62b 是原十轮 20 个相邻参数版本中的最高值，看到历史结果后才追加压力检验。相对 MS29 的全窗终值只提高 0.22%／0.03%，入篮后两档均低于 MS29。延迟一期比 MS02 少 2.71%／3.34%，撤前三正贡献段后落后 3.02%／1.85%。加密减仓半量时两档申报峰值也高于 100%。独立判断仍以 10 个预设主档为准。')
    tbl(['1.3 倍冲击','固定收盘','调出盈亏前','决策时点','申报时点'],[
      [nm(k),*[str(sum(int(t['hits'])for t in stress if t['key']==k and t['stress']=='1.3'and t['stage']==n and t['cost']=='main'))+'／'+str(sum(int(t['hits'])for t in stress if t['key']==k and t['stress']=='1.3'and t['stage']==n and t['cost']=='stress'))for n in ['fixed','equity','decision','submission']]]for k in ['D','44','51',*deep,'62b']])
    say('计数单位为六种执行情景内累计的超限期，同一天可以反复出现，不当作独立压力事件。主档 MS54 通过这四项时点检查。MS53 和 MS61 的加密半量决策压力都仍越线，第三仓半量时压力成本按当期结算权益又触及 100.4%。单独检查阻塞收盘会漏报这两项。')
    gates=rec(Z/'gates.csv')
    tbl(['逐轮核查','两成本 Calmar','分窗保全','配平后','延迟','撤最佳段','126 期','252 期','相邻参数','独立前瞻'],[
     [nm(v['key']),*[v[n]for n in ['fullCalmar','returnDD','equal','late','withdraw','windows126','windows252','neighbors','forward']]]for v in gates])
    say('完整门槛包括 PBO 不高于 20%、修正 DSR 至少 95%、126 与 252 期分别首尾对齐至少 60% 胜率、至少四个完整窗口、邻域至少 70%、事件分散和独立前瞻。风险列另区分“没有新增缺口”与“历史缺口归零”。没有选取低频豁免。')
    say('建议继续以 MS02 为研究基准。保留 MS54 验证共同预算的极端保护，保留 MS61 观察第三仓回收与分腿审批的交互。暂不调整正式 R、JLR96、默认检阅或委托。停止围绕同一轮行情微调压力线。下一项有价值的检验是把受限的 V7 工具申请送回逐笔执行模型，独立模拟改量后的成交与滑点，再用新出现的高压换仓事件验证。')
    say('MS61 即使等总名义时两档 Calmar 都领先，也付出了更多回撤。撤去最佳段后相对 MS02 终值变为 −2.33%／−0.76%，前三段合计撤回后为 −4.32%／−3.06%。据此不把联用现金回收认定为跨行情稳定增益。')
    head('九　版本、限制与失败记录')
    say('本轮在研究适配器内复用历史时钟，未改变生产策略。两币阶段上游与实际研究账本各自重演，三币信号保留 MS02。收益和执行证据为已见历史，前瞻收益日为 0。SOXS、SOXL、SPY 各自核准，SPY 非零目标只有一个交接日，不据此设独立参数。')
    say('归档保留五个中断。内层订单字段不一致时按实际模拟成交明细核对，缺申请量留空。正式 R 和 JLR96 使用各自 V7 原账本，不按 SV44-live 归因。等敞口缩放通过关闭新规则的同一适配器复算，避免跨引擎缓存冲突。MS62b 没有主档执行副本，独立重跑并复核其常规路径一致。其对照缩放曾引用旧缓存接口，已绑定 14 条完成的情景路径，重新执行同适配器的配平和撤回检验。未更改判据或删除失败版本。')
    tbl(['版本','新增许可类型','压力上限','模式','较低 Calmar','相对 MS02 终值'],[
       [labels[k],roles[k[:2]]if k in family else nm(k),format(family[k].ceiling,'.0%')if k in family else '沿用','邻域'if k in family and len(k)==3 else ('主档'if k in family else '参照'),lower(k,'full'),display(k,'relative',fmt='+.2%')]for k in [*refs,*family]])
    write(H/'report.md','\n\n'.join(md)+'\n')
    write(CAT/'MSV.html',figure(sheet))
    writer.write_frozen(H/'state.json',dict(goal='MS02分腿限额，十轮独立验证',baseline=labels['D'],rounds=[dict(id=labels[k],review=read_json(folder(k)/'results.json')['results']['review'])for k in centers],
      candidates=dict(risk=labels['54'],comparison=labels['61'],posthoc=labels['62b']),formal=[labels['R'],labels['JLR96']],passed=[],approval=False,forward=0,orders=False,
      evidence=seals,findings='联合预算降低压力，牺牲部分扩张期收益。十个主档均未实现两成本共同改善，延迟、关键贡献撤回及累计搜索反证仍在。',next='按受限数量重新模拟逐笔成交、费用与未平义务，等待独立高压换仓。'))
    failures={f.parent.name:digest(f)for f in H.glob('*/failed_run.json')}
    writer.write_frozen(CAT/'MSV.binding.json',dict(seals=seals,html=digest(CAT/'MSV.html'),report=digest(H/'report.md'),state=digest(H/'state.json'),failures=failures,code=digest(Path(__file__))))
    print(digest(CAT/'MSV.binding.json'))
if __name__=='__main__':report()
