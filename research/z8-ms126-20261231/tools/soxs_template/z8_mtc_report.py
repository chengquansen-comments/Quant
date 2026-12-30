"""MS119–120. Read-only evidence, reproducible charts and decision register."""
from .z8_mtc_audit_r1 import *
from .z8_mtc_volatility import V
from html import escape
def write(path,text):
    raw=text.encode()
    if path.exists():assert path.read_bytes()==raw
    else:atomic_write(path,raw)
def nm(k):
    return {'D':'MS02','A':'MS01','41':'MS02','R':'正式 R','JLR96':'JLR96'}.get(k,'MS'+k+(' · 同预留' if k.endswith('c')else ' · 原增强日' if k.endswith('t')else ''))
def figure(tags):
    page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>MS119–120 去掉第三仓的双成本对照研究</title><style>body{font:16px/1.75 system-ui,sans-serif;margin:auto;max-width:1160px;padding:24px 5% 66px;background:#f3f6f6;color:#122f42}h1{font-size:clamp(22px,4vw,36px)}h2{font-size:22px;margin-top:32px}.card{background:white;padding:15px 18px;border-radius:10px;overflow:auto;border:1px solid #d8e6e6}table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}td,th{padding:8px 10px;white-space:nowrap;text-align:right;border-bottom:1px solid #e2ebeb}td:first-child,th:first-child{position:sticky;left:0;background:white;text-align:left;color:#006b65}select{font-size:15px;border-radius:6px;border:1px solid #acbfbd;padding:7px;color:#214b51;margin:3px}small{color:#557282}#s{font-weight:650;color:#006f68;margin:13px 2px}svg{min-width:640px;width:100%}</style><body>
    <small>MS119–120　／　历史模拟　／　2026-12-10 截点</small><h1>去掉第三仓后，两核心补回了多少收益？</h1><div class="card">
    <select id="k" aria-label="策略">"""
    choices0=['119','109b','120','118','119c','119t','120c','120t']
    choices=''.join('<option value="'+k+'">'+nm(k)+'</option>'for k in choices0)
    page+=choices+"""</select><select id="ref" aria-label="参照"><option value="109b">对 MS109b</option><option value="118">对 MS118</option><option value="119">对 MS119</option><option value="120">对 MS120</option><option value="119c">对 MS119c</option><option value="120c">对 MS120c</option></select><select id="cost" aria-label="成本"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="win" aria-label="区间"><option value="full">主窗</option><option value="pre">入篮前</option><option value="post">入篮后</option><option value="original">原 1,300 期</option></select>
    <select id="mode" aria-label="曲线"><option value="rel">相对收益</option><option value="dd">共同收盘回撤</option></select><div id="s"></div><div id="metric" style="font-variant-numeric:tabular-nums"></div><div id="plot"></div><small>绿色为所选策略。相对收益在零线上方代表领先。切换回撤后，橙线表示对照。图按共同收盘重新计算，表内最大回撤另含周末。</small></div>"""
    curves={c:{k:np.round(np.log(view(c,k)['nav']),9).tolist()for k in choices0}for c in COST}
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
    seals={d.name:valid(d)for d in [PLAN,P,E,U,Q,A2,V]}
    CATY.mkdir(exist_ok=True,parents=True)
    main=['109b','119','118','120']
    mt=table(A2,'metrics')
    md=['# 去掉第三仓，两核心能否补回收益？'];sheet=[]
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
    def show(i,t,ph='full',f='.2%'):return two(mt,t,f,key=i,phase=ph)
    def low0(k,field='calmar',ph='full'):return format(min(float(r[field])for r in sub(mt,key=k,phase=ph)),'.4f')
    def sd(k,c):
        nav=view(c,k)['nav'];return np.std(nav[1:]/nav[:-1]-1,ddof=1)*np.sqrt(252)
    def vol(k):return '／'.join(format(sd(k,c),'.2%')for c in COST)
    say('结论　保留第三仓。正式 MS109b 和风险候选 MS118 在去掉第三仓后，两个核心各自增加了敞口，但合计只补回原第三仓约一半的净现金贡献。两套组合的收益和 Calmar 同时下降，超过 20% 的回撤都从 5 次增至 8 次。第三仓低成交率是主要反证。')
    say('2021-05-03 纽约共同收盘归一至 2026-12-10，共 1,409 个收益期。按主成本／压力成本顺序展示，费率档为 10／30 基点，纳入原交易成本、资金费与调拨。每期按 75,000 U 固定规模执行，指数用各期净收益连乘，年化按实际天数计算。复合倍数未检验无限放大交易后的容量。用户要求的比较只改研究账本，未改正式策略或委托。')
    head('一　同本金下的四个主要版本')
    say('MS119 由 MS109b 去除第三仓，MS120 由 MS118 去除第三仓。两条三仓原路径按主压分别逐字段复现。两仓取消全部第三仓交易、选标收益、预留及义务，释放的现金留在统一账户；基础请求、63／252 期增强分配、15% 上限、原步进和各自压力约束继续生效。原有名义不按新比例强制补满。')
    tbl(['版本','净年化','日历最大回撤','Calmar','较低 Calmar','索提诺','期末指数倍数','对各自三仓终值'],[[nm(i),show(i,'cagr'),show(i,'dd',f='.3%'),show(i,'calmar',f='.3f'),low0(i),show(i,'sortino',f='.3f'),show(i,'multiple',f='.1f'),show(i,'relative',f='+.2%')]for i in main])
    tbl(['版本','10% 次数','15% 次数','15% 天数','20% 次数','20% 天数','最长回撤天数','年化波动率','尾部5%均损','最差期','上涨捕获'],[[nm(i),*[show(i,t,f='.0f')for t in ['n10','n15','d15','n20','d20','longest']],vol(i),show(i,'tailLoss'),show(i,'worst'),show(i,'upcapture')]for i in main])
    say('Calmar 用共同收盘净值的最大回撤，表内日历回撤另含周末。相对终值按两仓终值除以对应三仓终值减一。索提诺的最低可接受收益取零。年化波动率为共同期净收益样本标准差乘根号 252。两仓版的最大回撤均在 2022-12-28 见底，至 2023-01-09 恢复。最长回撤可能位于另一段。')
    head('二　第三仓拿走多少现金，又带回多少收益')
    tbl(['版本','加密平均名义','V7 平均名义','第三仓平均名义','平均总名义','第三仓平均预留','年单边换手倍数'],[[nm(i),*[show(i,t)for t in ['crypto','semi','third','gross','reserve']],show(i,'turn',f='.2f')]for i in main])
    say('第三仓预留包含实际投入，不再加到总名义。资金释放约 16 个权益百分点后，双核心名义只增加约 6 个百分点。原第三仓名义约为 14%，因此去除后组合平均名义反而减少约 8 个百分点。两仓更集中于加密和半导体，日收益波动随之变大。')
    diff=table(A2,'difference')
    tbl(['两仓减三仓 · U','加密净变化','V7 净变化','第三仓净变化','合计净现金差','双核补回率'],[[nm(k)+' − '+nm(b),*[two(diff,q,'+,.0f',pair=k,phase='full')for q in ['crypto','semi','third','net']],two(diff,'recovered','.2%',pair=k,phase='full')]for k,b in pairs.items()])
    say('现金差按固定本金逐期净损益相加。补回率等于两核心增量除以移除的第三仓净收益。对照路径的现金总差与后续复合终值差含义不同。V7 外部缩放费归 V7，在第三仓账中反向冲回一次。逐期核对两仓版第三仓名义、预留、交易费和净损益均为零。')
    head('三　保留现金和重新分配的区别')
    say('c 组沿用对应原组合当期的预留金额，改持无息现金，不持有第三仓。t 组解除预留，增强请求仅可在原组合零预留日发起。最后一组移除第三仓的增强资格限制。以上两条中间路径按母版当时可知的决定配对，只用于归因。')
    tbl(['组合','净年化','日历最大回撤','低 Calmar','平均名义','对三仓终值'],[[nm(i),show(i,'cagr'),show(i,'dd'),low0(i),show(i,'gross'),show(i,'relative',f='+.2%')] for i in ['109b','119c','119t','119','118','120c','120t','120']])
    dc=table(A2,'decompose')
    tbl(['两仓版本','步骤','加密差 U','V7 差 U','第三仓差 U','净现金差 U','当步年化差 · 百分点','当步相对终值'],[[nm(i),title,*[two(dc,t,'+,.0f',pair=i,phase='full',after=target)for t in ['crypto','semi','third','net']],'／'.join(format(100*float(sub(dc,pair=i,phase='full',after=target,cost=c)[0]['ann']),'+.2f')for c in COST),two(dc,'relative','+.2%',pair=i,phase='full',after=target)]for i in central for target,title in [(i+'c','同预留改现金'),(i+'t','解除现金预留'),(i,'开放原增强申请')]])
    say('每步相对终值须连乘，年化之差可按百分点相加。第一步包含取消真实第三仓义务后引起的风险审批变化。另固定原双核净贡献逐期重算，保留第三仓相对会计置零的终值增幅为 MS109b '+two(diff,'flatCounter','+.2%',pair='119',phase='full')+'，MS118 '+two(diff,'flatCounter','+.2%',pair='120',phase='full')+'。这项只作会计归因。')
    head('四　入篮前后与年度')
    for ph,lab in [('pre','无 HYPE · 1,091 期'),('post','有 HYPE · 318 期'),('original','原执行段 · 1,300 期')]:
        tbl([lab,'净年化','日历回撤','较低 Calmar','较低索提诺','20% 次数','20% 天数','相对各自三仓终值'],[[nm(i),show(i,'cagr',ph),show(i,'dd',ph),low0(i,ph=ph),low0(i,'sortino',ph),show(i,'n20',ph,'.0f'),show(i,'d20',ph,'.0f'),show(i,'relative',ph,'+.2%')]for i in main])
    say('前 109 期是代理。2021-10-06 按库存差和费用衔接，2025-09-05 收盘为 HYPE 入篮分界。计算分段回撤时重设高水位，持仓与待履行义务跨界连续。两版相同的成分准入和 BTC 规则均保留。')
    ev=table(A2,'events')
    tbl(['对各自三仓终值','2021 起算后','2022','2023','2024','2025','2026 截点前'],[[nm(i),*[two(ev,'relative','+.2%',key=i,ref=b,group='year',name=str(t))for t in range(2021,2027)]]for i,b in pairs.items()])
    say('年度按收益结束日划分，首尾不是完整自然年。2021 年的正增量主要发生在代理期，因此不能将原执行段的结果机械外推至更早历史。')
    head('五　同名义与同风险是两种不同约束')
    for folder,tag,method in [(U,'match','按全窗平均总名义缩小原三仓双核'),(V,'match','按全窗年化波动率缩小两仓双核')]:
        rr=both(folder,tag)
        cols=('gross','otherGross')if folder==U else ('vol','otherVol')
        tbl([method,'调整倍率','两仓匹配值','三仓匹配值','两仓年化','三仓年化','两仓日历回撤','三仓日历回撤','两仓 Calmar','三仓 Calmar'],[[nm(k)+' 对 '+nm(b),*[two(rr,f,fmt,key=k,phase='full') for f,fmt in [('factor','.4f'),(cols[0],'.3%'),(cols[1],'.3%'),('cagr','.2%'),('otherCAGR','.2%'),('draw','.2%'),('baseDraw','.2%'),('cm','.3f'),('otherCM','.3f')]]]for k,b in pairs.items()])
    say('从 1.075 倍基础请求出发，最多缩放四次，高侧单独重演。名义容差 0.10 个百分点，波动率容差 0.15 个百分点，主窗两对两档均在容差内。名义匹配下两仓年化更高，日历回撤也更深，Calmar 仍较低。缩小核心会改变第三仓可用余额与持仓，故不能视为对整条三仓收益做线性缩放。')
    st=table(A2,'static')
    tbl(['将三仓每日净收益静态对齐两仓平均名义','三仓折算系数','两仓 Calmar','三仓折算 Calmar','两仓相对终值'],[[nm(k),*[two(st,c,f,key=k,ref=b,phase='full')for c,f in [('ratio','.4f'),('cm','.3f'),('otherCM','.3f'),('relative','+.2%')]]]for k,b in pairs.items()])
    say('实际波动匹配是看到两仓名义下降而波动上升后追加的诊断。倍率按全窗已实现的波动率比值确定，选择匹配误差最小的一步。两种匹配都使用已见统计量，只作归因，不是可直接执行的未来调仓参数。')
    head('六　成交条件是主要反证')
    ex=table(A2,'execution')
    tbl(['1,300 期执行条件','MS119 对 MS109b 终值','Calmar 差','MS120 对 MS118 终值','Calmar 差'],[[lab,*[two(ex,t,f,key=i,case=s)for i in central for t,f in [('relative','+.2%'),('delta','+.3f')]]]for s,lab in [('normal','常规'),('single','延迟一个决策期'),('half','加密成交减半'),('half3','第三仓成交半量'),('stuck','换仓阻塞'),('exOil','剔除布油'),('native','另列 94 期原生合约')]])
    say('第三仓半量场景按原模拟将买卖缺口分步成交，旧仓卖出存在时延后新建。此时两仓终值相对三仓的差距收窄到约正负 1.5% 内，但两仓 Calmar 仍落后。去掉布油重选后，三仓终值仍高。两仓中的去布油和第三仓半量均与各自常规净值逐日一致。阻塞还影响核心仓成交，单独列示。原生 94 期独立开账，未纳入长窗，不代表实盘。')
    costs=table(A2,'execution_cost')
    tbl(['原执行段','加密成交率','加密减仓成交率','有增强的期数','加密费 U','V7 外层调拨费 U','第三仓费 U','资金费净贡献 U'],[[nm(k),*[two(costs,t,f,key=k,phase='original')for t,f in [('fills','.2%'),('sell','.2%'),('enhanced','.0f'),('cryptoFee',',.0f'),('v7fee',',.0f'),('thirdfee',',.0f'),('funding','+,.0f')]]]for k in main])
    monthly=table(A2,'month')
    tbl(['第三仓月选区间','MS109b 当期第三仓净现金 U','MS118 当期第三仓净现金 U'],[[name,*[two(monthly,'cash','+,.0f',key=i,winner=s)for i in roots]]for s,name in [('LLY','LLY'),('GLD','GLD'),('SLV','SLV'),('BNO','BNO'),('MIX','交接日')]])
    say('仅分析原执行段。按当月信号赢家归类，有旧仓的跨标的交接日另列，不把它当作某一标的单独成交。四类当选期间的第三仓净现金均为正。')
    head('七　极端压力与深回撤')
    union=table(A2,'union');minute=table(A2,'minute')
    tbl(['版本','1.3 倍决策峰值','提交峰值','结算权益峰值','1.5 倍固定本金超限日','加密半量含义务峰值','超限分钟','加密半量先买峰值'],[[nm(k),*[two(union,n,f,key=k,stage=t,power=p)for t,n,f,p in [('decision','peak','.2%','1.3'),('submission','peak','.2%','1.3'),('equity','peak','.2%','1.3'),('fixed','hits','.0f','1.5')]],two(minute,'peak','.2%',key=k,case='half',stage='pending'),two(minute,'pendingMinutes','.0f',key=k,case='half',stage='pending'),two(minute,'peak','.2%',key=k,case='half',stage='buy_first')]for k in main])
    say('日级按约定冲击下损失与维持保证金合计占权益的比率计算，跨六个执行场景同一天只计一次。1.3 倍情景含加密 52%、半导体杠杆工具 58.5%、SPY 19.5% 不利变动及第三仓 45% 跌幅和 15% 维持保证金。100% 表示压力模型缺口，不表示发生强平或强平概率。')
    say('每条分钟路径覆盖 2,723,100 个分钟。加密按模拟成交及报价重估，计资金费、在途和旧义务，V7 是内部冻结成交与外层额度，第三仓按已承诺额，后两者日末确认损益。先买后卖假设按固定本金将区间全部加密卖出推到末尾。分钟只复核风险，不产生交易时点。MS109b 的已知缺口并未因删第三仓而消失。')
    head('八　抗过拟合与事件撤回')
    win=table(A2,'windows');cc=table(A2,'concentration')
    def count(k,b,n,t):
        return '／'.join(next(x['wins']+'/'+x['count']for x in win if x['key']==k and x['ref']==b and x['phase']=='full' and x['cost']==c and x['window']==str(n)and x['tail']==str(t))for c in COST)
    directions=[('119','109b'),('120','118'),('109b','119'),('118','120'),('120','119')]
    tbl(['比较方向','126 首','126 尾','252 首','252 尾','正段','负段','有效正段','最大正段','前三正段'],[[nm(i)+' 对 '+nm(b),*[count(i,b,n,t)for n in (126,252)for t in (0,1)],*[two(cc,f,fmt,key=i,ref=b,group='block')for f,fmt in [('positive','.0f'),('negative','.0f'),('effective','.2f'),('top1','.2%'),('top3','.2%')]]]for i,b in directions])
    say('非重叠胜窗按共同收盘 Calmar，首尾分别从窗口起点或终点对齐。入篮后只有两个 126 期窗和一个 252 期窗，不能据此判断独立跨窗稳定性。')
    def owncase(rr,i,n):return [v for v in rr if v['key']==i and v['case']==v['cost']+str(n)]
    tbl(['撤回左侧方案的优势段','撤最佳后终值差','撤前三后终值差','撤前三后 Calmar','右侧 Calmar'],[[nm(i)+' 对 '+nm(b),two(owncase(r,i,1),'relative','+.2%'),two(owncase(r,i,3),'relative','+.2%'),two(owncase(r,i,3),'cm','.3f'),two(owncase(r,i,3),'otherCM','.3f')]for k,q in pairs.items()for i,b,r in [(k,q,both(U,'restore')),(q,k,both(Q,'without'))]])
    say('每对按原 14 个时间段累计相对对数收益排序。恢复右侧规则时不清空库存，未成交卖单不提前释放。先按计划撤回两仓最有利的段，看到贡献集中后再追加相反方向。三仓最有利的三段是 2021-10-06 至 2022-10-25、2026-07-09 至 2026-12-10、2024-11-11 至 2025-05-08。撤去三仓前三段后终值落后两仓，回撤调整后的 Calmar 仍领先。')
    pbo=table(A2,'pbo')
    tbl(['选择范围','记录数','去重后','6 块 PBO','8 块 PBO'],[[label+' · '+title,v['total'],v['unique'],*[format(float(sub(pbo,scope=s,phase=ph,blocks=n)[0]['pbo']),'.2%')for n in ['6','8']]]for s,label in [('pair','四条主路径'),('all','累计含对照')]for ph,title in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]for v in sub(pbo,scope=s,phase=ph,blocks='8')])
    say('双成本净收益同时去重。小范围中原策略与删减版的排序不能单独证明新规则有增益，累计试验包括失败和关联路径，PBO 为策略族选模偏差的诊断，不能解释为单项失败概率。以 504 期历史起步，隔一期每 126 期按较低 Calmar 在各自两条路径中重选。扩展和滚动检验均未切换到两仓，选模终值与原三仓一致。')
    bt=table(A2,'bootstrap')
    tbl(['126 期配对重采样','两仓终值领先比例','2.5% 分位','97.5% 分位','校正 DSR'],[[nm(i),*[two(bt,f,fmt,key=i,ref=b,phase='full')for f,fmt in [('positive','.2%'),('low','+.2%'),('high','+.2%')]],two(table(A2,'dsr'),'adjusted','.3%',key=i,phase='full',scope='all')]for i,b in pairs.items()])
    say('循环抽取 2,000 组 126 期区块。重采样区间含零，校正 DSR 不能证明相对三仓有优势。全部为已见历史，缺独立前瞻，删除一个仓位不存在天然连续邻档。本次建议保留原结构，同时保留对第三仓真实成交能力和收益集中度的质疑。')
    gates=table(A2,'checks')
    tbl(['删除第三仓的验收项','MS119','MS120'],[[t,*[sub(gates,key=i,item=t)[0]['verdict']for i in central]]for t in dict.fromkeys(x['item']for x in gates)])
    head('附　复现与范围')
    tbl(['版本','含义'],[[names[i],('正式只读母版'if i=='109b'else '上轮风险候选')if i in roots else '基于 '+nm(basekey(i))+' 的'+{'dual':'完整两仓','cash':'同预留现金对照','time':'原增强日期对照'}[branches[i][1]]]for i in keys])
    say('00-plan 记录冻结设计。01-pairs 保存母版复核及各版执行，02-execution-r1 是重演后的有效执行证据，03-rebuttal 与 04-reverse 为双向反证，05-audit-r1 汇总，06-volatility 为补充的波动匹配。初次原生回放的第三仓额度判断与零预留断言冲突，修正隔离入口后保留断言并重跑。首次汇总因输出字段重名中断，仅更正输出函数重算。两份失败记录及原始证据均保留，未计入成功路径或选模次数。')
    series={(i,c):view(c,i)['cal']for i in keys for c in COST}
    calrows=['date,'+','.join(i+'-'+c for i,c in series)]
    for ix in range(len(next(iter(series.values())))):
        calrows.append(str(np.datetime64(dates[0])+np.timedelta64(ix,'D'))+','+','.join(format(v[ix],'.17g')for v in series.values()))
    write(CATY/'MTC.calendar.csv','\n'.join(calrows)+'\n')
    write(Y/'report.md','\n\n'.join(md)+'\n')
    write(CATY/'MTC.html',figure(sheet))
    writer.write_frozen(Y/'state.json',dict(version='MS119-120@1.0.0',goal='正式版与候选各自取消第三仓后的收益风险变化',versions=names,comparisons=pairs,decision='保留原结构，无正式变更',as_of=dates[-1],forward=0,promoted=False,checks=gates,seals=seals,findings=['释放现金对双核贡献不够补回原收益','两仓深回撤更频繁且更久'],limits=['前三段集中度','部分成交压力','独立前瞻不足'],next='校准第三仓可成交数量、未成交余量与机会成本'))
    writer.write_frozen(CATY/'MTC.binding.json',dict(seals=seals,calendar=digest(CATY/'MTC.calendar.csv'),failures={p.parent.name:digest(p)for p in Y.glob('*/failed_run.json')},html=digest(CATY/'MTC.html'),report=digest(Y/'report.md'),state=digest(Y/'state.json'),file=Path(__file__).name,code=digest(Path(__file__))))
    print('reviewed',len(seals),len(md),digest(Y/'report.md'))
if __name__=='__main__':report()
