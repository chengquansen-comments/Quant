"""MS167–169. Standalone chart and evidence summary."""
from .z8_mtn_audit import *
from .z8_mtn_extra import side,detail
from tools.data_center.storage import atomic_write
from html import escape
def locked(p,body):
    b=body.encode('utf-8')
    if p.exists():assert p.read_bytes()==b
    else:atomic_write(p,b)
def dashboard(sheet):
    curves={}
    for c in costs:
        for k in trials:
            for u in ['raw','risk']:
                curves[k+c+u]=[np.log(pair_path(c,k,b,u)['nav']).round(7).tolist()for b in [True,False]]
    start="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>MS167–169 · 三仓等风险晋升复核</title><style>
    body{max-width:1080px;margin:auto;background:#f3f5f4;color:#19353d;font:16px/1.75 system-ui,sans-serif;padding:35px 4%}
    h1{font-size:clamp(27px,4vw,40px);letter-spacing:-.02em}h2{font-size:23px;margin:35px 0 8px}
    section{background:white;padding:14px 19px;border-radius:12px;border:1px solid #d6dfdf;overflow:auto;margin:16px 0}
    select{font:inherit;background:white;border:1px solid #9cb1b9;border-radius:7px;margin:4px;padding:5px 10px}
    th,td{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;border-bottom:1px solid #e0e5e3;padding:8px 10px}
    th{color:#637681} td:first-child,th:first-child{position:sticky;left:0;background:white;text-align:left;color:#126054}
    table{font-size:14px;width:100%;border-collapse:collapse}b,small{color:#116156}svg{min-width:660px;width:100%}.warn{color:#a3402b}
    </style><small>Z8　三仓研究　／　MS167–169　／　只读历史复核</small><h1>杠杆上限提高后，Calmar 改善了吗？</h1>
    <section><b>MS157T 与候选对照</b><select id="variant"><option>168C</option><option>167A</option><option>167B</option><option>167K</option><option>168R</option><option>169S</option><option>169L</option></select>
    <select id="basis"><option value="risk">等风险</option><option value="raw">原方案</option></select>
    <select id="scope"><option value="full">全窗</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option><option value="design">前922期</option><option value="late">后487期</option><option value="may">2026年5月</option></select>
    <select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select>
    <select id="mode"><option value="rel">相对终值差</option><option value="dd">收盘回撤</option></select>
    <div id="readout"></div><div id="graph"></div><small>区段重置高水位，图中为纽约共同收盘。表格日历回撤还包含周末。等风险时按各自训练期配平，与候选对应的正式对照倍率可能不同。</small></section>"""
    js="""const $=x=>document.getElementById(x);
    function render(){
      const [l,h]=spans[$('scope').value],c=$('cost').value,dd=$('mode').value=='dd',k=$('variant').value;
      let [base,trial]=series[k+c+$('basis').value],list=[];
      for(const u of dd?[base,trial]:[trial]){
        let peak=u[l];let v=u.slice(l,h+1).map((x,j)=>{peak=Math.max(x,peak);return Math.expm1(dd?x-peak:x-u[l]-base[l+j]+base[l])*100});
        list.push({v:v,col:u===base?'#176d79':'#ae4527',key:u===base?'正式 MS157T':'MS'+k});
      }
      $('readout').innerHTML=list.map(q=>'<b style="color:'+q.col+'">'+q.key+' '+(dd?Math.min(...q.v):q.v.at(-1)).toFixed(3)+'%</b>').join('　');
      const z=list.flatMap(q=>q.v),lo=Math.min(-.1,...z),hi=Math.max(.1,...z),X=i=>72+840*i/(h-l),Y=v=>15+215*(hi-v)/(hi-lo);
      let s='<svg viewBox="0 0 980 267" role="img" aria-label="历史风险校准回放">';
      for(let n=0;n<5;n++){let y=lo+(hi-lo)*n/4,j=Math.round((h-l)*n/4);s+='<path d="M72 '+Y(y)+' H912" stroke="#e4e9e7"/><text x="1" y="'+(Y(y)+4)+'" font-size="13">'+y.toFixed(2)+'%</text><text x="'+X(j)+'" y="254" font-size="13" text-anchor="middle">'+dates[l+j]+'</text>'}
      s+='<path d="M72 '+Y(0)+' H912" stroke="#74888d" stroke-dasharray="4 3"/>';
      for(const q of list)s+='<polyline fill="none" stroke="'+q.col+'" stroke-width="1.7" points="'+q.v.map((v,i)=>X(i).toFixed(1)+','+Y(v).toFixed(2)).join(' ')+'"/>';
      $('graph').innerHTML=s+'</svg>'
    }for(const k of ['cost','scope','mode','variant','basis'])$(k).onchange=render;render();"""
    return start+''.join(sheet)+'<script>const series='+json.dumps(curves)+',spans='+json.dumps(dict(segments,may=[dates.index('2026-04-30'),dates.index('2026-06-01')]))+',dates='+json.dumps(dates)+';'+js+'</script></html>'

def report():
    folders=[*parentsN,side,detail,auditN]
    assert all(check(p)for p in folders)
    md=['# MS167–169 · 提高双核心杠杆上限'];sheet=[]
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
    k=subject()
    ev=lambda name:table(evidence,name)
    get=lambda name:table(auditN,name)
    mt=ev('metrics');memo=ev('money')
    label=lambda j:display.get(j,'MS'+j)
    def summary(j,ph='full',mode='raw'):
        q=pick(mt,key=j,series=mode,phase=ph)
        return [label(j),*vals(q,[('cagr','.2%'),('dd','.3%'),('n20','.0f'),('d20','.0f')]),low(q),*vals(q,[('sortino','.3f'),('relative','+.2%')])]
    cols=['净年化','日历最大回撤','20% 次数','20% 天数','低 Calmar','索提诺','相对终值']
    assert k=='167A'
    usage=ev('usage')
    full=pick(usage,phase='full')
    qfit=[q for path in rounds for q in both(path,'fit')]
    say('结论　保留正式 MS157T。训练期按协议选中 MS167A。把双核心增强上限提到 25% 后，原倍率的低 Calmar 提高，但配平后主成本 Calmar 和两档收益落后，原方案还增加资金缺口。第二轮 MS168C 只在两票同向时放宽，双成本配平均有改善。它是查看全窗后保留的观察项，未替换训练期代表。')
    say('2021-05-03 至 2026-12-10，1,409 个共同收益期。前 109 期共用日级代理，2021-10-06 起独立执行模拟 1,300 期。以 75,000 U 固定规模核算成交，日净收益按指数复合。年化不代表等容量实盘可实现。所有历史均已见，独立前瞻按要求不作门槛。主／压力成本依次是 10／30 基点及原借贷、资金费与调拨。按纽约日线及 UTC 20 点原时钟决策，下一窗口执行。分钟仅模拟成交和压力。')
    head('一　杠杆从哪里来')
    say('本轮提高的是原本允许增强时的双核心额度，初始可用预算按核心分配。正式版基础倍率 1.075，单一核心得到全部增强时，倍数上界由 1.075 × 1.15 提至 1.075 × 1.25 或 1.075 × 1.35。该倍数作用于原有申请。双核最终名义还取决于子仓目标、归还资金、风控及成交。没有修改交易所杠杆或保证金参数。')
    say('半导体原 1.2／1.4 分步、三本 30／30／40 及开盘上限不变。加密和第三仓沿用原规则，旧仓未退出不让出本金。原日级调节速度保持，每核心新增倍率至多 5 个百分点，双核新增增强名义每日合计不超过权益 5%，常规回落最多 10 点，强制保护优先。增强压力、半导体保护、联合审批依次保留 85%、95% 和 97.5% 再扣最多 2.5 点。')
    tbl(['阶段','版本','基础倍率','增强上限','分配规则'],[
        ['正式','MS157T','1.075','15%','63 与 252 期投票，分歧按申请名义'],
        ['提升一','MS167A','1.075','25%','沿用正式分配'],
        ['提升一','MS167B','1.075','35%','沿用正式分配'],
        ['放大对照','MS167K','1.150','15%','只放大基础请求，不参与优选'],
        ['提升二','MS168C','1.075','25%','两票同向才提高，分歧沿用 15%'],
        ['提升二','MS168R','1.075','25%','额外 10 点乘以 1 减双核总申请名义占比，负值取零'],
        ['精简','MS169S','1.075','25%','两票不同向时不申请增强，删除需求分配'],
        ['精简','MS169L','1.075','25%','只保留 252 期票，平票均分']])
    say('增强上限适用于新申请。额度从上一期实批逐步过渡，双核心各自可能仍有未退增强，历史申请不能充当实际批准。正式主成本执行段，加密有 98 期、半导体有 112 期达到原上限。')
    tbl(['执行 1,300 期','超过旧单仓上限期数','加密期数','半导体期数','双核平均名义','双核峰值名义','核准目标峰值','触发联合拒绝期数'],[[label(j),*vals(full,[('count','.0f'),('cOver','.0f'),('sOver','.0f'),('meanHeld','.2%'),('maxHeld','.2%'),('maxTarget','.2%'),('clipped','.0f')],key=j)]for j in [B,*trials]])
    say('账面名义按双核七个工具分别取绝对值再求和，不含第三仓。表内倍数与名义不等同于穿透杠杆工具后的方向风险。')
    head('二　按 Calmar 选出训练代表')
    tr=table(rounds[-1],'summary')
    tbl(['训练前 922 期','原低 Calmar','等风险低 Calmar','原缺口日','等风险缺口日','等风险年化','等风险回撤'],[[label(j),low(tr,key=j,series='raw'),low(tr,key=j,series='risk'),dual(tr,'hits','.0f',key=j,series='raw'),*vals(tr,[('hits','.0f'),('cagr','.2%'),('dd','.2%')],key=j,series='risk')]for j in trials])
    say('只用截至 2024-12-31 的 922 期筛选。优先排除有资金缺口和风险配平失败的路径，再比较双成本较低 Calmar，先配平后原方案，索提诺用于同分。两轮分别保留 '+label(elected()[0])+'、'+label(elected()[1])+'。精简轮未在相同安全条件下同时保留 99.5% Calmar、年化降幅不超过 0.5 点和回撤加深不超过 0.1 点。代表仍为 '+label(k)+'。')
    tbl(['各原方案全窗',*cols],[summary(j)for j in [*ctrl,*trials]])
    tbl(['各原方案全窗','净值倍数','10% 次数','15% 次数','最长回撤天数','最差日','尾部 5% 均损','上涨捕获','夏普','年换手','平均名义','第三仓预留'],[[label(j),*vals(mt,[('multiple',',.1f'),('n10','.0f'),('n15','.0f'),('longest','.0f'),('worst','.2%'),('tailLoss','.2%'),('upcapture','.2%'),('sharpe','.3f'),('turn','.2f'),('gross','.2%'),('reserve','.2%')],key=j,phase='full',series='raw')] for j in [B,*trials]])
    head('三　等风险对照与成分分段')
    tbl(['比较对象','候选倍率','正式倍率','训练误差','配平年化','配平回撤','主／压 Calmar','低 Calmar','正式低 Calmar','终值差'],[[label(j),*vals(qfit,[('scale','.6f'),('base','.6f'),('gap','.3%')],key=j),*vals(mt,[('cagr','.2%'),('dd','.3%'),('calmar','.3f')],key=j,series='risk',phase='full'),low(mt,key=j,series='risk',phase='full'),format(min(num(q,'refCM')for q in pick(mt,key=j,series='risk',phase='full')),'.4f'),dual(mt,'relative','+.3%',key=j,series='risk',phase='full')]for j in trials])
    say('较高的日净收益波动一侧从本身基础倍率下调，训练误差容限 0.5%。倍率由每档交易成本独立校准，重新执行完整组合。它们只供比较，不能把同一策略在两档下的倍率直接拼成交易规则。每行对照均为同组配平后的正式版。风险匹配不消除后续波动漂移。')
    for ph,name in [('pre','无 HYPE · 1,091 期'),('post','有 HYPE · 318 期')]:
        tbl([name+'，原方案',*cols],[summary(j,ph)for j in [B,*trials]])
    riskRows=pick(mt,series='risk')
    tbl(['分段','方案','年化','正式年化','回撤','正式回撤','低 Calmar','正式低 Calmar','相对终值'],[[title,label(j),*vals(riskRows,[('cagr','.2%'),('refCAGR','.2%'),('dd','.3%'),('refDD','.3%')],phase=ph,key=j),low(riskRows,phase=ph,key=j),format(min(num(r,'refCM')for r in pick(riskRows,key=j,phase=ph)),'.4f'),dual(riskRows,'relative','+.3%',key=j,phase=ph)]for ph,title in [('pre','无 HYPE'),('post','有 HYPE'),('late','后 487 期'),('actual','执行段')]for j in [k,'168C','169L']])
    say('2025-09-05 为成分变化分界。区段只重置净值统计及高水位，策略与在途连续，两个市场阶段的差异不可直接归因给 HYPE。日历回撤含周末，Calmar 用共同收盘。')
    tbl(['原方案对正式版','加密差 U','半导体差 U','第三仓差 U','合计差 U','等名义终值差','匹配残差'],[[label(j),*vals(memo,[('coin','+,.0f'),('semiDelta','+,.0f'),('thirdDelta','+,.0f'),('total','+,.0f'),('relative','+.2%'),('residual','.1e')],series='raw',key=j,phase='full')]for j in trials])
    say('分仓现金按固定执行规模累加。等名义仅对正式版各仓净贡献按平均名义比例作静态归因，无模拟新增成交，不作否决项。')
    tbl(['执行段','总成交率','减仓成交率','费用 U','其中调拨 U','资金费记账 U'],[[label(j),*vals(full,[('fill','.2%'),('reduce','.2%'),('fees',',.0f'),('transfer',',.0f'),('funding',',.0f')],key=j)]for j in [B,*trials]])
    head('四　极端压力与执行')
    norm=table(detail,'normal')
    tbl(['常规原方案','1.3 倍峰值','峰值日期，主／压','超限日','1.5 倍超限日'],[[label(j),dual(norm,'peak','.4%',key=j,series='raw'),'／'.join(only(norm,cost=c,key=j,series='raw')['day']for c in costs),*vals(norm,[('hits','.0f'),('heavy','.0f')],key=j,series='raw')]for j in [B,*trials]])
    say('正式策略中的硬约束全部保留。杠杆、库存、未成交、资金费和第三仓旧义务可在不同日重合。正式版自身亦有极端缺口。常规原方案 MS167A 在 2025-05-08 主成本触线，MS167B 在 2023-10-31 两档触线。单一回撤统计会漏掉这些压力日。')
    scnames=['常规','组合延迟一期','加密减量','第三仓减量','换仓阻塞','去油']
    for src,tag,name in [(pressureN,k,'训练代表 MS167A'),(side,'168C','补充诊断 MS168C')]:
        for typ,desc in [('raw','原方案'),('risk','配平')]:
            sc=pick(both(src,'scenes'),series=typ,key=tag,phase='full')
            tbl([name+' · '+desc,'年化','回撤','正式回撤','对正式终值','低 Calmar','主压 Calmar 差','1.3 倍峰值','超限日'],[[title,*vals(sc,[('cagr','.2%'),('dd','.3%'),('refdd','.3%'),('relative','+.2%')],case=q),low(sc,case=q),*vals(sc,[('excessCM','+.3f'),('pressure','.4%'),('hits','.0f')],case=q)]for q,title in zip(priority,scnames)])
    un=table(detail,'union')
    tbl(['方案','1.3 倍峰值','1.3 倍超限日','对照超限日','1.5 倍超限日','对照超限日'],[[label(j)+tag,*vals(un,[('peak','.4%'),('hits','.0f'),('ref','.0f')],power='1.3',key=j,series=v),*vals(un,[('hits','.0f'),('ref','.0f')],power='1.5',key=j,series=v)] for j in [k,'168C']for v,tag in [('raw',' 原'),('risk',' 配平')]])
    say('压力统计仅覆盖 1,300 期原执行段，六情景跨日期去重。1.3 倍含加密 52%、行业工具 58.5%、SPY 19.5% 不利冲击及第三仓 45% 跌幅和 15% 维持保证金，覆盖审批、持仓、在途、先买和同分钟先买模拟上界。1.5 倍仅比较固定本金。达到 100% 表示模拟资金缺口，不能解释为实际强平概率。成交和压力资料是模拟结果。')
    say('第一轮要求正式版在两成本下重建净值、目标、持仓、在途审批和分钟压力并逐字段核对。六情景另查真实模拟义务、资金、分腿和费用，对持有资格用空仓、残仓、原库存、反向库存替换测试。')
    head('五　抗过拟合与反证')
    val=both(checksN,'test')
    who={'169N1':'上限 22.5%','169N2':'上限 27.5%','169May':'两日回原版','expand':'扩展重选','roll':'滚动重选','main1':'撤主最佳','main3':'撤主前三','stress1':'撤压最佳','stress3':'撤压前三'}
    for ph,name in [('full','全窗'),('post','有 HYPE')]:
        lines=[]
        for tag,title in who.items():
            use='walk' if tag in ('expand','roll')and ph=='full'else ph
            data=pick(val,phase=use,case=tag)
            if data:lines.append([title,*vals(data,[('steps','.0f'),('cagr','.2%'),('dd','.3%'),('baseDD','.3%'),('relative','+.3%'),('excessCM','+.3f')])])
        tbl([name+'，原倍率','全窗切换配置期','年化','回撤','对照回撤','终值差','Calmar 差'],lines)
    say('两日指 2026 年 5 月 12 日和 15 日。两日只把新增杠杆规则切回原版，保留正式半导体分步。撤段保留后续组合状态和所有行情，不直接删除收益。扩展与滚动从 504 期训练开始，隔 21 期，每 126 期重选，首表对比后 884 期。六路径中后两轮依赖原训练期选择，时序结果属于条件诊断。')
    tbl(['时间重选','训练截止','执行始','执行止','选择'],[[v['method'],v['lock'],v['first'],v['last'],label(v['choice'])]for v in table(checksN,'walk')])

    v0=pick(both(side,'test'),phase='full')
    tbl(['MS168C 补充撤回','原年化','最大回撤','终值差','Calmar 差'],[[who[q],*vals(v0,[('cagr','.2%'),('dd','.3%'),('relative','+.3%'),('excessCM','+.3f')],case=q)]for q in sorted({v['case'] for v in v0})])
    say('MS168C 补充检验在查看本轮完整历史后决定。使用既有上限和分配规则，只补压力与原倍率关键段，不重复计入选模支持。未单独完成邻域验收，不能把 MS167A 的验证结论转给 MS168C。')
    for key0 in [k,'168C']:
        con=pick(ev('concentration'),key=key0)
        tbl([label(key0)+' 分组','正段','负段','有效正段','最大占比','前三占比','负对数增量和'],[[q+' '+name,*vals(con,[('positive','.0f'),('negative','.0f'),('effective','.2f'),('top1','.2%'),('top3','.2%'),('negative_sum','+.4f')],series=v,basis=b)]for v,q in [('raw','原'),('risk','配平')]for b,name in [('events','14 段'),('fixed','63 期'),('year','年度')]])
        win=pick(ev('windows'),key=key0);anchors=pick(ev('anchors'),key=key0)
        def winratio(v,ph,w,tail):
            return '／'.join(q['wins']+'胜'+q['count']+'窗'for q in pick(win,series=v,phase=ph,width=str(w),tail=str(tail)))
        def passratio(v,ph,w):
            rs=pick(anchors,series=v,phase=ph,width=str(w))
            return format(num(rs[0],'rate'),'.2%')if rs else '不足'
        tbl([label(key0)+' 区段','长度','首对齐','尾对齐','双档达标起点占比'],[[lab+title,w,winratio(v,ph,w,0),winratio(v,ph,w,1),passratio(v,ph,w)]for v,lab in [('raw','原'),('risk','配平')]for ph,title in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]for w in [126,252]])
    say('每种对齐至少四个不重叠窗，要求两档 Calmar 胜率均至少 60%。318 期的有 HYPE 段不足以单独证明跨周期稳定性。不同起点互相重叠。')
    pbo=get('pbo')
    tbl(['试验家族','分段','累计','去重','六块 PBO','八块 PBO'],[[fam,title,r['total'],r['unique'],format(num(only(pbo,scope=f,phase=ph,blocks='6'),'pbo'),'.2%'),format(num(r,'pbo'),'.2%')]for fam,f in [('本轮','local'),('累计','union')]for ph,title in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE'),('late','后 487 期')]for r in pick(pbo,scope=f,phase=ph,blocks='8')])
    say('正式及六条新路径、一条放大对照、两条邻档组成局部家族。历史 666 条加 9 条，双档净收益联合去重。以各原方案低 Calmar 计算 PBO。未逐折重建全部训练配平和条件式选择，PBO 仅为历史诊断。累计族自相关修正 DSR 为 '+dual(get('dsr'),'adjusted','.4%',key=k,scope='union',phase='full')+'，衡量单条策略绝对表现，不能证明相对优势。')
    boot=pick(ev('sampling'),series='risk',key=k)
    tbl(['MS167A 配对抽样','块长','终值差 2.5% 分位','中位','97.5% 分位','双正比例'],[[name,w,*vals(boot,[('low','+.2%'),('mid','+.2%'),('high','+.2%')],phase=ph,width=str(w)),format(num(only(boot,cost='main',phase=ph,width=str(w)),'joint'),'.2%')]for ph,name in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]for w in [63,126]])
    say('同步循环抽取两成本相对对数收益 5,000 次，不重跑策略选模。原14段撤回、年度、全起点对齐和分仓费用详见附件。')
    gates=get('gates')
    tbl(['验收项','结果','要求'],[[q['item'],q['status'],q['rule']]for q in gates])

    head('六　研究决定')
    say('保留正式 MS157T。直接提升基础倍率的主要收益来自更大风险。25% 的训练代表原方案带来更高的较低档 Calmar，配平后主成本落后。MS168C 是后续独立复核对象，配平后的主、压两档 Calmar 都有提高，但 126 期窗口只赢 3／11，正贡献依然集中。简化为单一长票或分歧直接空置都没有达到保全要求。禁止自动晋升、实例变更或下单。')
    versions=refs4|idsN|{'169C-'+j:v for j,v in read(side/'protocol.json')['parameters']['detail']['ids'].items()}
    tbl(['方案','版本'],[[j,v]for j,v in versions.items()])
    locked(home/'report.md','\n\n'.join(md)+'\n')
    locked(cat/'MS169.html',dashboard(sheet))
    seals={d.name:z.verify(d)for d in folders}
    z.write_frozen(home/'state.json',dict(version='MS167-169@0.1.0',goal='提高双核心杠杆上限',baseline=appointed.ID,registry=versions,selected=k,rounds=elected(),evaluation=read(auditN/'results.json')['results'],asof=dates[-1],gates=gates,history='已见',orders=False,promoted=False,seals=seals,findings=['基础放大未改善较低Calmar','25%原方案存在压力缺口','双票同向可观察','简化后未达标'],next='保持正式基础额度，独立复核同向增强的跨期稳定性和极端余量'))
    z.write_frozen(cat/'MS169.binding.json',dict(seals=seals,failures={p.parent.name:digest(p)for p in home.glob('*/failed_run.json')},report=digest(home/'report.md'),state=digest(home/'state.json'),html=digest(cat/'MS169.html'),code=digest(Path(__file__)),file=Path(__file__).name))
    print('report',digest(home/'report.md'))
if __name__=='__main__':report()

