"""MS26–40. Read-only evidence, reproducible charts and decision register."""
from .z8_msr_explain import *
from .z8_msr_transfer import F
from html import escape
def write(path,text):
    raw=text.encode()
    if path.exists():assert path.read_bytes()==raw
    else:atomic_write(path,raw)
def nm(k):
    return {'D':'MS02','A':'MS01','26':'MS02','R':'正式 R','JLR96':'JLR96'}.get(k,'MS'+k)
def figure(tags):
    page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>MS26–40 第三仓资金回收与双核风险预算</title><style>body{font:16px/1.75 system-ui,sans-serif;margin:auto;max-width:1160px;padding:24px 5% 66px;background:#f3f6f6;color:#122f42}h1{font-size:clamp(22px,4vw,36px)}h2{font-size:22px;margin-top:32px}.card{background:white;padding:15px 18px;border-radius:10px;overflow:auto;border:1px solid #d8e6e6}table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}td,th{padding:8px 10px;white-space:nowrap;text-align:right;border-bottom:1px solid #e2ebeb}td:first-child,th:first-child{position:sticky;left:0;background:white;text-align:left;color:#006b65}select{font-size:15px;border-radius:6px;border:1px solid #acbfbd;padding:7px;color:#214b51;margin:3px}small{color:#557282}#s{font-weight:650;color:#006f68;margin:13px 2px}svg{min-width:640px;width:100%}</style><body>
    <small>MS26–40　／　历史模拟　／　2026-12-10 截点</small><h1>第三仓提前归还资金，双核心恢复更稳吗？</h1><div class="card">
    <select id="k" aria-label="策略">"""
    keys=['29','D','A','R','JLR96',*[k for k in spec if k not in ('26','29')]]
    choices=''.join('<option value="'+k+'">'+nm(k)+'</option>'for k in keys)
    page+=choices+"""</select><select id="ref" aria-label="参照"><option value="D">对 MS02</option><option value="A">对 MS01</option><option value="R">对 R</option><option value="JLR96">对 JLR96</option></select><select id="cost" aria-label="成本"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="win" aria-label="区间"><option value="full">主窗</option><option value="pre">入篮前</option><option value="post">入篮后</option></select>
    <div id="s"></div><div id="plot"></div><small>曲线为按所选窗口重新归一化的组合相对净值。零线上方表示累计领先。</small></div>"""
    curves={c:{k:np.round(np.log(get(c,k)['nav']),9).tolist()for k in keys}for c in COST}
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
    seals={q.name:validate(q)for q in (D,P,E,U,A,F,G,L)}
    assert seals[A.name]=='3b37a4b7a8522b908b8244645f613c55f7ee03701e759a6a198e2c5622032386'
    CAT.mkdir(parents=True,exist_ok=True)
    md=['# MS26–40　第三仓资金提前归还与双核心恢复'];sheet=[]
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
    keys=['D','A','R','JLR96','29','33','34']
    say('MS02 继续作为晋升目标，保留原月选与双核心的趋势分配。MS29 在扣除两档成本后均改善了收益，资金流转也更顺畅。不过，把最有利的三个时段切回原规则后相对增益转负，换仓阻塞时仍有极端风险缺口。八个主要改法均未过关。本轮没有晋升、改动正式策略或授权交易。')
    say('同一组合固定 75,000 U 执行，收益指数按期复合。2021-05-03 至 2026-12-10 共 1,409 个共同收益期。下列双数均按主／压力成本排序，成本参数为 0.1%／0.3%，沿用原挂法、资金费和交易约束。净年化只表示历史指数增长，固定规模现金损益另计。Calmar 取共同收盘，排名取两档中较低值。表中回撤按日历净值，包含周末。')
    head('一　晋升目标和对照')
    tbl(['三仓策略','净年化','最大回撤','双成本 Calmar','较低值','≥20% 次数','≥20% 天数','年换手'],
        [[nm(k),display(k,'cagr'),display(k,'dd'),display(k,'calmar',fmt='.3f'),lower(k,'full'),display(k,'n20',fmt='.0f'),display(k,'d20',fmt='.0f'),display(k,'turn',fmt='.2f')]for k in keys])
    say('MS02 相对正式 R 的主／压终值高 32.67%／34.90%，相对 JLR96 高 34.55%／38.28%。但它的压力成本回撤深于这两套正式版本，压力档回撤超 20% 的天数也比 R 多 3 天。MS29 缩短深度回撤时间，未减少次数。主成本下 ≥15% 的回撤由 10 增到 12 次。')
    for ph,label in [('pre','无 HYPE，1,091 期'),('post','有 HYPE，318 期')]:
        tbl([label,'净年化','最大回撤','较低 Calmar','相对 MS02 终值','相对 MS01 终值','相对 R 终值','相对 JLR96 终值'],
         [[nm(k),display(k,'cagr',ph),display(k,'dd',ph),lower(k,ph),*[display(k,col,ph,'+.2%')for col in ['relative','A','R','JLR96']]]for k in keys])
    say('2025-09-05 共同收盘切分。保持原库存、在途、审批和份额，统计区间单独归一。入篮前后同时包含市场环境变化，不单独解释为 HYPE 效应。MS29 在入篮后较低 Calmar 超过 MS01，但主成本终值仍落后 MS01 约 0.34%。')
    head('二　现金和风险额度分开处理')
    say('双核心指加密与 V7。各腿近期同向目标增量与当前库存缺口取小，扣除在途后汇总。方向撤销、成交补足便注销。原申请最多记三次共同决策，权重依次为 1、2/3、1/3，多次按各腿最大有效需求计算。资金仍归统一账户，不直接给特定币或某一核心。')
    say('MS27 只退超出 2.5 个账户百分点缓冲的被动预留。MS28 只少做第三仓新增。MS29 合并两项，保留存量，第三仓恢复按原月选和原审批进行。MS30 另在缺口未清时分步退已有仓，首次最多 2.5 点，连续最多 5 点。旧仓未卖不记可用资金。')
    say('增强倍率之和上限为 0.15，只有原条件许可才放行。MS31 在原 63／252 期投票与各核心的未覆盖新增压力占本核心目标压力比之间各取一半。MS32 另把增量压力约束在原申请内。MS33 和 MS34 分别把 MS32 叠加到 MS29 和 MS30。MS35 将增强份额均分。原信号、仓龄、防守、常规恢复和上限均保留。')
    tbl(['单独与联合','改动','较低 Calmar','入篮前','入篮后','相对 MS02 终值','最大回撤'],[[nm(k),roles[k],lower(k,'full'),lower(k,'pre'),lower(k,'post'),display(k,'relative',fmt='+.2%'),display(k,'dd')]for k in ['26',*core]])
    say('事前主项是 MS33 与 MS34。两项均落后，MS29 为结果揭晓后按原规则选出的最强对照。仅退预留几乎无增益，仅暂停新增未保住主成本收益，合并后才改善。恢复缺口可以说明资金需求，但没有稳定预测哪一侧能赚取更高收益。')
    head('三　水看现金流转，土与金看压力')
    funds=rec(A/'funds.csv')
    def waterrow(k,field,fmt='.0f'):return dual(funds,field,fmt,key=k,phase='original')
    tbl(['完整执行段','少加指令期','被动预留下降期','存量另减期','增强改配期','旧仓超过第三仓可用额度天数','次开净回收覆盖','逐日未覆盖额合计 U'],[
      [nm(k),*[waterrow(k,col) for col in ['pause','freed','extra','changed','tied']],waterrow(k,'coverage','.3%'),waterrow(k,'deficit',',.0f')]for k in ['26','27','28','29','30','32','33','34']])
    say('原执行段 1,300 期，MS02 双核心有新需求 965／958 次，同时有需求 268／267 次。存在新增且第三仓被动预留超过 2.5 点仅 27／33 次。先减少新承诺才有更多可归还的现金。少加是步进和风控前的申请变化，不能视作已成交额度。净覆盖按卖出扣买入与费用并以净减需求封顶。逐日缺口可重复跨日，不能直接计为亏损。')
    say('MS29 降低待退出资金量和超额占用天数，次开覆盖率略降。第三仓分步额外卖出虽进一步减少积压，却牺牲收益风险比。')
    acc=rec(G/'account.csv');limit=rec(L/'pressure.csv')
    tbl(['2024-11-08 阻塞决策','加密压力','V7 压力','第三仓压力','合计压力','阻塞场景全段回撤'],
       [[nm(k),*[dual(limit,n,'.3%',key=k,case='stuck',day='2024-11-08')for n in ['crypto','semi','third','total']],dual(acc,'dd',key=k,case='stuck',ref='D' if k!='D' else 'R')]for k in keys])
    say('这一决策对应 11 月 11 日结算。MS02 和 MS29 的第三仓为零，双核心合计压力仍超 100%。MS33 的受限改配将压力进一步推高。相较 R，MS02 的主要差异来自 V7 方向敞口。应先合并核算旧仓未平和新仓许可，再决定能否恢复增强。')
    say('压力沿用压力向量的 1.3 倍、分档维持保证金、第三仓跌 45% 和维持比例 15% 等原条件。加密用模拟收盘库存，V7 用原审批净名义。100% 表示假设冲击下安全余量耗尽，不代表发生真实强平。旧新名义上界可能同方向重复计算，另列在 06-bridge。')
    head('四　增量来自哪里')
    cash=rec(G/'separate.csv')
    tbl(['MS29 比 MS02','加密净差 U','V7 净差 U','第三仓净差 U','总净差 U','相对终值','固定审批剥离第三仓后'],[
      [label,*[dual(cash,k,'+,.0f',key='29',period=v)for k in ['crypto','v7','third','net']],*[dual(cash,k,'+.2%',key='29',period=v)for k in ['terminal','frozenThirdCash']]]for v,label in [('full','全窗'),('pre','入篮前'),('post','入篮后'),('earlier','最佳段前'),('spring','2026-04-08 至 07-09'),('later','最佳段后')]])
    say('后段收益主要来自 V7。去掉第三仓自身交易损益时，两条路径分别保留原预留和双核心审批，现金无再投资。该列只作归因。固定执行规模净现金可相加，指数终值按复合路径另算。')
    cyc=rec(A/'cycle.csv');fx=rec(A/'five.csv')
    tbl(['MS29 相对 MS02','木 · 修复','火 · 扩张','势能衰减','下行阶段','土 · 水下均方根差','金 · 尾损差','水 · 核心减仓及时率差'],[
       [label,*[dual(cyc,v,'+.3%',key='29',phase=ph,band='21')for v in ['wood','fire','fade','decline']],*[dual(fx,v,'+.3%',key='29',phase=ph)for v in ['earthDiff','metalDiff','waterDiff']]]for ph,label in [('dual','原执行段无 HYPE'),('post','有 HYPE')]])
    say('前四列用已完成的 21／63 期外部状态划分下一期对数收益差，另存 5／21 和 42／126。土与金为损失量，下降较好。水按共同买卖任务中两边较小的减仓请求量配平。入篮后的修复和衰减期有正贡献，但扩张与下行期相反，尾部平均损失也略有增加。')
    head('五　等敞口复算和迁移检验')
    equal=readat(U,'matched');legs=rec(A/'legMatch.csv')
    assert all(int(v['matched'])for v in equal)
    pairs=[('D','A'),('D','R'),('D','JLR96'),('29','D'),('33','D'),('34','D')]
    tbl(['较高总名义侧缩放','匹配后终值差','左侧 Calmar','右侧 Calmar','左侧回撤','右侧回撤','逐仓等名义归因'],[
      [nm(k)+' 对 '+nm(b),*[dual(equal,n,f,key=k,ref=b,phase='full')for n,f in [('relative','+.2%'),('cm','.3f'),('otherCM','.3f'),('dd','.2%'),('otherDD','.2%')]],dual(legs,'relative','+.2%',key=k,ref=b,phase='full')]for k,b in pairs])
    say('缩减平均总名义较高一侧的基础申请，再走审批、成交和连续库存，容差 0.1 个百分点。所有配对均达标。MS29 原总名义约 75.25%／75.34%，MS02 为 76.20%／76.28%。缩放后 MS29 仍赢 Calmar，但最大回撤加深约 0.61／0.40 个百分点。匹配改变双核和第三仓构成，不能将缩放产生的终值差当作新增收益。末列只用各仓平均名义比例重标原净贡献，供归因。')
    sh=readat(U,'shadow')
    tbl(['MS29 资金规则放置位置','执行段终值差','入篮前执行段','入篮后'],[
      [label,*[dual(sh,'relative','+.3%',key='29',case=t,phase=ph)for ph in ['original','dual','post']]]for t,label in [('real','仅组合执行账本'),('shadow','仅上游参照账本')]])
    say('上游参照账本影响后续核心申请，不占第二份本金。两条路径分别只改一处，差额不直接相加。入篮前仅改执行账本两档均落后，优势出现在参照路径。入篮后则几乎全部来自执行账本。两段的正增量来源并不相同。')
    trans=readat(F,'paired')
    tbl(['原样移植 MS29','相对各自母版','无 HYPE','有 HYPE','新 Calmar','母版 Calmar'],[
       [lab,*[dual(trans,'relative','+.2%',parent=t,phase=ph)for ph in ('full','pre','post')],*[dual(trans,col,'.3f',parent=t,phase='full')for col in ['cm','otherCM']]]for t,lab in [('A','MS01'),('B','14 期取样＋MS02 加密'),('C','105 期涨幅＋MS01 加密'),('E03','只换回 2022 年 1 月选标')]])
    say('这是事后可迁移性复核。每组先关掉增量逻辑逐字段复核原路径，再只打开同一套资金规则。最后一行两侧均把 2022 年 1 月的 BNO 改回 LLY。切换选标检验 MS02 对旧行情的依赖，撤掉新增资金操作检验 MS29 自身的增益，两者不同。MS01 移植后相对自身终值提高 3.73%／5.35%，但全窗回撤从 22.87%／24.00% 加深到 22.93%／24.13%。四个迁移对照均改善常规终值，同时都加深主成本回撤。MS37-C 的压力 Calmar 为 14.360，属于事后交叉归因，不能作为独立晋升依据。')
    head('六　成交、延迟及独立性')
    tbl(['相对终值差','一期延迟','旧仓阻塞','加密减仓半量','第三仓半量','不选布油','原生 94 期'],[
      [nm(k)+' 对 '+nm(b),*[dual(acc,'relative','+.2%',key=k,ref=b,case=v)for v in ['single','stuck','half','half3','exOil','native']]]for k,b in pairs])
    say('成交敏感性沿用原 1,300 期，原生 94 期从 2026-07-29 独立开账。MS02 原生窗口落后 R 和 JLR96，MS29 也没有补上。MS29 在去油重演时仍有增益，延迟执行却落后 MS02，回撤升到 32.71%／35.48%。这组数据为模拟成交。')
    con=rec(A/'concentration.csv');win=rec(A/'windows.csv')
    def rates(k,b,n):
        return '，'.join('/'.join(str(round(100*float(v['wins'])/float(v['n'])))+'%' for v in win if v['key']==k and v['ref']==b and v['width']==str(n) and v['tail']==t and v['phase']=='full')for t in ['0','1'])
    tbl(['主／压，首对齐，尾对齐','126 期胜率','252 期胜率','最大正段占比','前三占比','有效正段'],[
      [nm(k)+' 对 '+nm(b),rates(k,b,126),rates(k,b,252),*[dual(con,v,fmt,key=k,ref=b,group='block')for v,fmt in [('top1','.2%'),('top3','.2%'),('effective','.2f')]]]for k,b in pairs])
    say('126 期有 11 个完整窗口，252 期有 5 个。MS02 对 R 与 JLR96 均达到首尾 60% 门槛，但对 MS01 部分未达标。MS29 对 MS02 首对齐 126 期只赢 4／11 与 5／11，252 期均为 2／5。HYPE 后只有两个 126 期和一个 252 期窗口，不足以单独验收。')
    cuts0=readat(U,'withdraw')
    def omit(k,n):
        return '／'.join(format(float(next(v['relative']for v in cuts0 if v['cost']==c and v['key']==k and v['phase']=='full'and v['case']==c+n)),'+.2%')for c in COST)
    tbl(['切回同期 MS02 规则','撤最佳段','撤前三正段','撤 2022 年 1 月资金干预','撤 2026 年 4 至 8 月','撤 7 月 31 日'],[
        [nm(k),omit(k,'1'),omit(k,'3'),*[dual(cuts0,'relative','+.2%',phase='full',key=k,case=t)for t in ['oil','spring','weekend']]]for k in ['29','33','34']])
    say('按原 13 段加前 109 期，分别以主压对数超额排序，切回对应时段的原资金规则并延续库存和后续风险。MS29 最佳段为 2026-04-08 到 07-09。最大正段与前三正段均超过 30% 与 60% 的集中度上限。相邻的 1 期与 5 期记忆虽保住较低 Calmar，均未保住全窗及两段的全部年化、回撤和 Calmar 条件。')
    walkdata=readat(U,'walk')
    tbl(['连续选模对 MS02','终值差','选模 Calmar','同期 MS02'],[[lab,dual(walkdata,'relative','+.2%',ref='D',mode=kind),dual(walkdata,'calmar','.3f',ref='D',mode=kind),dual(walkdata,'refcm','.3f',ref='D',mode=kind)] for kind,lab in [('expand','扩展训练'),('rolling','滚动训练')]])
    say('首 504 期后每 126 期按较低 Calmar 选择，隔开最新收益一个决策期，从原账本连续执行。扩展训练小幅领先，滚动训练双负。22 条本轮路径八块 PBO 为 30.00%。同窗家族含历史失败共 313 项，按双成本去重 296 条后六块／八块 PBO 为 40.00%／52.86%，入篮后 283 条八块为 92.86%，均未满足 20% 上限。该值衡量这一组反复筛选的风险。')
    say('MS02 与 MS29 的全窗修正 DSR 均在 99.99% 以上，反映的是整体策略夏普率。它不能验证两版本之间的小差异。全部是已见历史，家族覆盖仍有限，独立前瞻为零。保留 MS02、MS01 和正式对照，MS29 只列观察。')
    head('七　下一道晋升门槛')
    say('优先验证双核同时恢复时，对旧仓未退与新仓先开的合计风险设置同一新增上限。把原趋势归属和额外风险是否获准分开。记录每次仅限制增强、恢复和未满足额度，独立检验 2024 年 11 月以外的压力期、完整成交、延迟与原生合约，不能按单日反推阈值。第三仓继续按原规则处理。')
    say('MS26 复核母版。14 条成本与情景路径全字段一致。109 期历史代理缺完整分钟成交和资金费，交接沿用 2021-10-06 库存差处理。首次运行发现代理的第三仓上限沿用退还前数值，断言阻止运行。修订版取退还后真实可用上限，关闭干预完整复核。等敞口初次运行缺缩放模块导入，修复后全量重跑该层。两份失败记录均归档，未放宽判据。')
    tbl(['冻结版本','配置','较低 Calmar','有 HYPE 较低值','相对 MS02 终值'],[[(names|baseline)[k],str(asdict(spec[k]))if k in spec else nm(k),lower(k,'full'),lower(k,'post'),display(k,'relative',fmt='+.2%')]for k in [*refs,*spec]])
    say('MS36 为执行与反证。MS37-A、B、C、E03 均为 0.1.0 版迁移诊断。MS38 至 MS40 为统计、账本和压力归因，协议与数据使用各自摘要绑定。')
    for n in (failed,prior_U):assert digest(n/'protocol.json')==read_json(n/'failed_run.json')['protocol_sha256']
    write(H/'report.md','\n\n'.join(md)+'\n')
    write(CAT/'MSR.html',figure(sheet))
    writer.write_frozen(H/'state.json',dict(goal='复核 MS02 能否在降低第三仓资金占用的同时稳定双核心恢复',research=baseline['D'],control=baseline['A'],
        formal=[baseline['R'],baseline['JLR96']],status='已见历史，未通过验收',review=names['29'],rejected=[names[k]for k in candidate if k!='29'],qualified=False,forward=0,orders=False,
        protocols=seals,problem='回收无法消除双核心同时恢复的超限。MS29撤前三贡献转负，参照账本与实际执行贡献换位。',next='只对双核新增增强设置合并预算，验证延迟、未平与非同一事件。等待新的独立行情。'))
    writer.write_frozen(CAT/'MSR.binding.json',dict(seals=seals,html=digest(CAT/'MSR.html'),report=digest(H/'report.md'),state=digest(H/'state.json'),code=digest(Path(__file__)),
        failures={q.name:digest(q/'failed_run.json')for q in [failed,prior_U]}))
    print(digest(CAT/'MSR.binding.json'))
if __name__=='__main__':report()
