"""Standalone read-only diagnostic: daily risk budget vs realised relative return."""
from .z8_mtj_verify import *
from tools.data_center.storage import atomic_write
from html import escape
def locked(p,body):
    b=body.encode('utf-8')
    if p.exists():assert p.read_bytes()==b
    else:atomic_write(p,b)
def dashboard(sheet):
    panel={}
    for c in costs:
        for k in ['144R','144N','144X']:
            x=regular(c,k);v=x['permission'];y=full(c,'129E')
            panel[k+c]=[np.round(a0,6).tolist()for a0 in (v[:,25:32].sum(1)*S,v[:,2],v[:,0],np.log(x['nav'][cut:]/y['nav'][cut:]))]
    options=''.join('<option value="'+k+'">MS'+k+'</option>'for k in ['144R','144N','144X'])
    start="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>MS144–153 · 十轮抗过拟合复核</title><style>
    body{max-width:1080px;margin:auto;background:#f3f5f4;color:#19353d;font:16px/1.75 system-ui,sans-serif;padding:35px 4%}
    h1{font-size:clamp(27px,4vw,40px);letter-spacing:-.02em}h2{font-size:23px;margin:35px 0 8px}
    section{background:white;padding:14px 19px;border-radius:12px;border:1px solid #d6dfdf;overflow:auto;margin:16px 0}
    select{font:inherit;background:white;border:1px solid #9cb1b9;border-radius:7px;margin:4px;padding:5px 10px}
    th,td{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;border-bottom:1px solid #e0e5e3;padding:8px 10px}
    th{color:#637681} td:first-child,th:first-child{position:sticky;left:0;background:white;text-align:left;color:#126054}
    table{font-size:14px;width:100%;border-collapse:collapse}b,small{color:#116156}svg{min-width:660px;width:100%}.warn{color:#a3402b}
    </style><small>Z8　／　MS144–153　／　历史模拟</small><h1>只限制新增，能否保住趋势收益？</h1>
    <section><select id="model">"""+options+"""</select>
    <select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select>
    <select id="scope"><option value="actual">执行段</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option><option value="late">留后段</option></select>
    <select id="mode"><option value="base">本次少批的名义（U）</option><option value="load">原申请压力</option><option value="relative">对 MS129E 的终值差</option></select>
    <div id="graph"></div><input type="range" id="at" min="0" value="0" style="width:94%;accent-color:#086758"><p id="sample"></p>
    <small>拖动查看原倍率账本的决策和该期结束表现。压力为调整前的义务和申请合计，包含两种方向的最坏占用。少批金额不代表节省本金，仅比较当期批准量。下方另列风险配平结果。</small></section>"""
    js="""const $=v=>document.getElementById(v),limits={actual:[0,1300],pre:[0,982],post:[982,1300],late:[813,1300]};
    function draw(reset){
      const [a,b]=limits[$('scope').value],n=b-a, [base,fixed,load,ratio]=data[$('model').value+$('cost').value],m=$('mode').value;
      const relative=ratio.slice(a+1,b+1).map(v=>Math.expm1(v-ratio[a])*100),x=m=='base'?base.slice(a,b):m=='load'?load.slice(a,b).map(t=>100*t):relative;
      const r=$('at');r.max=n-1;if(reset)r.value=x.indexOf(Math.max(...x));
      const j=+r.value,i=a+j,lo=Math.min(0,...x),hi=Math.max(m=='load'?100:.5,...x),X=t=>74+837*t/(n-1),Y=v=>16+203*(hi-v)/(hi-lo);
      let svg='<svg viewBox="0 0 980 268" role="img" aria-label="动态风险曲线">';
      for(let q=0;q<=4;q++){let v=lo+(hi-lo)*q/4,z=Math.round((n-1)*q/4);svg+='<path d="M74 '+Y(v)+' H911" stroke="#dce6e1"/><text x="3" y="'+(Y(v)+4)+'" font-size="13">'+v.toFixed(m=='base'?0:2)+(m=='base'?'':'%')+'</text><text x="'+X(z)+'" y="245" text-anchor="middle" font-size="13">'+dates[a+z]+'</text>'}
      svg+='<polyline stroke="#146c60" fill="none" stroke-width="1.5" points="'+x.map((v,t)=>X(t).toFixed(2)+','+Y(v).toFixed(2)).join(' ')+'"/><path stroke="#bd5b20" d="M'+X(j)+' 14 V220"/>';
      $('graph').innerHTML=svg+'</svg>';
      $('sample').textContent=dates[i]+' 决策　少批 '+base[i].toFixed(1)+' U　存量压力 '+(100*fixed[i]).toFixed(2)+'%　原申请压力 '+(100*load[i]).toFixed(2)+'%　至 '+dates[i+1]+' 相对终值 '+relative[j].toFixed(2)+'%';
    }
    for(const s of ['model','scope','mode','cost'])$(s).onchange=()=>draw(true);$('at').oninput=()=>draw(false);draw(true);"""
    return start+''.join(sheet)+'<script>const dates='+json.dumps(dates[cut:])+',data='+json.dumps(panel)+';'+js+'</script></html>'
def report():
    folders=[*pathsJ[:6],blocks_ok,*pathsJ[7:]]
    assert all(check(p)for p in folders)
    md=['# MS144–153 · 十轮抗过拟合复核'];sheet=[]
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
    k=lead();mt=table(periods,'metrics');ev=table(periods,'events');prof=table(periods,'profile');gates=table(verdictdir,'gates')
    assert k=='144R' and not read(verdictdir/'results.json')['results']['qualified']
    say('结论　MS144R 通过训练期筛选，完整验收未通过。相同训练风险下，后 487 期优于正式 MS109b，但低于 MS129E、MS124E 和 MS134C。限制新增缓解了上一轮整体收缩的收益损失，仍未证明相对原防守母版有稳定增益。保留原策略，未改检阅或委托。')
    say('窗口 2021-05-03 至 2026-12-10，1,409 个纽约共同收益期。前 109 期保留代理，随后 1,300 期模拟成交。7.5 万 U 固定执行，收益指数逐期连乘。主／压力成本 10／30 基点，含冻结资金费和调拨。半导体仓使用 SV44-live 和 plainStep。决策限已完成日线，分钟只核验模拟执行和压力。')
    say('十轮为同一协议的十项不同验证，共享历史样本，不能作为十份独立支持。独立前瞻按已确认规则移出门槛，等名义仅作归因。按照 z8-risk-review@1.1.0，主压分别与正式 MS109b 比较，以共同收盘 Calmar 的较低值排名。日历回撤含周末。')
    def results(j,p,q):
        cond=dict(key=j,phase=p,series=q)
        return [cls(j),*vals(mt,[('cagr','.2%'),('dd','.3%'),('calmar','.3f')],**cond),low(mt,**cond),*vals(mt,[('sortino','.3f'),('relative','+.3%')],**cond)]
    columns=['净年化','日历最大回撤','Calmar','低 Calmar','索提诺','对正式终值差']
    for ph,label in [('late','留后 487 期'),('full','全窗'),('pre','无 HYPE · 1,091 期'),('post','有 HYPE · 318 期')]:
        tbl(['等风险 · '+label,*columns],[results('E',ph,'raw')]+[results(j,ph,'risk')for j in ['124E','129E','134C','140A',*trialsJ]])
    say('无 HYPE 与有 HYPE 在 2025-09-05 共同收盘衔接，分段重置高水位，不清空持仓。HYPE 后段是留后段的一部分。数据全部已见，分段不能单独说明币种的因果作用。')
    head('第 1 轮　保留已有仓位，隔离新增风险')
    say('先按 MS129E 取得本次批准，再扣除同向库存与在途买入覆盖量。附加限制只作用于尚未承诺的增量，不能迫使盈利存量额外卖出，原有减仓与退出照常。前 982 个执行期的两币参考账本按母版单独运行，避免同一限制施加两次。')
    say('沿用 MS140A 的压力区间。含旧仓、未退出义务与新申请的压力从 80% 上升到 95% 时，折扣线性增加至 0.075 / 1.075，收紧每期最多 0.025 / 1.075，恢复先半步。144N 限全部新增，144X 只扣可选增强，144R 在存量压力下降、同向许可持续时，让上一期额外受限的基础需求免于重复扣减。')
    inventory=table(rawdir,'inventory')
    tbl(['原倍率版本','实际扣减期数','缓解期数','累计少批 U','加密损益差 U','半导体损益差 U','第三仓损益差 U','对 MS129E 终值'],[[cls(j),*vals(inventory,[('active','.0f'),('recovery','.0f'),('cut',',.0f')],key=j,phase='actual'),*vals(prof,[('crypto','+,.0f'),('semi','+,.0f'),('third','+,.0f'),('vsParent','+.3%')],key=j,series='raw',phase='full')]for j in trialsJ])
    def winner(j,c,sl):
        x=regular(c,j);v=x['permission'];q=v[:,25:32][:,sl]
        mask=(v[:,39:46]>0)&(v[:,4:11]*x['approval'][:,31:38]>0.)
        return (q*mask[:,sl]).sum()/max(q.sum(),1.e-10)
    tbl(['事后库存归因','浮盈同向腿占扣减额','半导体浮盈同向腿占本仓扣减额'],[[cls(j),*['／'.join(format(winner(j,c,sl),'.2%')for c in costs)for sl in [slice(None),slice(4,7)]]]for j in trialsJ])
    say('库存回放核对空仓、残量、在途与反向仓。原 MS129E 目标、净值、费用、审批及分钟账本复现一致。累计少批是各日批准差之和，可能多日覆盖同一需求。浮盈归因按决策时可见成本计算，不代表此后一定盈利。')
    head('第 2 轮　等风险训练和预先锁定')
    fits=both(fitdir,'fit')
    tbl(['训练排序','倍率','波动率相对误差','超线日合计','低 Calmar','前三集中度达标'],[[cls(j),dual(fits,'scale','.6f',key=j),dual(fits,'gap','.3%',key=j),item['hits'],format(num(item,'low'),'.4f'),'未达标'if int(item['concentrated'])else'达标']for item in table(fitdir,'train')for j in [item['key']]])
    say('仅使用截至 2024-12-31 的前 922 期，按净日收益标准差调低高风险一侧的基础请求倍率，误差上限 0.5%。先看原倍率和配平后的资金缺口，再看训练误差、正贡献集中度、低 Calmar 和索提诺。MS144X 的原倍率主成本在 2024-02-29 出现 100.412% 压力。MS144R 按预设次序进入后续验证。')
    tbl(['原倍率 · 全窗',*columns],[results(j,'full','raw')for j in ['E','39S','JLR96','124E','129E','134C','140A',*trialsJ]])
    head('第 3 轮　跨起点与分段')
    ws=table(periods,'windows');anchors=table(periods,'anchors')
    def rate(series,p,n,h):
        return '／'.join(v['wins']+'/'+v['count'] for v in pick(ws,key=k,series=series,phase=p,width=str(n),tail=str(h)))
    tbl(['MS144R 对正式','126 首','126 尾','252 首','252 尾'],[[lab,*[rate('risk',p,n,h)for n in (126,252)for h in (0,1)]]for p,lab in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE'),('late','留后')]])
    tbl(['等风险达标起点','期间','126 期','252 期'],[[cls(b),lab,*[v['both']+'/'+v['valid'] if int(v['valid']) else '不足'for n in ('126','252') for v in pick(anchors,series='risk',ref=b,phase=p,width=n)]]for b in ['E','129E']for lab,p in [('全窗','full'),('无 HYPE','pre'),('有 HYPE','post')]])
    say('各起点内部不重叠，两成本 Calmar 胜率均至少 60% 才计达标，起点之间有重叠。每项至少需四窗。有 HYPE 段最多两个 126 期块、一个 252 期块。')
    head('第 4 轮　按时间重新选择')
    walkrows=both(rolldir,'walk');folddata=read(rolldir/'protocol.json')['parameters']['detail']['folds']
    tbl(['训练起点 · 滚动','训练截止','验证起点','验证截止','扩展','滚动'],[[t['trainStart'],t['trainEnd'],t['start'],t['end'],cls(e['key']),cls(t['key'])]for e,t in zip(folddata['expand'],folddata['roll'])])
    tbl(['顺序复合','对正式','对 MS124E','对 MS129E','对 MS134C'],[[lab,*[dual(walkrows,'relative','+.3%',ref=i,phase='joint',method=q)for i in ['E','124E','129E','134C']]]for lab,q in [('扩展','expand'),('滚动','roll')]])
    say('从 504 期开始，隔离 21 期，每 126 期只用已发生的原倍率双档低 Calmar 在三项新方案与三个母版中重选。保留跨界库存，末尾两期只计整体。两套历史时序选择全都回到 MS124E 或 MS134C。')
    head('第 5 轮　集中度与整段撤回')
    tbl(['相对正式版','口径','正段','负段','最大占比','前三占比','有效正段','扣最大后','扣前三后'],[[cls(j),lab,*vals(ev,[('positive','.0f'),('negative','.0f'),('top1','.2%'),('top3','.2%'),('effective','.2f'),('remove1','+.2%'),('remove3','+.2%')],key=j,phase='full',source='event',series=ss)]for j in ['124E','129E','134C','140A',*trialsJ]for ss,lab in [('raw','原倍率'),('risk','等风险')]])
    remove=both(ablation,'restore')
    tbl(['切回 MS129E','对母版终值','对正式终值','对母版 Calmar 差'],[[lab,*[dual([v for v in remove if v['case']==v['cost']+tag],t,f,ref=b)for b,t,f in [('129E','relative','+.3%'),('E','relative','+.3%'),('129E','excessCM','+.4f')]]]for tag,lab in [('event1','原分段最佳'),('fixed1','63 期最佳'),('fixed3','63 期前三')]])
    say('对正式版按正的净对数财富差分摊，扣除列仅作会计归因。对直接母版用原倍率重新走全部后续成交，旧仓、成本和资金反馈持续结转。14 段中只有 2025-11-26 至 2026-04-08 对 MS129E 为正，11 段为负，其余近零，无法按原分组撤回三个正贡献段。固定 63 期分组单独列出。')
    head('第 6 轮　分块重采样与多重比较')
    paired=table(blocks_ok,'paired');ci=table(blocks_ok,'intervals')
    tbl(['等风险对照','整段主／压终值差','126 期下界','126 期上界','两档同时为正','联合 p','校正 p'],[[cls(b),format(num(v,'main'),'+.3%')+'／'+format(num(v,'stress'),'+.3%'),*vals(ci,[('low','+.2%'),('high','+.2%')],key=k,ref=b,series='risk',phase='full',width='126'),format(num(only(ci,key=k,ref=b,series='risk',phase='full',width='126',cost='main'),'joint'),'.2%'),format(num(v,'p'),'.4f'),format(num(v,'holm'),'.4f')]for b in ['E','129E','134C','124E'] for v in pick(paired,key=k,ref=b,series='risk')])
    say('以 63 和 126 期分别进行 5,000 次循环分块抽样，两成本共用同一时间索引。表格给出 126 期历史经验区间的 2.5% 与 97.5% 分位。原 14 段双档同时翻转符号，取较小累计增量作单侧检验，24 项以 Holm 修正。事件不保证独立，抽样未重算成交，不能解读为未来概率。')
    head('第 7 轮　相邻参数与方向')
    local=table(verdictdir,'neighbor')
    tbl(['邻档','全窗年化','对 MS144R 终值','对 MS129E 终值','对正式 Calmar 差','压力峰值'],[[lab,dual(local,'cagr',key=j,ref=k,phase='full'),*[dual(local,t,f,key=j,ref=b,phase='full')for b,t,f in [(k,'relative','+.3%'),('129E','relative','+.3%'),('E','excessCM','+.4f'),('E','riskPeak','.3%')]]]for j,lab in [('150L','强度 0.75 倍'),('150H','强度 1.25 倍'),('150S','起点 75%'),('150F','起点 85%')]])
    say('四项预设对照原倍率均保留，按两成本同时胜过正式版统计邻域。两种减弱限制的改动都优于中心版，两种加大限制的改动均落后。该方向性支持缩小干预。')
    head('第 8 轮　时间错位、成交与尾部')
    sc=table(verdictdir,'scenes');tails=table(verdictdir,'tails');fees=table(verdictdir,'fees')
    tbl(['MS144R','口径','1.3 倍峰值','超限日','日历最大回撤','低 Calmar','对同情景正式终值'],[[lab,tag,*vals(sc,[('riskPeak','.3%'),('hits','.0f'),('dd','.2%')],series=q,phase='full',case=j),low(sc,series=q,phase='full',case=j),dual(sc,'relative','+.2%',series=q,phase='full',case=j)]for j,lab in zip(stages,['正常','延迟一期','加密半量','第三仓半量','旧仓阻塞','去油'])for q,tag in [('raw','原倍率'),('risk','配平后')]])
    heavy=table(audit139.out,'heavy')
    tbl(['1.5 倍冲击','原倍率超限日','配平后超限日'],[[cls(j),*[dual(heavy,'hits','.0f',key=j,series=q)for q in ['raw','calibrated']]]for j in CAND]+[[cls(k),*[dual(tails,'heavy','.0f',series=q)for q in ['raw','risk']]]])
    say('1.3 倍不利冲击采用加密 52%、杠杆行业工具 58.5%、SPY 19.5%，第三仓 45% 损失和 15% 维持保证金。分钟模拟加密，覆盖在途、同分钟先买和整段推迟卖出。半导体和第三仓按日内义务估计，损益按期结算。达到 100% 是模型资金缺口，不能当成真实强平概率。1.5 倍使用固定本金按日期去重。')
    tbl(['配平后执行段','加密成交率','减仓成交率','费用 U','调拨费 U','资金费净额 U'],[[name,*vals(fees,[('fill','.2%'),('reduce','.2%'),('fee',',.0f'),('transfer',',.0f'),('fund','+,.0f')],series='risk',case=j)]for j,name in zip(stages,['正常','延迟一期','加密半量','第三仓半量','阻塞','去油'])])
    tbl(['配平后全窗','指数倍数','10%次数','15%次数','20%次数','20%天数','最长回撤天数','尾均损','上行捕获','夏普','年换手'],[[cls(j),*vals(mt,[('multiple','.1f'),('n10','.0f'),('n15','.0f'),('n20','.0f'),('d20','.0f'),('longest','.0f'),('tailLoss','.2%'),('upcapture','.2%'),('sharpe','.3f'),('turn','.2f')],key=j,series='risk',phase='full')]for j in [*CAND,*trialsJ]])
    say('各策略、期间和成本下的非零换手区间数及年均天数见 metrics.csv。半导体外层为组合风险订阅，无法确认全部实盘成交次数。迟一期情景按原第三仓 1.5 倍名义核验本金，风险仍计全部未平义务。')
    head('第 9 轮　等平均折扣与延后信号')
    null=table(verdictdir,'placebo')
    tbl(['对照相对 MS144R','期间','终值差','Calmar 差','日历回撤','压力峰值'],[[lab,title,*vals(null,[('relative','+.3%'),('excessCM','+.4f'),('dd','.2%'),('riskPeak','.3%')],key=j,ref=k,phase=q)]for j,lab in [('152-flat','恒定折扣'),('152-lag','压力延后一日')]for q,title in [('full','全窗'),('late','留后')]])
    say('152-flat 取前 813 个执行期平均折扣率固定，仍只限制可新增部分，历史均值只适合留后解释。152-lag 只把附加压力指标延后一期，原申请、库存和母版时钟不变。对照列正值说明该项比冻结候选高。两种反证不参与改选。')
    head('第 10 轮　过拟合概率和晋升')
    pbo=table(verdictdir,'pbo')
    tbl(['试验族','分段','记录数','路径数','六块 PBO','八块 PBO'],[[lab,title,r['total'],r['unique'],*[format(num(only(pbo,scope=q,phase=p,blocks=n),'pbo'),'.2%')for n in ['6','8']]]for q,lab in [('local','本轮含对照'),('union','累计')]for p,title in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE'),('late','留后')]for r in pick(pbo,scope=q,phase=p,blocks='8')])
    say('累计 635 项加三种新增规则、四项邻档和两项时间对照。原倍率路径按双成本日收益共同去重，按较低 Calmar 评估选模，未模拟全部研究决策。MS144R 累计族校正 DSR 为 '+dual(table(verdictdir,'dsr'),'adjusted','.4%',scope='union',key=k,phase='full')+'。')
    tbl(['验收项目','结果','要求'],[[r['item'],r['result'],r['requirement']]for r in gates])
    say('独立前瞻和等名义均未作为否决项。两个 time 项只列为反证。现有证据不支持把额外折扣加入正式策略。下一步优先核验半导体内部两个短模块和方向模块的新增需求，区分逆势补仓、趋势加仓与保护后的恢复，先评估可改善的上限。')
    tbl(['试验名','版本'],[[k0,i] for k0,i in (namesJ|fixedIDs).items()])
    say('首轮目录绑定复用了旧路径，冻结器拒绝写入，已核对原摘要并改为本轮目录。第六轮初版统计在封存时出现重名，06-block-r1 重新生成并逐字节核对四张原始结果表。没有改动入选规则或重选。保留全部失败记录。')
    locked(home/'report.md','\n\n'.join(md)+'\n')
    locked(cat/'MS153.html',dashboard(sheet))
    seals={p.name:z.verify(p)for p in folders}
    z.write_frozen(home/'state.json',dict(version='MS144-153@0.1.0',goal='限制主动新增与趋势存量分离的十轮抗过拟合',registry=namesJ|fixedIDs,selected=k,verdict=read(verdictdir/'results.json')['results']['status'],criteria=standard,forwardGate=False,nominalGate=False,promoted=False,orders=False,asof=dates[-1],history='已见',gates=gates,seals=seals,rounds=[dict(stage=n+144,folder=p.name,review=read(p/'results.json')['results']['review']) for n,p in enumerate(folders[1:])],findings=['原始存量不被额外削减','原倍率只在一组事件中优于 MS129E','等风险后未优于原母版'],next='先核验半导体内部新增需求与压缩代价'))
    z.write_frozen(cat/'MS153.binding.json',dict(seals=seals,failures={p.parent.name:digest(p)for p in home.glob('*/failed_run.json')},report=digest(home/'report.md'),html=digest(cat/'MS153.html'),state=digest(home/'state.json'),code=digest(Path(__file__)),file=Path(__file__).name))
    print(digest(home/'report.md'))
if __name__=='__main__':report()
