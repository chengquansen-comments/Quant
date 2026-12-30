"""MS41–52. Read-only evidence, reproducible charts and decision register."""
from .z8_msu_neighbor_r1 import *
from html import escape
def write(path,text):
    raw=text.encode()
    if path.exists():assert path.read_bytes()==raw
    else:atomic_write(path,raw)
def nm(k):
    return {'D':'MS02','A':'MS01','41':'MS02','R':'正式 R','JLR96':'JLR96'}.get(k,'MS'+k)
def figure(tags):
    page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>MS41–52 双核心共用新增风险额度</title><style>body{font:16px/1.75 system-ui,sans-serif;margin:auto;max-width:1160px;padding:24px 5% 66px;background:#f3f6f6;color:#122f42}h1{font-size:clamp(22px,4vw,36px)}h2{font-size:22px;margin-top:32px}.card{background:white;padding:15px 18px;border-radius:10px;overflow:auto;border:1px solid #d8e6e6}table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}td,th{padding:8px 10px;white-space:nowrap;text-align:right;border-bottom:1px solid #e2ebeb}td:first-child,th:first-child{position:sticky;left:0;background:white;text-align:left;color:#006b65}select{font-size:15px;border-radius:6px;border:1px solid #acbfbd;padding:7px;color:#214b51;margin:3px}small{color:#557282}#s{font-weight:650;color:#006f68;margin:13px 2px}svg{min-width:640px;width:100%}</style><body>
    <small>MS41–52　／　历史模拟　／　2026-12-10 截点</small><h1>双核心如何共用新增风险额度？</h1><div class="card">
    <select id="k" aria-label="策略">"""
    keys=['44','D','29','R','JLR96','51',*[k for k in experiments if k not in ('41','44','51')]]
    choices=''.join('<option value="'+k+'">'+nm(k)+'</option>'for k in keys)
    page+=choices+"""</select><select id="ref" aria-label="参照"><option value="D">对 MS02</option><option value="29">对 MS29</option><option value="R">对 R</option><option value="JLR96">对 JLR96</option></select><select id="cost" aria-label="成本"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="win" aria-label="区间"><option value="full">主窗</option><option value="pre">入篮前</option><option value="post">入篮后</option></select>
    <div id="s"></div><div id="plot"></div><small>曲线为按所选窗口重新归一化的组合相对净值。零线上方表示累计领先。</small></div>"""
    curves={c:{k:np.round(np.log(view(c,k)['nav']),9).tolist()for k in keys}for c in COST}
    js="""const $=id=>document.getElementById(id);
    function draw(){
      const c=raw[$('cost').value],v=c[$('k').value],w=c[$('ref').value],[l,h]=spans[$('win').value];
      const r=v.slice(l,h+1).map((t,i)=>100*Math.expm1(t-w[i+l]-v[l]+w[l]));
      const lo=Math.min(-1,...r),hi=Math.max(1,...r),X=i=>64+865*i/(h-l),Y=t=>20+208*(hi-t)/(hi-lo);
      $('s').textContent=dates[l]+' 至 '+dates[h]+'　相对终值 '+(r.at(-1)>0?'+':'')+r.at(-1).toFixed(2)+'%';
      let g='<svg viewBox="0 0 990 276" role="img" aria-label="相对财富曲线">';
      for(const t of [lo,0,hi])g+='<path stroke="'+(t===0?'#8ba4ae':'#e4eeee')+'" d="M64 '+Y(t)+'H929"/><text x="2" y="'+(Y(t)+4)+'" font-size="12">'+t.toFixed(1)+'%</text>';
      for(let i=0;i<=4;i++){let d=Math.round(i*(h-l)/4);g+='<text x="'+X(d)+'" y="258" text-anchor="middle" font-size="13">'+dates[l+d]+'</text>'}
      $('plot').innerHTML=g+'<polyline fill="none" stroke="#007b73" stroke-width="2" points="'+r.map((t,i)=>X(i).toFixed(1)+','+Y(t).toFixed(1)).join(' ')+'"/></svg>'}
    for(const k of ['k','ref','cost','win'])$(k).onchange=draw;draw()"""
    return page+''.join(tags)+'<script>const raw='+json.dumps(curves)+',dates='+json.dumps(dates)+',spans='+json.dumps(spans)+';'+js+'</script></body></html>'

def report():
    seals={q.name:valid(q)for q in (D,P,E2,U,A,F,W)}
    assert saved()==read_json(E2/'protocol.json')['parameters']['snapshot']
    CAT.mkdir(parents=True,exist_ok=True)
    md=['# MS41–52　双核心新增上限与换仓压力'];sheet=[]
    def say(x):md.append(x);sheet.append('<p>'+escape(x)+'</p>')
    def head(x):md.append('## '+x);sheet.append('<h2>'+escape(x)+'</h2>')
    def tbl(cols,lines):md.append(h.prev.tablemd(cols,lines));sheet.append(h.prev.tablehtml(cols,lines))
    def dual(items,column,fmt='.2%',**conditions):
        x=[next(v[column]for v in items if v['cost']==c and all(v[n]==w for n,w in conditions.items()))for c in COST]
        return '／'.join(format(float(r),fmt)if r else '—'for r in x)
    values=rec(A/'metrics.csv')
    def display(k,field,ph='full',fmt='.2%'):return dual(values,field,fmt,key=k,phase=ph)
    def lower(k,ph):
        return f"{min(float(v['calmar'])for v in values if v['key']==k and v['phase']==ph):.3f}"
    def readat(sub,stem):return [r for c in COST for r in rec(sub/f'{stem}-{c}.csv')]
    main=['D','29','R','JLR96','42','43','44','45','46','47','51']
    small=['D','29','R','JLR96','44','45','51']
    def matched(k,t,ph='full'):return display(k,t,ph,'+.2%')
    say('建议继续以 MS02 为研究母版。MS44 降低了旧仓阻塞时的极端压力，代价是全窗两档 Calmar 略降。有 HYPE 段付出的收益代价更明显。保留 MS44 作为保险对照，正式 R 和 JLR96 不动。尚无独立前瞻，未晋升或交易。')
    say('主窗 2021-05-03 至 2026-12-10。固定 75,000 U 执行，按期收益复合生成指数。表中双数按主／压力成本排列，沿用 0.1%／0.3% 成本情景和原资金费。年化和终值均指历史模拟指数，不外推执行规模。双成本较低共同收盘 Calmar 为首要排序，回撤另按含周末的日历净值统计。')
    head('一　常规回放和两段表现')
    tbl(['组合','净年化','最大回撤','主／压 Calmar','较低值','≥20% 次数','≥20% 天数','相对 MS02 终值'],[
        [nm(k),display(k,'cagr'),display(k,'dd'),display(k,'calmar',fmt='.3f'),lower(k,'full'),display(k,'n20',fmt='.0f'),display(k,'d20',fmt='.0f'),matched(k,'relative')]for k in main])
    say('MS29 的较低 Calmar 为 14.333，但保留了母版的压力缺口。MS51 为事后联合对照，不将它当成独立确认。预设 95% 邻档 MS46b 的专项复核随稳健性检验列出。')
    for ph,label in [('pre','无 HYPE · 1,091 期'),('post','有 HYPE · 318 期')]:
        tbl([label,'净年化','最大回撤','较低 Calmar','相对 MS02 终值','相对 MS29','相对 R','相对 JLR96'],[
           [nm(k),display(k,'cagr',ph),display(k,'dd',ph),lower(k,ph),*[matched(k,u,ph)for u in ['relative','29','R','JLR96']]]for k in main])
    say('在 2025-09-05 共同收盘切分。每段重置评价高水位，仓龄、库存和在途义务连续。MS44 的相对终值由入篮前 +0.97%／+0.81% 变为入篮后 −2.59%／−1.80%。市场环境和入篮时间重合，不能把变化单独归因给 HYPE。')
    head('二　新增怎么限，旧仓什么时候释放')
    say('原加密和 V7 先按各自时钟与仓龄规则提出申请。保留原有 V7 的 95% 审批和加密提交时的 80% 限制，再以同一账户的剩余承载能力约束新增。第三仓按逐腿旧仓与新目标计义务，同向取大、反向相加。未成交的卖单没有释放额度。')
    say('加密用实持与结转的较高名义加在途正向余量，V7 用实持和上一净义务分别与本次申请计算重叠，再逐腿取大。计入冲击损失及 1.05 倍分档维持保证金。主压力将加密、SOXS／SOXL、SPY 的不利冲击幅度取为 52%、58.5%、19.5%，第三仓下跌 45%，维持率 15% 另计缓冲。历史档表为冻结截面，未复原所有历史规则。')
    say('MS42 只限制 V7 可识别的未占用增强；MS43 保护原有同向存量。V7 按整仓收益倍率记账，若一条腿已有仓而另一条正在新增，保护旧腿可能无法压住新增。MS44 在出现净新增压力时，允许整仓按可用额度缩小，记录因此连带减少的旧腿。没有新增时不主动清理原风险。')
    say('MS45 在 MS44 上按压力分步恢复。首次恢复最多 2.5 个压力百分点，连续恢复 5 点。按当日已有压力计算，未发生新增时状态可以延续。MS46 另将加密净新增与 V7 整体申请一同纳入求解，原 V7 申请不增加占用时保留倍率，V7 不增加压力时允许保留原倍率。MS47 在 MS45 上启用 MS29。MS51 为看过主试验后追加的现金回收与 MS44 的配对诊断，单列，不参与原筛选。')
    admit=rec(A/'admission.csv')
    def adm(k,t,fmt='.0f'):return dual(admit,t,fmt,key=k,phase='original')
    tbl(['90% 主档','V7 缩放期','加密提前限制期','连带缩旧腿期','旧义务本已超线期','仍额外超线期','平均总敞口','年换手'],[
        [nm(k),*[adm(k,t)for t in ['newV','newC','collateral','inherited','incrementAbove']],display(k,'gross'),display(k,'turn',fmt='.2f')]for k in [*centers,'51']])
    say('90% 是新增许可线，价格漂移或此前义务可能已经高于此线。原始上限附近，MS02 主成本决策压力超过 85%、90%、95% 各有 52、29、5 期，按相邻不超过 21 期粗合并为 13、9、3 组。95% 档过于稀疏，不足以单独定阈值。')
    head('三　同时占用、成交和结算分别复核')
    risk=rec(A/'shock.csv');fillrows=rec(A/'arrival.csv');performance=rec(A/'performance.csv')
    def press(k,t,v='peak',fmt='.2%',s='stuck',m='1.3'):return dual(risk,v,fmt,key=k,stage=t,case=s,stress=m)
    tbl(['换仓阻塞','决策时压力峰值','申报后压力峰值','固定规模收盘峰值','外提前权益峰值','固定超限期','阻塞最大回撤'],[
        [nm(k),*[press(k,t) for t in ['decision','submission','fixed','equity']],press(k,'fixed','hits','.0f'),dual(performance,'dd',key=k,case='stuck')]for k in [*main,'44a','44b','46b']])
    say('MS02 的四个固定规模收盘缺口来自同一决策日 2024-11-08，在 11-11 结算。旧仓阻塞时，当次加密新增批准比例为零。固定规模压力达到 100.50%／100.95%，以当期盈亏尚未调出的权益计算为 88.95%／89.34%。下一期外提前压力又升到 100.49%／101.01%。因此保留两种分母，也逐日检验风险有没有推迟。')
    say('在六组执行情景、两档成本的 1.3 倍冲击中，MS44 的固定收盘、外提前权益和申报压力均没有达到 100%。另有一项存量缺口仍在。2024-02-29 加密半量场景决策时，MS02 原压力为 102.19%／102.04%，MS44 为 100.20%／100.29%，MS51 为 100.21%／100.30%。MS44 的原义务已超额，新增加密额度获准比例为零。仅限制新增无法抹去这项存量风险。')
    say('下表为同一批加密订单，按模拟成交时间检查首次买入是否发生在前一减仓完全成交之前。若卖出根本没有完成，买入也算重叠。成交顺序压力把该批已成交买入全部提前，旧仓不卖，保留 V7 与第三仓义务。固定申报价格和规模，可涵盖跨收盘的成交。该表只衡量顺序风险，不能还原分时权益低点。')
    def fillv(k,s,q,fmt='.0f'):return dual(fillrows,q,fmt,key=k,case=s)
    tbl(['策略及情景','有买入和减仓申请','旧仓未完即买','这类换仓先买峰值','所有申报时点峰值','有买入时超限期'],[
        [nm(k)+' '+label,fillv(k,s,'swap'),fillv(k,s,'overlap'),fillv(k,s,'maxRotate','.4%'),fillv(k,s,'maxFirst','.2%'),fillv(k,s,'highWhileBuying')]for s,label in [('normal','正常'),('stuck','阻塞')]for k in ['D','29','44','45']])
    say('MS02 与 MS44 在确有新买的换仓中，按申报价重排的压力仍不高于 80%。已有库存、V7 恢复与次日价格变化共同造成的缺口更大。最宽上界把未批准目标及第三仓旧新全部相加，只供保守诊断，见 shock 表的 upper 列。')
    tbl(['加码冲击 · 阻塞','1.1 倍超限期','1.3 倍超限期','1.5 倍超限期','1.5 倍压力峰值','1.5 倍剔除 2024-11 超限期'],[
        [nm(k),*[press(k,'fixed','hits','.0f',m=u) for u in ('1.1','1.3','1.5')],press(k,'fixed',m='1.5'),press(k,'fixed','outside','.0f',m='1.5')]for k in small])
    say('上表保持第三仓冲击不动，只改变双核心冲击。达到 100% 表示该压力模型下可用余量耗尽，并非确认发生真实强平。分场景天数可能对应同一行情，不叠加作独立验证。')
    head('四　执行稳健性、敞口与反证')
    tbl(['相对同期 MS02 终值','延迟一期','加密换仓阻塞','加密减半','第三仓半量','不选布油','原生 94 期'],[
      [nm(k),*[dual(performance,'relative','+.2%',case=s,key=k) for s in ['single','stuck','half','half3','exOil','native']]]for k in ['29','R','JLR96',*targets(),'51']])
    say('执行检验覆盖 2021-10-06 起 1,300 期。阻塞场景在存在换仓时阻塞加密减仓，仍可新买；V7 使用策略重算的净名义和同倍率收益及费用。原生窗口从 2026-07-29 重新开账，只有 94 期，不采用混合代理期的保证金数字代替。')
    def loadcsv(folder,stem):return [r for c in COST for r in rec(folder/f'{stem}-{c}.csv')]
    eq=loadcsv(U,'matched')+loadcsv(F,'equal')
    legs=rec(A/'legs.csv')
    tbl(['按总名义复算','名义差','相对终值','左侧 Calmar','右侧 Calmar','逐仓名义匹配终值差'],[
       [nm(k)+' 对 '+nm(b),*[dual(eq,n,fmt,key=k,ref=b,phase='full')for n,fmt in [('gap','.3%'),('relative','+.2%'),('cm','.3f'),('otherCM','.3f')]],dual(legs,'relative','+.2%',key=k,ref=b,phase='full')]for k,b in [('44','D'),('44','29'),('44','R'),('44','JLR96'),('42','D'),('45','D'),('51','D')]])
    failedMatch=sum(v['matched']!='1'for v in eq)
    say(f'较高名义一侧调整基础申请后重新审批和成交，最多四次，平均名义差不超过 0.1 个百分点。共 {len(eq)} 条配对，未达容差 {failedMatch} 条。缩放会改变原双核心分配、库存和成交，尤其不能把缩小 JLR96 后的终值差当成新增风控收益。末列仅对各仓净贡献按名义比例归因。')
    say('MS44 对 MS02 等总名义后，终值差 −0.59%／+0.28%，两档 Calmar 仍落后。与 85% 线相比，90% 线的收益代价较小。95% 线在正常行情与 MS02 等价，无法解决同一阻塞缺口。')
    removed=loadcsv(U,'withdraw')+loadcsv(F,'events')
    def omit(k,t):
        def lookup(c):
            label=c+t if t in ('1','3') else t
            return next((format(float(v['relative']),'+.2%')for v in removed if v['key']==k and v['cost']==c and v['case']==label and v['phase']=='full'),'不足')
        return '／'.join(map(lookup,COST))
    concentration=rec(A/'concentration.csv')
    tbl(['相对 MS02','最大正段占比','前三占比','有效正段','撤最佳终值差','撤前三终值差','撤 2024 年 11 月'],[
        [nm(k),*[dual(concentration,q,fmt,key=k,ref='D',group='block')for q,fmt in [('top1','.1%'),('top3','.1%'),('effective','.2f')]],*[omit(k,t)for t in ['1','3','crisis']]]for k in [*targets(),'51']])
    say('按前 109 期和原 13 个连续时段划分，分别对主压正贡献排序。撤回是将该时段操作切回母版、随后继续重演，库存不重置。MS44 原窗收益已经落后，撤去 2024-11-01 至 12-02 之间的干预后，落后扩大到 3.58%／3.02%。季度和年度另存。多个情景的同日告警不算多个独立事件。')
    win=rec(A/'windows.csv')
    def rate(k,b,length,t):
        return '／'.join(str(v['wins'])+'/'+str(v['n'])for v in win if v['key']==k and v['ref']==b and v['phase']=='full' and v['width']==str(length) and v['tail']==str(t))
    tbl(['不重叠 Calmar 胜窗','126 首端','126 尾端','252 首端','252 尾端'],[
        [nm(k)+' 对 '+nm(b),*[rate(k,b,n,t)for n in [126,252]for t in [0,1]]]for k,b in [('D','R'),('D','JLR96'),('44','D'),('44','29'),('44','R'),('44','JLR96'),('45','D'),('51','D')]])
    q0=rec(A/'pbo.csv')
    def pbo(sc,ph,n,col='pbo'):
        t=next(q[col]for q in q0 if q['scope']==sc and q['phase']==ph and q['blocks']==str(n))
        return format(float(t),'.2%') if col=='pbo' else t
    tbl(['按双成本去重','全窗条数','六块 PBO','八块 PBO','无 HYPE 八块','有 HYPE 八块'],[
       [name,pbo(sc,'full',8,'unique'),pbo(sc,'full',6),*[pbo(sc,ph,8)for ph in ['full','pre','post']]]for sc,name in [('local','本轮原族'),('history','合并已有历史'),('extended','另含 MS51 组')]])
    dsr=rec(A/'dsr.csv');screen=rec(A/'screen.csv')
    tbl(['相对 MS02','修正 DSR','全窗两档 Calmar 均升','两段均双升','年化回撤同步达标','相邻通过数'],[
        [nm(r['key']),dual(dsr,'adjusted','.3%',key=r['key'],phase='full',scope='extended'),*[('是'if v else '否')for v in (r['full']=='True',r['pre']=='True'and r['post']=='True',r['allMetrics']=='True')],r['neighborWins']+'/2']for r in screen])
    say('门槛为 PBO ≤20%、修正 DSR ≥95%、首尾不重叠窗口各至少四个且胜率 ≥60%、最大及前三正贡献占比 ≤30% 与 ≤60%、邻域 ≥70%。DSR 衡量整套策略的表现。入篮后只有两个 126 期和一个 252 期，不足以验证。累计家族只覆盖能还原同一主窗的试验。')
    say('首 504 期后每 126 期在关闭干预与六个中心版本间选双成本 Calmar 较低值最高的方案，隔开最新收益一期。扩展训练与滚动训练的连续组合终值分别落后 MS02 3.36%／5.01%、3.87%／5.75%。均为历史内的时序检验。')
    head('补充　MS46b 的 95% 联合申请上限')
    say('邻域中 MS46b 全窗主／压年化 380.72%／340.34%，较低 Calmar 为 14.204，略高于 MS02。无 HYPE 段终值 +1.69%／+1.64%，有 HYPE 段 −1.35%／−1.50%。这是看过邻域后追加的 MS52 反证，未追认该档为事前主项。')
    nr=rec(W/'risk.csv');npf=rec(W/'performance.csv')
    tbl(['MS46b 对 MS02','终值差','固定规模峰值','外提前峰值','决策峰值','申报峰值'],[[lab,dual(npf,'relative','+.2%',case=s),*[dual(nr,'peak',case=s,stress='1.3',stage=n) for n in ['fixed','equity','decision','submission']]]for s,lab in [('normal','正常'),('stuck','阻塞'),('single','延迟'),('half','加密半量'),('half3','第三仓半量'),('exOil','去布油')]])
    removed+=loadcsv(W,'withdraw')
    say('原生 94 期相对终值 '+dual(npf,'relative','+.2%',case='native')+'。按相同平均名义复算后终值差 '+dual(loadcsv(W,'match'),'relative','+.2%')+'。撤最佳段 '+omit('46b','1')+'，撤前三段 '+omit('46b','3')+'。两档 126 期首对齐只赢 6／11 与 5／11，正贡献前三段占 89.28%／89.74%，未通过。')
    head('五　五行与周期复核')
    five=rec(A/'five.csv');cy=rec(A/'cycle.csv')
    tbl(['相对 MS02','木 · 修复','火 · 扩张','土 · 水下负担','金 · 尾部均损','水 · 减仓及时率'],[
       [nm(k)+' '+label,*[dual(cy,t,'+.3%',key=k,phase=ph,band='21')for t in ['wood','fire']],*[dual(five,t,'+.3%',key=k,phase=ph)for t in ['earthDiff','metalDiff','waterDiff']]]for k in ['44','45','51']for ph,label in [('dual','前段'),('post','后段')]])
    say('木火按 21／63 期事前外部市场阶段累计下一期对数超额，另存 5／21 和 42／126。土为日历回撤均方根差，金为最差 5% 收益期平均损失差，负值较好。水对同类减仓按共同较小请求额配平。审计覆盖原 1,300 期，前段不含代理。')
    head('六　延迟代价与晋升判断')
    bookkeeping=[];lines=[]
    for k in ['44','51']:
        for t,lab in [('single','延迟一期'),('half','加密减半'),('stuck','换仓阻塞')]:
            dates0=[];legs0=[]
            for c in COST:
                x=resolve(k,c,t);y=raw('D',c,t)
                value=np.diff(np.log(x['nav']/y['nav']))
                u=x['book'][:,1:4]-y['book'][:,1:4]
                ix=int(np.argmin(value))
                dates0.append(dates[CUT+ix]);legs0.append(u.sum(0))
                np.testing.assert_allclose(u.sum(1),x['book'][:,0]-y['book'][:,0],atol=1.e-7)
                for i,l in enumerate(value):
                    bookkeeping.append(dict(key=k,cost=c,scene=t,decision=dates[CUT+i],end=dates[CUT+i+1],increment=l,
                     crypto=u[i,0],v7=u[i,1],third=u[i,2],total=u[i].sum()))
            lines.append([nm(k)+' '+lab,*['／'.join(format(v[i],'+,.0f')for v in legs0)for i in range(3)],'／'.join(dates0)])
    tbl(['对 MS02，1,300 期','加密净差 U','V7 净差 U','第三仓净差 U','最大负贡献决策日'],lines)
    say('固定规模下，MS44 延迟一期时 V7 少赚 5,381／5,203 U，最大单期落后均来自 2021-11-17。MS44 的保护是在 V7 总倍率上增设限制，旧腿与新腿不能独立处理，迟一期恢复会影响整仓。2026-04-22 加密减仓半量的主成本情景中，仅 V7 当期就落后约 4,191 U。')
    say('MS51 全窗终值较 MS02 高 0.80%／3.09%，但比 MS29 低 1.65%／1.01%。加入新限额能防住本次主冲击中的旧仓阻塞缺口，仍未保住主成本 Calmar、入篮后主成本收益和延迟执行结果。保持为事后对照。')
    say('下一步优先核对 V7 内部已有的保护腿和新增方向腿能否独立记账，保持旧腿原审批，仅对新增方向和未兑现增强使用同一风险池。现有整仓倍率不能准确模拟这种执行，须先取得分腿成交和调拨账本，关闭干预后复现 MS02，再观察不同于 2024 年 11 月的独立高压恢复期。')
    head('七　复核边界与版本')
    say('前 109 期为历史现货与 ETF 代理，缺完整分钟成交和资金费。10 月 6 日按原规则衔接执行段。关闭干预逐字段复现 MS02，原生 94 期独立重开。MS41 核对阈值覆盖，MS48 为成交与冲击，MS49 为反证，MS50 汇总诊断。未修改旧策略包、持仓、行情或订单。')
    say('研究适配器最初漏接第三仓申请入口，随后首日结转与取整后实持存在微差，已恢复母版取高规则。MS29 压力包额外两份观察表与经济账本分开核验。原生适配器修正全历史索引与短窗位置的对应关系。汇总时另修正日期与压力列重名。邻档事件复核修正分组去重键，原成交与配平文件按摘要保留。六份中断记录与修订均保留，原参数、验收及日级时钟不变。')
    tbl(['登记标识','模式','上限','主窗较低 Calmar','有 HYPE 较低 Calmar','对 MS02 终值'],[
       [versions[k],experiments[k].mode if k in experiments else nm(k),format(experiments[k].ceiling,'.0%')if k in experiments and k!='41'else '原规则',lower(k,'full'),lower(k,'post'),matched(k,'relative')]for k in [*refs,*experiments]])
    say('a／b 分别为 85% 和 95%。MS41 是关闭开关的 MS02，MS47 与 MS51 启用 MS29 的预留回收。MS46 申请上界另计加密获准增量，最终提交按原加密更严许可。恢复步长指压力占用百分点。表中所有反证和归因只用于研究。')
    tab(H/'opportunity.csv',bookkeeping)
    write(H/'report.md','\n\n'.join(md)+'\n')
    write(CAT/'MSU.html',figure(sheet))
    writer.write_frozen(H/'state.json',dict(goal='MS02 双核共用新增风险上限',research=versions['D'],formal=[versions['R'],versions['JLR96']],liquidity=versions['29'],
        insurance=versions['44'],paired=versions['51'],results=seals,promote=False,orders=False,forward=0,
        blocked='多个情景收盘共用一次超限。MS44在1.3倍下保护固定规模收盘，但2月29日已有义务仍超限，延迟及入篮后落后。1.5倍仍有风险。MS45恢复较慢，MS51依赖已见历史。',next='取得逐腿V7成交和内部费用，区分旧腿维持与新增恢复，冻结后验证非同一危机。'))
    writer.write_frozen(CAT/'MSU.binding.json',dict(seals=seals,html=digest(CAT/'MSU.html'),report=digest(H/'report.md'),state=digest(H/'state.json'),
       opportunity=digest(H/'opportunity.csv'),code=digest(Path(__file__)),failures={p.name:digest(p/'failed_run.json')for p in [H/'02-full',H/'02-full-r1',H/'03-fill',H/'03-fill-r1',H/'05-audit',H/'07-neighbor']}))
    print(digest(CAT/'MSU.binding.json'))
if __name__=='__main__':report()
