"""MS158–162 historical research report."""
from .z8_mtl_bridge import *
from tools.data_center.storage import atomic_write
from html import escape
def locked(p,body):
    b=body.encode('utf-8')
    if p.exists():assert p.read_bytes()==b
    else:atomic_write(p,b)
def dashboard(sheet):
    curves={}
    for c in costs:
        for k in [*mainkeys,*switches,'158Equal']:
            v=path_at(c,k,'risk')
            curves[k+c]=np.log(v['nav']).round(10).tolist()
    start="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>MS158–162 · 三仓等风险晋升复核</title><style>
    body{max-width:1080px;margin:auto;background:#f3f5f4;color:#19353d;font:16px/1.75 system-ui,sans-serif;padding:35px 4%}
    h1{font-size:clamp(27px,4vw,40px);letter-spacing:-.02em}h2{font-size:23px;margin:35px 0 8px}
    section{background:white;padding:14px 19px;border-radius:12px;border:1px solid #d6dfdf;overflow:auto;margin:16px 0}
    select{font:inherit;background:white;border:1px solid #9cb1b9;border-radius:7px;margin:4px;padding:5px 10px}
    th,td{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;border-bottom:1px solid #e0e5e3;padding:8px 10px}
    th{color:#637681} td:first-child,th:first-child{position:sticky;left:0;background:white;text-align:left;color:#126054}
    table{font-size:14px;width:100%;border-collapse:collapse}b,small{color:#116156}svg{min-width:660px;width:100%}.warn{color:#a3402b}
    </style><small>Z8　三仓研究　／　MS158–162　／　只读历史复核</small><h1>MS157T 的回撤改善来自哪几天？</h1>
    <section><b>等风险回放</b>
    <select id="scope"><option value="may">2026 年 5 月</option><option value="late">锁定倍率后 487 期</option><option value="full">全窗</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option><option value="actual">原执行段</option><option value="design">训练期</option></select>
    <select id="cost"><option value="stress">压力成本</option><option value="main">主成本</option></select>
    <select id="mode"><option value="dd">共同收盘回撤</option><option value="rel">对 MS109b 终值差</option></select>
    <div id="readout"></div><div id="graph"></div><small>首档增强由 1.4 倍降至 1.2 倍。撤回即在对应决策恢复直接增强。曲线按共同收盘、区间起点重置，日历最大回撤另含周末。对正式版的终值差以零为界。</small></section>"""
    js="""const $=x=>document.getElementById(x);
    function render(){
      const [l,h]=spans[$('scope').value],c=$('cost').value,dd=$('mode').value=='dd';
      let colors={'157E':'#007361','158D2':'#b3650e','158D12':'#b7374e','129E':'#3475ad','157T':'#56319c','E':'#455763','158D1':'#00836e','158Equal':'#476689'},base=series['E'+c],list=[];
      const labels={'158D12':'两次均撤','158D1':'撤 12 日','158D2':'撤 15 日','158Equal':'同倍率 MS129E','E':'MS109b'};
      for(const k of ($('scope').value=='may'?['158Equal','158D12','158D2','158D1','157T']:dd?['E','129E','157E','158D12','157T']:['129E','157E','158D12','157T'])){
        const u=series[k+c];let peak=u[l];let v=u.slice(l,h+1).map((x,j)=>{peak=Math.max(x,peak);return Math.expm1(dd?x-peak:x-u[l]-base[l+j]+base[l])*100});
        list.push({v:v,col:colors[k],key:labels[k]||'MS'+k});
      }
      $('readout').innerHTML=list.map(q=>'<b style="color:'+q.col+'">'+q.key+' '+(dd?Math.min(...q.v):q.v.at(-1)).toFixed(3)+'%</b>').join('　');
      const z=list.flatMap(q=>q.v),lo=Math.min(-.1,...z),hi=Math.max(.1,...z),X=i=>72+840*i/(h-l),Y=v=>15+215*(hi-v)/(hi-lo);
      let s='<svg viewBox="0 0 980 267" role="img" aria-label="历史风险校准回放">';
      for(let n=0;n<5;n++){let y=lo+(hi-lo)*n/4,j=Math.round((h-l)*n/4);s+='<path d="M72 '+Y(y)+' H912" stroke="#e4e9e7"/><text x="1" y="'+(Y(y)+4)+'" font-size="13">'+y.toFixed(2)+'%</text><text x="'+X(j)+'" y="254" font-size="13" text-anchor="middle">'+dates[l+j]+'</text>'}
      s+='<path d="M72 '+Y(0)+' H912" stroke="#74888d" stroke-dasharray="4 3"/>';
      for(const q of list)s+='<polyline fill="none" stroke="'+q.col+'" stroke-width="1.7" points="'+q.v.map((v,i)=>X(i).toFixed(1)+','+Y(v).toFixed(2)).join(' ')+'"/>';
      $('graph').innerHTML=s+'</svg>'
    }for(const k of ['cost','scope','mode'])$(k).onchange=render;render();"""
    return start+''.join(sheet)+'<script>const series='+json.dumps(curves)+',spans='+json.dumps(dict(segments,may=[dates.index('2026-04-30'),dates.index('2026-06-01')]))+',dates='+json.dumps(dates)+';'+js+'</script></html>'
def report():
    folders=[*inputs,review,bridge]
    assert all(check(p)for p in folders)
    md=['# MS158–162 · MS157T 的分步增强能跨周期降低回撤吗'];sheet=[]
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
    k='157T';keyset=[k,'157E','129E','E']
    a0=lambda f:table(review,f)
    ctrl=lambda f:table(comparison,f)
    mt=both(may,'results');gates=a0('gates')
    def group(tag,ph='full',u='risk',b='E',version=None):
        return pick(mt,key=version or (k if tag in switches else tag),case=tag if tag in switches else 'normal',phase=ph,series=u,ref=b)
    def result(tag,ph='full',u='risk',ver=None):
        q=group(tag,ph,u,version=ver)
        return [display[tag] if ver is None else display[ver]+' 同撤',*vals(q,[('cagr','.2%'),('dd','.3%'),('calmar','.3f')]),low(q),*vals(q,[('sortino','.3f'),('relative','+.3%')])]
    cols=['净年化','日历最大回撤','Calmar','较低 Calmar','索提诺','对正式版终值']
    say('结论　保留正式 MS109b。MS157T 在多个年份减轻深跌，2026 年 5 月两次首档调整却解释了后 487 期约 99% 的最大回撤改善。撤销这两次决策后，入篮后的终值在两档成本下均落后正式版。MS157E 全窗较低 Calmar 更高，两项调整的依赖也存在。')
    say('全窗为 2021-05-03 至 2026-12-10，共 1,409 个共同收益期。固定 75,000 U 模拟执行，前 109 期为日级代理，从 2021-10-06 起独立回放 1,300 期。逐期净收益复合，指数年化不表示真实资金能按同样容量复投。主／压力两档为 10／30 基点，含原借贷、资金费、调拨和在途成本。Calmar 使用共同收盘，日历回撤含周末。')
    head('一　同风险比较')
    say('沿用 MS129E 的加密、第三仓及三仓审批规则。半导体为 SV44-live，两本短模块与 SMH 方向模块按 30／30／40 分账。仅将原本允许 1.4 倍增强的首次许可改为 1.2 倍。若上次原始许可也高于 1 倍，则本次允许直接到 1.4 倍。普通、防守和深跌条件不改。MS157E 另有普通补空回吐控制和保护后首次补空限制。时点为纽约日线与加密 UTC 20 点原时钟，分钟只用于模拟成交和压力估值。上游许可及份额冻结，半导体净值、减速和三仓反馈重算。')
    say('用截至 2024-12-31 的前 922 期匹配正式版净日波动，误差容限 0.5%。MS157T 基础倍率为 1.068540／1.068125，训练误差 0.152%／0.169%。MS129E 为 1.061387／1.060632，MS157E 和正式版保留 1.075。风险配平不保证后续波动相等。2025-09-05 为 HYPE 分界。分段只重置评价基准，状态、在途和资金连续。前后市场不同，不能把差异归因给单币。')
    for ph,title in [('full','全窗'),('pre','无 HYPE · 1,091 期'),('post','有 HYPE · 318 期'),('late','锁定后 · 487 期'),('actual','原执行段 · 1,300 期')]:
        tbl([title,*cols],[result(j,ph)for j in keyset])
    tbl(['原倍率全窗',*cols],[result(j,'full','raw')for j in keyset])
    tbl(['等风险全窗','净值倍数','10% 次数','15% 次数','20% 次数','20% 天数','最长回撤天数','尾均损','上行捕获','夏普','年换手'],[[display[j],*vals(group(j),[('multiple','.1f'),('n10','.0f'),('n15','.0f'),('n20','.0f'),('d20','.0f'),('longest','.0f'),('tailLoss','.2%'),('upcapture','.2%'),('sharpe','.3f'),('turn','.2f')])]for j in keyset])
    tbl(['等风险全窗','加密名义','半导体名义','第三仓名义','平均预留','加密净贡献 U','半导体净贡献 U','第三仓净贡献 U'],[[display[j],*vals(group(j),[('crypto','.2%'),('semi','.2%'),('third','.2%'),('reserve','.2%'),('cashC',',.0f'),('cashV',',.0f'),('cashT',',.0f')])]for j in keyset])
    head('二　撤回 2026 年 5 月的两次调整')
    say('各撤回情景只把指定收盘的首档许可恢复到 1.4 倍，保留同日行情及原有内部成交，按新许可重算后续组合。整月撤回还包括 5 月 4 日。所有情景沿用原训练倍率。同倍率 MS129E 是只拿走分步机制的对照，普通 MS129E 使用各自风险校准。')
    tbl(['锁定后 · 487 期',*cols],[result(j,'late')for j in [k,*switches,'158Equal','129E','E','157E']]+[result('158D12','late',ver='157E')])
    tbl(['有 HYPE 段',*cols],[result(j,'post')for j in [k,'158D12','158Month','158Equal','157E']]+[result('158D12','post',ver='157E')])
    say('锁定后同倍率对照回撤 21.650%／21.967%。MS157T 降至 18.468%／18.644%，双撤后为 21.611%／21.935%，仅剩约 0.039／0.032 个百分点的改善。相对独立配平的 MS129E，双撤后回撤略深。两次调整都在同一回撤段，不能当两次独立危机。')
    pair0=table(bridge,'paired')
    tbl(['共同收盘','T 当期净收益','双撤当期净收益','T 多赚 U','其中半导体 U','T 累计领先'],[[d,*vals(pair0,[('returnOn','+.3%'),('returnOff','+.3%'),('total','+,.1f'),('semi','+,.1f'),('relative','+.3%')],day=d)]for d in ['2026-05-13','2026-05-14','2026-05-15','2026-05-18','2026-05-19','2026-05-20','2026-05-22',dates[-1]]])
    say('5 月 15 日是影响较大的一次。5 月 18 日的收盘损失减少约 2.46／2.49 个百分点，19 日由亏转盈。两日现金差均来自半导体。原版谷底在 18 日，双撤后推到 19 日，20% 回撤由零恢复至一次、两天。到历史末端，两次调整合计让半导体现金贡献多约 2,772／2,859 U，加密减少约 32／39 U。')
    head('三　有多少次能重现')
    gr=pick(both(episodes,'clusters'),phase='last+22')
    tbl(['增强区间','次数','观察终点','保留分步少回撤','期内相对终值','延续到末端的终值差'],[[r['first']+' 至 '+r['lastSignal'],r['n'],r['until'],*vals(gr,[('avoided','+.3%'),('relative','+.3%'),('final','+.3%')],case=r['case'])]for r in gr if r['cost']=='main'])
    say('以上使用原倍率，42 次首档按相邻触发间隔超过 21 期合并为 9 组。每次撤一组，观察期从首个信号至最后信号次期再延长 21 期。正数为保留分步更好。七组双成本回撤同时变浅，其中仅四组也提高终值。2026 年 5 月 15 日后没有另一次首档。')
    ann=pick(ctrl('annual'),key=k,series='risk')
    tbl(['年','较 MS129E 少回撤','相对终值','较同倍率少回撤','同倍率相对终值'],[[y,*[j for b in ['129E','158Equal']for j in vals(ann,[('saved','+.3%'),('relative','+.3%')],year=y,ref=b)]]for y in sorted({r['year']for r in ann})])
    say('2021 与 2026 为不完整年度。同倍率下 2023、2025、2026 均有实质回撤改善。2025、2026 的收益反而下降。不同基础倍率解释了部分年度细小差异。')
    roll=pick(ctrl('roll'),series='risk',phase='full',width='252',ref='129E')
    sized=pick(a0('size_check'),phase='full',width='252',ref='129E',edge='0.005')
    tbl(['252 期滚动对 MS129E','更浅','更深','相同','至少浅 0.5 点','至少深 0.5 点'],[[display[j],*vals(roll,[('lower','.0f'),('deeper','.0f'),('same','.0f')],key=j),*vals(sized,[('better','.0f'),('worse','.0f')],key=j)]for j in [k,'158D12']])
    say('1,158 个起点互相重叠，只描述覆盖面。微小恶化次数较多。事后另看至少半个百分点的差距，正常及双撤后仍有一部分窗口受益，没有同等幅度的恶化。此分层不参与选优。')
    head('四　压力测试与执行时钟')
    capacity=table(bridge,'capacity')
    tbl(['等风险','1.1 倍超限日','1.3 倍峰值','1.3 倍超限日','1.5 倍超限日','其中入篮前','其中入篮后'],[[display[j],*vals(capacity,[('mildHits','.0f'),('peak','.4%'),('hits','.0f'),('heavy','.0f')],key=j,phase='full'),*[dual(capacity,'heavy','.0f',key=j,phase=ph)for ph in ['pre','post']]]for j in keyset])
    say('同一日期跨场景去重。1.1、1.5 倍为固定本金六场景，1.3 倍合并日终、提交、审批、在途及先买后卖的分钟上界。正式版延迟和去油缺少分钟记录，四版并排时 1.3 倍仅比较共同具备分钟的正常、加密半量、第三仓半量和换仓阻塞。1.3 倍对应加密 52%、行业杠杆工具 58.5%、SPY 19.5% 的不利冲击，第三仓按 45% 下跌与 15% 维持保证金。100% 代表模型资金线，超限次数无法换算成实盘强平概率。')
    scenes=pick(a0('stress'),phase='full',series='risk')
    lab=['常规','组合晚一期','加密半量','第三仓半量','换仓阻塞','去油','半导体方向和增强晚一期','短模块首窗半量']
    tbl(['MS157T 情景','年化','回撤','1.3 倍峰值','超限日','对 MS129E 终值','对 MS157E 终值','对正式版终值'],[[name,*vals(scenes,[('cagr','.2%'),('dd','.2%'),('pressure','.4%'),('hits','.0f'),('vs129','+.2%'),('vs157E','+.2%'),('relative','+.2%')],case=sc)]for sc,name in zip(allcases,lab)])
    say('末两项让半导体内部方向与增强档延迟或首段减量，MS129E、MS157E 同条件，正式版仅提供常规参照。外层组合晚一期时仍有相对优势，但回撤升至约三成。内层滞后则双档落后 MS129E。主成本加密半量于 2025-05-08 占用 99.9896%，几乎没有余量。')
    integ=pick(both(pressure,'integrity'),series='risk')
    tbl(['模拟执行','总成交率','减仓成交率','费用 U','其中调拨 U','资金费记账 U'],[[name,*vals(integ,[('fill','.2%'),('reduce','.2%'),('fees',',.1f'),('transfer',',.1f'),('fund',',.1f')],case=sc)]for sc,name in zip(allcases,lab)])
    sens=pick(both(neighbor,'sensitivity'),ref='E',phase='full',series='risk')
    tbl(['邻档敏感性','净年化','最大回撤','低 Calmar','常规压力峰值','超限日'],[[display[j],*vals(sens,[('cagr','.2%'),('dd','.2%')],key=j),low(sens,key=j),*vals(sens,[('peakRisk','.3%'),('hits','.0f')],key=j)]for j in neighbors])
    say('首档 1.1 与 1.3 均保持中心倍率，不重新校准。邻档的原收益风险检验通过，但 1.3 首档在常规执行下出现双成本模型缺口。这个 1.3 是首档放大倍率，冲击强度是另一输入。每条执行路径覆盖 2,723,100 分钟，核对账户权益、残仓与审批、资金占用，以及替换空仓、残仓和反向库存后的优先资格掩码。')
    head('五　抗过拟合')
    pbo=a0('pbo')
    tbl(['累计家族','试验','去重','六块 PBO','八块 PBO'],[[name,t['total'],t['unique'],format(num(only(pbo,scope='union',phase=ph,blocks='6'),'pbo'),'.2%'),format(num(t,'pbo'),'.2%')]for ph,name in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE'),('late','锁定后')]for t in pick(pbo,scope='union',phase=ph,blocks='8')])
    say('累计 656 项加本轮两项相邻倍率，用原倍率双成本净日收益联合去重。PBO 衡量家族选优风险。MS157T 调整后 DSR 为 '+dual(a0('dsr'),'adjusted','.3%',key=k,phase='full',scope='union')+'，只检验自身表现。MS157T 曾是事后精简项，本轮锁定检验，所有历史均已见。')
    wins=pick(ctrl('windows'),series='risk',key=k)
    anchor=pick(ctrl('anchors'),series='risk',key=k)
    def countwin(b,ph,w,tail):
        r=pick(wins,ref=b,phase=ph,width=str(w),tail=str(tail))
        return '／'.join(a['wins']+'胜'+a['count']+'窗'for a in r)
    def rate(b,ph,w):
        rows=pick(anchor,ref=b,phase=ph,width=str(w))
        return format(float(rows[0]['rate']),'.2%') if rows else '不足四窗'
    tbl(['对照','区段','窗口','首对齐','尾对齐','所有有效起点双档过线比例'],[[display[b],title,w,countwin(b,ph,w,0),countwin(b,ph,w,1),rate(b,ph,w)]for b in ['E','129E','157E']for ph,title in [('full','全'),('pre','前'),('post','后')]for w in [126,252]])
    say('不重叠窗口比较 Calmar，至少四窗且胜率不低于 60%。入篮后只有两个 126 期窗和一个 252 期窗。相对正式版全窗较稳，相对直接母版的结果受对齐方式影响。')
    co=pick(ctrl('concentration'),key=k)
    tbl(['正贡献来源','正段','负段','有效正段','最大占比','前三占比','负对数贡献和'],[[display[b]+' '+title,*vals(co,[('positive','.0f'),('negative','.0f'),('effective','.2f'),('top1','.2%'),('top3','.2%'),('negative_sum','+.4f')],basis=mode,ref=b,series='risk')]for b in ['E','129E','157E']for mode,title in [('events','原 14 段'),('fixed','每 63 期')]])
    v=a0('validation')
    tbl(['原倍率对 MS129E','终值差','Calmar 差'],[[name,*vals(v,[('relative','+.3%'),('excessCM','+.4f')],variant=label,ref='129E')]for label,name in [('main1','撤主成本最佳'),('main3','撤主成本前三'),('stress1','撤压力最佳'),('stress3','撤压力前三'),('expand','扩展选模 884 期'),('roll','滚动选模 884 期')]])
    say('撤最佳与前三以原 14 段相对 MS129E 的净对数贡献排名，切回该段原始增强，保留后续状态。两成本撤回选中的受影响日期相同，不能重复计票。时序选模从 504 期训练开始，隔 21 期，每 126 期在 MS157T、MS129E 间按低 Calmar 选取，跨界不重置。扩展选模 Calmar 领先但终值落后。')
    boot=pick(ctrl('sampling'),key=k,series='risk',ref='129E')
    tbl(['配对重采样','块长','终值差 2.5% 分位','中位','97.5% 分位','双档同时正比例'],[[name,w,*vals(boot,[('low','+.2%'),('mid','+.2%'),('high','+.2%')],phase=ph,width=str(w)),format(float(only(boot,phase=ph,width=str(w),cost='main')['joint']),'.2%')]for ph,name in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE'),('late','锁定后')]for w in [63,126]])
    say('两成本按相同起点对日对数收益差循环抽块 5,000 次，只诊断相对终值。全窗区间跨零，没有重演每次重新选模的全部自由度。')
    tbl(['晋升核查','结果','定义'],[[r['item'],r['status'],r['rule']]for r in gates])
    head('六　决定与复核入口')
    say('不晋升。跨周期的局部保护值得保留，最近一次深回撤的改善却极其集中。比起继续调首档数字，更值得检验方向与增强许可分开延迟时的损失来源，并以同倍率对照隔离基础放大。等名义只作归因，独立前瞻按用户口径不设门槛。正式策略、检阅、交易权限不变。')
    versions=refs4|newids|{u:diag(u)for u in ['157D1','157D2','157D12']}
    tbl(['方案','冻结编号'],[[display.get(j,j),v]for j,v in versions.items()])
    locked(home/'report.md','\n\n'.join(md)+'\n')
    locked(cat/'MS162.html',dashboard(sheet))
    seals={p.name:z.verify(p) for p in folders}
    z.write_frozen(home/'state.json',dict(version='MS158-162@0.1.0',goal='分步增强回撤的跨周期稳定性',registry=versions,selected=k,verdict=read(review/'results.json')['results']['verdict'],criteria=standard,forwardGate=False,nominalGate=False,promoted=False,orders=False,asof=dates[-1],history='已见',gates=gates,seals=seals,observations=['锁定后同倍率回撤改善约99%与两次决策有关','存在更早的独立区段改善','内层滞后落后于母版','撤前三段、事件集中和分段PBO未通过'],next='只拆分半导体内部方向与增强时钟的延迟，不对两次调整调参'))
    z.write_frozen(cat/'MS162.binding.json',dict(seals=seals,failures={},report=digest(home/'report.md'),html=digest(cat/'MS162.html'),state=digest(home/'state.json'),code=digest(Path(__file__)),file=Path(__file__).name))
    print(digest(home/'report.md'))
if __name__=='__main__':report()
