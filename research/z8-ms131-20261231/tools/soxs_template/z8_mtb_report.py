"""MS115–118. Read-only evidence, reproducible charts and decision register."""
from .z8_mtb_audit import *
from .z8_mtb_native import Q
from html import escape
def write(path,text):
    raw=text.encode()
    if path.exists():assert path.read_bytes()==raw
    else:atomic_write(path,raw)
def nm(k):
    return {'D':'MS02','A':'MS01','41':'MS02','R':'正式 R','JLR96':'JLR96'}.get(k,'MS'+k)
def figure(tags):
    page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>MS115–118 退出风险的一轮对照研究</title><style>body{font:16px/1.75 system-ui,sans-serif;margin:auto;max-width:1160px;padding:24px 5% 66px;background:#f3f6f6;color:#122f42}h1{font-size:clamp(22px,4vw,36px)}h2{font-size:22px;margin-top:32px}.card{background:white;padding:15px 18px;border-radius:10px;overflow:auto;border:1px solid #d8e6e6}table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}td,th{padding:8px 10px;white-space:nowrap;text-align:right;border-bottom:1px solid #e2ebeb}td:first-child,th:first-child{position:sticky;left:0;background:white;text-align:left;color:#006b65}select{font-size:15px;border-radius:6px;border:1px solid #acbfbd;padding:7px;color:#214b51;margin:3px}small{color:#557282}#s{font-weight:650;color:#006f68;margin:13px 2px}svg{min-width:640px;width:100%}</style><body>
    <small>MS115–118　／　历史模拟　／　2026-12-10 截点</small><h1>减仓还没完成时，新增额度该留多少？</h1><div class="card">
    <select id="k" aria-label="策略">"""
    keys=[lead(),*baselines,*[k for k in newkeys if k!=lead()],*variants()]
    choices=''.join('<option value="'+k+'">'+nm(k)+'</option>'for k in keys)
    page+=choices+"""</select><select id="ref" aria-label="参照"><option value="109b">对 MS109b</option><option value="109">对 MS109</option><option value="102">对 MS102</option><option value="69J">对 MS69J</option><option value="85">对 MS85</option><option value="116">对 MS116</option><option value="R">对 R</option><option value="JLR96">对 JLR96</option></select><select id="cost" aria-label="成本"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="win" aria-label="区间"><option value="full">主窗</option><option value="pre">入篮前</option><option value="post">入篮后</option><option value="original">原 1,300 期</option></select>
    <select id="mode" aria-label="曲线"><option value="rel">相对收益</option><option value="dd">共同收盘回撤</option></select><div id="s"></div><div id="metric" style="font-variant-numeric:tabular-nums"></div><div id="plot"></div><small>绿色为所选策略。相对收益在零线上方代表领先。切换回撤后，橙线表示对照。图按共同收盘重新计算，表内最大回撤另含周末。</small></div>"""
    curves={c:{k:np.round(np.log(data(c,k)['nav']),9).tolist()for k in keys}for c in COST}
    js="""const $=id=>document.getElementById(id);
    function draw(){
      const c=raw[$('cost').value],v=c[$('k').value],w=c[$('ref').value],[l,h]=spans[$('win').value];
      let base=$('mode').value=='rel';function underwater(a){let peak=a[l];return a.slice(l,h+1).map(z=>{peak=Math.max(peak,z);return 100*Math.expm1(z-peak)})}
      let ref=base?[]:underwater(w);
      const r=base?v.slice(l,h+1).map((t,i)=>100*Math.expm1(t-w[i+l]-v[l]+w[l])):underwater(v);
      const lo=Math.min(-1,...r,...ref),hi=Math.max(1,...r),X=i=>64+865*i/(h-l),Y=t=>20+208*(hi-t)/(hi-lo);
      $('s').textContent=dates[l]+' 至 '+dates[h]+(base?'　相对终值 '+(r.at(-1)>0?'+':'')+r.at(-1).toFixed(2)+'%':'　收盘最大回撤 '+(-Math.min(...r)).toFixed(2)+'% 与 '+(-Math.min(...ref)).toFixed(2)+'%');
      let rr=score[$('k').value+'-'+$('cost').value+'-'+$('win').value];$('metric').textContent=rr;
      let g='<svg viewBox="0 0 990 276" role="img" aria-label="相对财富曲线">';
      for(const t of [lo,0,hi])g+='<path stroke="'+(t===0?'#8ba4ae':'#e4eeee')+'" d="M64 '+Y(t)+'H929"/><text x="2" y="'+(Y(t)+4)+'" font-size="12">'+t.toFixed(1)+'%</text>';
      for(let i=0;i<=4;i++){let d=Math.round(i*(h-l)/4);g+='<text x="'+X(d)+'" y="258" text-anchor="middle" font-size="13">'+dates[l+d]+'</text>'}
      if(!base)g+='<polyline fill="none" stroke="#c57431" stroke-width="1.8" points="'+ref.map((t,i)=>X(i).toFixed(1)+','+Y(t).toFixed(1)).join(' ')+'"/>';
      $('plot').innerHTML=g+'<polyline fill="none" stroke="#007b73" stroke-width="2" points="'+r.map((t,i)=>X(i).toFixed(1)+','+Y(t).toFixed(1)).join(' ')+'"/></svg>'}
    for(const k of ['k','ref','cost','win','mode'])$(k).onchange=draw;draw()"""
    score={r['key']+'-'+r['cost']+'-'+r['phase']:'净年化 {:.2%}　日历最大回撤 {:.3%}　Calmar {:.4f}　索提诺 {:.4f}'.format(*[float(r[t])for t in ['cagr','dd','calmar','sortino']])for r in table(A2,'metrics')}
    return page+''.join(tags)+'<script>const raw='+json.dumps(curves)+',dates='+json.dumps(dates)+',spans='+json.dumps(spans)+',score='+json.dumps(score,ensure_ascii=False)+';'+js+'</script></body></html>'

def report():
    ll=leaders();k=lead()
    seals={p.name:valid(p)for p in [PLAN,*map(dest,newkeys),T,G,A2,A3,Q]}
    CATY.mkdir(exist_ok=True,parents=True)
    md=['# 三仓策略 MS115–118　退出进度与恢复额度复核'];sheet=[]
    def say(t):md.append(t);sheet.append('<p>'+escape(t)+'</p>')
    def head(t):md.append('## '+t);sheet.append('<h2>'+escape(t)+'</h2>')
    def tbl(cols,rows):
        cells=[list(map(str,v))for v in rows]
        md.append(h.prev.tablemd(cols,cells));sheet.append(h.prev.tablehtml(cols,cells))
    def two(rows,col,fmt='.2%',**kw):
        vv=[]
        for c in COST:
            vals=sub(rows,cost=c,**kw)
            assert len(vals)<=1,(col,kw,len(vals))
            val=vals[0][col]if vals else ''
            vv.append(format(float(val),fmt)if val else '不足')
        return '／'.join(vv)
    metrics=table(A2,'metrics')
    def show(n,col,ph='full',f='.2%'):return two(metrics,col,f,key=n,phase=ph)
    def low0(n,field='calmar',ph='full'):return format(min(float(v[field])for v in sub(metrics,key=n,phase=ph)),'.4f')
    assert k=='118'
    ordered=['109b','109','102','69J','85',*newkeys,'R','JLR96']
    focus=['109b','109','102','115','116','117',k]
    gates=table(A3,'gates')
    say('结论　首筛选出 MS118 做完整复核，保留为风险对照。MS109b 仍是收益参照，MS102 为强基线。没有版本同时满足收益、回撤、稳定性及压力要求，不建议晋升。正式版本、检阅与交易均不变。')
    say('2021-05-03 收盘归一至 2026-12-10，共 1,409 个共同收益期。主成本／压力成本按 10／30 基点档，包含原始费用、调拨、资金费及未成交库存。每期固定 75,000 U 执行，收益率连乘为复合指数，年化按实际天数折算。指数不代表随净值无限扩大订单的账户回报。所有数据均为已见历史。')
    head('一　四轮里哪条规则值得保留')
    tbl(['版本','本轮检验的输入','初筛超限计数','守住四指标的窗口','低 Calmar','低索提诺'],[[nm(i),labels[i],-rank(i)[0],str(rank(i)[1])+'/3',low0(i),low0(i,'sortino')]for i in newkeys])
    say('三个优化版本和一个精简版本都从 MS109b 开始。先按常规、加密半量、第三仓半量三种执行下 1.3 倍压力超限数排序。日级四时点与分钟持仓、含义务及买入先行按日期合并，两档成本各自去重再相加。随后看全窗、入篮前、入篮后三窗中，年化、日历最大回撤、共同收盘 Calmar 和 Sortino 两档均不劣于 MS109b 的窗口数。并列取双成本较低 Calmar，再看较低索提诺与精简程度。')
    tbl(['版本','净年化','最大回撤','双成本 Calmar','低 Calmar','双成本索提诺','对 MS109b 终值','对 MS102 终值'],[[nm(i),show(i,'cagr'),show(i,'dd',f='.3%'),show(i,'calmar',f='.4f'),low0(i),show(i,'sortino',f='.4f'),show(i,'109b',f='+.3%'),show(i,'102',f='+.3%')]for i in ordered])
    say('Calmar 分母为共同收盘净值最大回撤，表列回撤另按含周末的日历路径计算。索提诺以零为目标，分母为全部期负收益平方的均值开方，日均收益除以它再乘 √252。MS115 保留了母版收益，也保留了极端压力缺口。MS116 已解决首筛缺口，MS117 加入上期减仓记忆后对两档终值的影响均小于 0.01%。')
    tbl(['策略','期末指数倍数','20% 次数','20% 天数','最长回撤','最差5%均损','最差期','上涨捕获','总名义','年换手倍数'],[[nm(i),show(i,'multiple',f='.1f'),show(i,'n20',f='.0f'),show(i,'d20',f='.0f'),show(i,'longest',f='.0f'),show(i,'tailLoss'),show(i,'worst'),show(i,'upcapture'),show(i,'gross'),show(i,'turn',f='.2f')]for i in focus])
    head('二　怎样核实退出进度')
    say('收盘按现有数量、当时价格与目标计算退出需求，反向换仓保留旧腿，未成交卖单不释放本金。上期未退量用上期拟减数量扣除已观测的同向净减少，最多保留本次同向实际库存，再用当前价格计价。增仓或单纯涨价不能增加已登记的未退数量。数量核对是未完成意图的估计，不能替代交易所撤单和成交回执。')
    say('MS115 只看上期拟减数量的剩余。MS116 只看当下已有头寸超出同向新目标的数量。MS117 对每腿取两者中的较大者。MS118 删除独立的上期拟退数量记忆，复用原账本持仓与原结转义务，取两者相对当期同向目标的较大超额。审计列仍计算历史数值，精简版决策不读取它。')
    say('把上述各腿的未退名义送入原 1.3 倍联合压力函数，不重复计第三仓。有效许可线取 95% 与 97.5% 减去未退压力两者的较大值。沿用 MS109b 的存量和新增缓冲，原双核的同向基础目标优先、增强分步恢复、第三仓归还和加密报价均不变。原有硬约束继续独立生效。若压力已由存量占满，仅拒绝新增。')
    act=table(A2,'activation')
    tbl(['常规 1,300 期','收紧许可的期数','触及95%期数','改变批准目标的期数','其中入篮前','其中入篮后','平均许可线'],[[nm(i),*[two(act,n,f,key=i,case='normal',phase=p)for n,f,p in [('lowered','.0f','original'),('floor','.0f','original'),('changed','.0f','original'),('changed','.0f','dual'),('changed','.0f','post'),('avg','.2%','original')]]]for i in newkeys])
    say('改变批准目标按当日同一套持仓、资金与原始申请重算 MS109b 并逐腿比较。后续的路径依赖单列。前 109 期为代理，缺少完整可核实成交数量，MS115 的额外条件置零，MS117 在该段只用当期拟退信息。2021-10-06 按原交接成本连续衔接。长窗加密使用模拟成交，V7 使用内部冻结订单及外部核准敞口折算，组合权益按原口径结算。')
    head('三　有 HYPE 与无 HYPE 分开看')
    for ph,lab in [('pre','无 HYPE · 1,091 期'),('post','有 HYPE · 318 期'),('original','原执行段 · 1,300 期')]:
        tbl([lab,'净年化','日历最大回撤','低 Calmar','低索提诺','对 MS109b 终值','对 MS102 终值'],[[nm(i),show(i,'cagr',ph),show(i,'dd',ph,'.3%'),low0(i,ph=ph),low0(i,'sortino',ph),show(i,'109b',ph,'+.3%'),show(i,'102',ph,'+.3%')]for i in focus])
    say('2025-09-05 共同收盘为 HYPE 入篮分界，重置分段高水位，实际路径上的资金、仓龄及订单继续衔接。成分准入及个币信号沿用 MS102，不按币名决定额度。阶段差异不能单独归因于 HYPE。')
    attr=table(A2,'attribution')
    tbl(['MS118 相对 MS109b','加密 U','半导体 U','第三仓 U','合计 U','相对终值'],[[title,*[two(attr,n,f,key=k,phase=p,condition='all')for n,f in [('crypto','+.1f'),('semi','+.1f'),('third','+.1f'),('cash','+.1f'),('growth','+.3%')]]]for title,p in [('原执行段','original'),('原执行段入篮前','dual'),('入篮后','post')]])
    say('现金差逐期按固定本金相加，终值差按复合指数相除，统计含义不同。')
    head('四　压力保护与执行代价')
    screen=table(A2,'screen')
    tbl(['加密成交减半','持仓压力峰值','含旧义务和在途峰值','超限分钟','全部买入先行峰值'],[[nm(i),two(screen,'peak','.3%',key=i,case='half',stage='equity'),two(screen,'peak','.3%',key=i,case='half',stage='pending'),two(screen,'pendingMinutes','.0f',key=i,case='half',stage='pending'),two(screen,'peak','.3%',key=i,case='half',stage='buy_first')]for i in newkeys])
    minute=table(A2,'minute');un=table(A2,'union')
    def mm(i,s,t,col='peak',f='.3%'):return two(minute,col,f,key=i,case=s,stage=t)
    def risk(i,tag,mult='1.3',field='peak',fmt='.3%'):return two(un,field,fmt,key=i,stage=tag,power=mult)
    rated=['109b','109','102',k]
    tbl(['版本','常规含义务','加密半量含义务','第三仓半量含义务','阻塞含义务','1.5 倍固定本金超限日'],[[nm(i),*[mm(i,s,'pending')for s in ['normal','half','half3','stuck']],risk(i,'fixed','1.5','hits','.0f')]for i in rated])
    tbl(['1.3 倍日级峰值','决策','提交','固定本金','结算权益'],[[nm(i),*[risk(i,t)for t in ['decision','submission','fixed','equity']]]for i in rated])
    say('六类日级情景按相同日期取并集。1.3 倍冲击按加密 52%、半导体杠杆工具 58.5%、SPY 19.5% 的不利价格变动和分档维持保证金，第三仓下跌 45% 加 15% 维持保证金。100% 是该假设下的资金缺口边界，不是强平概率。每条长窗压力路径覆盖 2,723,100 分钟。分钟只重估加密按模拟成交后的持仓、资金费和费用，V7 用核准名义及旧义务，第三仓按承诺额，二者日末入账。全买先行把加密卖出推至区间末，分母为固定本金。')
    rows=[]
    for d,s in [('2021-11-15','normal'),('2024-02-28','half'),('2025-05-07','half')]:
        i=dates.index(d)-CUT
        for t in ['115','116','117','118']:
            r=panel('main',t,s)['approval'][i]
            rows.append([d,nm(t),*[format(r[j],'.3%')for j in [8,9,10,3,6,7]]])
    tbl(['主成本决策日','版本','上期剩余名义','当期拟退名义','额外压力估计','许可线','拒绝加密名义','拒绝 V7 名义'],rows)
    say('第一组为常规成交，后两组是加密半量下缺口暴露的前一次决策。表内名义均相对组合权益，审计中并列显示两种数量口径。2021-11-15 主成本上期实际剩余指示为零，但当期已有待退量。只看昨天的进度无法覆盖当天新发生的换仓。')
    delay=table(A2,'delay')
    tbl(['整体迟一期','对 MS109b 终值','对 MS109 终值','对 MS102 终值','对母版 Calmar 差'],[[nm(i),*[two(delay,'relative','+.3%',key=i,ref=b)for b in ['109b','109','102']],two(delay,'delta','+.4f',key=i,ref='109b')]for i in newkeys])
    ex=table(A2,'execution')
    tbl(['MS118 执行压力','对 MS109b 终值','对 MS109 终值','对 MS102 终值','对母版 Calmar 差'],[[lab,*[two(ex,'relative','+.3%',key=k,case=s,ref=b)for b in ['109b','109','102']],two(ex,'delta','+.4f',key=k,case=s,ref='109b')]for s,lab in [('normal','原执行'),('half','加密半量'),('half3','第三仓半量'),('single','延迟一期'),('stuck','阻塞'),('exOil','去布油'),('native','独立原生 94 期')]])
    native=table(Q,'timing');align=table(Q,'alignment')
    tbl(['原生合约段','V7 减仓笔数','全成笔数','名义成交率','未退清即有新增的期数','与母版目标不同的期数','相对终值'],[[nm(i),*[two(native,q,f,key=i,scope='any')for q,f in [('orders','.0f'),('complete','.0f'),('ratio','.2%'),('early','.0f')]],two(align,'changeGoal','.0f',key=i),two(align,'relative','+.3%',key=i)]for i in focus])
    say('原生合约窗口独立开账，按第一笔新增成交前的模拟减仓进度计数，含空头回补，同分钟按新增先行。名义成交率按单笔初始锚价折算。该段没有真实账户回执，不能据此认定实盘退出更快。')
    say('原生段的 V7 减仓有 6／7 个区间留有未成交数量。MS118 许可线虽有 87／88 期低于上限，但没有一次改变相对母版的核准目标，无法用这 94 期确认在真实压力下的增益。')
    head('五　对照与稳健性')
    eq=both(G,'equal')
    tbl(['等平均名义','剩余名义差','通过容差标记','终值差','MS118 Calmar','对照 Calmar'],[[nm(b)+label,*[two(eq,t,f,ref=b,phase=ph)for t,f in [('gap','.4%'),('matched','.0f'),('relative','+.3%'),('cm','.4f'),('otherCM','.4f')]]]for b,ph,label in [('109b','full','全窗'),('109b','pre','前'),('109b','post','后'),('109','full','全窗'),('102','full','全窗'),('102','post','后')]])
    say('高名义侧最多缩放四次，原始差距在 0.10 个百分点以内时直接采用原记录。1 代表达到容差，0 表示证据不足。sleeves.csv 另列按各仓平均名义静态配平的归因。')
    restored=both(G,'restore')
    tbl(['区间换回 MS109b','终值差','MS118 切回后 Calmar','对照 Calmar'],[[label,*[two(restored,t,f,case=name,phase='full')for t,f in [('relative','+.3%'),('cm','.4f'),('otherCM','.4f')]]]for name,label in [('main1','主档最佳段'),('stress1','压档最佳段'),('main3','主档前三段'),('stress3','压档前三段'),('crisis','2024 年 11 月'),('known','三次已知缺口月份')]])
    say('按原 14 段和两档成本选出贡献期。只切回对应区间的许可，保留库存与后续成交。已知缺口月份为 2021 年 11 月、2024 年 2 月、2025 年 5 月。')
    w=table(A2,'windows');ev=table(A2,'concentration')
    def win(i,b,n,t):
        return '／'.join(next(x['wins']+'/'+x['count']for x in w if x['key']==i and x['ref']==b and x['phase']=='full' and x['cost']==c and x['window']==str(n)and x['tail']==str(t))for c in COST)
    tbl(['策略','参照','126 首','126 尾','252 首','252 尾','正段','负段','有效正段','最大占比','前三占比'],[[nm(i),nm(b),*[win(i,b,n,t)for n in (126,252)for t in (0,1)],*[two(ev,q,f,key=i,ref=b,group='original')for q,f in [('positive','.0f'),('negative','.0f'),('effective','.2f'),('top1','.2%'),('top3','.2%')]]]for i,b in [*((t,'109b')for t in newkeys),(k,'109'),(k,'102')]])
    say('胜窗按非重叠共同收盘 Calmar，首尾指从头或末尾对齐。入篮后只有两个 126 期和一个 252 期窗口，证据不足。贡献为冻结分段的对数相对收益。年度切分和相邻危机合并同时留档。')
    years=table(A2,'years')
    tbl(['对 MS109b 终值','2021 起算后','2022','2023','2024','2025','2026 截点前'],[[nm(i),*[two(years,'daily','+.3%',key=i,ref='109b',year=str(q))for q in range(2021,2027)]]for i in newkeys])
    pbo=table(A2,'pbo')
    tbl(['试验族','记录数','去重后','六块 PBO','八块 PBO'],[[label+' · '+title,v['total'],v['unique'],*[format(float(sub(pbo,scope=s,phase=ph,blocks=n)[0]['pbo']),'.2%')for n in ['6','8']]]for s,label in [('batch','本轮含母版与邻档'),('all','历史累计')]for ph,title in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]for v in sub(pbo,scope=s,phase=ph,blocks='8')])
    say('按两档成本联合日收益去重，以较低 Calmar 评估策略族选模过拟合概率。该方法不能完整复制风险优先筛选，用作诊断。PBO 不表示单个候选失败的概率。全窗自相关修正 DSR 为 '+two(table(A2,'dsr'),'adjusted','.3%',scope='all',phase='full',key=k)+'，不能单独证明相对母版有增益。')
    fw=both(G,'walk')
    tbl(['历史时序重放','对 MS109b 终值','对 MS109 终值','对 MS102 终值','选模 Calmar','母版 Calmar'],[[label,*[two(fw,'relative','+.3%',ref=b,key='combined',method=method)for b in ['109b','109','102']],*[two(fw,q,'.4f',ref='109b',key='combined',method=method)for q in ['calmar','otherCM']]]for method,label in [('expand','扩展'),('roll','滚动')]])
    say('训练 504 期后隔一期，以较低 Calmar 从 MS109b 与本轮四项中每 126 期重选，按当时申请持续记账。邻档 MS118a 和 MS118b 对未退压力按半倍和 1.5 倍计算，终值相对母版为 '+show(k+'a','109b',f='+.3%')+' 与 '+show(k+'b','109b',f='+.3%')+'。相邻档只用于反证。')
    boot=table(A2,'bootstrap')
    tbl(['配对区块重采样','优于母版比例','相对终值 2.5% 分位','97.5% 分位'],[[text,*[two(boot,f,t,key=k,ref='109b',phase=ph)for f,t in [('positive','.1%'),('low','+.3%'),('high','+.3%')]]]for ph,text in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]])
    say('按 126 期连续对数收益差循环重采样 2,000 组。包括时序重放在内都属于已见历史，不计独立前瞻。')
    say('MS118 首尾对齐的 252 期窗均仅胜 2/5。全窗两档成本前三正段贡献超过 87%，扣除前三后均落后。受累于集中度、延迟和累计试验族，单条 DSR 达标不足以晋升。')
    head('六　晋升复核与建议')
    tbl(['项目','标准','结果'],[[x['item'],x['criteria'],x['result']]for x in gates])
    say('MS118 相对 MS109 在两档成本的全窗 Calmar 均有提高。对 MS109b 全窗和入篮后仍落后。等敞口后两档全窗 Calmar 也没有超过母版，执行延迟会进一步扩大差距。故本轮将 MS118 作为低压力研究对照，保留 MS102 为强基线。不同风险边界的收益不可视为无风险增益。')
    say('下一次最需要的证据是新发生的高压日与真实订单进度，尤其是资金何时真正解锁、卖出未成交时新增能否延后、延后错失多少反弹。当前历史无法证明用更细的上期数量记忆能改善这些问题。')
    head('附　冻结版本和复核入口')
    tbl(['策略与版本','用途'],[[v,labels.get(i,'母版或对照'if i in baselines else '预留压力系数扰动')]for i,v in allnames().items()])
    say('00-plan 为预注册、覆盖及单元测试。01 至 04 为四轮独立协议及逐日账本。05-tests 和 06-falsify 为压力与反证。07-comparison 包含全部指标、归因、分段、时序和试验族证据，08-audit 为验收判断，09-native 保存独立模拟成交核对。风险时点与评分方式均在回放前冻结。')
    series={(i,c):data(c,i)['cal']for i in allnames()for c in COST}
    keys=list(series)
    calrows=['date,'+','.join(i+'-'+c for i,c in keys)]
    for index in range(len(next(iter(series.values())))):
        calrows.append(str(np.datetime64(dates[0])+np.timedelta64(index,'D'))+','+','.join(format(series[t][index],'.17g')for t in keys))
    write(CATY/'MTB.calendar.csv','\n'.join(calrows)+'\n')
    write(Y/'report.md','\n\n'.join(md)+'\n')
    write(CATY/'MTB.html',figure(sheet))
    writer.write_frozen(Y/'state.json',dict(goal='检验按退出数量动态限制新增能否保留 MS109b 收益',version='MS115-118@1.0.0',baseline=bench['109b'],as_of=dates[-1],windows=spans,leaders=ll,registry=allnames(),config=asdict(saved(k)),selected=vnames[k],promoted=False,forward=0,
      findings=['只看上期未退出量仍有缺口','当期未退与原义务取严，入选 MS118','另外保存上期拟退数量没有可辨别的额外增量'],rejected=['三窗四指标均不劣母版','延迟后仍领先母版'],open=['实盘回执与模拟数量差','高压与普通期成本'],next='用未见的真实减仓、撤单和原生合约回执验证退出口径',checks=gates,seals=seals))
    writer.write_frozen(CATY/'MTB.binding.json',dict(seals=seals,calendar=digest(CATY/'MTB.calendar.csv'),failures={p.parent.name:digest(p)for p in Y.glob('*/failed_run.json')},html=digest(CATY/'MTB.html'),report=digest(Y/'report.md'),state=digest(Y/'state.json'),file=Path(__file__).name,code=digest(Path(__file__))))
    print('report',len(seals),len(md),digest(Y/'report.md'))
if __name__=='__main__':report()
