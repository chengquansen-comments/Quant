"""Chinese evidence report and local interactive chart."""
from .z8_mte_audit import *
from .z8_mte_precision import fine
from html import escape
from tools.data_center.storage import atomic_write
def label(k):return {'39S':'BZW39S','E':'正式 MS109b','31':'BZW31','F':'BZR03-F','JLR96':'JLR96'}.get(k,'MS'+k)
def frozen(p,body):
    raw=body.encode('utf-8')
    if p.exists():assert p.read_bytes()==raw
    else:atomic_write(p,raw)
def chart(sheet,metrics):
    ks=[lead(),*bench,*[t for t in new if t!=lead()],*variants()]
    choices=''.join(f'<option value="{k}">{label(k)}</option>'for k in ks)
    names={'full':'全窗','pre':'无 HYPE','post':'有 HYPE','design':'筛选段','late':'留后段','actual':'原 1,300 期','bz':'BZ 可用期'}
    times=''.join(f'<option value="{q}">{n}</option>'for q,n in names.items())
    curves={c:{k:np.round(np.log(data(c,k)['nav']),10).tolist()for k in ks}for c in costs}
    head="""<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MS126–130 三仓研究</title><style>
    body{background:#f3f5f2;color:#163037;font:16px/1.7 system-ui,sans-serif;max-width:1130px;margin:auto;padding:3% 5% 60px}
    .box{background:white;border:1px solid #d3deda;border-radius:12px;padding:12px 16px;margin:12px 0;overflow:auto}
    table{font-size:14px;width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}th,td{padding:8px;text-align:right;white-space:nowrap;border-bottom:1px solid #e1e7e3}
    th:first-child,td:first-child{position:sticky;left:0;text-align:left;background:white;color:#00695f}th{color:#5e736e}select{font:inherit;margin:4px;border:1px solid #b6c9c4;padding:5px;border-radius:6px;background:white}
    svg{width:100%;min-width:625px}b{color:#006b5c}h2{font-size:22px;margin-top:30px}h1{font-size:clamp(24px,4vw,36px);line-height:1.4}small{color:#58716c}
    </style><body><small>三仓研究　／　MS126 至 MS130　／　历史模拟</small><h1>旧仓未退时，双核心还能增加多少风险？</h1>
    <div class="box">方案 <select id="x">"""+choices+"""</select> 对照 <select id="y">"""+choices+"""</select><select id="c"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="p">"""+times+"""</select>
    <select id="m"><option value="rel">相对收益</option><option value="dd">共同收盘回撤</option></select><p><b id="value"></b></p><div id="plot"></div><small>绿色为所选策略，回撤图的橙色为对照。每段重置评价高水位，表内最大回撤另计周末。</small></div>"""
    js="""const $=s=>document.getElementById(s);
    function draw(){
     const [l,r]=spans[$('p').value],u=curves[$('c').value],x=u[$('x').value],y=u[$('y').value],single=$('m').value=='rel';
     function dd(v){let peak=v[l];return v.slice(l,r+1).map(z=>{peak=Math.max(z,peak);return Math.expm1(z-peak)*100})}
     const a=single?x.slice(l,r+1).map((v,i)=>Math.expm1(v-x[l]-y[l+i]+y[l])*100):dd(x),b=single?[]:dd(y);
     const lo=Math.min(-1,...a,...b),hi=Math.max(1,...a,...b),X=i=>74+854*i/(r-l),Y=t=>16+208*(hi-t)/(hi-lo);
     let svg='<svg viewBox="0 0 990 270" role="img" aria-label="净值差和回撤">';
     for(const m of [lo,0,hi])svg+='<path stroke="#d7e0df" d="M74 '+Y(m)+'H928"/><text font-size="13" x="1" y="'+(Y(m)+5)+'">'+m.toFixed(1)+'%</text>';
     for(let j=0;j<=4;j++){let i=Math.round(j*(r-l)/4);svg+='<text x="'+X(i)+'" y="254" text-anchor="middle" font-size="13">'+dates[l+i]+'</text>'}
     function line(v,col){return '<polyline fill="none" stroke="'+col+'" stroke-width="2" points="'+v.map((w,i)=>X(i).toFixed(1)+','+Y(w).toFixed(1)).join(' ')+'"/>'}
     $('plot').innerHTML=svg+(single?'':line(b,'#c36524'))+line(a,'#047868')+'</svg>';
     $('value').textContent=dates[l]+' 至 '+dates[r]+'　'+(single?'相对终值 '+a.at(-1).toFixed(3)+'%':'收盘最大回撤 '+(-Math.min(...a)).toFixed(2)+'% ／ '+(-Math.min(...b)).toFixed(2)+'%');
    }
    $('y').value='124E';for(const n of ['x','y','c','p','m'])$(n).onchange=draw;draw();"""
    return head+''.join(sheet)+'<script>const curves='+json.dumps(curves)+',dates='+json.dumps(dates)+',spans='+json.dumps(spans)+';'+js+'</script></body></html>'
def report():
    assert leaders()==['126D','126D','128P','129E'] and base124.check(panel)
    allp=[plan,*stages,d5,dd,fine,qa,audit]
    assert all(check(p)for p in allp)
    k=lead();mt=table(audit,'metrics');md=['# MS126–130　三仓整合五轮复核'];sheet=[]
    def say(t):md.append(t);sheet.append('<p>'+escape(t)+'</p>')
    def head(t):md.append('## '+t);sheet.append('<h2>'+escape(t)+'</h2>')
    def tbl(headers,lines):
        lines=[list(map(str,row))for row in lines]
        md.append('\n'.join(['| '+' | '.join(row)+' |'for row in [headers,['---']*len(headers),*lines]]))
        render=lambda row,tag:'<tr>'+''.join('<'+tag+'>'+escape(u)+'</'+tag+'>'for u in row)+'</tr>'
        sheet.append('<div class="box"><table>'+render(headers,'th')+''.join(render(row,'td')for row in lines)+'</table></div>')
    def dual(rows,name,fmt='.2%',**filters):
        result=[]
        for c in costs:
            r=select(rows,cost=c,**filters);assert len(r)<=1,(name,filters)
            result.append(format(float(r[0][name]),fmt)if r and r[0][name] else '不足')
        return '／'.join(result)
    def show(i,n,p='full',fmt='.2%'):return dual(mt,n,fmt,key=i,phase=p)
    def low(i,p='full',n='calmar'):return format(min(float(t[n])for t in select(mt,key=i,phase=p)),'.4f')
    say('建议保留 MS129E 为压力保护观察项，暂不晋升。相同输入下，两档成本各有 54 次收紧新增。分钟持仓、在途和买入先行情景的 1.3 倍压力降回资金线以内，最窄余量仅 0.20 个百分点。全窗低 Calmar 落后母版，收益差主要来自 V7，特别是 HYPE 入篮后。')
    say('2021-05-03 共同收盘至 2026-12-10，共 1,409 个收益期。每格依次为主成本与压力成本，沿用 10／30 基点、实际资金费模型与原费用。按 75,000 U 固定规模模拟执行，各期净收益连乘构造指数。复利倍数未模拟订单随账户指数扩大后的容量。全部历史均已见，独立前瞻为零。')
    head('一　相同窗口、相同本金')
    focus=['E','F','JLR96','31','39S','124E',k]
    tbl(['路径','净年化','日历最大回撤','低 Calmar','索提诺','相对 MS124E 终值','平均总名义'],[[label(i),show(i,'cagr'),show(i,'dd',fmt='.3%'),low(i),show(i,'sortino',fmt='.4f'),show(i,'relative',fmt='+.3%'),show(i,'gross')]for i in focus])
    say('正式 MS109b 保留油仓的原映射。BZR03-F 用于分开油仓映射差异，BZW31 保留原 50% 申请上限。39S 采用 75% 上限，优先退回多余被动预留。MS124E 继承 39S，进一步退回可用现金，增强分歧时按双核名义需求分配。研究基准 JLR96 和正式版本均不变。')
    tbl(['路径','期末指数倍数','10% 次数','15% 次数','20% 次数','20% 天数','最长回撤天数','最差5%均损','上涨捕获','年单边换手'],[[label(i),show(i,'multiple',fmt='.1f'),*[show(i,n,fmt='.0f')for n in ['n10','n15','n20','d20','longest']],show(i,'tailLoss'),show(i,'upcapture'),show(i,'turn',fmt='.2f')]for i in ['E','39S','124E',k]])
    say('Calmar 按共同收盘计算，每组取主压较小者。日历回撤包含周末，索提诺以零为目标。主档最大回撤位于共用代理段，需另看 1,300 期执行段。上涨捕获相对母版。')
    tbl(['MS129E 终值变化','相对母版','相对 39S','相对正式 MS109b'],[[lab,*[show(k,n,p,'+.3%') for n in ('124E','39S','E')]]for p,lab in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE'),('late','留后段')]])
    head('二　土与金怎样限制旧仓重叠')
    say('土衡量总承载力。逐腿取实仓和结转义务的较大占用，加上尚可能成交的加密买单。反向时，旧方向待平和新方向开仓分别计。第三仓已承诺额度继续占用。未成交的卖单不释放本金。')
    say('金限制新增。逐腿应退量取两种口径的较大值，每种均用原持有绝对量减去与目标同向的重叠。按 1.3 倍冲击估计这部分风险，审批线从 97.5% 最多再下降 2.5 个百分点。既有义务超线时不再增加风险，不强行假设旧仓已卖。只有一边有应退时，让另一边具有续持资格的基础需求先用余量。应退消失后，下次共同收盘按当时授权恢复。')
    say('水保留未承诺资金回收与原 2.5 点缓冲，每期额外回收最多 5 点。木沿用原始持有资格和新需求，火沿用 63／252 期的投票与增强步长。本轮没有按币名增设规则或新增交易时点。')
    ac=table(audit,'actions')
    tbl(['相同输入下替换审批','应退与新增同日','净收紧期数','加密少批名义 U','半导体少批名义 U'],[[lab,*[dual(ac,n,fmt,key=k,case=s,phase=p)for n,fmt in [('both','.0f'),('restricted','.0f'),('crypto',',.0f'),('semi',',.0f')]]]for s,p,lab in [('normal','full','正常执行段'),('normal','pre','入篮前执行段'),('normal','post','入篮后'),('half','full','加密半量'),('half3','full','第三仓半量'),('stuck','full','旧仓阻塞')]])
    say('每天固定 MS129E 的实仓、在途、上游授权、申请与策略前态，再用 MS124E 审批同一需求。金额为各决策的净批准差之和，可能多日涉及同一需求，不能解读为节省本金或已实现收益。')
    head('三　逐轮选择与失败项')
    for i,gp in enumerate(groups):
        q=table(stages[i],'design')
        tbl(['第 '+str(i+1)+' 轮','机制','筛选超限日合计','筛选低 Calmar','全窗净年化','全窗回撤','全窗低 Calmar','留后对母版终值'],[[label(t),explain.get(t,'上轮结果'),select(q,key=t)[0]['hits'],low(t,'design'),show(t,'cagr'),show(t,'dd',fmt='.3%'),low(t),show(t,'relative','late','+.2%')]for t in [q[0]['key'],*gp]])
        say(['第一轮选出 MS126D。按应退金额的压力预留，筛选段风险缺口消失。比例版 MS126R 在压力较大的新增请求面前留得过少。','第二轮保留 MS126D。只在两周期分歧时限制申请总量或改按开方分配，两者都扩大了筛选段回撤。','第三轮选出 MS128P。给无应退的另一边优先权，保留已有趋势申请。MS128T 与联合版对增强重复收紧，未收回收益。','第四轮保留等价精简版 MS129E。只求解实际生效的审批分组，正常和加密半量两成本下的目标、净值、审批和账本逐项一致。取消延续排序的 MS129O 超过年化容差，一次同比例放行的 MS129S 还新增超限日。'][i])
    say('只用截至 2024-12-31 的 922 期选方案。两成本分别合并常规与加密半量的日级和分钟超限日期，再加总两档。先少超限，再少最差回撤恶化，再比较原值与逐仓等名义 Calmar 增量的较弱一项、低 Calmar 和低索提诺。精简须无新增缺口，保留低 Calmar 的 99.5%，两档年化降幅各不超过 0.5 点、回撤增幅不超过 0.1 点。第五轮仅作验证。')
    head('四　资金流转与跨阶段表现')
    for ph,title in [('pre','无 HYPE · 1,091 期'),('post','有 HYPE · 318 期'),('actual','原执行段 · 1,300 期'),('late','留后 · 487 期'),('bz','BZ 可用 · 175 期')]:
        tbl([title,'净年化','日历最大回撤','低 Calmar','低索提诺','相对 MS124E 终值'],[[label(i),show(i,'cagr',ph),show(i,'dd',ph,'.3%'),low(i,ph),low(i,ph,'sortino'),show(i,'relative',ph,'+.3%')]for i in ['E','39S','124E',k]])
    say('各条路径前 109 期均使用历史日级代理，2021-10-06 起对照真实可用的市场数据与模拟交易。2025-09-05 共同收盘为 HYPE 分界，分窗重设评价高水位，不清空组合持仓。留后期从 2024 年最后一个共同收盘归一。原油按 BNO 产生信号，BZ 上市后采用期内合约成交和资金费，175 期不能代表全部资产都是原生合约。')
    steps=table(audit,'steps');legs=table(audit,'leg')
    tbl(['相对直接上轮','加密增量 U','半导体增量 U','第三仓增量 U','当步终值差','增强改变期数','选标改变期数'],[[label(i),*[dual(steps,q,f,key=i)for q,f in [('crypto','+,.0f'),('semi','+,.0f'),('third','+,.0f'),('step','+.3%'),('changeBoost','.0f'),('owners','.0f')]]]for i in ['126D','126R','127N','127Q','128P','128T','128B','129E','129O','129S']])
    tbl(['MS129E 对母版','加密 U','半导体 U','第三仓 U','净增 U','同预留现金终值差'],[[lab,*[dual(legs,q,f,key=k,phase=p)for q,f in [('crypto','+,.0f'),('v7','+,.0f'),('third','+,.0f'),('total','+,.0f'),('cashRelative','+.2%')]]]for p,lab in [('full','全窗'),('pre','入篮前'),('post','入篮后')]])
    say('各仓增量按 75,000 U 规模的净现金损益差累计，同预留现金列固定各路径的资金占用、双核成交和成本，仅将第三仓净损益设零，供会计归因。入篮后差额集中在 V7，第三仓现金差不足 1 U。HYPE 分段同时包含行情变化，不能归因于 HYPE 本身。')
    head('五　持有资格、实仓与成交')
    inv=table(qa,'inventory')
    tbl(['固定上游与路径反馈','双核反事实数','第三仓反事实数','第三仓金额有差异的期数','重启时有旧仓','资金反馈后选标变化期数'],[[lab,*[dual(inv,q,'.0f',case=s)for q in ['coreTrials','thirdTrials','thirdChanges','reentryStock','ownerFeedback']]]for s,lab in [('normal','正常'),('single','延迟一期'),('half','加密半量'),('half3','第三仓半量'),('stuck','旧仓阻塞')]])
    say('固定原始申请与资金授权，空仓、残量、未成交、反向或在途情况不能改变方向或续持资格。重算资金后，上游可用额度可以发生变化。合成序列专测退出、重新启动与反向，实仓控制尚可提交的数量。前 982 期加密取历史两币交接后的申请，余下按仓龄前请求。正常报价沿用原时钟，旧版 39S 仅按既有规则重演。')
    st=table(audit,'stress')
    tbl(['MS129E 执行情景','相对同情景母版 终值','日历回撤','Calmar','加密成交率','加密减仓成交率','V7 调拨费 U','资金费净贡献 U'],[[lab,*[dual(st,q,f,key=k,case=s)for q,f in [('relative','+.2%'),('dd','.2%'),('calmar','.3f'),('filled','.2%'),('reductions','.2%'),('transfer',',.0f'),('fund','+,.0f')]]]for s,lab in [('normal','正常'),('single','延迟一期'),('half','加密半量'),('half3','第三仓半量'),('stuck','旧仓阻塞'),('omit','去布油')]])
    say('延迟一期后，MS129E 的压力成本回撤升至 32.94%。旧仓阻塞或加密半量也扩大了相对母版的收益损失。仅限制新风险没有修复执行错位。')
    head('六　极端压力与旧仓')
    mm=table(audit,'minutes');peak=table(audit,'peaks')
    tbl(['1.3 倍压力','情景','分钟持仓峰值','含余单及旧义务峰值','含义务超限分钟','全部买入先行峰值'],[[label(i),lab,*[dual(mm,t,f,key=i,case=s,stage=stage)for stage,t,f in [('equity','peak','.3%'),('pending','peak','.3%'),('pending','pendingMinutes','.0f'),('buy_first','peak','.3%')]]]for i in ['E','39S','124E',k]for s,lab in [('normal','正常'),('half','加密半量'),('half3','第三仓半量'),('stuck','阻塞')]])
    tbl(['跨场景同日去重','1.3 倍决策峰值','提交峰值','结算权益峰值','1.5 倍固定本金超限日'],[[label(i),*[dual(peak,n,f,key=i,power=p,stage=q)for q,p,n,f in [('decision','1.3','peak','.2%'),('submission','1.3','peak','.2%'),('equity','1.3','peak','.2%'),('fixed','1.5','hits','.0f')]]]for i in ['E','39S','124E',k]])
    say('1.3 倍冲击时，加密按 52% 逆向波动，杠杆半导体工具按 58.5%，SPY 按 19.5%，第三仓按下跌 45% 及 15% 维持保证金。100% 表示模型资金缺口，不能当作实际强平概率。加密按模拟成交时刻重估库存与资金费，V7 和第三仓按冻结日内义务计，损益日末入账。买入先行只推迟加密卖出。')
    say('常规情景两档含义务超限时间由 63／49 分钟降至零。2024-02-28 审批时比母版少批约 1,930／2,006 U，2025-05-07 少批约 5,419／4,072 U。下一期面对库存时再拦新增，无法撤回前一收盘已承担的义务。加密半量、买单先行峰值仍接近 100%，加大假设冲击仍有缺口。')
    say('1.5 倍冲击下，按固定执行本金跨场景按日期去重，超限从母版 37／34 日降至 30／26 日。1.3 倍通过不能外推为更强冲击下安全。')
    rd=table(audit,'risk_days')
    tbl(['1.3 倍分段','常规超限日','加密半量超限日','第三仓半量超限日','阻塞超限日','迟一期日级超限日','去油日级超限日'],[[label(i)+' · '+lab,*[dual(rd,'hits','.0f',key=i,phase=ph,source='all',case=s)for s in ['normal','half','half3','stuck','single','omit']]]for i in ['E','39S','124E',k] for ph,lab in [('pre','入篮前执行段'),('post','入篮后')]])
    say('每格按同场景同日去重，各格可能重叠。四种成交情景有分钟回放，每条 2,723,100 分钟。延迟与去油仅有日级压力。首 109 期不计入压力与资格测试。各时点、日期及峰值见 risk_days.csv、scenario.csv 和 minutes.csv。')
    head('七　同样平均敞口还能赚多少')
    eq=both(dd,'match')
    extra=both(fine,'fine')
    tbl(['主检验 · MS129E 对照','名义残差','相对终值','配平后 Calmar','对照 Calmar','前段终值差','后段终值差'],[[label(b),*[dual(eq,t,f,phase='full',ref=b)for t,f in [('gap','.4%'),('relative','+.3%'),('cm','.4f'),('otherCM','.4f')]],*[dual(eq,'relative','+.3%',phase=p,ref=b)for p in ['pre','post']]]for b in ['124E','39S','E']])
    say('原检验对高名义侧下调基础申请倍率，按原时钟重算权益、审批和实际模拟成交。前 109 期共用代理。最多四次，容差 0.10 个百分点，分段沿用全窗倍率，无独立配平。相对母版的主成本原始差只有 0.0932 个百分点，按协议无需调整，因此补做下表的精度检查。')
    tbl(['附加精度检查','高侧倍率','平均名义残差','达到精度','相对终值','左侧 Calmar','右侧 Calmar'],[[label(i)+' 对 '+label(b),*[dual(extra,t,f,phase='full',key=i,ref=b)for t,f in [('scale','.6f'),('gap','.5%'),('matched','.0f'),('relative','+.3%'),('cm','.4f'),('otherCM','.4f')]]]for i,b in [(k,'124E'),(k,'39S'),('124E','39S'),(k,'E')]])
    say('压力成本下与母版的名义残差略高于 0.01 个百分点，记 0 表示该档超出附加容差，表内只作近似参考。其余记 1。倍率只按平均名义差求解，五次为限。更严格配平后，对 39S 的差距比母版缩小，但两档终值均落后。对正式 MS109b 也未保住终值。附加检验不改变预注册结果。')
    static=table(audit,'static')
    tbl(['按三仓分别静态缩放对照','全窗相对终值','前段相对终值','后段相对终值','全窗 Calmar 差'],[[label(b),*[dual(static,'relative','+.3%',key=k,ref=b,phase=p)for p in ['full','pre','post']],dual(static,'delta','+.4f',key=k,ref=b,phase='full')]for b in ['124E','39S','E']])
    say('静态分仓缩放只做收益归因，未重算资金竞争和成交。尤其对正式 MS109b，静态与重新执行结果不同，晋升采用重新执行口径。')
    head('八　反证与晋升复核')
    win=table(audit,'windows');cc=table(audit,'concentration')
    def count(b,n,t):
        return '／'.join(next(x['wins']+'/'+x['count']for x in win if x['key']==k and x['ref']==b and x['phase']=='full'and x['cost']==c and x['length']==str(n)and x['tail']==str(t))for c in costs)
    tbl(['MS129E 相对','126 首','126 尾','252 首','252 尾','63 期最大正块','前三正块','有效正块'],[[label(b),*[count(b,n,t)for n in [126,252]for t in [0,1]],*[dual(cc,t,f,key=k,ref=b,method='fixed')for t,f in [('top1','.2%'),('top3','.2%'),('effective','.2f')]]]for b in ['124E','39S','E']])
    omit=both(dd,'restore')
    tbl(['恢复母版 整段申请','终值差','切回后 Calmar','母版 Calmar'],[[lab,*[dual([v for v in omit if v['case']==v['cost']+code],t,f)for t,f in [('relative','+.3%'),('cm','.4f'),('otherCM','.4f')]]]for code,lab in [('event1','原14段最佳'),('event3','原14段前三'),('fixed1','固定63期最佳'),('fixed3','固定63期前三')]])
    say('整段切回时保留当天的库存、在途和资金。两种分段各自以主、压选出的日期交叉回放。另将 2021 年 11 月、2024 年 2 月和 2025 年 5 月同时恢复为母版，终值差为 '+dual(omit,'relative','+.3%',case='known')+'。')
    yr=table(audit,'events')
    tbl(['相对母版','当年终值差','去该年后的终值差'],[[year,*[dual(yr,t,'+.3%',key=k,ref='124E',group=year,method='year')for t in ['relative','without']]]for year in sorted(set(t['group']for t in yr if t['method']=='year'))])
    tbl(['预留强度','年化','最大回撤','低 Calmar','正常含义务分钟峰值','超限日'],[[label(q),show(q,'cagr'),show(q,'dd'),low(q),*['／'.join(format(fn(load((d5/f'{c}-{q}-normal-minutes.npz') if q in variants() else mfile(c,q,'normal'))['peak_pending']),fmt)for c in costs)for fn,fmt in [(max,'.3%'),(lambda v:sum(v>=1.),'.0f')]]]for q in ['130L',k,'130H']])
    say('MS130L 与 MS130H 分别把应退风险的预留强度改为 0.5 倍和 1.5 倍，均受原 2.5 点上限限制。半倍重现超限，强度增加没有解决低 Calmar 落后。')
    fw=both(dd,'walk')
    tbl(['历史选模','对母版终值','对39S终值','对正式MS109b终值','选模 Calmar','母版 Calmar'],[[title,*[dual(fw,'relative','+.2%',ref=b,case=tag)for b in ['124E','39S','E']],dual(fw,'calmar','.4f',ref='124E',case=tag),dual(fw,'refCM','.4f',ref='124E',case=tag)]for tag,title in [('expand','扩展'),('roll','滚动')]])
    pbo=table(audit,'pbo')
    tbl(['选模范围','记录数','去重后','六块 PBO','八块 PBO'],[[title+' · '+lab,v['total'],v['unique'],*[format(float(select(pbo,scope=s,phase=p,blocks=n)[0]['pbo']),'.2%')for n in ['6','8']]]for s,title in [('local','本轮含对照'),('union','累计可比族')]for p,lab in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE'),('late','留后')]for v in select(pbo,scope=s,phase=p,blocks='8')])
    say('累计统计归并前序 MS、第三仓 BZW、CE 资格试验及本组。原样重复的双成本日收益联合去重。PBO 用较低 Calmar 对一组策略选模，未复制结构继承、安全过滤及事后研究方向，仅作诊断。全窗数值很低时仍须看阶段分化。校正 DSR 为 '+dual(table(audit,'dsr'),'adjusted','.3%',scope='union',phase='full',key=k)+'，不能证明相对强基线有增益。')
    say('时序重放按扩展或滚动 504 期，隔一期，每 126 期从已构建方案及 MS124E 中重选。留后窗口虽未用来确定前三轮赢家，但行情与旧研究已知。以 126 期为块做 2,000 次配对循环重采样，全窗相对终值 95% 经验区间下端为 '+dual(table(audit,'bootstrap'),'low','+.2%',key=k,phase='full',length='126')+'，上端为 '+dual(table(audit,'bootstrap'),'high','+.2%',key=k,phase='full',length='126')+'。')
    gates=table(audit,'gates')
    tbl(['验收项目','标准','结果'],[[r['item'],r['reason'],r['verdict']]for r in gates])
    say('全窗累计八块 PBO 为 2.86%，两段分别升到 25.71% 和 52.86%，均超过 20% 门槛。原 14 段前三正贡献占 89.98%／89.52%，撤回后相对终值变为 −2.07%／−2.17%。有 HYPE 段只有两个完整 126 期块与一个 252 期块。')
    head('九　后续与复核入口')
    say('MS129E 留作压力防守对照。优先区分仍未平的 V7 义务与已经确认减少的库存，先测按实际释放额度及时恢复的收益上界。只有等风险、迟一期与入篮后均能保住收益，才值得继续扩展。保留 MS124E、39S 对照和正式 MS109b，未更改检阅、交易或委托。')
    tbl(['方案','版本'],[[label(tag),version] for tag,version in fullnames().items()])
    say('00-plan 为预注册设计，01 至 04 为三轮优化与精简，05 至 08 为压力、配平、事件切回、滚动选模、库存反事实和总体审计。05b 是在看过初始名义差后追加的精度检查。逐年剔除和分仓静态估算均属归因，独立前瞻为零。')
    series={(q,c):data(c,q)['cal']for q in fullnames()for c in costs}
    lines=['day,'+','.join(i+'-'+c for i,c in series)]
    for i in range(len(next(iter(series.values())))):
        lines.append(str(np.datetime64(dates[0])+np.timedelta64(i,'D'))+','+','.join(format(v[i],'.17g')for v in series.values()))
    frozen(cat/'calendar.csv','\n'.join(lines)+'\n')
    frozen(home/'report.md','\n\n'.join(md)+'\n')
    frozen(cat/'MS130.html',chart(sheet,mt))
    seals={p.name:z.verify(p)for p in allp}
    z.write_frozen(home/'state.json',dict(version='MS126-130@0.1.0',goal='以 MS124E 为母版检验旧义务与新增压力、等名义收益及稳健性',registry=fullnames(),leaders=leaders(),selected=k,baseline=tags['124E'],parameters=asdict(cfg(k)),checks=gates,seals=seals,promoted=False,orders=False,forward=0,
       facts=['MS129E 与 MS128P 正常和加密半量等价','旧仓义务缓冲收窄了极端缺口','主压全窗终值低于母版，差额来自 V7'],rejected=['删除基础与增强排序无代价','等敞口后稳定获胜','延迟与部分成交均能保住收益'],next='区分无法释放的风险与已确认净减仓后的恢复权，先用等风险的延迟及库存反事实设上界',asof=dates[-1]))
    z.write_frozen(cat/'MS130.binding.json',dict(seals=seals,failures={p.parent.name:digest(p)for p in home.glob('*/failed_run.json')},calendar=digest(cat/'calendar.csv'),report=digest(home/'report.md'),html=digest(cat/'MS130.html'),state=digest(home/'state.json'),code=digest(Path(__file__)),file=Path(__file__).name))
    print('report',digest(home/'report.md'),len(md))
if __name__=='__main__':report()
