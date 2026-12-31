"""MS173–176 evidence. One offline HTML file and a portable Markdown review."""
from .z8_mtp_audit import *
from html import escape
from tools.data_center.storage import atomic_write
from collections import Counter
titles=dict(point='单点',platform='参数平台',ensemble='九组集成',worst='最差阶段优先',nested='嵌套主线',mother='MS168C')
def name(k):return 'MS'+k
def locked(p,b):
    v=b.encode()
    if p.exists():assert p.read_bytes()==v
    else:atomic_write(p,v)
def dashboard(sheet):
    curves={};heat={};labels={};nav=both(walk,'nav')
    methods=[*models,'mother']
    mt=table(evidence,'metrics')
    for typ in ['raw','risk']:
        for c in costs:
            for scheme in ['expand','roll']:
                for m in methods:
                    q=pick(nav,scheme=scheme,method=m,cost=c,series=typ)
                    assert len(q)==633
                    line=lambda key:[round(math.log(float(t[key])),7) for t in q]
                    curves[m+c+typ+scheme]=line('nav')
                    if m=='mother':curves['official'+c+typ+scheme]=line('ref')
            for ph in ['full','design','late','pre','post']:
                heat[ph+c+typ]=[[num(only(mt,key=gen.label(i,j),cost=c,ref=B,series=typ,phase=ph),'excessCM')for j in range(3)]for i in range(3)]
    start="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>MS173–176 · 双周期与嵌套检验</title><style>
    body{max-width:1080px;margin:auto;background:#f3f5f4;color:#19353d;font:16px/1.75 system-ui,sans-serif;padding:35px 4%}
    h1{font-size:clamp(27px,4vw,40px);letter-spacing:-.02em}h2{font-size:23px;margin:35px 0 8px}
    section{background:white;padding:14px 19px;border-radius:12px;border:1px solid #d6dfdf;overflow:auto;margin:16px 0}
    select{font:inherit;background:white;border:1px solid #9cb1b9;border-radius:7px;margin:4px;padding:5px 10px}
    th,td{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;border-bottom:1px solid #e0e5e3;padding:8px 10px}
    th{color:#637681} td:first-child,th:first-child{position:sticky;left:0;background:white;text-align:left;color:#126054}
    table{font-size:14px;width:100%;border-collapse:collapse}b,small{color:#116156}svg{min-width:660px;width:100%}.warn{color:#a3402b}

    .row{display:grid;grid-template-columns:3fr 2fr;gap:12px}.box{font-size:14px;line-height:2}.box table{margin:8px 0}.box td{text-align:center}.box b{color:#23494b}
    @media(max-width:960px){.row{grid-template-columns:100%}section{min-width:0}}
    </style><small>Z8　/　三仓　/　MS173–176　/　历史验证</small>
    <h1>跨周期的优势，能延续到下一折吗？</h1>
    <select id="basis"><option value="risk">等风险</option><option value="raw">原倍率</option></select>
    <select id="cost"><option value="stress">压力成本</option><option value="main">主成本</option></select>
    <div class="row"><section><b>外层连续验证 · 632 期</b><br>
    <select id="variant"><option value="nested">嵌套主线</option><option value="point">单点</option><option value="platform">参数平台</option><option value="ensemble">九组集成</option><option value="worst">最差阶段优先</option></select>
    <select id="scheme"><option value="roll">滚动</option><option value="expand">扩展</option></select>
    <select id="ref"><option value="official">对正式 MS157T</option><option value="mother">对母版 MS168C</option></select>
    <select id="mode"><option value="rel">相对终值</option><option value="dd">共同收盘回撤</option></select>
    <div id="readout"></div><div id="graph"></div>
    <small>外层各折重新选型且实际承接上一折。虚线为换折日。表格另列含周末的日历回撤。</small></section>
    <section class="box"><b>固定周期网格 · 相对正式 Calmar 差</b>
    <select id="scope"><option value="design">开发 922 期</option><option value="late">后 487 期</option><option value="full">全窗</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select>
    <div id="heat"></div><small>绿为改善，橙为落后。行是短周期，列是长周期。黑框为原 MS168C。网格为初次开发锁定后的单独回放。</small></section></div>"""
    js="""const $=x=>document.getElementById(x);
    function render(){
      const l=0,h=632,c=$('cost').value,dd=$('mode').value=='dd',k=$('variant').value,b=$('ref').value;
      const suffix=c+$('basis').value,sel=suffix+$('scheme').value;
      let base=vectors[b+sel],trial=vectors[k+sel],list=[];
      let z0=maps[$('scope').value+suffix],top=Math.max(0.00001,...z0.flat().map(Math.abs));
      $('heat').innerHTML='<table><tr><th>短 / 长</th><th>168</th><th>210</th><th>252</th></tr>'+z0.map((row,i)=>'<tr><td>'+[42,63,84][i]+'</td>'+row.map((a,j)=>'<td style="background:rgba('+(a>0?'44,158,132':'219,123,75')+','+(0.08+Math.abs(a)*.42/top)+');'+(i==1&&j==2?'outline:2px solid #233f45;':'')+'">'+(a>0?'+':'')+a.toFixed(3)+'</td>').join('')+'</tr>').join('')+'</table>';
      for(const u of dd?[base,trial]:[trial]){
        let peak=u[l];let v=u.slice(l,h+1).map((x,j)=>{peak=Math.max(x,peak);return Math.expm1(dd?x-peak:x-u[l]-base[l+j]+base[l])*100});
        list.push({v:v,col:u===base?'#176d79':'#ae4527',key:u===base?(b=='official'?'MS157T':'MS168C'):labels[k]});
      }
      $('readout').innerHTML=list.map(q=>'<b style="color:'+q.col+'">'+q.key+' '+(dd?Math.min(...q.v):q.v.at(-1)).toFixed(3)+'%</b>').join('　');
      const z=list.flatMap(q=>q.v),lo=Math.min(-.1,...z),hi=Math.max(.1,...z),X=i=>72+840*i/(h-l),Y=v=>15+215*(hi-v)/(hi-lo);
      let s='<svg style="min-width:475px" viewBox="0 0 980 267" role="img" aria-label="历史风险校准回放">';
      for(let n=0;n<5;n++){let y=lo+(hi-lo)*n/4,j=Math.round((h-l)*n/4);s+='<path d="M72 '+Y(y)+' H912" stroke="#e4e9e7"/><text x="1" y="'+(Y(y)+4)+'" font-size="13">'+y.toFixed(2)+'%</text><text x="'+X(j)+'" y="254" font-size="13" text-anchor="middle">'+dates[l+j]+'</text>'}
      s+='<path d="M72 '+Y(0)+' H912" stroke="#74888d" stroke-dasharray="4 3"/>';
      for(let i of [126,252,378,504])s+='<path d="M'+X(i)+' 15 v215" stroke="#96a8ac" stroke-dasharray="4 3"/>';
      for(const q of list)s+='<polyline fill="none" stroke="'+q.col+'" stroke-width="1.7" points="'+q.v.map((v,i)=>X(i).toFixed(1)+','+Y(v).toFixed(2)).join(' ')+'"/>';
      $('graph').innerHTML=s+'</svg>'
    }for(const k of ['cost','scope','mode','variant','basis','ref','scheme'])$(k).onchange=render;render();"""
    return start+''.join(sheet)+'<script>const vectors='+json.dumps(curves,separators=(',',':'))+',maps='+json.dumps(heat)+',labels='+json.dumps(titles,ensure_ascii=False)+',dates='+json.dumps(dates[777:])+';'+js+'</script></html>'
def report():
    folders=[*parentsP,audit]
    assert all(check(f)for f in folders)
    md=['# MS173–176 · 参数平台、多周期集成与最差阶段优化'];sheet=[]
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
    k=subject();chosen=elected()
    ev=lambda n:table(evidence,n)
    mt=ev('metrics');use=ev('usage');opts=table(lock,'choices');schedule=table(lock,'schedule')
    main=pick(mt,ref=B)
    oos=both(walk,'metrics');folds=both(walk,'folds')
    gate=table(audit,'gates')
    def bothlow(data,field,**kw):return format(min(num(row,field)for row in pick(data,**kw)),'.4f')
    say('本轮把选型放在当时可见的训练集里。初次开发锁定的主线为 '+name(k)+'。每次重新训练时允许切换，最终承接上一折仓位。两种结果分别报告。验收结论为'+read(audit/'results.json')['results']['verdict']+'。正式登记、检阅和交易不变。')
    say('同窗 2021-05-03 至 2026-12-10，共 1,409 个收益期，前 109 期为共用代理。随后 1,300 期保留统一审批、资金回收、半导体与币种资格、模拟成交与未平义务。固定 75,000 U 执行，逐期净收益复合，年化不能外推实盘可复投容量。主／压力成本 10／30 基点及原借贷、资金费和调拨。沿用纽约和加密日切，日线决策、下一窗口执行，分钟用于模拟成交和压力核对。历史全部已见，独立前瞻不参与晋升。')
    head('一　先看外层验证')
    say('首个 756 期训练窗后隔 21 期，从 '+dates[777]+' 收盘起，连续验证 632 期。前四折各 126 期，末折 128 期。扩展窗保留全部旧数据，滚动窗只取最近 756 期。首个外层决策前所有路径均按正式 MS157T 承接，含母版切入对照。每折把训练选择的票和风险倍率投入完整连续账本，跨折不重置仓位或在途，不拼接各个独立候选的事后净值。')
    osets=[('nested','嵌套主线'),('point','单点'),('platform','参数平台'),('ensemble','九组集成'),('worst','最差阶段优先'),('mother','MS168C')]
    for scheme,caption in [('roll','滚动'),('expand','扩展')]:
        d=pick(oos,phase='walk',scheme=scheme,series='risk')
        def row(m,title):
            v=pick(d,method=m)
            return [title,*vals(v,[('cagr','.2%'),('dd','.3%'),('calmar','.3f')]),low(v),*vals(v,[('relative','+.2%'),('vsParent','+.2%'),('matched','.0f'),('hits','.0f')])]
        b0=pick(d,method='nested')
        tbl([caption+'外层配平','净年化','日历回撤','Calmar','较低值','对正式终值','对母版终值','配平合格折','缺口日'],[['正式 MS157T',*vals(b0,[('refCAGR','.2%'),('refDD','.3%'),('refCM','.3f')]),bothlow(b0,'refCM'),'基准','—','—','—']]+[row(m,title)for m,title in osets])
        h=pick(folds,method='nested',series='risk',scheme=scheme)
        tbl([caption+'折','锁定日','执行日','期数','选中方案','主压倍率','主线 Calmar','正式 Calmar','母版 Calmar'],[[int(q['fold'])+1,q['lock'],q['start'],q['n'],name(q['key']),dual(h,'scale','.3f',fold=q['fold']),*vals(h,[('candidate','.3f'),('base','.3f'),('mother','.3f')],fold=q['fold'])]for q in pick(schedule,scheme=scheme,cost='main',method='nested')])
    tbl(['等风险外层','区段','主线较低值','正式较低值','母版较低值','终值对正式','对母版','主线实际波动','正式实际波动'],[[title,p,low(a0),bothlow(a0,'refCM'),bothlow(a0,'parentCM'),*vals(a0,[('relative','+.3%'),('vsParent','+.3%'),('vol','.2%'),('baseVol','.2%')])]for mode,title in [('roll','滚动'),('expand','扩展')]for ph,p in [('pre','无 HYPE · 314 期'),('post','有 HYPE · 318 期'),('walk','全部 632 期')]for a0 in [pick(oos,scheme=mode,method='nested',phase=ph,series='risk')]])
    stage=[]
    for scheme,caption in [('roll','滚动'),('expand','扩展')]:
        for m,title in osets:
            v=pick(folds,method=m,series='risk',scheme=scheme)
            def changes(ref):return [min(num(r,'candidate')for r in pick(v,fold=str(i)))-min(num(r,ref)for r in pick(v,fold=str(i)))for i in range(5)]
            a0=changes('base');b0=changes('mother')
            stage.append([caption,title,sum(q>1.e-10 for q in a0),sum(q>1.e-10 for q in b0),format(min(a0),'+.4f'),format(min(b0),'+.4f'),format(np.mean(a0),'+.4f')])
    tbl(['外层','选法','胜正式折数','胜母版折数','最差折对正式','最差折对母版','平均对正式'],stage)
    say('每折先取两档较低 Calmar，再减去相应基准的较低值。均值不等于连续净值的 Calmar。扩展与滚动共用同五段行情，不能合并为十个独立事件。若两种方法选中完全相同的序列，复用已核实路径。')
    head('二　如何生成参数平台与最差阶段候选')
    say('生成短周期 42、63、84 和长周期 168、210、252 的九种组合，以两仓倒波动份额产生投票。MS168C 是 63／252 组合。严格同向可申请 25% 增强，分歧按需求分 15%。MS157T 保留 15%。各组合在同一已完成收盘计算增强申请，权重先平均，再统一调速、审批、计费与交易。周期无法直接用当前成分向过去回填。')
    say('选单点以三个内层验证块的较低 Calmar 增量均值为准。参数平台按四个相邻 2×2 区域中较弱两点的平均得分挑选区域，部署整个区域的等权申请。九组集成不选参数，直接等权。最差阶段优先在四区和九组集成之间比较各自最差 126 期。嵌套主线再从上述提案中优先选缺口罚次少、配平有效、最差阶段增量高的方案，之后比较均值和成分数。未用外层结果回选。')
    say('每个训练窗末尾连续三段各 126 期。每段单独用此前且相隔 21 期的数据配平。外层锁定时再用完整训练窗确定倍率，逐档以正式版净日收益波动为标尺。先看原 1.075 的相对误差是否在 0.5% 内，否则在 1.075、1.065、1.055 中取绝对误差最小者，超出容差保留失败。原始候选按相同规则生成因果路径，再按当时可见的前缀独立打分。训练复核与按时点重选均属于历史模拟。')
    tbl(['区域','周期对','计算方式'],[[name(q),'、'.join('/'.join(map(str,gen.nodes[z0]))for z0 in members),'各 25%']for q,members in gen.blocks.items()]+[['MS174Mix','九组全部','各 1/9']])
    dev=pick(opts,tag='dev')
    tbl(['开发提案','初次锁定','内层均值差','最弱块增量','平台下半区','压力罚次','配平失效项'],[[titles[q['method']],name(q['key']),*[format(num(q,z0),'+.4f')for z0 in ['mean','minimum','neighbor']],q['penalty'],q['invalid']]for q in dev])
    say('压力罚次可重复包含同一日的原倍率与配平轨道及内层与重拟合时钟，只用于训练筛选。下文风险表另按真实模拟交易日期去重。')
    head('三　固定版本复核')
    say('开发观察期为前 922 期，截至 2024-12-31。后 487 期保持锁定版本和原有资金反馈。HYPE 在 2025-09-05 收盘入篮，之前 1,091 期，之后 318 期。分段只重置评价高水位。成分变化与历史市场状态同时改变，不单独归因给 HYPE。')
    reportkeys=list(dict.fromkeys([B,P,k,*chosen.values()]))
    for ph,title in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE'),('late','后 487 期')]:
        def oneline(j):
            x0=pick(main,phase=ph,key=j,series='risk')
            return [name(j),*vals(x0,[('cagr','.2%'),('dd','.3%'),('calmar','.3f')]),low(x0),*vals(x0,[('sortino','.3f'),('relative','+.3%')]),dual(mt,'relative','+.3%',phase=ph,key=j,series='risk',ref=P)if j not in ctrl else '—']
        tbl([title+'，开发期配平','净年化','日历回撤','Calmar','较低值','索提诺','对正式终值','对母版终值'],[oneline(j)for j in reportkeys])
    tbl(['原倍率','年化','日历回撤','低 Calmar','净值倍数','10% 次数','15% 次数','20% 次数','20% 天数','最长回撤天数','最差 5% 均损','上涨捕获','夏普','年换手'],[[name(j),*vals(x0,[('cagr','.2%'),('dd','.3%')]),low(x0),*vals(x0,[('multiple',',.1f'),('n10','.0f'),('n15','.0f'),('n20','.0f'),('d20','.0f'),('longest','.0f'),('tailLoss','.2%'),('upcapture','.2%'),('sharpe','.3f'),('turn','.2f')])]for j in reportkeys for x0 in [pick(main,key=j,phase='full',series='raw')]])
    fit0=pick(table(lock,'fit'),tag='dev',fold='refit')
    tbl(['全体固定路径','倍率','误差','开发低 Calmar','留后低 Calmar','全窗低 Calmar','对正式终值','训练内最弱块'],[[name(j),*vals(fit0,[('scale','.3f'),('gap','.3%')],key=j),*[low(main,key=j,series='risk',phase=p)for p in ['design','late','full']],dual(main,'relative','+.2%',phase='full',key=j,series='risk'),format(num(only(table(lock,'rank'),tag='dev',key=j),'lowStage'),'+.3f')]for j in keys])
    tbl(['配平执行段','双核平均名义','峰值名义','增强超过 15% 期','成交率','减仓成交率','费用 U','调拨 U','资金费 U'],[[name(j),*vals(use,[('meanHeld','.2%'),('maxHeld','.2%'),('over','.0f'),('fill','.2%'),('reduce','.2%'),('fees',',.0f'),('transfer',',.0f'),('fund',',.0f')],key=j,series='risk',phase='full')]for j in reportkeys])
    tbl(['相对正式版','加密差 U','半导体差 U','第三仓差 U','同名义终值差','同预留终值差','预留残差'],[[name(j),*vals(ev('money'),[('coin','+,.0f'),('semiDelta','+,.0f'),('thirdDelta','+,.0f'),('relative','+.2%')],key=j,ref=B,phase='full',series='risk'),*vals(ev('reserve_pair'),[('fixedReserve','+.2%'),('residual','.1e')],key=j,ref=B,phase='full',series='risk')]for j in reportkeys if j not in ctrl])
    say('同名义按各仓平均名义比率缩放基准净贡献，同预留按候选可用核心份额缩放基准双核单位资本收益。均为事后归因，不能取代成交回放或作为否决项。残差为同预留现金的份额误差。')
    head('四　资金压力与延迟')
    sc=both(stressdir,'scenes')
    scnames=['正常','组合延迟一期','加密半量','第三仓半量','换仓阻塞','去油']
    for tag,title in [('risk','等风险'),('raw','原倍率')]:
        d=pick(sc,series=tag,phase='full',key=k)
        tbl([title+' · 固定主线','净年化','日历回撤','较低 Calmar','对正式终值','对母版终值','1.3 倍压力峰值','超限日'],[[cap,*vals(d,[('cagr','.2%'),('dd','.3%')],case=q),low(d,case=q),*vals(d,[('relative','+.3%'),('vs168','+.3%'),('pressure','.3%'),('hits','.0f')],case=q)]for q,cap in zip(stages,scnames)])
    un=pick(both(stressdir,'union'),phase='full')
    tbl(['六情景合并 · 等风险','1.3 倍峰值','1.3 倍缺口日','1.5 倍固定本金缺口日','延迟终值对正式','阻塞终值对正式','第三仓半量对正式'],[[name(j),*vals(un,[('peak','.4%'),('hits','.0f'),('heavy','.0f')],key=j,series='risk'),*[dual(sc,'relative','+.2%',key=j,phase='full',series='risk',case=q)for q in ['single','stuck','half3']]]for j in reportkeys])
    say('1.3 倍使用原冲击向量和分档保证金，包括加密 52%、行业杠杆工具 58.5%、SPY 19.5% 逆向冲击、第三仓 45% 下跌和 15% 维持要求。取持仓、审批、提交、分钟在途、先买及同分钟先买上界，六情景按日去重。1.5 倍仅对固定本金口径检查，1.1 倍分项在 shocks 文件。100% 是给定冲击的资金线，不能换算实盘强平概率。')
    say('外层切换路径单独统计常规成交的分钟压力上界。上述六情景针对开发期固定提案。两者不会重复计作独立证据。持仓资格由相邻申请决定，另核空仓、残仓、反向库存、结转及资金守恒。原份额、归还义务及半导体分步规则不变。')
    head('五　反证与晋升')
    val=both(tests,'test')
    lab={'176N1':'增强上限 22.5%','176N2':'增强上限 27.5%','176May':'两日回到正式','main1':'撤主最佳','main3':'撤主前三','stress1':'撤压最佳','stress3':'撤压前三'}
    v0=pick(val,phase='full')
    tbl(['主线原倍率','切回参照','年化','回撤','相对终值','Calmar 差'],[[lab[q.removeprefix('parent-')],name(P if q.startswith('parent-')else B),*vals(v0,[('cagr','.2%'),('dd','.3%'),('relative','+.3%'),('excessCM','+.4f')],case=q)]for q in [*lab,*['parent-'+r for r in lab if not r.startswith('176')]]if pick(v0,case=q)])
    say('两日指 2026-05-12、2026-05-15，仅将增强预算规则切回正式。原 14 段逐段切回 MS157T，另据各成本相对相应对照的正贡献选择最佳和前三实际重演，保留全程资金、成交与库存反馈。未达到所需正段数时记证据不足。')
    for j in list(dict.fromkeys([k,P])):
        data=pick(ev('concentration'),key=j,ref=B)
        tbl([name(j)+' 对正式','正段','负段','有效正段','最大占比','前三占比','负贡献和'],[[q+' '+title,*vals(data,[('positive','.0f'),('negative','.0f'),('effective','.2f'),('top1','.2%'),('top3','.2%'),('negative_sum','+.4f')],basis=tag,series=typ)]for q,typ in [('原','raw'),('配平','risk')]for tag,title in [('events','14 段'),('fixed','63 期'),('year','年度')]])
    wins=pick(ev('windows'),series='risk',ref=B)
    def ratio(j,ph,w,tail):
        return '／'.join(row['wins']+'胜'+row['count']+'窗' for row in pick(wins,key=j,phase=ph,width=str(w),tail=str(tail)))
    tab=pick(ev('anchors'),ref=B,series='risk')
    def passrate(j,ph,w):
        q=pick(tab,key=j,phase=ph,width=str(w))
        return format(num(q[0],'rate'),'.1%')if q else '不足'
    tbl(['对正式等风险','分段','期数','首对齐','尾对齐','有效起点双档过线比例'],[[name(j),lab,w,ratio(j,ph,w,0),ratio(j,ph,w,1),passrate(j,ph,w)]for j in reportkeys if j!=B for ph,lab in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]for w in [126,252]])
    say('同一对齐方式下时间窗互不重叠。每种至少四窗且两成本胜率均达到 60%。多起点互相重叠，318 期后段仅两个半年窗、一个年窗。年度、各起点及回撤下降且终值不降的联合计数在明细内。')
    pbo=table(audit,'pbo')
    tbl(['试验族','区段','总数','去重','六块 PBO','八块 PBO'],[[lab,p,r['total'],r['unique'],format(num(only(pbo,phase=ph,scope=f,blocks='6'),'pbo'),'.2%'),format(num(r,'pbo'),'.2%')]for f,lab in [('local','本轮'),('union','累计')]for ph,p in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE'),('late','锁定后')]for r in pick(pbo,scope=f,phase=ph,blocks='8')])
    dsr=pick(table(audit,'dsr'),key=k,scope='union',phase='full')
    say('累计 684 条旧路径，新试验中 MS168C 已归档，净增 13 条和两个邻档，按双成本原倍率日收益去重。PBO 只诊断静态选优。DSR 按 701 项含两条旧未完成尝试校正，自相关调整后 '+dual(dsr,'adjusted','.3%')+'，计入额外 28 个倍率试算为 '+dual(dsr,'extra','.3%')+'。绝对夏普显著不能代替对母版的净增量检验。')
    boot=pick(ev('sampling'),key=k,series='risk')
    tbl(['配对抽块','区段','期数','终值差下 2.5%','中位','上 97.5%','双档正比例'],[[name(b0),p,w,*vals(boot,[('low','+.2%'),('mid','+.2%'),('high','+.2%')],ref=b0,phase=ph,width=str(w)),format(num(only(boot,cost='main',ref=b0,phase=ph,width=str(w)),'joint'),'.2%')]for b0 in ctrl if b0!=k for ph,p in [('full','全窗'),('pre','前段'),('post','后段')]for w in (63,126)])
    say('同一日期的两成本净对数收益差同步循环抽样 5,000 次。只描述相对收益分布，不模拟完整的历史研究过程。协议、历史已见标识及被淘汰单点均已保留。')
    tbl(['核查项','结论','依据'],[[r['item'],r['status'],r['rule']]for r in gate])
    head('六　边界和复现')
    say('参数平台表示相邻表现的比较，不保证稳定区已经找到。最长 252 期受原始预热覆盖限制，不能将边缘高分外推。首轮因投票输入类型中止，没有用于打分的路径。更正类型后两参照的目标、净值、审批和分钟压力全部逐字段复现。换参前缀另以第 777 期改动周期和倍率进行核验。')
    say('所有结果是多轮研究已使用的历史。外层隔离了本轮参数及算法选择，无法消除此前决定使用这些市场、参数范围和母版带来的偏差。保留原正式版历史验收风险，不发起交易或自动晋级。')
    versions0=versions|read(tests/'protocol.json')['parameters']['detail']['ids']
    tbl(['配置','版本'],[[j,v]for j,v in versions0.items()])
    locked(home/'report.md','\n\n'.join(md)+'\n')
    locked(cat/'MS176.html',dashboard(sheet))
    seals={d.name:z.verify(d)for d in folders}
    z.write_frozen(home/'state.json',dict(version='MS173-176@0.1.0',goal='生成阶段抗过拟合与嵌套验证',baseline=appointed.ID,mother=diag(P),registry=versions0,selected=k,choices=chosen,evaluation=read(audit/'results.json')['results'],asof=dates[-1],gates=gate,history='已见',orders=False,promoted=False,seals=seals,outer={q:pick(oos,method='nested',scheme=q,phase='walk',series='risk')for q in ('roll','expand')},bottleneck='可用周期上界与独立市场阶段不足',next='复核最差折与对照的差额来源，保持两基准不变'))
    z.write_frozen(cat/'MS176.binding.json',dict(seals=seals,failures={p.parent.name:digest(p)for p in home.glob('*/failed_run.json')},report=digest(home/'report.md'),state=digest(home/'state.json'),html=digest(cat/'MS176.html'),code=digest(Path(__file__)),file=Path(__file__).name))
    print('report',digest(home/'report.md'))
if __name__=='__main__':report()
