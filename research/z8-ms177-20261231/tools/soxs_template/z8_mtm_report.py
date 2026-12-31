"""MS163–166. Standalone chart and evidence summary."""
from .z8_mtm_audit import *
from .z8_mtm_effects import effects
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
                curves[k+c+u]=[np.log(pair_path(c,k,b,u)['nav']).round(10).tolist()for b in [True,False]]
    start="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>MS163–166 · 三仓等风险晋升复核</title><style>
    body{max-width:1080px;margin:auto;background:#f3f5f4;color:#19353d;font:16px/1.75 system-ui,sans-serif;padding:35px 4%}
    h1{font-size:clamp(27px,4vw,40px);letter-spacing:-.02em}h2{font-size:23px;margin:35px 0 8px}
    section{background:white;padding:14px 19px;border-radius:12px;border:1px solid #d6dfdf;overflow:auto;margin:16px 0}
    select{font:inherit;background:white;border:1px solid #9cb1b9;border-radius:7px;margin:4px;padding:5px 10px}
    th,td{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;border-bottom:1px solid #e0e5e3;padding:8px 10px}
    th{color:#637681} td:first-child,th:first-child{position:sticky;left:0;background:white;text-align:left;color:#126054}
    table{font-size:14px;width:100%;border-collapse:collapse}b,small{color:#116156}svg{min-width:660px;width:100%}.warn{color:#a3402b}
    </style><small>Z8　三仓研究　／　MS163–166　／　只读历史复核</small><h1>再次减仓，少亏多少、少赚多少？</h1>
    <section><b>MS157T 与候选对照</b><select id="variant"><option>163W</option><option>163P</option><option>164D</option><option>164G</option><option>165S</option><option>165F</option></select>
    <select id="basis"><option value="risk">等风险</option><option value="raw">原倍率</option></select>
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
    folders=[*parentsM,effects,auditM]
    assert all(check(p)for p in folders)
    md=['# MS163–166 · 三仓半导体增强与利润保护'];sheet=[]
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
    k=subject();assert k=='163W'
    ev=lambda name:table(evidence,name)
    get=lambda name:table(auditM,name)
    mt=ev('metrics');memo=ev('money');touch=table(effects,'timing')
    label=lambda j:display.get(j,'MS'+j)
    def summary(j,ph='full',mode='raw'):
        q=pick(mt,key=j,series=mode,phase=ph)
        return [label(j),*vals(q,[('cagr','.2%'),('dd','.3%'),('n20','.0f'),('d20','.0f')]),low(q),*vals(q,[('sortino','.3f'),('relative','+.2%')])]
    cols=['净年化','日历最大回撤','20% 次数','20% 天数','低 Calmar','索提诺','相对终值']
    say('本轮保留正式 MS157T。六个试验全部在两档等风险比较中落后，精简也未保住收益和回撤。三日净跌能识别正在发生的回吐，不能证明下一期还会继续走弱。正式版仍保留原验收缺口。')
    say('2021-05-03 至 2026-12-10，1,409 个共同收益期。前 109 期共用日级代理，2021-10-06 起独立执行模拟 1,300 期。以 75,000 U 固定规模核算成交，日净收益按指数复合。年化不代表等容量实盘可实现。所有历史均已见，独立前瞻按要求不作门槛。主／压力成本依次是 10／30 基点及原借贷、资金费与调拨。按纽约日线及 UTC 20 点原时钟决策，下一窗口执行。分钟仅模拟成交和压力。')
    head('一　两轮提升和一轮精简')
    say('固定正式 MS157T 1.075 倍、MS129E 双核审批、第三仓与加密规则。半导体 SV44-live 的 30／30／40 内层订单保持原样，用未加外层杠杆的三本合计收盘净值计算对数收益。重算外层档位、plainStep 减速、核准敞口、资金竞争及组合成交。原 0.5 防守优先。所有改动限于半导体外层。')
    tbl(['轮次','版本','改动','训练结果'],[
       ['提升一','MS163P','连续增强且三期净跌时由 1.4 回到 1.2','落后'],
       ['提升一','MS163W','连续增强时扣减 0.2 乘三期下行效率','入选复核'],
       ['提升二','MS164D','延续 163W。前 17 期盈利，按后三期净跌占盈利与净跌之和收缩','本轮代表'],
       ['提升二','MS164G','延续 163W。20 期上涨时按三期下行效率收缩','落后'],
       ['精简','MS165S','删除 163W 条件，仅留 164D 盈利回吐约束','未保全'],
       ['精简','MS165F','仅按三期下行效率扣最多 0.0625 倍，不新增跨日状态','未保全']])
    say('三期下行效率等于三期累计对数收益的负部除以逐期绝对对数收益之和，无下跌时为零。164D、164G、165S 的扣减上限为 0.25 倍，首期最多 0.0625，持续确认后每期最多再减 0.125，每期最多恢复 0.125。原 0.5 档重置新增约束。倍数对应半导体子仓。')
    tr=table(rounds[-1],'summary')
    tbl(['训练至 2024-12-31','低 Calmar','年化','回撤','1.3 倍压力峰值','改变期数'],[[label(j),low(tr,key=j),*vals(tr,[('cagr','.2%'),('dd','.3%'),('pressurePeak','.3%'),('changed','.0f')],key=j)]for j in [B,*trials]])
    say('仅用前 922 期原倍率比较。先看资金超限日和回撤恶化，再按较低共同收盘 Calmar、索提诺和年化排序。每轮保留诊断代表。第三轮若安全性相同，年化最多降 0.5 个百分点、回撤最多加深 0.1 个百分点且保住 99.5% 低 Calmar，优先选择简化版本。两项简化未满足条件，按协议锁定 MS163W，不用后段重新选优。')
    tbl(['原倍率全窗',*cols],[summary(j)for j in [*ctrl,*trials]])
    tbl(['原倍率全窗','净值倍数','10% 次数','15% 次数','最长回撤天数','最差日','尾部 5% 均损','上涨捕获','夏普','年换手','平均名义','第三仓预留'],[[label(j),*vals(mt,[('multiple',',.1f'),('n10','.0f'),('n15','.0f'),('longest','.0f'),('worst','.2%'),('tailLoss','.2%'),('upcapture','.2%'),('sharpe','.3f'),('turn','.2f'),('gross','.2%'),('reserve','.2%')],key=j,phase='full',series='raw')] for j in [B,*trials]])
    head('二　配平波动后还有没有增益')
    qfit=both(paired,'fit')
    tbl(['比较对象','候选倍率','对照倍率','训练误差','候选低 Calmar','对应正式低 Calmar','终值差'],[[label(j),*vals(qfit,[('scale','.6f'),('base','.6f'),('gap','.3%')],key=j),low(mt,key=j,series='risk',phase='full'),format(min(num(q,'refCM')for q in pick(mt,key=j,series='risk',phase='full')),'.4f'),dual(mt,'relative','+.3%',key=j,series='risk',phase='full')]for j in trials])
    say('使用前 922 个共同日组合净收益的样本标准差，较高侧从 1.075 下调，差距在 0.5% 内则不动。每次从成交引擎重放，不按收益选倍率。各行对应自己的正式对照，实际登记不变。正式版等风险下调后，MS163W 的差距收窄，仍未达到同风险对照。')
    for ph,name in [('pre','无 HYPE · 1,091 期'),('post','有 HYPE · 318 期')]:
        tbl([name+'，原倍率',*cols],[summary(j,ph)for j in [B,*trials]])
    kfit=pick(mt,key=k,series='risk')
    tbl(['等风险分段','163W 年化','对照年化','163W 回撤','对照回撤','163W 低 Calmar','对照低 Calmar','终值差','163W 波动','对照波动'],[[title,*vals(kfit,[('cagr','.2%'),('refCAGR','.2%'),('dd','.3%'),('refDD','.3%')],phase=ph),low(kfit,phase=ph),format(min(num(q,'refCM')for q in pick(kfit,phase=ph)),'.4f'),*vals(kfit,[('relative','+.3%'),('vol','.2%'),('baseVol','.2%')],phase=ph)]for ph,title in [('full','全窗'),('design','训练'),('late','后 487 期'),('pre','无 HYPE'),('post','有 HYPE'),('actual','执行 1,300 期'),('bz','布油重叠 175 期')]])
    say('2025-09-05 为成分变化分界。区段只重置净值统计及高水位，策略与在途连续，两个市场阶段的差异不可直接归因给 HYPE。日历回撤含周末，Calmar 用共同收盘。')
    tbl(['原倍率对正式版','加密差 U','半导体差 U','第三仓差 U','合计差 U','等名义终值差','匹配残差'],[[label(j),*vals(memo,[('coin','+,.0f'),('semiDelta','+,.0f'),('thirdDelta','+,.0f'),('total','+,.0f'),('relative','+.2%'),('residual','.1e')],series='raw',key=j,phase='full')]for j in trials])
    say('分仓现金按固定执行规模累加。等名义仅对正式版各仓净贡献按平均名义比例作静态归因，无模拟新增成交，不作否决项。')
    head('三　错过反弹的成本')
    tbl(['改变档位的决策','期数','次期跑赢占比','差额盈亏比','正差 U','负差 U','合计 U'],[[label(j),*vals(touch,[('n','.0f'),('winrate','.2%'),('payoff','.3f'),('profit','+,.0f'),('loss','+,.0f'),('net','+,.0f')],key=j,phase='full',direction='all')]for j in trials])
    tbl(['163W 事后分组','期数','次期现金差 U','半导体差 U','加密差 U','第三仓差 U'],[[name,*vals(touch,[('n','.0f'),('net','+,.0f'),('semi','+,.0f'),('crypto','+,.0f'),('third','+,.0f')],key=k,phase='full',direction=tag)]for tag,name in [('positive','正式半导体次期盈利'),('other','正式半导体次期未盈利')]])
    say('以正式版半导体的次期损益作事后归类，不能用来决定交易。主成本两类各 24 期。减仓在未盈利组多保留 1,784 U，却在盈利组少赚 8,422 U。48 个次期差额合计 −6,638 U。其他日资金反馈约 +606 U，完整净差 −6,032 U。次期胜率按组合净差为正计，盈亏比为平均正差除以平均负差绝对值。')
    episodes0=pick(table(effects,'episodes'),key=k)
    tbl(['首日至末次信号','次数','触发次期差 U','延长至','连续区间差 U','连续区间终值差'],[[q['signal']+' 至 '+q['last'],q['n'],dual(episodes0,'net','+,.0f',group=q['group']),q['until'],*vals(episodes0,[('holding','+,.0f'),('relative','+.3%')],group=q['group'])]for q in episodes0 if q['cost']=='main'])
    say('按相邻改变超过 21 期断组，六组触发日的次期合计均为负。延长至末次的下一期再过 21 期则有组别转正，说明连续资金路径也重要。这些是历史拆分，不能作为独立重复试验。')
    bd=pick(table(effects,'byday'),key=k)
    tbl(['2026 年 5 月信号','下一共同日','原倍数','新倍数','正式半导体净贡献 U','组合差 U'],[[d,only(bd,cost='main',signal=d)['date'],*vals(bd,[('before','.3f'),('after','.3f'),('baseSemi','+,.0f'),('net','+,.0f')],signal=d)]for d in ['2026-05-12','2026-05-15','2026-05-18','2026-05-19']])
    say('5 月 12 日与 15 日为首档，两版相同。5 月 18 日与 19 日的连续增强受到新约束，恰好少吃随后的反弹。候选损失与原先两次首档对回撤的保护可以同时存在。')
    head('四　时钟与极端压力')
    clocks=table(effects,'clock')
    tbl(['正式版原倍率对自身','方向晚一期','外层晚一期','两者晚一期','原内部延迟','两者的交互','原情景残差'],[[name,*vals(clocks,[(col,'+.3%')for col in ['direction','gear','joint','delay','interaction','residual']],phase=ph)]for ph,name in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE'),('late','后 487 期')]])
    say('只推迟日线信息，不插入交易点。交互按联合终值相对倍数除以两个单项相对倍数的乘积再减一。原内部延迟与单独固定短仓时钟的联合延迟，在本次终值上相同。前段增强推迟略有好处，后段损失较大，方向延迟两段都损失。')
    scenarios=both(riskM,'scenes')
    labels=['正常','组合延迟','加密半量','第三仓半量','旧仓阻塞','去油','方向延迟','外层延迟','方向与外层延迟','原内部延迟','短模块首窗半量']
    for u,name in [('risk','等风险'),('raw','原倍率')]:
        sc=pick(scenarios,series=u,key=k,phase='full')
        tbl([name,'净年化','回撤','正式回撤','终值差','低 Calmar','1.3 倍峰值','缺口日'],[[title,*vals(sc,[('cagr','.2%'),('dd','.2%'),('refdd','.2%'),('relative','+.2%')],case=q),low(sc,case=q),*vals(sc,[('pressure','.4%'),('hits','.0f')],case=q)]for q,title in zip(priority,labels)])
    un=get('union')
    tbl(['范围','方案','原倍率或配平','1.3 倍峰值','1.3 倍超限日','1.5 倍固定本金超限日'],[[desc,label(j),name,*vals(un,[('peak','.4%'),('hits','.0f'),('heavy','.0f')],key=j,scope=scope,series=u,phase='full')]for scope,desc in [('standard','六项'),('all','十一项')]for u,name in [('raw','原'),('risk','配平')]for j in [B,k]])
    say('压力统计仅覆盖有完整执行路径的 1,300 期，跨情景按日期去重。1.3 倍含加密 52%、行业工具 58.5%、SPY 19.5% 不利冲击以及第三仓 45% 跌幅和 15% 维持保证金。覆盖实际持仓、决策、在途、先买和同分钟先买的模拟上界。1.5 倍只比较固定本金，达到 100% 表示模型资金缺口，不能据此推断真实强平概率。')
    integ=both(riskM,'integrity')
    tbl(['原倍率执行','名义成交','减仓成交','费用 U','调拨 U','资金费记账 U','账本误差 U'],[[title,*vals(integ,[('fill','.2%'),('reduce','.2%'),('fees',',.0f'),('transfer',',.0f'),('fund',',.0f'),('maxError','.1e')],case=q)]for q,title in zip(priority,labels)])
    say('核实三仓现金、分腿、调拨费、上一申请连续性、未退占用。各原倍率执行路径用空仓、残仓、原库存、反向库存验证同向优先资格独立。成交及核准仍取决于真实模拟库存。')
    head('五　抗过拟合与反证')
    val=both(testsM,'test')
    who={'166L':'力度 0.75','166H':'力度 1.25','166May':'两日只撤新机制','166both':'两版两日均直上 1.4','expand':'扩展重选','roll':'滚动重选','main1':'撤主最佳','main3':'撤主前三','stress1':'撤压最佳','stress3':'撤压前三'}
    for ph,name in [('full','全窗'),('post','有 HYPE')]:
        lines=[]
        for tag,title in who.items():
            use='walk' if tag in ('expand','roll')and ph=='full'else ph
            data=pick(val,phase=use,case=tag)
            if data:lines.append([title,*vals(data,[('steps','.0f'),('cagr','.2%'),('dd','.3%'),('baseDD','.3%'),('relative','+.3%'),('excessCM','+.3f')])])
        tbl([name+'，原倍率','全窗改动期','年化','回撤','对照回撤','终值差','Calmar 差'],lines)
    say('两日指 2026 年 5 月 12 日和 15 日。仅撤新机制时对照为正式原版，同时取消首次分步时以同样取消的正式版为对照。其余对照为正式原版。撤段保留后续组合状态和所有行情，不直接删除收益。扩展与滚动从 504 期训练开始，隔 21 期，每 126 期重选，首表对比后 884 期。六路径中后两轮依赖原训练期选择，时序结果属于条件诊断。')
    tbl(['时间重选','训练截止','执行始','执行止','选择'],[[v['method'],v['lock'],v['first'],v['last'],label(v['choice'])]for v in table(testsM,'walk')])
    con=pick(ev('concentration'),key=k)
    tbl(['分组','正段','负段','有效正段','最大占比','前三占比','负对数增量和'],[[q+' '+name,*vals(con,[('positive','.0f'),('negative','.0f'),('effective','.2f'),('top1','.2%'),('top3','.2%'),('negative_sum','+.4f')],series=v,basis=b)]for v,q in [('raw','原'),('risk','配平')]for b,name in [('events','14 段'),('fixed','63 期'),('year','年度')]])
    win=pick(ev('windows'),key=k);anchors=pick(ev('anchors'),key=k)
    def winratio(v,ph,w,tail):
        return '／'.join(q['wins']+'胜'+q['count']+'窗'for q in pick(win,series=v,phase=ph,width=str(w),tail=str(tail)))
    def passratio(v,ph,w):
        rs=pick(anchors,series=v,phase=ph,width=str(w))
        return format(num(rs[0],'rate'),'.2%')if rs else '不足'
    tbl(['区段','长度','首对齐','尾对齐','双档达标起点占比'],[[lab+title,w,winratio(v,ph,w,0),winratio(v,ph,w,1),passratio(v,ph,w)]for v,lab in [('raw','原'),('risk','配平')]for ph,title in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]for w in [126,252]])
    say('每种对齐至少四个不重叠窗，要求两档 Calmar 胜率均至少 60%。318 期的有 HYPE 段不足以单独证明跨周期稳定性。不同起点互相重叠。')
    pbo=get('pbo')
    tbl(['试验家族','分段','累计','去重','六块 PBO','八块 PBO'],[[fam,title,r['total'],r['unique'],format(num(only(pbo,scope=f,phase=ph,blocks='6'),'pbo'),'.2%'),format(num(r,'pbo'),'.2%')]for fam,f in [('本轮','local'),('累计','union')]for ph,title in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE'),('late','后 487 期')]for r in pick(pbo,scope=f,phase=ph,blocks='8')])
    say('正式及六条新路径、两条邻档组成局部家族。历史 658 条加 8 条，双档净收益联合去重。按原倍率低 Calmar 计算 PBO，仅诊断选择风险。累计族自相关修正 DSR 为 '+dual(get('dsr'),'adjusted','.4%',key=k,scope='union',phase='full')+'，衡量单条策略绝对表现，不能证明相对优势。')
    boot=pick(ev('sampling'),series='risk',key=k)
    tbl(['配对抽样','块长','终值差 2.5% 分位','中位','97.5% 分位','双正比例'],[[name,w,*vals(boot,[('low','+.2%'),('mid','+.2%'),('high','+.2%')],phase=ph,width=str(w)),format(num(only(boot,cost='main',phase=ph,width=str(w)),'joint'),'.2%')]for ph,name in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]for w in [63,126]])
    say('同步循环抽取两成本相对对数收益 5,000 次，不重跑策略选模。原14段撤回、年度、全起点对齐和分仓费用详见附件。')
    gates=get('gates')
    tbl(['验收项','结果','要求'],[[q['item'],q['status'],q['rule']]for q in gates])
    head('六　结论和版本')
    say('保留正式 MS157T。停止沿近期回吐继续压低半导体连续增强的方向。局部保护损失了更大的次期盈利，精简后仍然如此。下一步优先调查方向切换时能否减少延误与旧仓阻塞，保留首次分步和原连续增强。未修改登记、检阅或委托。')
    say('方案计划预检查曾因数值类型无法写入而中止，未产生候选结果。第一轮首次汇总压力峰值与峰值日期重名，中止记录见 02-profit。修正列名后重新执行，未改变原参数或选择条件。')
    versions=refs4|idsM|read(testsM/'protocol.json')['parameters']['detail']['ids']
    tbl(['方案','版本'],[[j,v]for j,v in versions.items()])
    locked(home/'report.md','\n\n'.join(md)+'\n')
    locked(cat/'MS166.html',dashboard(sheet))
    seals={d.name:z.verify(d)for d in folders}
    z.write_frozen(home/'state.json',dict(version='MS163-166@0.1.0',goal='分步增强与回吐保护',baseline=appointed.ID,registry=versions,selected=k,rounds=leadersM(),evaluation=read(auditM/'results.json')['results'],asof=dates[-1],gates=gates,history='已见',orders=False,promoted=False,seals=seals,findings=['收益受损','缩减集中于反弹前','简化后未达标'],next='验证方向延迟与旧仓阻塞，保留正式连续增强'))
    z.write_frozen(cat/'MS166.binding.json',dict(seals=seals,failures={p.parent.name:digest(p)for p in home.glob('*/failed_run.json')},report=digest(home/'report.md'),state=digest(home/'state.json'),html=digest(cat/'MS166.html'),code=digest(Path(__file__)),file=Path(__file__).name))
    print('report',digest(home/'report.md'))
if __name__=='__main__':report()
