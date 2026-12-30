"""MS103–114. Read-only evidence, reproducible charts and decision register."""
from .z8_mta_audit import *
from .z8_mta_priority import AA
from .z8_mta_native import Q
from .z8_mta_front import FF
from .z8_mta_neighbor import W1
from html import escape
def write(path,text):
    raw=text.encode()
    if path.exists():assert path.read_bytes()==raw
    else:atomic_write(path,raw)
def nm(k):
    return {'D':'MS02','A':'MS01','41':'MS02','R':'正式 R','JLR96':'JLR96'}.get(k,'MS'+k)
def figure(tags):
    page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>MS103–114 三仓三轮研究与晋升审查</title><style>body{font:16px/1.75 system-ui,sans-serif;margin:auto;max-width:1160px;padding:24px 5% 66px;background:#f3f6f6;color:#122f42}h1{font-size:clamp(22px,4vw,36px)}h2{font-size:22px;margin-top:32px}.card{background:white;padding:15px 18px;border-radius:10px;overflow:auto;border:1px solid #d8e6e6}table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}td,th{padding:8px 10px;white-space:nowrap;text-align:right;border-bottom:1px solid #e2ebeb}td:first-child,th:first-child{position:sticky;left:0;background:white;text-align:left;color:#006b65}select{font-size:15px;border-radius:6px;border:1px solid #acbfbd;padding:7px;color:#214b51;margin:3px}small{color:#557282}#s{font-weight:650;color:#006f68;margin:13px 2px}svg{min-width:640px;width:100%}</style><body>
    <small>MS103–114　／　历史模拟　／　2026-12-10 截点</small><h1>旧仓退出前，谁先恢复风险额度？</h1><div class="card">
    <select id="k" aria-label="策略">"""
    keys=[lead(),'109b',*baselines,*[k for k in newkeys if k!=lead()]]
    choices=''.join('<option value="'+k+'">'+nm(k)+'</option>'for k in keys)
    page+=choices+"""</select><select id="ref" aria-label="参照"><option value="102">对 MS102</option><option value="69J">对 MS69J</option><option value="69L">对 MS69L</option><option value="104">对 MS104</option><option value="108">对 MS108</option><option value="109">对 MS109</option><option value="85">对 MS85</option><option value="R">对 R</option><option value="JLR96">对 JLR96</option></select><select id="cost" aria-label="成本"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="win" aria-label="区间"><option value="full">主窗</option><option value="pre">入篮前</option><option value="post">入篮后</option><option value="original">原 1,300 期</option></select>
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
    seals={p.name:valid(p)for p in [PLAN,*map(dest,newkeys),T,G,A2,A3,Q,AA,FF,W1]}
    CATY.mkdir(exist_ok=True,parents=True)
    md=['# 三仓策略 MS103–114　十二轮优化与精简'];sheet=[]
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
    focus=list(dict.fromkeys(['102','69J','85',k,'109b','108','111','114']))
    wide=focus+['R','JLR96']
    changes=table(A2,'change')
    checks0=table(A3,'gates')
    say('结论　保留 MS102 为研究母版。三个大循环按事前规则分别筛出 '+'、'.join(nm(t)for t in ll)+'。'+nm(k)+' 进入完整复核，暂不晋升。MS69J 和 MS85 保持对照，正式登记、默认检阅和委托均未改变。')
    say('首个有效共同收盘 2021-05-03，统一截点 2026-12-10，1,409 个收益期。首 109 期为代理，2021-10-06 按库存差计费衔接原 1,300 期。按 75,000 U 固定规模执行，每期净收益连乘构造指数，按实际天数年化，未模拟资金无限扩大。下表均为主成本／压力成本，费率档 10／30 基点，资金费、调拨和原挂单按各版账本保留。')
    head('一　相对母版守住了什么')
    say('先核对风险，再看年化、回撤、Calmar 和索提诺是否同时守住。Calmar 按共同收盘净值，表内最大回撤另用含周末日历路径。索提诺以零为目标，用共同日平均收益除以全部期间负收益平方均值的平方根，乘 √252。较低值取两档成本中较小者。MS109b 仅为预先冻结的邻档，单列的复核不改变此前选择。')
    tbl(['策略','净年化','最大回撤','双成本 Calmar','较低 Calmar','双成本索提诺','对 MS102 终值'],[[nm(i),show(i,'cagr'),show(i,'dd',f='.3%'),show(i,'calmar',f='.4f'),low0(i),show(i,'sortino',f='.4f'),show(i,'102',f='+.3%')]for i in wide])
    tbl(['策略','终值倍数','20% 次数','20% 天数','最长回撤','最差5%均损','最差日','上涨捕获','平均总名义','年换手'],[[nm(i),show(i,'multiple',f='.1f'),show(i,'n20',f='.0f'),show(i,'d20',f='.0f'),show(i,'longest',f='.0f'),show(i,'tailLoss'),show(i,'worst'),show(i,'upcapture'),show(i,'gross'),show(i,'turn',f='.2f')]for i in focus])
    for ph,lab in [('pre','无 HYPE · 1,091 期'),('post','有 HYPE · 318 期'),('original','原执行 · 1,300 期')]:
        tbl([lab,'净年化','最大回撤','较低 Calmar','较较低索提诺','对 MS102 终值'],[[nm(i),show(i,'cagr',ph),show(i,'dd',ph,'.3%'),low0(i,ph=ph),low0(i,'sortino',ph),show(i,'102',ph,'+.3%')]for i in focus])
    say('HYPE 在 2025-09-05 共同收盘入篮，分段重设评价高水位，持仓、账龄和未平义务连续。前后分段包含市场变化，不能推断 HYPE 本身的影响。成分信号及 BTC 轮换沿用已冻结的 MS102，所有成分只受共同许可和对称的存量条件约束。')
    head('二　各轮改动和保留理由')
    say('每组依次做三轮优化、一轮精简。首轮组内比较，后两组与进入本组的方案一同排名。首筛按常规、加密半量、第三仓半量的四时点日级与动态持仓、含义务、全部买入先行三类分钟压力计数。达到 100% 的区间各成本内按日期去重，两成本加总。先少缺口，再看主窗与两段各有多少窗四项指标两成本都不劣于 MS102，随后按双成本较低 Calmar、较低索提诺、精简顺序。')
    for count in range(3):
        group=newkeys[4*count:4*count+4]
        tbl(['第 '+str(count+1)+' 组','机制','对照起点','净年化','最大回撤','低 Calmar','低索提诺','缺口计数','过关窗'],[[nm(i)+(' · 精简' if i==group[-1]else ''),labels[i],nm(sub(changes,key=i)[0]['ref']),show(i,'cagr'),show(i,'dd',f='.3%'),low0(i),low0(i,'sortino'),-rank(i)[0],str(rank(i)[1])+'/3']for i in group])
        say(['MS104 入选。保留次日净义务，将压力计算中的存量与申请后相应的较大名义统一除以 0.95，再接受原 95% 许可线审查。不同腿反向按旧新相加，固定第三仓义务不重算。原持仓已超限时只能拒绝新增。MS103、105、106 对未发部分的处理未能满足要求。','MS109 入选。原 95% 上限触发后，在同一方向已有实持、且仍属基础申请的增量先竞争额度，余下再按同比例放行。基础申请用原目标除以各核心当前增强倍率。MS108 只要求已有同向仓位，最低 Calmar 与 MS109 相差不足 0.0003，索提诺更高。两者保留作相近方案。','第三组保留 '+nm(k)+'。资金底座原 252 期预热与名义配额不变。只改变增强可用时的请求。MS111 把 63、252 期两票平均改为连续倒波动份额的均值，MS112 分歧时增强请求归零，MS113 合并，MS114 仅用 252 期连续份额。原恢复、撤回步长与风险下限均保留。'][count])
    head('三　半导体旧义务什么时候释放')
    say('区分三笔金额。真实持仓按当时可见库存计，未成交卖出不能释放本金，反向新旧风险并计。仓龄前申请未获批准的部分没有对应新订单。MS103 只在下一次审批去掉该部分的模拟预留，保留已批准目标与实际库存的较严者。MS106 在本次联合审批中也去掉该项。原生合约不对实持作这项虚拟释放。')
    attr=table(A2,'attribution')
    tbl(['对照与候选','加密净增 U','V7 净增 U','第三仓净增 U','三仓合计 U','相对终值'],[[nm(sub(changes,key=i)[0]['ref'])+' → '+nm(i),*[two(attr,n,'+.1f',key=i,phase='original',condition='all')for n in ('crypto','semi','third','cash')],two(attr,'growth','+.3%',key=i,phase='original',condition='all')]for i in newkeys])
    say('上表是原执行段对各自直接比较起点的模拟现金差与终值差。现金按固定规模相加，终值反映复合路径。前 109 期不在上表内。')
    index=dates.index('2024-11-11')-CUT
    example=[]
    for i in ['102','103','104','108','109',*([k]if k!='109'else [])]:
        x=panel('main',i,'half');u=x['goal'][index-1];prev0=x['conservative'][index-1,4:]
        fp=checks.T/'intra-main-half.npz'if i=='102'else dest(i)/'minute-main-half.npz'
        z0=eng.load(fp)
        example.append([nm(i),*[format(t,'.3%')for t in (sum(abs(u[:4])),sum(abs(u[4:])),sum(abs(prev0)-abs(u[4:])),z0['pending_held'][index],z0['pending_pre'][index]-z0['pending_held'][index],z0['peak_pending'][index])]])
    tbl(['主成本 · 加密半量','11月8日加密目标','V7 目标','未发预留差','11月11日峰值同刻持仓压力','V7 旧义务增量','含余单峰值'],example)
    say('这是 2024 年已知事件。11 月 8 日这一笔原申请与核准后的额外结转差为零，只删除未发预留无法消除 11 月 11 日缺口。减少了下一时段起始风险的机制才对这段有效。五行视角下，土约束总承载，水只在可确认时回流，金决定新增次序，木火对应恢复与趋势增强。')
    native=table(Q,'timing')
    tbl(['原生合约 94 期','V7 减仓单数','完全成交笔数','按请求锚价成交比','未成交余量 U','完成时长中位数 / 分钟','90% 分位 / 分钟','减仓期数','与新增重合期数','新增先于退清期数'],[[nm(i),*[two(native,n,f,key=i,scope='any')for n,f in [('orders','.0f'),('complete','.0f'),('ratio','.2%'),('missing','.0f'),('median','.0f'),('q90','.0f'),('days','.0f'),('both','.0f'),('early','.0f')]]]for i in ['102','69J','85',k]])
    say('原生合约段重放并核对净值和已有账本字段，从模拟订单日记提取 V7 减仓，含回补空头。同一共同日提交的两核心新增中，第一笔成交时仍有旧减仓单未完成就计一次，相同成交时刻按新增先行。完成时长只取完全成交订单，从该单首个报价阶段起算。未成交余量是历次名义之和，不代表期末库存。该段不是实盘回执，无法倒推出 2024 年旧仓的实际释放时刻。MS109 与 MS102 在这段的减仓统计相同，新增先成交的 24／24 期全部涉及加密新增。')
    head('四　双核心竞争的收益从哪里来')
    tbl(['对 MS104 原执行段','对照竞争期数','竞争当天现金差 U','其余日期现金差 U','合计现金差 U','后段竞争期数','后段合计现金差 U'],[[nm(i),*[two(attr,n,f,key=i,phase=ph,condition=o)for n,f,ph,o in [('n','.0f','original','constrained'),('cash','+.1f','original','constrained'),('cash','+.1f','original','other'),('cash','+.1f','original','all'),('n','.0f','post','constrained'),('cash','+.1f','post','all')]]]for i in newkeys[4:8]])
    say('竞争期按同一 MS104 对照定义。扣除同向持仓和在途后，两个核心都要求新增且联合审批拒绝了部分申请。当天与其余日期按收益所在区间拆分，后者也包含库存和资本变化的后效。MS102 的原始竞争期数为 32／27，入篮后只有 7／7。')
    single=both(AA,'restore')
    tbl(['MS108 对 MS104','原终值差','换回后终值差','换回后 Calmar','MS104 Calmar'],[[name,*[two(single,q,f,phase='full',case=s)for q,f in [('prior','+.3%'),('relative','+.3%'),('cm','.4f'),('otherCM','.4f')]]]for s,name in [('main1','主档最佳段'),('stress1','压档最佳段'),('main3','主档前三段'),('stress3','压档前三段'),('crisis','2024 年 11 月')]])
    say('这是单项事后反证。保持压力缓冲相同，仅在选中区间把 MS108 同向存量优先换回 MS104 的同比例放行，循环重算后续实际模拟持仓、成交和费用。该复核不重新选择方案。')
    head('五　跨周期与跨年份稳定性')
    yrs=table(A2,'years')
    tbl(['相对 MS102 终值','2021 · 起算后','2022','2023','2024','2025','2026 · 截点前'],[[nm(i),*[two(yrs,'daily','+.3%',key=i,ref='102',year=str(q))for q in range(2021,2027)]]for i in ['104','108','109','111','112','113','114']])
    say('年度结果按收益结束日分配，首尾为不完整年。MS109 只有 2024 两成本都领先。分歧时撤回增强的 MS112 与 MS113 在两个阶段都少赚。MS114 全窗年化最高，压力成本下超过 20% 回撤天数从 22 增加到 33。')
    w=table(A2,'windows')
    def win(i,n,t):
        return '／'.join(next(x['wins']+'/'+x['count']for x in w if x['key']==i and x['ref']=='102'and x['phase']=='full'and x['cost']==c and x['window']==str(n)and x['tail']==str(t))for c in COST)
    ev=table(A2,'concentration')
    tbl(['对 MS102','126 首','126 尾','252 首','252 尾','正段','负段','有效正段','最大贡献','前三贡献'],[[nm(i),*[win(i,n,t)for n in (126,252)for t in (0,1)],*[two(ev,q,f,key=i,ref='102',group='original')for q,f in [('positive','.0f'),('negative','.0f'),('effective','.2f'),('top1','.2%'),('top3','.2%')]]]for i in ['69J','85','104','108','109','109b','111','114']])
    say('胜窗按非重叠共同收盘 Calmar，首尾指从头或末尾对齐。入篮后只有两个 126 期和一个 252 期窗口，不能证明跨窗稳定。贡献按冻结的 14 段对数相对收益计算，合并相邻危机段另存 concentration.csv。')
    head('六　极端行情与执行反证')
    union=table(A2,'union');minute=table(A2,'minute')
    def hazard(i,s,n='peak',f='.2%',power='1.3'):return two(union,n,f,key=i,stage=s,power=power)
    tbl(['策略','1.3 倍决策','提交','固定本金','结算权益','1.5 倍固定本金超限日'],[[nm(i),*[hazard(i,s)for s in ['decision','submission','fixed','equity']],hazard(i,'fixed','hits','.0f','1.5')]for i in ['102','69J','85',k]])
    say('在 1,300 期原执行段逐日合并常规、加密成交减半、第三仓半量、阻塞、迟一期、去布油。同一日期不重复累计。1.3 倍情景下加密 52% 不利冲击，半导体杠杆工具 58.5%，SPY 19.5%，第三仓下跌 45% 加 15% 维持保证金。达到 100% 代表指定冲击下出现模拟资金缺口。')
    def mm(i,s,n,col='peak',f='.3%'):return two(minute,col,f,key=i,case=s,stage=n)
    tbl(['1.3 倍','成交情景','持仓峰值','含在途及旧义务','含义务超限分钟','全部买入先行'],[[nm(i),lab,mm(i,s,'equity'),mm(i,s,'pending'),mm(i,s,'pending','pendingMinutes','.0f'),mm(i,s,'buy_first')]for s,lab in [('normal','常规'),('half','加密半量'),('half3','第三仓半量'),('stuck','阻塞')]for i in ['102','85',k]])
    say('每条分钟路径含 2,723,100 个时点。逐分钟按模拟成交更新加密持仓、费用与资金费，V7 采用核准名义及保守旧义务，第三仓按已承诺额，二者盈亏日末入账。全买先行用原成交金额与固定本金，将加密卖出推到区间末。模拟不能转换为实际强平概率，分钟未用于选择交易时点。')
    ex=table(A2,'execution');extraex=both(FF,'execution')
    tbl(['策略','情景','对 MS102 终值','对 MS69J 终值','对 MS85 终值','对 MS102 的 Calmar 差'],[[nm(i),lab,*[two(ex+extraex,'relative','+.3%',key=i,case=s,ref=b)for b in ['102','69J','85']],two(ex+extraex,'delta','+.4f',key=i,case=s,ref='102')]for i in [k,'108','114']for s,lab in [('normal','原执行'),('half','加密半量'),('half3','第三仓半量'),('exOil','去布油'),('single','延迟一期'),('stuck','阻塞'),('native','原生 94 期')]if i==k or s in ('single','stuck','native')])
    say('MS109 为预设筛选的深查对象。MS108 与 MS114 另按两档中较低索提诺最高和年化最高两个事后理由追加反证，二者未替代主排名。原生 94 期重新开账，不能拼到原执行段。')
    head('七　等敞口、贡献集中度与延迟')
    eq=both(G,'equal')+both(FF,'equal')
    tbl(['策略','对照与期间','名义差','达标标记','相对终值','新方案 Calmar','对照 Calmar'],[[nm(i),nm(b)+lab,*[two(eq,q,f,key=i,ref=b,phase=ph)for q,f in [('gap','.4%'),('matched','.0f'),('relative','+.3%'),('cm','.4f'),('otherCM','.4f')]]]for i in [k,'108','114']for b,ph,lab in [('102','full','全期'),('102','pre','前段'),('102','post','后段'),('69J','full','全期'),('85','full','全期')]if i==k or (b=='102'and ph=='full')])
    say('达标标记 1 代表平均总名义差不超过 0.10 个百分点。原值已达标时保留原账本，超出时只缩小较高一方并重演，最多四次。未达标不宣称配平。逐仓事后按名义配比缩放的结果只作归因。')
    restore=both(G,'restore')
    more=both(FF,'restore')
    withdraw=[]
    for i in [k,'108','114']:
        for n in ['1','3']:
            v=[x for x in restore if x['case']==x['cost']+n and x['phase']=='full'] if i==k else sub(more,key=i,case=n)
            withdraw.append([nm(i),n,*[two(v,q,f)for q,f in [('relative','+.3%'),('cm','.4f'),('otherCM','.4f')]]])
    tbl(['对 MS102','撤前几段','终值差','撤回后 Calmar','MS102 Calmar'],withdraw)
    say('按各自成本历史最有利的整段恢复 MS102 许可，按原先时点衔接，后续未平单及资金连续传递。MS109 另用对侧成本选段和两个已知缺口月份做反证。单独恢复 2024 年 11 月后相对终值 '+two(restore,'relative','+.3%',case='crisis',phase='full')+'。')
    pbo=table(A2,'pbo')
    tbl(['试验族','记录数','去重后','六块 PBO','八块 PBO'],[[label+' · '+title,v['total'],v['unique'],*[format(float(sub(pbo,scope=s,phase=ph,blocks=n)[0]['pbo']),'.2%')for n in ['6','8']]]for s,label in [('batch','本轮含母版及邻档'),('all','历史累计')]for ph,title in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]for v in sub(pbo,scope=s,phase=ph,blocks='8')])
    say('PBO 衡量策略族的选模偏差。各路径按两成本逐期收益共同去重，选模按双成本较低 Calmar。该检验无法完全复刻逐组继承与极端约束，须结合滚动与累计试验看。相同全窗路径的不同名字不会重复计票。自相关修正 DSR 为 '+two(table(A2,'dsr'),'adjusted','.3%',scope='all',phase='full',key=k)+'，用于衡量单条路径。')
    fw=both(G,'walk')
    tbl(['历史时序重放','对 MS102 终值','对 MS69J 终值','对 MS85 终值','所选 Calmar','MS102 Calmar'],[[label,*[two(fw,'relative','+.3%',ref=b,key='combined',method=method)for b in ['102','69J','85']],*[two(fw,q,'.4f',ref='102',key='combined',method=method)for q in ['calmar','otherCM']]]for method,label in [('expand','扩展'),('roll','滚动')]])
    say('先用 504 期历史，隔一期，以双成本较低 Calmar 从 MS102 与本轮 12 条路径中每 126 期重选一次。按当时可用信息切换规则并保留组合状态。历史选模结果不计为新前瞻。MS109 的共同压力线从 95% 扰动到 90% 与 97.5% 时，终值相对母版分别为 '+show(k+'a','102',f='+.3%')+' 和 '+show(k+'b','102',f='+.3%')+'。更宽松的边界不能直接作为新推荐。')
    boot=table(A2,'bootstrap')
    tbl(['配对区块重采样','优于 MS102 比例','相对终值 2.5% 分位','97.5% 分位'],[[text,*[two(boot,f,t,key=k,ref='102',phase=ph)for f,t in [('positive','.1%'),('low','+.3%'),('high','+.3%')]]]for ph,text in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]])
    say('按 126 期连续对数收益差循环抽样 2,000 次。各档均为已见历史的诊断。')
    head('八　单独复核预设邻档 MS109b')
    say('MS109b 是主协议预先列出的 97.5% 许可线。它保留统一缓冲算法，压力计算中也将全额名义除以 0.975。仅在共同日预算可用时放宽，原 V7 与加密的其他硬约束继续生效。因全窗指标突出，追加以下诊断。该邻档不参与原十二轮晋级，也不能把 95% 再次解释为未见样本。')
    tbl(['MS109b','净年化','日历回撤','较低 Calmar','较低索提诺','对 MS102 终值','对 MS69J 终值','对 MS85 终值'],[[lab,show('109b','cagr',ph),show('109b','dd',ph,'.3%'),low0('109b',ph=ph),low0('109b','sortino',ph),*[show('109b',b,ph,'+.3%')for b in ['102','69J','85']]] for ph,lab in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]])
    bx=both(W1,'execution');bxrisk=both(W1,'risk')
    def br(s,field):return two(bxrisk,'peak','.3%',case=s,stage=field)
    tbl(['场景','相对母版终值','相对母版 Calmar 差','决策峰值','提交峰值','含义务分钟峰值','全买先行'],[[lab,two(bx,'relative','+.3%',case=s,ref='102'),two(bx,'delta','+.4f',case=s,ref='102'),*[br(s,field) if (s!='native' and (field.startswith('day-')or s not in ('single','exOil')))else '未测'for field in ['day-decision','day-submission','pending','buy_first']]]for s,lab in [('normal','原执行'),('half','加密半量'),('half3','第三仓半量'),('stuck','阻塞'),('single','延迟一期'),('exOil','去布油'),('native','原生 94 期')]])
    be=both(W1,'equal');cut=both(W1,'restore')
    tbl(['等名义','达标标记','终值差','候选 Calmar','对照 Calmar'],[[nm(b),*[two(be,q,f,ref=b)for q,f in [('matched','.0f'),('relative','+.3%'),('cm','.4f'),('otherCM','.4f')]]]for b in ('102','69J','85')])
    tbl(['撤回到 MS102','相对终值','候选 Calmar','母版 Calmar'],[[lab,*[two(cut,q,f,case=case)for q,f in [('relative','+.3%'),('cm','.4f'),('otherCM','.4f')]]]for case,lab in [('main1','主档最佳段'),('stress1','压档最佳段'),('main3','主档前三段'),('stress3','压档前三段'),('crisis','2024年11月')]])
    say('MS109b 延迟一决策的相对终值仍为正。常规分钟权益压力在 2021-11-15 起算的区间越过 100%，加密半量时两档含义务各有两个区间超限，主成本在 2025-05-08 的提交压力同样越线。较高的收益以承担已确认的极端缺口为代价。')
    say('相对 MS102，MS109b 的 126 和 252 期首尾对齐胜窗均为 7/11 和 4/5。前三正段占比 '+two(ev,'top3','.2%',key='109b',ref='102',group='original')+'，超过 60% 上限。入篮后回撤两档均较深，且没有独立前瞻。邻档结果未作为新冠军重新启动调参。')
    head('九　晋升决策')
    tbl(['复核项','判据','结果'],[[v['item'],v['criteria'],v['result']]for v in checks0])
    say('MS109 的主要价值是压低双核心恢复与新建并行时的压力。和 MS102 相比，入篮后的回撤略浅，收益与 Calmar 未能保住。MS108、MS109 之间的排名差距很小，不足以证明增加一层基础目标资格值得长期保留。MS114 在收益和回撤上有相反取舍。维持原研究及正式指针，不自动晋升。')
    say('下一步优先取得三仓同步的实际委托、撤销、成交和抵押释放时间。先把旧仓、新增与未发出的意图区分清楚，按收盘前已知信息核对当期第一笔新增之前实际归还的风险，不再按 2024 年单次事件调整压力线。冻结后需有新行情和更多独立压力区间。')
    head('附　版本、证据和复现')
    tbl(['策略与版本','改动或用途'],[[t,labels.get(i,'正式或研究对照'if i in baselines else '边界扰动')]for i,t in allnames().items()])
    say('00-plan 为主协议。01 至 12 为独立实验和压力记录。13 至 16 是完整压力、重演、累计比较和门槛。17 原生计时、18 优先次序撤回、19 备选复核与 20 邻档复核均为事后证据。每项保留协议和校验摘要，代码与完整清单位于交付索引。')
    series={(i,c):data(c,i)['cal']for i in allnames()for c in COST}
    keys=list(series)
    calrows=['date,'+','.join(i+'-'+c for i,c in keys)]
    for index in range(len(next(iter(series.values())))):
        calrows.append(str(np.datetime64(dates[0])+np.timedelta64(index,'D'))+','+','.join(format(series[t][index],'.17g')for t in keys))
    write(CATY/'MTA.calendar.csv','\n'.join(calrows)+'\n')
    write(Y/'report.md','\n\n'.join(md)+'\n')
    write(CATY/'MTA.html',figure(sheet))
    writer.write_frozen(Y/'state.json',dict(goal='以MS102为母版复核旧义务、恢复竞争与周期稳定性',version='MS103-114@1.0.0',baseline=bench['102'],as_of=dates[-1],windows=spans,leaders=ll,registry=allnames(),config=asdict(saved(k)),selected=vnames[k],promoted=False,forward=0,
      findings=['预留不等于订单','已有同向基础仓优先配合统一缓冲可改善旧仓压力'],rejected=['提前释放未发意图可以解决全部缺口','周期分歧时撤回增强能守住收益','同向优先跨周期收益可靠'],open=['真实三仓清算释放时间与模拟上界差异','未见压力行情'],next='同一收盘目标下分开复核现金确认和新增义务',checks=checks0,seals=seals))
    writer.write_frozen(CATY/'MTA.binding.json',dict(seals=seals,calendar=digest(CATY/'MTA.calendar.csv'),failures={p.parent.name:digest(p)for p in Y.glob('*/failed_run.json')},html=digest(CATY/'MTA.html'),report=digest(Y/'report.md'),state=digest(Y/'state.json'),file=Path(__file__).name,code=digest(Path(__file__))))
    print('report',len(seals),len(md),digest(Y/'report.md'))
if __name__=='__main__':report()
