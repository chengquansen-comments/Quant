"""MS17–25. Read-only evidence, reproducible charts and decision register."""
from .z8_msd_audit import *
from html import escape
def write(path,text):
    raw=text.encode()
    if path.exists():assert path.read_bytes()==raw
    else:atomic_write(path,raw)
def nm(k):
    return {'D':'MS02','A':'MS01','B':'MS01 排名＋MS02 倾斜','22a':'MS22a 半额','22b':'MS22b 留现','R':'正式 R','JLR96':'JLR96'}.get(k,'MS'+k)
def figure(tags):
    page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>MS17–25 第三仓集中度检验</title><style>body{font:16px/1.75 system-ui,sans-serif;margin:auto;max-width:1160px;padding:24px 5% 66px;background:#f3f6f6;color:#122f42}h1{font-size:clamp(22px,4vw,36px)}h2{font-size:22px;margin-top:32px}.card{background:white;padding:15px 18px;border-radius:10px;overflow:auto;border:1px solid #d8e6e6}table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}td,th{padding:8px 10px;white-space:nowrap;text-align:right;border-bottom:1px solid #e2ebeb}td:first-child,th:first-child{position:sticky;left:0;background:white;text-align:left;color:#006b65}select{font-size:15px;border-radius:6px;border:1px solid #acbfbd;padding:7px;color:#214b51;margin:3px}small{color:#557282}#s{font-weight:650;color:#006f68;margin:13px 2px}svg{min-width:640px;width:100%}</style><body>
    <small>MS17–25　／　历史模拟　／　2026-12-10 截点</small><h1>第三仓持仓分散后，收益更稳吗？</h1><div class="card">
    <select id="k" aria-label="策略">"""
    keys=['18a','20a','17a','19a','21a','D','A','B','R','JLR96','22a','22b']
    choices=''.join('<option value="'+k+'">'+nm(k)+'</option>'for k in keys)
    page+=choices+"""</select><select id="ref" aria-label="参照"><option value="D">对 MS02</option><option value="22b">对第三仓留现</option><option value="A">对 MS01</option><option value="R">对 R</option><option value="JLR96">对 JLR96</option></select><select id="cost" aria-label="成本"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="win" aria-label="区间"><option value="full">主窗</option><option value="pre">入篮前</option><option value="post">入篮后</option></select>
    <div id="s"></div><div id="plot"></div><small>曲线为按所选窗口重新归一化的组合相对净值。零线上方表示累计领先。</small></div>"""
    curves={c:{k:np.round(np.log(path(c,k)['nav']),9).tolist()for k in keys}for c in COST}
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
    seals={d.name:verify_run(d)for d in (D,P,U,V,T)}
    assert seals[T.name]=='507c8c0ff3f9789b042f135345003b1e9e8e882ff020ffbd1845c8fd7efe6852'
    CAT.mkdir(parents=True,exist_ok=True)
    md=['# MS17–25　第三仓持仓分散和收益来源'];sheet=[]
    def say(x):md.append(x);sheet.append('<p>'+escape(x)+'</p>')
    def head(x):md.append('## '+x);sheet.append('<h2>'+escape(x)+'</h2>')
    def tbl(cols,lines):md.append(h.prev.tablemd(cols,lines));sheet.append(h.prev.tablehtml(cols,lines))
    def dual(items,column,fmt='.2%',**conditions):
        x=[next(v[column]for v in items if v['cost']==c and all(v[n]==w for n,w in conditions.items()))for c in COST]
        return '／'.join(format(float(r),fmt)if r else '—'for r in x)
    values=rec(T/'metrics.csv')
    def display(k,field,ph='full',fmt='.2%'):return dual(values,field,fmt,key=k,phase=ph)
    def lower(k,ph):
        return f"{min(float(v['calmar'])for v in values if v['key']==k and v['phase']==ph):.3f}"
    keys=['D','17a','18a','19a','20a','21a','22a','22b','B','A','R','JLR96']
    say('结论为保留 MS02 原有的第三仓月选，并继续以 MS01 作独立对照。15 个改动均未在主压两档同时保住年化、回撤和 Calmar。排名优势高度依赖 2022 年 1 月，但第三仓整体收益来源更分散。没有晋升或委托。')
    say('区间 2021-05-03 至 2026-12-10，1,409 个共同收益期，主成本／压力成本。全组合固定 75,000 U 执行，归一收益指数复合。净值不用于推算扩大实盘规模后的收益。日历最大回撤含周末，Calmar 用共同收盘，排名取两档较低值。')
    head('一　先区分两个问题')
    say('同一 MS02 加密与半导体底座下，从 126 期方向效率切换到 105 期涨幅排名，优势主要来自 2022-01-03 选择 BNO 而非 LLY。上轮 11 个连续月选分歧中，这一段占正贡献约 81%。这衡量的是两种选法之间的差距。')
    say('改看 MS02 和第三仓留现金 MS22b 的差距。23 个自然季度中，13 个贡献正、10 个贡献负。最高一季占正贡献 25.20%／26.12%，前三个合计 49.61%／51.34%。季度可能共享同一轮行情，不能据此宣布通过独立事件门槛。')
    cash=[q for c in COST for q in rec(V/f'{c}.csv')]
    tbl(['第三仓处理','相对全程留现终值','较低 Calmar','净现金增量 U'],[
        ['MS02 正常',display('D','22b',fmt='+.2%'),lower('D','full'),'／'.join(f"{(path(c,'D')['rows'][:,:3]-path(c,'22b')['rows'][:,:3]).sum()*S:+,.0f}"for c in COST)],
        *[[label,dual(cash,'relative','+.2%',case=key),f"{min(float(v['cm'])for v in cash if v['case']==key):.3f}",dual(cash,'net','+,.0f',case=key)]for key,label in [('oneMonth','仅 2022 年 1 月留现'),('main1','2022 年一季度留现'),('main3','前三贡献季度均留现')]],
        ['第三仓始终留现','基准',lower('22b','full'),'0']])
    say('前三季为 2022Q1、2023Q3、2025Q1。先按结算日分季，再在相应季度各月初将申请改为零，已有仓位按原执行退出。后续恢复与核心反馈一起重算。已看过收益后追加，属于事后诊断。留现时总敞口较低，不能由此单独证明选时能力。固定原双核和原预留、仅剔除第三仓净贡献的算术差额见 metrics.csv 的 vsCash。')
    head('二　五类分散机制')
    say('MS17a 在正收益前两名之间等分，只有一个合格者时保持全额。MS18a 一半在月首决定，另一半在其后第 10 个共同收盘更新，两个时点之间沿用上次第二份决定。MS19a 两种原排名各半。MS20a 一半在当月首次出现可用额度时重新确认。MS21a 在月首按当前、5 期前、10 期前的首名投票。MS22a 和 MS22b 留出一半和全部现金。任何两份选择相同则合并。')
    tbl(['完整组合','年化','日历最大回撤','较低 Calmar','相对 MS02 终值','20% 回撤天数','年换手倍数'],
        [[nm(k),display(k,'cagr'),display(k,'dd'),lower(k,'full'),display(k,'relative',fmt='+.2%'),display(k,'d20',fmt='.0f'),display(k,'turn',fmt='.2f')]for k in keys])
    tbl(['分段','无 HYPE 低 Calmar','有 HYPE 低 Calmar','入篮前相对 MS02 终值','入篮后相对 MS02 终值'],
        [[nm(k),lower(k,'pre'),lower(k,'post'),display(k,'relative','pre','+.2%'),display(k,'relative','post','+.2%')]for k in keys[:8]])
    say('2025-09-05 切分，前 1,091 期与后 318 期分别重置评价高水位，库存不重置。MS18a 后段终值提高 0.80%／0.73%，但全窗下降 4.42%／4.48%。在同平均名义下重放，全窗下降 6.13%／5.97%。')
    head('三　去掉关键月，收益能否独立增长')
    split=rec(T/'separate.csv')
    tbl(['处理','关键月效应','相对原关键月保留','双方都切回后的终值差','相对同加密、不同排名对照'],
        [[nm(k),dual(split,'E03','+.2%',key=k),dual(split,'retained','.1%',key=k),dual(split,'other','+.2%',key=k),dual(split,'vsPaired','+.2%',key=k)]for k in ['D',*centers]])
    say('关键月效应为正常终值与该方案仅在 2022 年 1 月切回 126 期方向效率排名后的终值之比减一，保留比按对数贡献算。双方切回比较候选与 MS02 均作相同干预。MS19a 和 MS21a 的其余时段略有增益，但不足以补回让出的收益。MS18a 在恢复原机制的下月重启两份时钟，切回结果包含这项衔接影响。')
    head('四　水与土：按真实模拟库存核对退出')
    dry=rec(T/'water.csv')
    def waterrow(k,name,fmt):return dual(dry,name,fmt,key=k,phase='original')
    tbl(['原执行段','双持期数','非空日均 HHI','长期名义 HHI','次开回收覆盖','旧仓超可用额度天数','收盘压力峰值'],
        [[nm(k),waterrow(k,'two','.0f'),waterrow(k,'dayHHI','.3f'),waterrow(k,'nominalHHI','.3f'),waterrow(k,'coverage','.3%'),waterrow(k,'tiedDays','.0f'),waterrow(k,'peak','.2%')]for k in ['D',*centers,'22a']])
    say('HHI 为各标的名义份额平方和，单标时为 1。按 1,300 期决策时真实模拟库存计算，包含价格漂移。非空日均和累计资金占用分别计算。MS17a 降低了每日集中度，却没有保住收益。不同日选同一标的也不会带来持有分散。')
    say('按当日所需净减名义与次开已实现卖出扣买入及费用后的较小值计回收，逐腿与下一收盘库存核对，末期按收支恒等式复算。旧 confirmed 字段在第三仓半量卖出的部分任务按原计划估计。以实际模拟成交替换该字段后，常规及第三仓半量两档成本的组合净值、损益和目标均无变化。旧档留存，报告只按实际净流入。')
    waterdata=read('recovery')
    tbl(['第三仓回收','正常','第三仓半量','延迟旧申请'],[[nm(k),*[dual(waterdata,'coverage','.3%',key=k,case=v)for v in ['normal','half3','single']]]for k in ['D','18a','20a']])
    head('五　稳健性与五行复核')
    stress=read('stress')
    tbl(['相对 MS02 终值','延迟一期','加密减仓半量','旧仓阻塞','第三仓半量','去布油','原生 94 期'],
       [[nm(k),*[dual(stress,'relative','+.2%',key=k,scenario=v)for v in extra]]for k in choose_test()])
    say('压力检查限 1,300 期，真实合约重叠独立重开为 94 期，仍为模拟成交。MS18a 去布油后领先，但保留完整篮子时落后。MS20a 迟一期有增益，第三仓半量压力成本却退步约 2.28%。原料与执行变化都能改变排序。')
    cyc=rec(T/'cycle.csv');fx=rec(T/'five.csv')
    tbl(['入篮后相对 MS02','木 · 修复','火 · 扩张','土 · 水下均方根差','金 · 最差 5% 均损差','水 · 核心减仓及时率差'],
       [[nm(k),*[dual(cyc,v,'+.3%',key=k,phase='post',band='21')for v in ['wood','fire']],*[dual(fx,v,'+.3%',key=k,phase='post')for v in ['earthDiff','metalDiff','waterDiff']]]for k in centers])
    say('木火列为 21/63 外部状态下下一期累计对数收益差，土金为损失指标，负值较好。水按同日同类减仓和清仓的共同较小请求量配平。其他周期、费用和资金占用见逐项表。')
    say('按前 504 期起训并隔离一期，每 126 期重选，等月初再执行。扩展及滚动选择器相对 MS02 均落后。合并已有同窗历史后，去重 275 条全窗路径八块 PBO 为 50.00%，入篮后 262 条为 92.86%。家族仍不完整，短窗 318 期不足以支持四个 126 或 252 期窗口。现有反证足以停止此组调整。')
    head('六　协议及失败项')
    say('2021-05-03 起前 109 期沿用历史代理，缺完整永续资金费和分钟成交，10 月 6 日按库存差扣费后衔接原执行账本。早段仅研究克隆允许两标的共享原上限，原 MS02 和同加密另一排名路径复核通过。延迟订单沿用原执行上限。双核原日级信号、三币顺序与分配不变；资金、实际库存、在途与审批随第三仓独立反馈。每笔额外增加合计先 2.5 点、续 5 点，不让未卖出的旧仓提前释放本金。')
    tbl(['冻结版本','配置','低 Calmar','后段低 Calmar','终值相对 MS02'],[[names[k],str(spec.get(k,nm(k))),lower(k,'full'),lower(k,'post'),display(k,'relative',fmt='+.2%')]for k in [*ref,*spec]])
    say('17b 给次名四分之一，17c 按正涨幅分配。18b/18c 错开 5/15 期。19b/19c 和 20b/20c 第二份占 25%/75%。21b/21c 间隔 3/10 期。MS23 的撤回与时序对照、MS25 的留现诊断逐项版本见对应协议。MS24 汇总全部失败结果，不启用任何新规则。')
    write(HOME/'report.md','\n\n'.join(md)+'\n')
    write(CAT/'MSD.html',figure(sheet))
    writer.write_frozen(HOME/'state.json',dict(research=names['D'],control=names['A'],rejected=candidates,qualified=False,forward=0,orders=False,
       conclusion='保留原月选。收益集中在排名差，不等同于整个第三仓依赖单段。',next='停止对既有四标的做更细的月选调参。按MS16独立等待新增分歧和真实资金回收样本。'))
    writer.write_frozen(CAT/'MSD.binding.json',dict(seals=seals,html=digest(CAT/'MSD.html'),report=digest(HOME/'report.md'),state=digest(HOME/'state.json'),code=digest(Path(__file__))))
    print(digest(CAT/'MSD.binding.json'))
if __name__=='__main__':report()
