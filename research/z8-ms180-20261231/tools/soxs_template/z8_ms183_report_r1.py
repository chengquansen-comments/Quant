"""MS180–183 report. All tested ceilings, including unsuccessful probes."""
import sys
sys.setrecursionlimit(max(4500,sys.getrecursionlimit()))
from .z8_mtr_audit import *
from .z8_mtr_slow import groupR
from .z8_mtr_edge import stepcheck
from html import escape
from tools.data_center.storage import atomic_write
from collections import Counter
def locked(p,body):
    b=body.encode('utf-8')
    if p.exists():assert p.read_bytes()==b
    else:atomic_write(p,b)

def dashboard(sheet,data):
    start="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>MS180–183 · 三仓等风险晋升复核</title><style>
    body{max-width:1080px;margin:auto;background:#f3f5f4;color:#19353d;font:16px/1.75 system-ui,sans-serif;padding:35px 4%}
    h1{font-size:clamp(27px,4vw,40px);letter-spacing:-.02em}h2{font-size:23px;margin:35px 0 8px}
    section{background:white;padding:14px 19px;border-radius:12px;border:1px solid #d6dfdf;overflow:auto;margin:16px 0}
    select{font:inherit;background:white;border:1px solid #9cb1b9;border-radius:7px;margin:4px;padding:5px 10px}
    th,td{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;border-bottom:1px solid #e0e5e3;padding:8px 10px}
    th{color:#637681} td:first-child,th:first-child{position:sticky;left:0;background:white;text-align:left;color:#126054}
    table{font-size:14px;width:100%;border-collapse:collapse}b,small{color:#116156}svg{min-width:660px;width:100%}.warn{color:#a3402b}

    body{max-width:1180px} .ctrl{display:flex;align-items:center;flex-wrap:wrap;gap:10px}
    label{font-size:14px;color:#284b4a}.legend{display:flex;flex-wrap:wrap;gap:18px;font-weight:600}
    .stats{display:grid;grid-template-columns:repeat(3,1fr);background:#f3f7f8;gap:16px;padding:16px 18px;margin:12px 0;border-radius:8px}
    .stats span{font-size:14px;color:#526870}.stats strong{display:block;font-size:22px;white-space:nowrap}
    .note{font-size:14px;color:#526870}svg text{font-size:14px;fill:#496061}h1{margin:4px 0 10px} .big{font-size:17px;font-weight:600}
    @media(max-width:700px){.stats{grid-template-columns:1fr}.stats strong{font-size:19px}}
    </style>
    <small>Z8　 /　MS180–183　 /　三仓历史研究</small>
    <h1>提高增强上限后，Calmar 在哪里回落？</h1>
    <section><div class="ctrl">
    <label>比较口径<select id="basis"><option value="risk">等风险</option><option value="raw">原倍率</option></select></label>
    <label>成本<select id="cost"><option value="low">双档取低</option><option value="main">主成本</option><option value="stress">压力成本</option></select></label>
    <label>观察期<select id="phase"><option value="full">全窗</option><option value="design">训练期</option><option value="late">后 487 期</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select></label>
    <label>指标<select id="metric"><option value="cm">Calmar</option><option value="growth">净年化</option><option value="dd">日历最大回撤</option><option value="pressure">常规模型压力峰值</option></select></label>
    </div><div id="legend" class="legend"></div><div id="graph"></div><div id="stats" class="stats"></div>
    <div class="note">横轴为同向增强申请上限。25% 是各分支原点。红色描边表示所选倍率在完整执行段任一成本出现 1.3 倍冲击资金缺口。压力峰值只统计完整执行段，选择其他观察期时不变。净年化、Calmar 取双档较低值，风险指标取较高值。悬停圆点查看明细。</div></section>"""
    js="""const $=x=>document.getElementById(x),colors=['#196f73','#bc6923','#5b57a0'],names=['MS177C → MS180C','MS178D → MS181D','MS179X → MS182X'];
    function draw(){
      const [u,c,ph,metric]=['basis','cost','phase','metric'].map(id=>$(id).value);
      const negative=['pressure','dd'].includes(metric),unit=metric=='cm'?'':'%',factor=unit?100:1;
      const fmt=n=>(n*factor).toFixed(unit?2:4)+unit;
      const compare=q=>{let x=q[metric];return c=='low'?(negative?Math.max(...x):Math.min(...x)):x[c=='main'?0:1]};
      let groups=[0,1,2].map(i=>points.filter(q=>q.family==i&&q.mode==u&&q.phase==ph).map(q=>({...q,y:compare(q)})));
      let all=groups.flat(),mx=Math.max(...all.map(q=>q.cap)),vals=all.map(q=>q.y);if(metric=='pressure')vals.push(1);
      let step=Math.max(.001,Math.max(...vals)-Math.min(...vals)),lo=Math.min(...vals)-step*.1,hi=Math.max(...vals)+step*.13;
      const X=v=>96+874*(v-25)/(mx-25),Y=v=>20+282*(hi-v)/(hi-lo);
      $('legend').innerHTML=names.map((n,i)=>'<span style="color:'+colors[i]+'">'+n+'</span>').join('');
      let s='<svg viewBox="0 0 1020 350" role="img" aria-label="增强上限与目标指标的关系">';
      for(let j=0;j<=5;j++){
        let y=lo+(hi-lo)*j/5;
        s+='<path d="M96 '+Y(y)+' H970" stroke="#e0e9eb"/><text text-anchor="end" x="87" y="'+(Y(y)+5)+'">'+fmt(y)+'</text>'
      }
      for(let j=25;j<=mx;j+=mx>85?10:5)s+='<text x="'+X(j)+'" y="331" text-anchor="middle">'+j+'%</text>';
      if(metric=='pressure')s+='<path d="M96 '+Y(1)+' H970" stroke="#ae3333" stroke-dasharray="6 4"/>';
      let info='';
      groups.forEach((g,i)=>{
        s+='<polyline fill="none" stroke="'+colors[i]+'" stroke-width="2.5" points="'+g.map(q=>X(q.cap)+','+Y(q.y)).join(' ')+'"/>';
        g.forEach(q=>{s+='<circle cx="'+X(q.cap)+'" cy="'+Y(q.y)+'" r="5" fill="'+colors[i]+'" stroke="'+(q.alert?'#be2020':'#fff')+'" stroke-width="2"><title>MS'+q.key+'　'+q.cap+'%　'+fmt(q.y)+(q.alert?'　出现资金缺口':'')+'</title></circle>'});
        let best=[...g].sort((a,b)=>negative?a.y-b.y:b.y-a.y)[0];
        info+='<div><span>'+names[i]+(negative?'　最低':'　最高')+'</span><strong style="color:'+colors[i]+'">'+best.cap+'%　'+fmt(best.y)+'</strong></div>'
      });
      $('graph').innerHTML=s+'</svg>';$('stats').innerHTML=info
    }
    for(const id of ['basis','cost','phase','metric'])$(id).onchange=draw;draw();"""
    return start+''.join(sheet)+'<script>const points='+json.dumps(data,separators=(',',':'))+';'+js+'</script></html>'

def report():
    folders=[*parentsN,home/"09b-neighbor",stepcheck,lagR,auditN,*[pathN(j) for j in variantsR()if j not in shortlist]]
    assert all(check(f)for f in folders)
    md=['# MS180–183 · 三仓增强上限与 Calmar 拐点'];sheet=[]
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
    label=lambda j:'MS'+j
    ev=lambda n:table(evidence,n)
    get=lambda n:table(auditN,n)
    ref=[q for q in ev('metrics')if q['ref']!=P];mom=pick(ev('metrics'),ref=P)
    eff=ev('effect25'); usage=pick(ev('usage'),phase='full')
    rec=read(auditN/'results.json')['results']
    curves=[];summary=[]
    def rate(j):return str(round(spec(j).cap*100))+'%'
    def field(j,m,p,col):return [num(only(ref,key=j,series=m,phase=p,cost=c),col) for c in costs]
    def pointsOf(j,i):
        for u0 in ['raw','risk']:
            press=[num(only(eff,key=j,cost=c,series=u0),'peak')for c in costs]
            for ph in ('full','design','late','pre','post'):
                curves.append(dict(key=j,cap=round(spec(j).cap*100),phase=ph,mode=u0,family=i,cm=field(j,u0,ph,'calmar'),growth=field(j,u0,ph,'cagr'),dd=field(j,u0,ph,'dd'),pressure=press,alert=max(press)>=1.))
    def line(j,ph='full',how='risk'):
        q=pick(ref,key=j,phase=ph,series=how)
        return [label(j),rate(j),*vals(q,[('cagr','.2%'),('dd','.3%'),('calmar','.3f')]),low(q),*vals(q,[('sortino','.3f'),('relative','+.3%')])]
    cols=['上限','净年化','日历回撤','两档 Calmar','较低值','索提诺','对正式终值']
    finals=list(dict.fromkeys([*controls,*elected(),*shortlist]))
    ladders=[[par,*rungkeys(i)]for i,par in enumerate(anchors)]
    def lc(j,mode,ph='full'):return min(field(j,mode,ph,'calmar'))
    def topkey(li,u0):return max(li,key=lambda j:lc(j,u0))
    for i,lineup in enumerate(ladders):
        for j in lineup:pointsOf(j,i)
        rawPeak=topkey(lineup,'raw');riskPeak=topkey(lineup,'risk')
        clear=[j for j in lineup if all(only(eff,key=j,cost=c,series=mode)['hits']=='0'for c in costs for mode in ['raw','risk'])]
        summary.append([label(lineup[0]),rate(lineup[-1]),rate(rawPeak),format(lc(rawPeak,'raw'),'.4f'),rate(riskPeak),format(lc(riskPeak,'risk'),'.4f'),rate(clear[-1])if clear else '无',label(elected()[i])])
    say('开发期预先锁定的最终复核对象为 '+label(k)+'，对应同向增强上限 '+rate(k)+'，量化验收'+rec['verdict']+'。全窗较低 Calmar 的最高读数用于定位拐点，资金超限记录保留。实际账户杠杆、正式策略及检阅不变。')
    say('2021-05-03 至 2026-12-10 共 1,409 个共同收益期。前 109 期共用原代理，2021-10-06 起按 75,000 U 固定规模模拟 1,300 期。按净收益复合，指数年化不能直接外推实际账户容量。数字依次为主成本／压力成本，10／30 基点及原有借贷、资金费和调拨。采用原纽约收盘和 UTC 20 点加密日切，成交及分钟估值只用于执行与压力。全部历史已见。')
    head('一　三个分支的上限在哪里')
    tbl(['起点','最后一档','原峰值档','原低 Calmar','配平峰值档','配平低 Calmar','常规未触线最高档','开发代表'],summary)
    say('基础倍率固定为 1.075。提高的是 63、252 期都支持同一核心时的增强申请。原三条路径从 25% 起，分歧仍为 15%，同一核心全额获批的理论倍率上界为 1.075 乘以一加增强上限，只作用在原有申请上。保留实仓、净结转、在途、第三仓占用、单日 5 点增强调速、原风险审批和硬限制。按此前规则取两成本共同收盘 Calmar 的较低值，回撤另用包含周末的日历净值。')
    say('每轮从 25% 起以 5 个百分点为步长。某档如果刷新截至当档的原倍率或等风险较低 Calmar 纪录，即重置该段计数。开发段第一次连续两档均未刷新后不再获得入选资格。全窗只用于确认是否还要向上试探。两种口径均连续两档未创新高才停。该判据定位沿本次步长的拐点，无法证明更远处没有其他峰值。先触及压力线的更高档只用于识别边界。')
    say('前 922 期截至 2024-12-31 单独匹配各成本下的净日收益波动。高侧降低倍率至相对误差不超过 0.5%，最多四次迭代，按误差最小选取。在其余阶段和压力情景锁定倍率。常规未触线档要求全窗正常回放的原与配平两种口径、两档成本均无 1.3 倍资金缺口。其他情景另列。')
    for n,li in enumerate(ladders):
        head(['二　MS180C · 第三仓清仓期按剩余风险折扣','三　MS181D · 第三仓缩减期共享风险','四　MS182X · 第三仓清仓期直接审批'][n])
        meta=read(rounds[n]/'results.json')['results']
        say('含 25% 起点的开发期最优为 '+label(meta['best'])+'。本轮新增档位进入复核的是 '+label(meta['selected'])+'。训练排名先比较资金缺口和匹配有效性，再依次比较等风险、原倍率下的较低 Calmar 和索提诺。开发期锁定后不按全窗最高值更换。')
        show=[]
        for j in li:
            q=only(table(rounds[n],'frontier'),key=j)
            show.append([label(j),rate(j),'开发' if int(q['eligible'])else '仅诊断',*[format(num(q,h),'.4f')for h in ['raw','risk','rawFull','riskFull']],format(num(q,'rawPeak'),'.3%'),format(num(q,'riskPeak'),'.3%'),dual(eff,'over','.0f',key=j,series='raw'),dual(eff,'atCap','.0f',key=j,series='raw')])
        tbl(['版本','上限','使用','开发原','开发配平','全窗原','全窗配平','原压力峰值','配平压力峰值','实批超25%期','实批触顶期'],show)
        tbl(['原方案',*cols],[line(j,'full','raw')for j in li])
        tbl(['等风险','匹配倍率','训练波动误差','年化','日历回撤','较低 Calmar','对该分支25%终值','对25% Calmar 差','压力缺口日'],[[label(j),'／'.join(format(float(fit(c,j)['scale']),'.5f')for c in costs),'／'.join(format(float(fit(c,j)['gap']),'.3%')for c in costs),*vals(ref,[('cagr','.2%'),('dd','.3%')],series='risk',phase='full',key=j),format(lc(j,'risk'),'.4f'),*vals(ev('same'),[('relative','+.2%'),('excessCM','+.4f')],key=j,series='risk',phase='full'),dual(eff,'hits','.0f',key=j,series='risk')]for j in li])
    head('五　精简能保住哪些收益')
    source=read(rounds[3]/'results.json')['results']['parent']
    say('三轮新增档位的开发代表中先选 '+label(source)+'。MS183V 仅把分歧期的 15% 请求改为各 7.5%，删除按需求分流。MS183X 在有未平第三仓时只保留目标归零的直接审批，去掉预折扣。MS183U 同时做两项改动。持有资格和实际交易库存继续独立。')
    say('同等安全条件下，要求训练期原倍率和配平两档的 Calmar 各保留至少 99.5%，年化最多少 0.5 点、回撤最多深 0.1 点。满足时先选联合、再选直接审批、最后选均分。规则和经济路径一致的对照只计一次。')
    active=list(dict.fromkeys([source,*shortlist]))
    tbl(['精简比较 · 等风险',*cols],[line(j)for j in active])
    tbl(['精简比较 · 原倍率',*cols],[line(j,'full','raw')for j in active])
    head('六　跨阶段与实际敞口')
    say('2025-09-05 收盘为 HYPE 分界，前 1,091 期、后 318 期。只重置评价高水位，不切断持仓、资金及未平义务。两个市场阶段不等同于同一时期的成分因果实验。')
    for ph,title in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE'),('late','后 487 期')]:
        tbl([title+' · 等风险',*cols],[line(j,ph,'raw' if j==B else 'risk')for j in finals])
    tbl(['原倍率','净值倍数','10% 次数','15% 次数','20% 次数','20% 天数','最长回撤天数','最差日','尾 5% 均损','上涨捕获','夏普','年换手'],[[label(j),*vals(ref,[('multiple',',.1f'),('n10','.0f'),('n15','.0f'),('n20','.0f'),('d20','.0f'),('longest','.0f'),('worst','.2%'),('tailLoss','.2%'),('upcapture','.2%'),('sharpe','.2f'),('turn','.2f')],key=j,series='raw',phase='full')]for j in finals])
    tbl(['执行段','双核平均名义','峰值名义','目标峰值','实批最高加密','实批最高半导体','联合拒绝期','总成交率','减仓成交率','费用 U','调拨 U','资金费 U'],[[label(j),*vals(usage,[('meanHeld','.2%'),('maxHeld','.2%'),('maxTarget','.2%'),('cmax','.3f'),('smax','.3f'),('clipped','.0f'),('fill','.2%'),('reduce','.2%'),('fees',',.0f'),('transfer',',.0f'),('funding',',.0f')],key=j)]for j in finals])
    say('实批倍率为增强容量审核后的比例，后续仍会通过仓龄、组合保证金与成交约束。双核名义为七腿绝对值求和，不包括第三仓，不等于穿透杠杆工具后的方向风险。')
    money=pick(ev('money'),phase='full',series='risk',ref=P);cash=pick(ev('reserve_pair'),phase='full',series='risk',ref=P)
    tbl(['对 MS168C','加密差 U','半导体差 U','第三仓差 U','等名义终值差','等预留终值差','预留残差'],[[label(j),*vals(money,[('coin','+,.0f'),('semiDelta','+,.0f'),('thirdDelta','+,.0f'),('relative','+.3%')],key=j),*vals(cash,[('fixedReserve','+.3%'),('residual','.1e')],key=j)]for j in finals if j not in ctrl])
    say('现金额按固定执行规模相加。等名义按各仓平均名义比率缩放母版净贡献。同预留按候选每期可用核心份额乘以母版每单位核心净收益，保持原第三仓贡献。两项只作归因，不作晋升否决。')
    head('七　成交压力与额外核对')
    scen=both(pressureN,'scenes')
    names=['常规','组合晚一期','加密半量','第三仓双向半量','换仓阻塞','去油','第三仓卖出半量','第三仓买入半量']
    for mode,title in [('risk','风险配平'),('raw','原倍率')]:
        v=pick(scen,key=k,series=mode,phase='full')
        tbl([label(k)+' · '+title,'年化','最大回撤','低 Calmar','对正式终值','对母版终值','1.3 倍峰值','缺口日'],[[lab,*vals(v,[('cagr','.2%'),('dd','.3%')],case=tag),low(v,case=tag),*vals(v,[('relative','+.2%'),('vs168','+.2%'),('pressure','.4%'),('hits','.0f')],case=tag)]for tag,lab in zip(priority,names)])
    un=pick(get('union'),phase='full')
    tbl(['情景','方案','倍率','1.3倍峰值','1.3倍超限日','1.5倍固定本金超限日'],[[title,label(j),lab,*vals(un,[('peak','.3%'),('hits','.0f'),('heavy','.0f')],scope=cap,key=j,series=typ)]for cap,title in [('standard','六标准'),('all','含单侧八项')]for j in [B,P,k]for typ,lab in [('raw','原'),('risk','配平')]])
    say('1.3 倍不利冲击覆盖分档保证金、审批、在途、先买和同分钟先买上界。包括加密 52%、行业杠杆工具 58.5%、SPY 19.5%、第三仓 45% 跌幅及 15% 维持要求。六标准情景不含最后两种单侧半量。1.5 倍仅为固定本金比较。按日期合并计数，100% 为模型资金线，不能直接估算实盘强平概率。')
    delay0=both(stepcheck,'delay')
    tbl(['额外延迟一期试验','较低 Calmar','回撤','1.3 倍峰值','峰值日期','缺口日'],[[label(j),low(delay0,key=j),*vals(delay0,[('dd','.3%'),('pressure','.4%')],key=j),'／'.join(only(delay0,cost=c,key=j)['day']for c in costs),dual(delay0,'hits','.0f',key=j)]for i in range(3)for j in [anchors[i],*rungkeys(i)[:2]]])
    say('上表仅补三分支的 25%、30%、35% 原倍率同延迟情景，不参与重新选型。单日上限升高后，旧有高增强可能在两票分歧时尚未回落。风险仍按全部真实模拟库存和义务计算。')
    near_rows=both(home/'09b-neighbor','boundary')
    tbl(['邻档追加复核','上限','执行','原低 Calmar','1.3 倍峰值','缺口日'],[[label(j),format(num(only(near_rows,key=j,case=sc0,cost='main'),'cap'),'.1%'),title,low(near_rows,key=j,case=sc0),*vals(near_rows,[('pressure','.3%'),('hits','.0f')],key=j,case=sc0)]for j in nears for sc0,title in [('normal','常规'),('single','晚一期')]])
    say('邻档原有参数及正常路径保持不动。看到净值后追加分钟压力检验。32.5% 在原倍率晚一期触线。首轮追加诊断因列名重复未完成，09b 更名后复核。仅用于定位边界，不改变预先选定的代表。')
    slow=pick(both(lagR,'slow'),series='risk',case='slow')
    for ph,title in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]:
        tbl(['第三仓卖出半量 · '+title,'年化','回撤','低 Calmar','对自身正常','对正式','对 MS168C','对同结构25%','资金缺口日'],[[label(j),*vals(slow,[('cagr','.2%'),('dd','.2%')],key=j,phase=ph),low(slow,key=j,phase=ph),*vals(slow,[('own','+.2%'),('relative','+.2%'),('vsParent','+.2%'),('vs25','+.2%'),('hits','.0f')],key=j,phase=ph)]for j in groupR()])
    say('卖出半量指贯穿历史执行段每次卖出只按一半处理，同次不提前使用预计卖款。自比列表示各路径相对其常规成交的损失，其余收益差按同情景对比。该压力情景不是单次未成交的预测。')
    head('八　抗过拟合与反证')
    val=both(checksN,'test')
    who={'183N1':'上限 −2.5 点','183N2':'上限 +2.5 点','183May':'两日回原版','expand':'扩展重选','roll':'滚动重选','main1':'撤主最佳','main3':'撤主前三','stress1':'撤压最佳','stress3':'撤压前三'}
    for ph,name in [('full','全窗'),('post','有 HYPE')]:
        lines=[]
        for tag,title in who.items():
            use='walk' if tag in ('expand','roll')and ph=='full'else ph
            data=pick(val,phase=use,case=tag)
            if data:lines.append([title,*vals(data,[('steps','.0f'),('cagr','.2%'),('dd','.3%'),('baseDD','.3%'),('relative','+.3%'),('excessCM','+.3f')])])
        tbl([name+'，原倍率','全窗切换配置期','年化','回撤','对照回撤','终值差','Calmar 差'],lines)
    say('两日指 2026 年 5 月 12 日和 15 日。两日只把新增杠杆规则切回原版，保留正式半导体分步。撤段保留后续组合状态和所有行情，不直接删除收益。扩展与滚动从 504 期训练开始，隔 21 期，每 126 期重选，首表对比后 884 期。重选含两个基准、三条原25%母版与每条分支的30%和35%档，各路径均预设，完整规则家族来自已见历史，时序结果属于条件诊断。')
    tbl(['时间重选','训练截止','执行始','执行止','选择'],[[v['method'],v['lock'],v['first'],v['last'],label(v['choice'])]for v in table(checksN,'walk')])

    v0=pick(val,phase='full',typ='parent')
    tbl(['撤回至母版','年化','回撤','相对 MS168C 终值','Calmar 差'],[[who[q[7:]],*vals(v0,[('cagr','.2%'),('dd','.3%'),('relative','+.3%'),('excessCM','+.4f')],case=q)]for q in sorted({v['case']for v in v0})])
    say('撤回及时间重选按原倍率，不得充当配平后收益。两成本在不同区段选出贡献最大的事件时，先各自选择，再按两种成本交叉重算。重合的撤回序列不重复计票。')
    def official(x):return [v for v in x if v['ref']!=P]
    for key0 in [k,P]:
        con=pick(official(ev('concentration')),key=key0)
        tbl([label(key0)+' 分组','正段','负段','有效正段','最大占比','前三占比','负对数增量和'],[[q+' '+name,*vals(con,[('positive','.0f'),('negative','.0f'),('effective','.2f'),('top1','.2%'),('top3','.2%'),('negative_sum','+.4f')],series=v,basis=b)]for v,q in [('raw','原'),('risk','配平')]for b,name in [('events','14 段'),('fixed','63 期'),('year','年度')]])
        win=pick(official(ev('windows')),key=key0);starts=pick(official(ev('anchors')),key=key0)
        def winratio(v,ph,w,tail):
            return '／'.join(q['wins']+'胜'+q['count']+'窗'for q in pick(win,series=v,phase=ph,width=str(w),tail=str(tail)))
        def passratio(v,ph,w):
            rs=pick(starts,series=v,phase=ph,width=str(w))
            return format(num(rs[0],'rate'),'.2%')if rs else '不足'
        tbl([label(key0)+' 区段','长度','首对齐','尾对齐','双档达标起点占比'],[[lab+title,w,winratio(v,ph,w,0),winratio(v,ph,w,1),passratio(v,ph,w)]for v,lab in [('raw','原'),('risk','配平')]for ph,title in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]for w in [126,252]])
    say('每种对齐至少四个不重叠窗，要求两档 Calmar 胜率均至少 60%。318 期的有 HYPE 段不足以单独证明跨周期稳定性。不同起点互相重叠。')
    pbo=get('pbo')
    tbl(['试验家族','分段','累计','去重','六块 PBO','八块 PBO'],[[fam,title,r['total'],r['unique'],format(num(only(pbo,scope=f,phase=ph,blocks='6'),'pbo'),'.2%'),format(num(r,'pbo'),'.2%')]for fam,f in [('本轮','local'),('累计','union')]for ph,title in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE'),('late','后 487 期')]for r in pick(pbo,scope=f,phase=ph,blocks='8')])
    say('两对照、三母版和新增版本含邻档构成局部家族。历史 707 条加本轮 '+str(len(variantsR())+2)+' 条，双档净收益联合去重。以各原方案低 Calmar 计算 PBO。未逐折重建全部训练配平和条件式选择，PBO 仅为历史诊断。未完成的两项早期试验不虚构净值，累计族 DSR 按 '+str(len(variantsR())+711)+' 项校正。代表自相关修正 DSR 为 '+dual(get('dsr'),'adjusted','.4%',key=k,scope='union',phase='full')+'，衡量单条策略绝对表现，不能证明相对优势。')
    boot=pick(official(ev('sampling')),series='risk',key=k)
    tbl(['锁定代表配对抽样','块长','终值差 2.5% 分位','中位','97.5% 分位','双正比例'],[[name,w,*vals(boot,[('low','+.2%'),('mid','+.2%'),('high','+.2%')],phase=ph,width=str(w)),format(num(only(boot,cost='main',phase=ph,width=str(w)),'joint'),'.2%')]for ph,name in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]for w in [63,126]])
    say('同步循环抽取两成本相对对数收益 5,000 次，不重跑策略选模。原14段撤回、年度、全起点对齐和分仓费用详见附件。')
    gates=get('gates')
    tbl(['验收项','结果','要求'],[[q['item'],q['status'],q['rule']]for q in gates])


    head('九　结论与追溯')
    say('本轮高档压力超限仍保留。停止规则对有限历史和步长有效，开发段胜出者与事后峰值不能互换。原倍率与配平倍率列作独立比较。交易系统和实盘账户均未改变。')
    versions=refs4|idsN|{j:diag(j) for j in variantsR()}|{j+'-risk':diag(j+'-risk')for j in variantsR()}|{'parent-'+j:x for j,x in read(checksN/'protocol.json')['parameters']['detail']['parentIds'].items()}
    tbl(['方案','冻结编号'],[[j,v]for j,v in versions.items()])
    locked(home/'report.md','\n\n'.join(md)+'\n')
    locked(cat/'MS183.html',dashboard(sheet,curves))
    seals={p.name:z.verify(p)for p in folders}
    z.write_frozen(home/'state.json',dict(version='MS180-183@0.1.0',goal='三轮提高增强上限并按 Calmar 定位拐点，一轮精简',baseline=appointed.ID,anchors=anchors,registry=versions,selected=k,rounds=elected(),evaluation=rec,asof=dates[-1],gates=get('gates'),history='已见',orders=False,promoted=False,seals=seals,frontier=summary,stop=[read(p/'results.json')['results']for p in rounds],next='保留原版，独立检验压力触线前的杠杆余量与延迟风险'))
    z.write_frozen(cat/'MS183.binding.json',dict(seals=seals,report=digest(home/'report.md'),state=digest(home/'state.json'),html=digest(cat/'MS183.html'),code=digest(Path(__file__)),file=Path(__file__).name))
    print('report',digest(home/'report.md'))
if __name__=='__main__':report()
