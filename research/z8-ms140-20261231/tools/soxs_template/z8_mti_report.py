"""Standalone read-only diagnostic: daily risk budget vs realised relative return."""
from .z8_mti_review_r1 import *
from .z8_mti_constant import constant
from tools.data_center.storage import atomic_write
from html import escape
def locked(p,body):
    b=body.encode('utf-8')
    if p.exists():assert p.read_bytes()==b
    else:atomic_write(p,b)
def dashboard(sheet):
    panel={}
    for c in costs:
        for k in choices:
            x=regular(c,k);v=x['budget'];y=full(c,'129E')
            panel[k+c]=[np.round(a0,6).tolist()for a0 in (1.075*v[:,3],v[:,0],v[:,1],np.log(x['nav'][cut:]/y['nav'][cut:]))]
    options=''.join('<option value="'+k+'">MS'+k+'</option>'for k in choices)
    start="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>MS140–143 · 动态基础倍率与统一风险预算</title><style>
    body{max-width:1080px;margin:auto;background:#f3f5f4;color:#19353d;font:16px/1.75 system-ui,sans-serif;padding:35px 4%}
    h1{font-size:clamp(27px,4vw,40px);letter-spacing:-.02em}h2{font-size:23px;margin:35px 0 8px}
    section{background:white;padding:14px 19px;border-radius:12px;border:1px solid #d6dfdf;overflow:auto;margin:16px 0}
    select{font:inherit;background:white;border:1px solid #9cb1b9;border-radius:7px;margin:4px;padding:5px 10px}
    th,td{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;border-bottom:1px solid #e0e5e3;padding:8px 10px}
    th{color:#637681} td:first-child,th:first-child{position:sticky;left:0;background:white;text-align:left;color:#126054}
    table{font-size:14px;width:100%;border-collapse:collapse}b,small{color:#116156}svg{min-width:660px;width:100%}.warn{color:#a3402b}
    </style><small>Z8　／　MS140–143　／　历史模拟</small><h1>收缩倍率的时机，值多少收益？</h1>
    <section><select id="model">"""+options+"""</select>
    <select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select>
    <select id="scope"><option value="actual">执行段</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option><option value="late">留后段</option></select>
    <select id="mode"><option value="base">基础倍率</option><option value="load">原申请压力</option><option value="relative">对 MS129E 的终值差</option></select>
    <div id="graph"></div><input type="range" id="at" min="0" value="0" style="width:94%;accent-color:#086758"><p id="sample"></p>
    <small>拖动查看原倍率账本的决策和该期结束表现。压力为调整前的义务和申请合计，包含两种方向的最坏占用。倍率只调节双核实际请求，不影响信号资格。下方另列风险配平结果。</small></section>"""
    js="""const $=v=>document.getElementById(v),limits={actual:[0,1300],pre:[0,982],post:[982,1300],late:[813,1300]};
    function draw(reset){
      const [a,b]=limits[$('scope').value],n=b-a, [base,fixed,load,ratio]=data[$('model').value+$('cost').value],m=$('mode').value;
      const relative=ratio.slice(a+1,b+1).map(v=>Math.expm1(v-ratio[a])*100),x=m=='base'?base.slice(a,b):m=='load'?load.slice(a,b).map(t=>100*t):relative;
      const r=$('at');r.max=n-1;if(reset)r.value=x.indexOf(m=='base'?Math.min(...x):Math.max(...x));
      const j=+r.value,i=a+j,lo=m=='base'? .995:Math.min(0,...x),hi=m=='base'?1.08:Math.max(m=='load'?100:.5,...x),X=t=>74+837*t/(n-1),Y=v=>16+203*(hi-v)/(hi-lo);
      let svg='<svg viewBox="0 0 980 268" role="img" aria-label="动态风险曲线">';
      for(let q=0;q<=4;q++){let v=lo+(hi-lo)*q/4,z=Math.round((n-1)*q/4);svg+='<path d="M74 '+Y(v)+' H911" stroke="#dce6e1"/><text x="3" y="'+(Y(v)+4)+'" font-size="13">'+v.toFixed(m=='base'?3:2)+(m=='base'?'':'%')+'</text><text x="'+X(z)+'" y="245" text-anchor="middle" font-size="13">'+dates[a+z]+'</text>'}
      svg+='<polyline stroke="#146c60" fill="none" stroke-width="1.5" points="'+x.map((v,t)=>X(t).toFixed(2)+','+Y(v).toFixed(2)).join(' ')+'"/><path stroke="#bd5b20" d="M'+X(j)+' 14 V220"/>';
      $('graph').innerHTML=svg+'</svg>';
      $('sample').textContent=dates[i]+' 决策　倍率 '+base[i].toFixed(4)+'　存量压力 '+(100*fixed[i]).toFixed(2)+'%　原申请压力 '+(100*load[i]).toFixed(2)+'%　至 '+dates[i+1]+' 相对终值 '+relative[j].toFixed(2)+'%';
    }
    for(const s of ['model','scope','mode','cost'])$(s).onchange=()=>draw(true);$('at').oninput=()=>draw(false);draw(true);"""
    return start+''.join(sheet)+'<script>const dates='+json.dumps(dates[cut:])+',data='+json.dumps(panel)+';'+js+'</script></html>'
def report():
    folders=[plan,rawdir,fitdir,testdir,alt,familydir,constant,roll,out]
    assert all(check(p)for p in folders)
    md=['# 三仓统一风险预算 · MS140–143'];sheet=[]
    def say(x):md.append(x);sheet.append('<p>'+escape(x)+'</p>')
    def head(x):md.append('## '+x);sheet.append('<h2>'+escape(x)+'</h2>')
    def tbl(names,rows):
        rows=[list(map(str,v))for v in rows]
        assert all(len(v)==len(names)for v in rows)
        md.append('\n'.join('| '+' | '.join(r)+' |'for r in [names,['---']*len(names),*rows]))
        def line(v,t):return '<tr>'+''.join('<'+t+'>'+escape(a)+'</'+t+'>'for a in v)+'</tr>'
        sheet.append('<section><table>'+line(names,'th')+''.join(line(v,'td')for v in rows)+'</table></section>')
    def dual(rows,col,fmt='.2%',**kw):
        def single(c):
            v=only(rows,cost=c,**kw)[col]
            return format(float(v),fmt)if v else '不足'
        return '／'.join(single(c)for c in costs)
    def vals(rows,items,**kw):
        return [dual(rows,n,f,**kw)for n,f in items]
    def low(rows,**kw):
        return format(min(num(t,'calmar')for t in pick(rows,**kw)),'.4f')
    k=lead();mt=table(out,'metrics');ev=table(out,'events');prof=table(out,'profile');gates=table(out,'gates')
    assert k=='140A' and not read(out/'results.json')['results']['qualified']
    def score(q,ph='full',series='risk'):
        return [cls(q),*vals(mt,[('cagr','.2%'),('dd','.3%')],key=q,phase=ph,series=series),low(mt,key=q,phase=ph,series=series),*vals(mt,[('sortino','.3f'),('relative','+.3%')],key=q,phase=ph,series=series)]
    def exposure(q,what='full',series='risk'):
        return dual(prof,'avg','.4f',key=q,phase=what,series=series)
    say('本轮不晋升。按冻结训练规则选出的 MS140A 有效缓和了部分压力峰值，但相对正式 MS109b 的正贡献更集中。相对 MS129E 与相近平均倍率的固定对照，动态调节的收益不足以抵消成本。保留 MS124E 为收益参照、MS129E 为防守参照、MS134C 为恢复观察项。')
    say('适用 z8-risk-review@1.1.0。按用户要求移除独立前瞻门槛，验收结果只基于冻结历史，不将未观测结果列为通过。等名义仅供归因。所有策略判断按原共同日线与 UTC20 日切，分钟只用于模拟成交和压力评估。')
    head('一　同一账户上的六种方案')
    say('2021-05-03 至 2026-12-10，1,409 个共同收益期。主／压分别为 10／30 基点，保留原手续费、资金费和调拨。以固定 75,000 U 执行，净收益连乘。前 109 期共用历史代理，1,300 期执行模拟从 2021-10-06 开始。半导体采用 SV44-live 与 plainStep。原资格、增强投票及第三仓已承诺资金不变。')
    say('土衡量承载。h 按已持库存、未处理的买入、半导体结转和第三仓当日义务计算存量压力，p 再覆盖当日有效申请。反向先覆盖旧方向与新开方向的同时占用。风险使用 1.3 倍冲击和分档保证金。以两者决定基础倍率，最终保留原有逐层硬审批。')
    tbl(['版本','形成收缩比例的规则','目的'],[['MS140','(p−80%) / 15%，截在 0 与 1 之间','只在接近压力上限时收缩'],['MS141','min(p / 95%, 1) 的平方','随需求压力连续收缩'],['MS142','min(h / 95%, 1) × min(p / 95%, 1)','同时考虑已占用与新申请']])
    say('金限制新增。基础倍率以 1.075 为上限，按上述比例减去至多 0.075。每日最多降 0.025，恢复首步至多 0.0125，连续上调最多 0.025。调整作用于第三仓审批和仓龄减速之后的双核有效请求，早于最终保证金审批，等比例计入半导体收益与调拨费。前 982 期用于生成两币输入的参考账本固定为 MS129E，避免重复缩放。')
    say('水决定是否有风险额度可以回流。A 路线沿用 MS129E。B 路线增加 MS134C 恢复，要求加密已成交净减量与前次应减量重合，且组合存量压力实际下降。原续持许可仍在的半导体申请，最多恢复被拒部分四分之一，压力增量不超过已确认减仓压力、存量降幅和 0.625 点的最小值。额度当期失效。木和火沿用原趋势资格和增强机制。')
    tbl(['方案','主／压平均基础倍率','收缩状态期数','实际恢复期数','恢复≥1 U期数','净恢复名义累计 U'],[[cls(i),exposure(i,series='raw'),*vals(prof,[('lower','.0f'),('fund','.0f'),('material','.0f'),('totalReleased',',.1f')],key=i,phase='full',series='raw')]for i in choices])
    say('倍率统计覆盖执行段。恢复名义是批准差额之和，不等于已成交额。原 MS134C 直接放行两档各 11 期，其中存量压力较前期下降的只有各 3 期，新增证据稀疏。')
    head('二　先冻结再比较')
    say('2024-12-31 以前 922 期训练。以组合净日收益样本标准差乘 √252 表示年化波动率。各成本仅下调训练风险较高一侧的倍率上限，目标相对误差 0.5% 以内。选优先看训练期原倍率及配平后常规压力超限，再看匹配、贡献集中度、配平后的较低共同收盘 Calmar 和较低索提诺。锁定后 487 期不再调参。历史均已见。')
    fitrows=both(fitdir,'fit');design=table(fitdir,'train')
    tbl(['训练排序','原倍率与配平超限日合计','候选上限','对照上限','训练波动误差','训练低 Calmar','前三正段达标'],[[cls(j),r['hits'],*vals(fitrows,[('scale','.5f'),('reference','.5f'),('gap','.3%')],key=j),format(num(r,'low'),'.4f'),'否'if int(r['concentrated'])else'是']for r in design for j in [r['key']]])
    say('MS140A、B 的训练风险高于正式版本，降低候选倍率。MS141 与 MS142 的训练风险较低，降低对照倍率。表内相对数使用各自行的配平对照。跨组比较时需要同时看风险差与原倍率结果。')
    baseline=['E','39S','124E','129E','134C']
    headers=['路径','净年化','日历回撤','低 Calmar','索提诺','对正式终值差']
    tbl(['原倍率 · 全窗',*headers[1:]],[score(i,'full','raw')for i in [*baseline,*choices]])
    for ph,title in [('late','留后 487 期'),('full','全窗'),('pre','无 HYPE · 1,091 期'),('post','有 HYPE · 318 期')]:
        tbl(['等风险 · '+title,*headers[1:]],[score('E',ph,'raw')]+[score(i,ph)for i in ['124E','129E','134C',*choices]])
    say('MS124E、MS129E 与 MS134C 使用 MS139 的同口径配平记录，正式版行列示未调倍率。各段在期初重置统计高水位，实仓状态连续。HYPE 分界为 2025-09-05，后段属于留后期。日历回撤含周末，Calmar 用共同收盘。分段差异不能直接归因于 HYPE。')
    tbl(['MS140A 对母版','区间','终值差','Calmar 差','实际年化波动差'],[[cls(b),title,*vals(table(out,'cross'),[('delta','+.3%'),('deltaCM','+.4f'),('volGap','+.3%')],key=k,phase=ph,ref=b,series='risk')]for b in CAND for ph,title in [('full','全窗'),('late','留后')]])
    tbl(['等风险 · 全窗','净值倍数','10%次数','15%次数','20%次数','20%天数','最长回撤天数','尾部均损','上行捕获','夏普','年换手'],[[cls(i),*vals(mt,[('multiple','.1f'),('n10','.0f'),('n15','.0f'),('n20','.0f'),('d20','.0f'),('longest','.0f'),('tailLoss','.2%'),('upcapture','.2%'),('sharpe','.3f'),('turn','.2f')],key=i,series='risk',phase='full')]for i in [*CAND,k]])
    head('三　损失来自整体规模还是调节时机')
    c0=table(constant,'profile');step=table(constant,'steps')
    tbl(['动态对恒定','恒定倍率','动态波动率','恒定波动率','终值差','Calmar 差'],[[lab,*vals(c0,[('controlScale','.5f'),('vol','.2%'),('refVol','.2%'),('relative','+.3%'),('excessCM','+.4f')],phase=ph,ref='constant')]for ph,lab in [('full','全窗'),('pre','入篮前'),('post','入篮后'),('late','留后')]])
    tbl(['相对恒定版 · 现金 U','天数','加密','半导体','第三仓','总差额'],[[lab,*vals(step,[('n','.0f'),('COIN','+,.1f'),('SV44','+,.1f'),('third','+,.1f'),('net','+,.1f')],phase='full',ref='constant',stage=ss)]for ss,lab in [('cut','下调倍率'),('low','低位保持'),('restore','上调倍率'),('full','其余时段')]])
    say('看到半导体拖累后，追加一个不参与排名的归因。取前 813 个实际执行期的平均基础倍率，固定在 MS129E 重新跑，不使用未来数据调参。各决策到下一收盘的损益按当日倍率方向归组，包含持仓延续与资金反馈。收缩期差额主要来自半导体，恢复期差额主要来自加密。')
    head('四　贡献集中度与抗过拟合')
    tbl(['对同期正式对照','口径','正段数','负段数','最大占比','前三占比','有效正段','去最佳后','去前三后'],[[cls(i),name,*vals(ev,[('positive','.0f'),('negative','.0f'),('top1','.2%'),('top3','.2%'),('effective','.2f'),('remove1','+.2%'),('remove3','+.2%')],key=i,series=q,phase='full',source='event')]for i in [*CAND,*choices]for name,q in [('原倍率','raw'),('等风险','risk')]])
    say('按事前 14 组计算相对净对数财富差的正贡献，前三占比上限 60%。扣除前三为差值归因。六个新方案均未降低集中度。MS140A 全窗等风险前三占 81.99%／81.61%，剔除后三仓相对正式版终值为 −5.07%／−4.19%。')
    restore=both(alt,'restore')
    tbl(['实际撤回母版','对 MS129E 终值','对 MS124E 终值','对正式版终值'],[[lab,*[dual([q for q in restore if q['case']==q['cost']+name],'relative','+.3%',ref=b)for b in ['129E','124E','E']]]for name,lab in [('event1','原组最佳'),('event3','原组前三'),('fixed1','63期最佳'),('fixed3','63期前三')]])
    say('撤回重演按相对 MS129E 正贡献最大的原分段和 63 期块，把该段的决策切回母版，没有重置持仓。各成本按自身最好区间展示，另保存跨成本交叉复核。若只恢复母版即可取回收益，不能认定动态节奏具有独立优势。')
    ws=table(out,'windows')
    def wins(q,p,w,h):
        return '／'.join(r['wins']+'/'+r['count'] for r in pick(ws,key=k,series=q,phase=p,width=str(w),tail=str(h)))
    tbl(['MS140A 窗口','口径','126 首','126 尾','252 首','252 尾'],[[name,cap,*[wins(q,p,w,h)for w in [126,252]for h in [0,1]]]for cap,q in [('原倍率','raw'),('等风险','risk')]for name,p in [('全窗','full'),('无 HYPE','pre'),('有 HYPE','post')]])
    say('按各窗口内重新归一的共同收盘 Calmar 比较。每项至少四个完整窗，入篮后不足。主压及首尾各自 60% 才通过。')
    walkdata=both(roll,'walk')
    tbl(['滚动选模','对正式','对 MS124E','对 MS129E','对 MS134C'],[[name,*[dual(walkdata,'relative','+.3%',method=m,phase='joint',ref=b)for b in ['E','124E','129E','134C']]]for name,m in [('扩展','expand'),('滚动','roll')]])
    say('原倍率历史训练 504 期起，隔离 21 期，每 126 期从六个新方案和两个母版中重选，以两档成本中较低的 Calmar 排名。二者均先选 MS140A 一段，再连续七段选 MS134C，最后一段只有两期。两条选模路径相同，不重复计作证据。')
    pbo=table(familydir,'pbo')
    tbl(['试验族','分段','原记录数','去重','六块 PBO','八块 PBO'],[[name,lab,r['total'],r['unique'],*[format(num(only(pbo,scope=q,phase=p,blocks=b),'pbo'),'.2%')for b in ['6','8']]]for name,q in [('本轮含对照','local'),('历史累计','union')]for lab,p in [('全窗','full'),('无 HYPE','pre'),('有 HYPE','post'),('留后','late')]for r in [only(pbo,scope=q,phase=p,blocks='8')]])
    say('累计 627 项加六个新版本及两个参数邻档，按双成本每日净收益联合去重。原倍率低 Calmar 选模的历史 PBO 只能作诊断，未模拟先按风险筛选的完整研究过程。MS140A 全窗累计族校正 DSR 为 '+dual(table(familydir,'dsr'),'adjusted','.3%',scope='union',phase='full',key=k)+'。')
    head('五　执行和压力')
    tails=table(out,'tails');sc=table(out,'scenes')
    priorstress=table(audit139.out,'risk');priorheavy=table(audit139.out,'heavy')
    def aggregate(i,kind):
        rs=[]
        for c in costs:
            vals0=pick(priorstress,key=i,cost=c,series=kind,phase='full')
            v=max(float(r['peak'])for r in vals0)
            rs.append(format(v,'.3%'))
        return '／'.join(rs)
    priorrows=[[cls(i),lab,aggregate(i,old),dual(priorheavy,'hits','.0f',key=i,series=old)] for i in ['124E','129E','134C']for lab,old in [('原倍率','raw'),('等风险','calibrated')]]
    tbl(['六情景','口径','1.3 倍最差压力','1.5 倍超限日'],priorrows+[[cls(k),lab,dual(tails,'peak','.3%',series=q),dual(tails,'heavy','.0f',series=q)]for lab,q in [('原倍率','raw'),('等风险','risk')]])
    tbl(['MS140A','口径','压力峰值','超限日','日历最大回撤','相对同情景正式终值','Calmar'],[[name,lab,*vals(sc,[('riskPeak','.3%'),('hits','.0f'),('dd','.3%'),('relative','+.3%'),('calmar','.3f')],case=m,series=q,phase='full')]for name,m in zip(['常规','迟一期','加密半量','第三仓半量','旧仓阻塞','去油'],stages)for lab,q in [('原倍率','raw'),('等风险','risk')]])
    say('1.3 倍压力覆盖加密 52%、杠杆半导体工具 58.5%、SPY 19.5% 逆向冲击及第三仓下跌 45% 与维持保证金 15%。100% 表示模型资金缺口，不代表实际强平概率。分钟模拟加密成交、资金费和延后卖出上界，半导体和第三仓保留原义务。1.5 倍为固定本金跨情景同日去重。MS140A 两成本、两种倍率共 24 条情景各 2,723,100 分钟。母版取 MS139，部分旧档迟一期、去油只有日级压力。')
    fees=table(out,'fees')
    tbl(['风险配平 · 执行段','加密成交率','减仓成交率','账本费用 U','调拨费 U','资金费净额 U'],[[name,*vals(fees,[('fill','.2%'),('reduce','.2%'),('fee',',.0f'),('transfer',',.0f'),('fund','+,.0f')],series='risk',case=m)]for name,m in zip(['常规','迟一期','加密半量','第三仓半量','旧仓阻塞','去油'],stages)])
    say('首次配平因两版报价分类回调共用缓存中止。02-matched-r1 分进程重跑并先核验正式版。初次完整审计对迟一期的第三仓名义使用了 1 倍本金核验，按既有规则改为该场景 1.5 倍名义，原持仓仍足额占用，风险按全部义务核算。仅修正检查，不改变模拟成交、压力或验收。两次中止均留档。')
    head('六　晋升判定')
    tbl(['项目','结果','判据'],[[r['item'],r['result'],r['requirement']]for r in gates])
    say('当前版本在同风险留后段略好于 MS109b，低 Calmar 仍低于三个母版。MS142A 留后表现高于 MS140A，但训练期未入选且风险标尺与正式版配平时下调了对照，不能以事后优胜替换。停止在当前三种名义压力曲线上继续调参数。优先区分新增杠杆和盈利头寸价格漂移，下一步可只限制额外主动新增，同时保留已盈利持仓的原退出规则。')
    registry=names()|{q:ALLIDS[q] for q in refs}
    tbl(['历史与研究版本','编号'],[[j,v]for j,v in registry.items()])
    say('03 为压力路径，04 为撤销及扰动，04b 为过拟合，04c 为后验固定倍率对照，05 为滚动，06-assessment-r1 为汇总。各窗换手区间见 metrics.csv，内部成交与组合外层订阅不可视作实际账户成交次数。未改正式策略、默认检阅或交易状态。')
    locked(home/'report.md','\n\n'.join(md)+'\n')
    locked(cat/'MS143.html',dashboard(sheet))
    seals={p.name:z.verify(p)for p in folders}
    z.write_frozen(home/'state.json',dict(version='MS140-143@0.1.0',goal='三仓动态承载与集中度、等风险业绩及尾部保护',registry=registry,selected=k,verdict=read(out/'results.json')['results']['verdict'],standard=standard,forwardGate=False,nominalGate=False,promoted=False,orders=False,history='已见',asof=dates[-1],gates=gates,seals=seals,facts=['原基础倍率的动态降档改善极端压力','收益贡献更集中','动态版弱于相近平均倍率固定母版'],next='保留存量盈利头寸，约束主动新增'))
    z.write_frozen(cat/'MS143.binding.json',dict(seals=seals,failures={p.parent.name:digest(p)for p in home.glob('*/failed_run.json')},report=digest(home/'report.md'),html=digest(cat/'MS143.html'),state=digest(home/'state.json'),code=digest(Path(__file__)),file=Path(__file__).name))
    print(digest(home/'report.md'))
if __name__=='__main__':report()
