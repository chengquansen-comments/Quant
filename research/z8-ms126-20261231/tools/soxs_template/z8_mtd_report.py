"""Chinese evidence report and local interactive chart."""
from .z8_mtd_audit_r1 import *
from html import escape
from tools.data_center.storage import atomic_write
def label(k):return {'39S':'BZW39S','E':'正式 MS109b','31':'BZW31','F':'BZR03-F','JLR96':'JLR96'}.get(k,'MS'+k)
def frozen(p,body):
    raw=body.encode('utf-8')
    if p.exists():assert p.read_bytes()==raw
    else:atomic_write(p,raw)
def chart(sheet,metrics):
    ks=['124E','39S','31','E','F','JLR96',*[k for k in new if k!='124E'],*variants()]
    choices=''.join(f'<option value="{k}">{label(k)}</option>'for k in ks)
    names={'full':'全窗','pre':'无 HYPE','post':'有 HYPE','design':'筛选段','late':'留后段','actual':'原 1,300 期','bz':'BZ 可用期'}
    times=''.join(f'<option value="{q}">{n}</option>'for q,n in names.items())
    curves={c:{k:np.round(np.log(data(c,k)['nav']),10).tolist()for k in ks}for c in costs}
    head="""<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MS121–125 三仓研究</title><style>
    body{background:#f3f5f2;color:#163037;font:16px/1.7 system-ui,sans-serif;max-width:1130px;margin:auto;padding:3% 5% 60px}
    .box{background:white;border:1px solid #d3deda;border-radius:12px;padding:12px 16px;margin:12px 0;overflow:auto}
    table{font-size:14px;width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}th,td{padding:8px;text-align:right;white-space:nowrap;border-bottom:1px solid #e1e7e3}
    th:first-child,td:first-child{position:sticky;left:0;text-align:left;background:white;color:#00695f}th{color:#5e736e}select{font:inherit;margin:4px;border:1px solid #b6c9c4;padding:5px;border-radius:6px;background:white}
    svg{width:100%;min-width:625px}b{color:#006b5c}h2{font-size:22px;margin-top:30px}h1{font-size:clamp(24px,4vw,36px);line-height:1.4}small{color:#58716c}
    </style><body><small>三仓研究　／　MS121 至 MS125　／　历史模拟</small><h1>核心仓如何分配第三仓归还的资金？</h1>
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
    $('y').value='39S';for(const n of ['x','y','c','p','m'])$(n).onchange=draw;draw();"""
    return head+''.join(sheet)+'<script>const curves='+json.dumps(curves)+',dates='+json.dumps(dates)+',spans='+json.dumps(spans)+';'+js+'</script></body></html>'
def report():
    assert lead()=='124E'
    allp=[plan,*stages,d5,dd,panel,qa,audit]
    assert all(check(p)for p in allp)
    k=lead();mt=table(audit,'metrics');md=['# MS121–125　三仓整合五轮复核'];sheet=[]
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
    say('研究结论　保留 MS124E 为收益观察项，不晋升。它等价于 MS123A，双成本较低 Calmar 由 14.8497 升至 15.1738。组合平均名义略高，等敞口后终值反而落后。第三仓半量成交和在途义务压力是两个独立反证。')
    say('2021-05-03 共同收盘至 2026-12-10，共 1,409 个收益期。每格依次为主成本与压力成本，沿用 10／30 基点、实际资金费模型与原费用。按 75,000 U 固定规模模拟执行，各期净收益连乘构造指数。复利倍数未模拟订单随账户指数扩大后的容量。全部历史均已见，独立前瞻为零。')
    head('一　相同窗口、相同本金')
    focus=['E','F','JLR96','31','39S','121I','122F','123A','124E']
    tbl(['路径','净年化','日历最大回撤','低 Calmar','索提诺','相对 39S 终值','平均总名义'],[[label(i),show(i,'cagr'),show(i,'dd',fmt='.3%'),low(i),show(i,'sortino',fmt='.4f'),show(i,'relative',fmt='+.3%'),show(i,'gross')]for i in focus])
    say('MS109b 为正式背景对照。BZR03-F 仅对齐油仓交易映射；BZW31 已独立维护第三仓资格，额外申请仍受 50% 上限；BZW39S 在原动态可用空间内将上限放至 75%，归还超过原 50% 的未承诺预留。新实验继承 39S。前三仓均按净额结算一次。')
    tbl(['路径','期末指数倍数','10% 次数','15% 次数','20% 次数','20% 天数','最长回撤天数','最差5%均损','上涨捕获','年单边换手'],[[label(i),show(i,'multiple',fmt='.1f'),*[show(i,n,fmt='.0f')for n in ['n10','n15','n20','d20','longest']],show(i,'tailLoss'),show(i,'upcapture'),show(i,'turn',fmt='.2f')]for i in ['E','31','39S',k]])
    say('Calmar 按共同收盘净值计算，低值取两档中较小者。表列回撤另含周末。索提诺以零为目标，对所有共同期的负收益平方取均值开方作为下行风险。MS124E 的 20% 回撤次数不变，累计天数从 14／23 增至 15／27。全窗主档最大回撤位于共享代理期，原 1,300 期主档回撤反而从 21.835% 升至 22.333%。')
    head('二　为何依次选择这四个版本')
    for i,g in enumerate(groups):
        tbl(['第 '+str(i+1)+' 轮','机制','筛选段低 Calmar','全窗净年化','全窗回撤','全窗低 Calmar','留后相对终值'],[[label(t),explain[t],low(t,'design'),show(t,'cagr'),show(t,'dd',fmt='.3%'),low(t),show(t,'relative','late','+.2%')]for t in g])
        say(['MS121I 入选。两核心的延续资格按相邻申请的方向判定，首次、加仓和漂移报价类别由申请变化决定。未成交残量只抵扣新需求，不能延长资格。MS121G 提前为拟退库存及结转义务预留压力，筛选回撤代价较大。','MS122F 入选。先沿 39S 归还上限外的被动现金，再返还缓冲 2.5 个组合百分点以上的可用余额，每期额外最多 5 点。旧仓与当日承诺仍占用。主压分别有 128／118 期发生额外返还。','MS123A 入选。原 63 和 252 期分配票一致时照旧，两票各一半时，以双核心当期绝对申请名义之比分配可用增强。仅改变原本有增强资格的日期，15% 总上限、步长和风险审批保持。反向分配和以连续比例代替投票均未胜出。','MS124E 保留了 MS123A 的决定，去掉第三仓四本不参与决策的虚拟试算及投票强度、下行和尾损旁路。历史正常路径的目标、净值、成交账本和审批字段逐值对齐。MS124S 平分和 MS124L 长周期单独分配未守住事前容差。等价实现联合去重。'][i])
    say('事前选择只用截至 2024-12-31 的 922 期。先少新增 1.3 倍结算缺口，再少最差回撤恶化，再按低 Calmar 和低索提诺排序。首轮限于落实资格独立的新结构，未替换39S对照。次轮及第三轮允许保留前版，精简轮按冻结的年化、回撤和 Calmar 容差选择。第五轮不能据后段改选冠军。')
    head('三　资金流转与跨阶段表现')
    for ph,title in [('pre','无 HYPE · 1,091 期'),('post','有 HYPE · 318 期'),('actual','原执行段 · 1,300 期'),('late','留后 · 487 期'),('bz','BZ 可用 · 175 期')]:
        tbl([title,'净年化','日历最大回撤','低 Calmar','低索提诺','相对 39S 终值'],[[label(i),show(i,'cagr',ph),show(i,'dd',ph,'.3%'),low(i,ph),low(i,ph,'sortino'),show(i,'relative',ph,'+.3%')]for i in ['E','31','39S',k]])
    say('前 109 期共有日级代理，2021-10-06 起对照真实可用的市场数据与模拟交易。2025-09-05 共同收盘为 HYPE 分界，分窗重设评价高水位，不清空组合持仓。留后期从 2024 年最后一个共同收盘归一。原油按 BNO 产生信号，BZ 上市后采用期内合约成交和资金费，175 期不能代表全部资产都是原生合约。')
    steps=table(audit,'steps');legs=table(audit,'leg')
    tbl(['相对直接上轮','加密增量 U','半导体增量 U','第三仓增量 U','当步终值差','增强改变期数','选标改变期数'],[[label(i),*[dual(steps,q,f,key=i)for q,f in [('crypto','+,.0f'),('semi','+,.0f'),('third','+,.0f'),('step','+.3%'),('changeBoost','.0f'),('owners','.0f')]]]for i in ['121I','122F','123A','124E']])
    tbl(['MS124E 对 39S','加密 U','半导体 U','第三仓 U','净增 U','同预留现金终值差'],[[lab,*[dual(legs,q,f,key=k,phase=p)for q,f in [('crypto','+,.0f'),('v7','+,.0f'),('third','+,.0f'),('total','+,.0f'),('cashRelative','+.2%')]]]for p,lab in [('full','全窗'),('pre','入篮前'),('post','入篮后')]])
    say('现金变动按每期 75,000 U 的净损益差相加。现金对照分别锁定各路径的原预留、双核成交和成本，仅将第三仓净收益置零后复合，供会计归因。两核增量以加密为主，入篮后半导体贡献较多。五行角度，水的作用是退回未承诺资金，木火反映双核增强申请，土金的承载与约束还没有消除重叠义务的风险。')
    head('四　持有资格、实仓与成交')
    inv=table(qa,'inventory')
    tbl(['固定上游与路径反馈','双核反事实数','第三仓反事实数','第三仓金额有差异的期数','重启时有旧仓','资金反馈后选标变化期数'],[[lab,*[dual(inv,q,'.0f',case=s)for q in ['coreTrials','thirdTrials','thirdChanges','reentryStock','ownerFeedback']]]for s,lab in [('normal','正常'),('single','延迟一期'),('half','加密半量'),('half3','第三仓半量'),('stuck','旧仓阻塞')]])
    say('固定原始申请与资金授权，空仓、残量、未成交、反向或在途情况不能改变方向或续持资格。重算资金后，上游可用额度可以发生变化。合成序列专测退出、重新启动与反向，实仓控制尚可提交的数量。前 982 期加密取历史两币交接后的申请，余下按仓龄前请求。正常报价沿用原时钟，旧版 39S 仅按既有规则重演。')
    st=table(audit,'stress')
    tbl(['MS124E 执行情景','相对同情景 39S 终值','日历回撤','Calmar','加密成交率','加密减仓成交率','V7 调拨费 U','资金费净贡献 U'],[[lab,*[dual(st,q,f,key=k,case=s)for q,f in [('relative','+.2%'),('dd','.2%'),('calmar','.3f'),('filled','.2%'),('reductions','.2%'),('transfer',',.0f'),('fund','+,.0f')]]]for s,lab in [('normal','正常'),('single','延迟一期'),('half','加密半量'),('half3','第三仓半量'),('stuck','旧仓阻塞'),('omit','去布油')]])
    say('第三仓成交受限时，MS124E 的优势反转。半量场景的固定规模净现金差中，V7 少赚约 716／1,036 U，第三仓自身少赚约 5／2 U。资金回流变慢对双核的影响值得优先复验。延迟时相对终值仍领先，但压力成本绝对回撤升至 32.94%。')
    head('五　风险与抗过拟合')
    mm=table(audit,'minutes');peak=table(audit,'peaks')
    tbl(['1.3 倍压力','情景','分钟持仓峰值','含余单及旧义务峰值','含义务超限分钟','全部买入先行峰值'],[[label(i),lab,*[dual(mm,t,f,key=i,case=s,stage=stage)for stage,t,f in [('equity','peak','.3%'),('pending','peak','.3%'),('pending','pendingMinutes','.0f'),('buy_first','peak','.3%')]]]for i in ['39S',k]for s,lab in [('normal','正常'),('half','加密半量'),('half3','第三仓半量'),('stuck','阻塞')]])
    tbl(['跨场景同日去重','1.3 倍决策峰值','提交峰值','结算权益峰值','1.5 倍固定本金超限日'],[[label(i),*[dual(peak,n,f,key=i,power=p,stage=q)for q,p,n,f in [('decision','1.3','peak','.2%'),('submission','1.3','peak','.2%'),('equity','1.3','peak','.2%'),('fixed','1.5','hits','.0f')]]]for i in ['39S',k]])
    say('1.3 倍冲击时，加密按 52% 逆向波动，杠杆半导体工具按 58.5%，SPY 按 19.5%，第三仓按下跌 45% 及 15% 维持保证金。100% 表示模型资金缺口，不能当作实际强平概率。加密按模拟成交时刻重估库存与资金费，V7 和第三仓按冻结日内义务计，损益日末入账。买入先行只推迟加密卖出。')
    say('2021-11-15 的旧缺口保留。正常情景另在 2024-02-29 产生含义务超限，当日第三仓批准为零。主成本峰值处，单看持仓压力 93.70%，加计旧 V7 义务后为 100.80%。2025-05-08 的提交压力也未解决。')
    eq=both(dd,'match')
    tbl(['平均总名义匹配','名义差','MS124E 对 39S 终值','匹配后 Calmar','39S Calmar'],[[lab,*[dual(eq,t,f,phase=p)for t,f in [('gap','.3%'),('relative','+.3%'),('cm','.4f'),('otherCM','.4f')]]]for p,lab in [('full','全窗匹配'),('pre','相同倍率下的前段'),('post','相同倍率下的后段')]])
    say('高名义一侧从原 1.075 倍基础请求向下重演，前 109 期保持不变。至多四步，主窗容差 0.10 个百分点。分段残差是相同倍率下结果，未独立拟合。MS124E 在匹配后主档 Calmar 落后，不能证明超出增加风险的独立价值。')
    win=table(audit,'windows');cc=table(audit,'concentration')
    def count(b,n,t):
        return '／'.join(next(x['wins']+'/'+x['count']for x in win if x['key']==k and x['ref']==b and x['phase']=='full'and x['cost']==c and x['length']==str(n)and x['tail']==str(t))for c in costs)
    tbl(['MS124E 相对','126 首','126 尾','252 首','252 尾','63 期最大正块','前三正块','有效正块'],[[label(b),*[count(b,n,t)for n in [126,252]for t in [0,1]],*[dual(cc,t,f,key=k,ref=b,method='fixed')for t,f in [('top1','.2%'),('top3','.2%'),('effective','.2f')]]]for b in ['39S','31','E']])
    omit=both(dd,'restore')
    tbl(['恢复 39S 整段申请','终值差','切回后 Calmar','母版 Calmar'],[[lab,*[dual([v for v in omit if v['case']==v['cost']+code],t,f)for t,f in [('relative','+.3%'),('cm','.4f'),('otherCM','.4f')]]]for code,lab in [('event1','原14段最佳'),('event3','原14段前三'),('fixed1','固定63期最佳'),('fixed3','固定63期前三')]])
    say('按决策区间切回 39S，保留未成交余量和连续库存。原 14 段中的最大贡献位于 2024-01-24 至 05-20。首尾对齐的 252 期胜率达标，126 期首对齐主成本仅 6/11。第三仓上限改为 70% 或 80% 后双成本 Calmar 仍领先，两项只作敏感性诊断。')
    fw=both(dd,'walk')
    tbl(['历史选模','对39S终值','对31终值','对正式MS109b终值','选模 Calmar','39S Calmar'],[[title,*[dual(fw,'relative','+.2%',ref=b,case=tag)for b in ['39S','31','E']],dual(fw,'calmar','.4f',ref='39S',case=tag),dual(fw,'refCM','.4f',ref='39S',case=tag)]for tag,title in [('expand','扩展'),('roll','滚动')]])
    pbo=table(audit,'pbo')
    tbl(['选模范围','记录数','去重后','六块 PBO','八块 PBO'],[[title+' · '+lab,v['total'],v['unique'],*[format(float(select(pbo,scope=s,phase=p,blocks=n)[0]['pbo']),'.2%')for n in ['6','8']]]for s,title in [('local','本轮含对照'),('union','累计可比族')]for p,lab in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE'),('late','留后')]for v in select(pbo,scope=s,phase=p,blocks='8')])
    say('累计统计归并前序 MS、第三仓 BZW、CE 资格试验及本组。原样重复的双成本日收益联合去重。PBO 用较低 Calmar 对一组策略选模，未复制结构继承、安全过滤及事后研究方向，仅作诊断。全窗数值很低时仍须看阶段分化。校正 DSR 为 '+dual(table(audit,'dsr'),'adjusted','.3%',scope='union',phase='full',key=k)+'，不能证明相对强基线有增益。')
    say('时序重放按扩展或滚动 504 期，隔一期，每 126 期从已构建方案及 39S 中重选。留后窗口虽未用来确定前三轮赢家，但行情与旧研究已知。以 126 期为块做 2,000 次配对循环重采样，全窗相对终值 95% 经验区间下端为 '+dual(table(audit,'bootstrap'),'low','+.2%',key=k,phase='full',length='126')+'，上端为 '+dual(table(audit,'bootstrap'),'high','+.2%',key=k,phase='full',length='126')+'。')
    gates=table(audit,'gates')
    tbl(['验收项目','标准','结果'],[[r['item'],r['reason'],r['verdict']]for r in gates])
    head('后续建议与证据')
    say('下一步先以相同风险预算检验第三仓减仓延迟如何影响双核可恢复额度，并复核新旧 V7 义务重叠。避免继续按历史收益放大上限。保持 BZW39S 对照、MS109b 正式只读以及原检阅不变。')
    tbl(['方案','版本'],[[label(tag),version]for tag,version in fullnames().items()])
    say('00-plan 冻结各轮，01 至 04 记录设计及成交，05 至 09 记录反证、累计试验、库存独立性及汇总。原始报价日志误将标量当数组、切回旧版需要持续推进观测计数、首次汇总读取精简档缺失的订单字段。三处均保留失败记录和修订版，未变更评分或压力门槛。最终有效目录以绑定摘要为准。')
    series={(q,c):data(c,q)['cal']for q in fullnames()for c in costs}
    lines=['day,'+','.join(i+'-'+c for i,c in series)]
    for i in range(len(next(iter(series.values())))):
        lines.append(str(np.datetime64(dates[0])+np.timedelta64(i,'D'))+','+','.join(format(v[i],'.17g')for v in series.values()))
    frozen(cat/'calendar.csv','\n'.join(lines)+'\n')
    frozen(home/'report.md','\n\n'.join(md)+'\n')
    frozen(cat/'MS125.html',chart(sheet,mt))
    seals={p.name:z.verify(p)for p in allp}
    z.write_frozen(home/'state.json',dict(version='MS121-125@0.1.0',goal='以39S为起点检验三仓资金流转与回撤',registry=fullnames(),leaders=leaders(),selected=k,baseline=tags['39S'],parameters=asdict(cfg(k)),checks=gates,seals=seals,promoted=False,orders=False,forward=0,
       facts=['124E 等价123A','正常增量主要来自加密','未承诺预留回收可增加双核权重'],rejected=['收益与实际名义无关','第三仓半量仍领先','已消除压力缺口'],next='等风险、部分退出与V7旧义务压力',asof=dates[-1]))
    z.write_frozen(cat/'MS125.binding.json',dict(seals=seals,failures={p.parent.name:digest(p)for p in home.glob('*/failed_run.json')},calendar=digest(cat/'calendar.csv'),report=digest(home/'report.md'),html=digest(cat/'MS125.html'),state=digest(home/'state.json'),code=digest(Path(__file__)),file=Path(__file__).name))
    print('report',digest(home/'report.md'),len(md))
if __name__=='__main__':report()
