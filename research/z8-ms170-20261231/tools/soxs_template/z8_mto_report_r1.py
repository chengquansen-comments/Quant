"""MS170–172. Reproducible read-only three-sleeve review."""
from .z8_mto_detail import *
from .z8_mto_lag import bench, candidate
from tools.data_center.storage import atomic_write
from html import escape
def locked(p,body):
    b=body.encode('utf-8')
    if p.exists():assert p.read_bytes()==b
    else:atomic_write(p,b)
def dashboard(sheet):
    curves={};seq=[];seen={}
    def put(key,x):
        values=np.log(x['nav']).round(7)
        sig=values.tobytes()
        if sig not in seen:
            seen[sig]=len(seq);seq.append(values.tolist())
        curves[key]=seen[sig]
    for c in costs:
        for use in ('raw','risk'):
            for j in trials:
                put(j+c+use,pair_path(c,j,False,use))
                put('ref'+j+c+use,pair_path(c,j,True,use))
            put(P+c+use,pair_path(c,P,False,use))
            for sc in ['slow','entry','half3']:
                for j in [B,P,subject()]:
                    put(j+c+use+sc,bench(c,j,use,sc) if j in ctrl else candidate(c,j,sc,use))
    start="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>MS170–172 · 三仓等风险晋升复核</title><style>
    body{max-width:1080px;margin:auto;background:#f3f5f4;color:#19353d;font:16px/1.75 system-ui,sans-serif;padding:35px 4%}
    h1{font-size:clamp(27px,4vw,40px);letter-spacing:-.02em}h2{font-size:23px;margin:35px 0 8px}
    section{background:white;padding:14px 19px;border-radius:12px;border:1px solid #d6dfdf;overflow:auto;margin:16px 0}
    select{font:inherit;background:white;border:1px solid #9cb1b9;border-radius:7px;margin:4px;padding:5px 10px}
    th,td{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;border-bottom:1px solid #e0e5e3;padding:8px 10px}
    th{color:#637681} td:first-child,th:first-child{position:sticky;left:0;background:white;text-align:left;color:#126054}
    table{font-size:14px;width:100%;border-collapse:collapse}b,small{color:#116156}svg{min-width:660px;width:100%}.warn{color:#a3402b}
    </style><small>Z8　三仓研究　／　MS170–172　／　只读历史复核</small><h1>第三仓退出延迟，会错过多少增强机会？</h1>
    <section><b>三仓对照</b><select id="variant"><option>172A</option><option>170W</option><option>170G</option><option>171P2</option><option>171R</option><option>171J2</option><option>172U</option><option value="slow">卖出半量 · 172A</option><option value="entry">买入半量 · 172A</option><option value="half3">双向半量 · 172A</option></select><select id="ref"><option value="157T">正式 MS157T</option><option value="168C">母版 MS168C</option></select>
    <select id="basis"><option value="risk">等风险</option><option value="raw">原方案</option></select>
    <select id="scope"><option value="full">全窗</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option><option value="design">前922期</option><option value="late">后487期</option><option value="may">2026年5月</option></select>
    <select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select>
    <select id="mode"><option value="rel">相对终值差</option><option value="dd">收盘回撤</option></select>
    <div id="readout"></div><div id="graph"></div><small>区段重置高水位，图中为纽约共同收盘。表格日历回撤还包含周末。等风险时按各自训练期配平，与候选对应的正式对照倍率可能不同。</small></section>"""
    js="""const $=x=>document.getElementById(x);
    function render(){
      const [l,h]=spans[$('scope').value],c=$('cost').value,dd=$('mode').value=='dd',id=$('variant').value,k=['slow','entry','half3'].includes(id)?'172A':id;
      const b=$('ref').value,trail=c+$('basis').value+(id==k?'':id);
      const lookup=(j)=>vectors[series[j+trail]];
      let base=lookup(b=='157T'&&id==k?'ref'+k:b),trial=lookup(k),list=[];
      for(const u of dd?[base,trial]:[trial]){
        let peak=u[l];let v=u.slice(l,h+1).map((x,j)=>{peak=Math.max(x,peak);return Math.expm1(dd?x-peak:x-u[l]-base[l+j]+base[l])*100});
        list.push({v:v,col:u===base?'#176d79':'#ae4527',key:u===base?'MS'+b:'MS'+k});
      }
      $('readout').innerHTML=list.map(q=>'<b style="color:'+q.col+'">'+q.key+' '+(dd?Math.min(...q.v):q.v.at(-1)).toFixed(3)+'%</b>').join('　');
      const z=list.flatMap(q=>q.v),lo=Math.min(-.1,...z),hi=Math.max(.1,...z),X=i=>72+840*i/(h-l),Y=v=>15+215*(hi-v)/(hi-lo);
      let s='<svg viewBox="0 0 980 267" role="img" aria-label="历史风险校准回放">';
      for(let n=0;n<5;n++){let y=lo+(hi-lo)*n/4,j=Math.round((h-l)*n/4);s+='<path d="M72 '+Y(y)+' H912" stroke="#e4e9e7"/><text x="1" y="'+(Y(y)+4)+'" font-size="13">'+y.toFixed(2)+'%</text><text x="'+X(j)+'" y="254" font-size="13" text-anchor="middle">'+dates[l+j]+'</text>'}
      s+='<path d="M72 '+Y(0)+' H912" stroke="#74888d" stroke-dasharray="4 3"/>';
      for(const q of list)s+='<polyline fill="none" stroke="'+q.col+'" stroke-width="1.7" points="'+q.v.map((v,i)=>X(i).toFixed(1)+','+Y(v).toFixed(2)).join(' ')+'"/>';
      $('graph').innerHTML=s+'</svg>'
    }for(const k of ['cost','scope','mode','variant','basis','ref'])$(k).onchange=render;render();"""
    return start+''.join(sheet)+'<script>const series='+json.dumps(curves)+',vectors='+json.dumps(seq,separators=(',',':'))+',spans='+json.dumps(dict(segments,may=[dates.index('2026-04-30'),dates.index('2026-06-01')]))+',dates='+json.dumps(dates)+';'+js+'</script></html>'

def report():
    folders=[*parentsN,clockO,lagO,detail,auditN]
    assert all(check(p)for p in folders)
    md=['# MS170–172 · 双周期共振与第三仓回收'];sheet=[]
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
    k=subject();assert k=='172A'
    ev=lambda name:table(evidence,name)
    get=lambda name:table(auditN,name)
    mt=ev('metrics');memo=ev('money')
    label=lambda j:'MS'+j
    def official(rows):return [r for r in rows if r['ref']!=P]
    def mother(rows):return pick(rows,ref=P)
    main0=official(mt)
    def mainrow(j,ph='full',mode='raw'):
        q=pick(main0,key=j,series=mode,phase=ph)
        return [label(j),*vals(q,[('cagr','.2%'),('dd','.3%'),('n20','.0f'),('d20','.0f')]),low(q),*vals(q,[('sortino','.3f'),('relative','+.3%')])]
    cols=['净年化','日历最大回撤','20% 次数','20% 天数','低 Calmar','索提诺','对正式终值']
    say('保留正式 MS157T 与研究母版 MS168C。精简代表 MS172A 在两档成本和两段成分期都超过正式版终值，但配平后的压力成本收益与 Calmar 仍输给母版。强行提前卖出第三仓的代价尤其大。优先解决的是已发出退出要求后，未平余量连续占用本金会怎样影响双核恢复。')
    say('研究范围为 2021-05-03 至 2026-12-10，1,409 个共同收益期。前 109 期共用日级代理，2021-10-06 起按 75,000 U 固定执行规模重放 1,300 期。净收益复合，年化不代表实盘复投容量。主／压力成本 10／30 基点，仍含原资金费、调拨和借贷。沿用纽约收盘和 UTC 20 点加密日切，下一窗口执行。分钟仅用于成交与压力。冻结历史上游份额与基础许可，重算投资组合的库存、资金、审批与执行。所有历史均已见。')
    head('一　先把强度、申请和实批分开')
    say('用 63、252 个共同期的两张倒波动配置票，分别将加密份额 p 变换成 x＝2p−1。正数支持加密，负数支持半导体，绝对值表示两仓相对波动差异。两票不同向时共振强度为零。两票同向时，母版给满 10 个百分点的额外预算。新规则在既有的 15% 上增加 10 点乘以强度。该量表达配额意见，不能当成价格上涨概率。')
    say('双核基础倍率 1.075，半导体 1.2／1.4 分步、加密成分资格、第三仓 84／105／126 持有资格及交易时钟不变。只在可用资金已归还时提出增强，仍以已有实批量及净名义约束增长。单仓倍率和双核新增增强名义每期最多增加 5 点。强制防守优先，旧仓和未成交卖单继续占用。')
    tbl(['轮次','版本','可用额度或回收规则'],[
        ['母版','MS168C','两票严格同向 25%，其余 15%，分歧按原申请名义分配'],
        ['提升一','MS170W','同向取两张票绝对强度中较弱一张'],
        ['提升一','MS170G','同向取两张票绝对强度的几何平均'],
        ['提升二','MS171P2','170G 加被动归还，只从最多 2.5 点未承诺预留中按强度收回'],
        ['提升二','MS171R','170G 加主动回收，先停加，再按实际需求与分步上限取小'],
        ['提升二','MS171J2','两种回收合并，旧仓与已承诺资金仍占用'],
        ['精简','MS172A','同向强度取算术平均，去掉额外回收和持续计数'],
        ['精简','MS172U','保留几何强度，按两期份额均值直接分配，去掉分歧时的需求分流']])
    say('主动与被动回收均要求双核有原三期回收需求且两票同向。主动版要求原席位仍有实仓，首次最多下调 2.5 点乘强度，持续确认后 5 点乘强度。原退出若更严格直接保留。取消计划新增和压低已有持仓分别记账，不能将取消的买入算成卖出成交。')
    demand=pick(ev('demand'),phase='full')
    tbl(['执行段','可申请期数','其中同向期','平均申请增强','实批超过 15% 期','多收预留期','额外减存量期','平均预留'],[[label(j),*vals(demand,[('free','.0f'),('positive','.0f'),('meanBid','.2%'),('extra','.0f'),('cashCount','.0f'),('saleDays','.0f'),('reserve','.2%')],key=j)]for j in trials])
    strengthTable=table(detail,'strength')
    tbl(['几何强度分组','训练上界，主／压','同向可用期','MS168C 实批','MS170G 实批','MS172A 实批','172A 对母版次期净差 U'],[[j,dual(strengthTable,'ceiling',phase='full',key=k,bin=str(j)),dual(strengthTable,'n','.0f',phase='full',key=k,bin=str(j)),*[dual(strengthTable,'mean',phase='full',key=m,bin=str(j))for m in [P,'170G',k]],dual(strengthTable,'net','+,.0f',phase='full',key=k,bin=str(j))] for j in range(1,5)])
    say('以母版无资金占用、两票同向日的训练期强度四分位分层，每期实批取两仓较大增强比例。实批受前期许可延续、原调速和总压力约束。净差包含既有库存反馈，只作事后描述。')
    head('二　等风险与双成本 Calmar')
    tr=table(rounds[-1],'summary')
    tbl(['前 922 期','原低 Calmar','配平低 Calmar','配平年化','配平回撤','压力峰值'],[[label(j),low(tr,key=j,series='raw'),low(tr,key=j,series='risk'),*vals(tr,[('cagr','.2%'),('dd','.3%'),('stressMax','.3%')],key=j,series='risk')]for j in trials])
    say('截至 2024-12-31，先比较资金缺口日和配平有效性，再按等风险较低 Calmar、原版较低 Calmar、较低索提诺选取。第一轮为 MS170G，第二轮为 MS171P2。合并训练得分仍以 MS170G 较高，MS172A 达到双档 Calmar 保留 99.5%、年化最多降低 0.5 点、回撤至多加深 0.1 点的精简要求。相近优先采用少状态版本。入选只代表进入复核。')
    tbl(['原倍率全窗',*cols],[mainrow(j)for j in [B,P,*trials]])
    qfit=[fit(c,j)for c in costs for j in [P,*trials]]
    tbl(['等风险全窗','候选倍率','正式倍率','训练误差','主压年化','日历回撤','主压 Calmar','较低值','对正式终值','对母版终值'],[[label(j),*vals(qfit,[('scale','.6f'),('base','.6f'),('gap','.3%')],key=j),*vals(main0,[('cagr','.2%'),('dd','.3%'),('calmar','.3f')],key=j,series='risk',phase='full'),low(main0,key=j,series='risk',phase='full'),dual(main0,'relative','+.3%',key=j,series='risk',phase='full'),dual(mother(mt),'relative','+.3%',key=j,series='risk',phase='full') if j!=P else '基准'] for j in [P,*trials]])
    say('按两档成本各自的训练期净日收益样本标准差向下匹配，误差容限 0.5%。两版主对照均锚定正式 MS157T，母版沿用先前封存的两档训练倍率。各段重置统计高水位，不重启策略。Calmar 按共同收盘，日历回撤包含周末。')
    for ph,title in [('pre','无 HYPE · 1,091 期'),('post','有 HYPE · 318 期'),('late','锁定后 487 期')]:
        tbl([title+' · 等风险',*cols],[mainrow(B,ph)]+[mainrow(j,ph,'risk')for j in [P,*trials]])
    say('2025-09-05 为 HYPE 实际入篮分界，行情差异和成分效应在时间上重合。不得据此前后拆分直接认定是 HYPE 导致差异。')
    head('三　为什么第三仓退出比买入重要')
    delay=both(lagO,'effects');clog=both(lagO,'results');held=both(lagO,'hold')
    say('对每一版按自己的正常执行计累计终值差。卖出半量指存在减仓时只执行一半，当次不提前复用被占用的本金，独立新买保持原规则。买入半量只减慢新增。联合版保留原第三仓半量机制及原油合约的实际历史报价规则。模拟贯穿整个执行段，不代表单次延误或真实成交概率。')
    tbl(['双向重放一致性','净值最大相对误差','目标最大绝对误差','第三仓最大差'],[[label(j),*vals(both(clockO,'parity'),[('maxNav','.2e'),('maxTarget','.2e'),('maxThird','.2e')],key=j)]for j in ctrl])
    for ph,title in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]:
        tbl([title+' 对自身','仅退出半量','仅买入半量','双向半量','乘法交互','退出影响加密 U','半导体 U','第三仓 U'],[[label(j)+' '+tag,*vals(delay,[('exit','+.2%'),('entry','+.2%'),('both','+.2%'),('interaction','+.2%'),('exitCoin','+,.0f'),('exitSemi','+,.0f'),('exitThird','+,.0f')],key=j,phase=ph,series=typ)]for tag,typ in [('原','raw'),('配平','risk')]for j in [B,P,k]])
    say('交互按联合终值相对倍数除以两个单侧相对倍数之积再减一。只慢卖出既延长旧仓库存，也可能延后换入，因此分解是按执行规则切换的完整组合效应。各仓现金按固定本金计算，无法直接相加为复合终值比例。')
    tbl(['原方案','常规预留','退出半量预留','失去可用日','失去高增强日','新增高增强日','退出半量对自身','同样退出延迟对母版'],[[label(j),*vals(held,[('baseReserve','.2%'),('reserve','.2%'),('blocked','.0f'),('lost','.0f'),('new','.0f'),('exit','+.2%')],key=j,phase='full',series='raw'),dual(clog,'vs168','+.2%',key=j,case='slow',phase='full',series='raw')]for j in list(dict.fromkeys([B,P,k,elected()[0],*groupsN[1]]))])
    blocked=pick(table(detail,'blocked'),series='raw',phase='full')
    tbl(['旧仓未退','受阻日','残仓中位数','残仓 90% 分位','最长连续期','低于 0.1% 日','其中错失高增强','低于 1% 日'],[[label(j),*vals(blocked,[('n','.0f'),('median','.4%'),('p90','.3%'),('fullLongest','.0f')],key=j,band='all'),*vals(blocked,[('n','.0f'),('lost','.0f')],key=j,band='small'),dual(blocked,'n','.0f',key=j,band='under1')]for j in [B,P,k]])
    say('受阻日定义为常规第三仓预留为零、只慢卖出后仍有预留。高增强日要求至少一个核心在组合审批前的增强倍率超过 1.15。小额分组为事后诊断，不是忽略库存的交易阈值。部分成交令接近零的余额反复存在，严格无占用条件放大了这种影响。上述交集天数不能单独证明全部损失来自小额残仓。')
    tbl(['相对 MS170G','只退预留','只限加并减仓','联合','乘法交互'],[[name,*vals(table(detail,'interaction'),[('cash','+.3%'),('exit','+.3%'),('both','+.3%'),('interaction','+.3%')],phase=ph,series='raw')]for ph,name in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE'),('late','后 487 期')]])
    usage=pick(ev('usage'),phase='full')
    tbl(['原方案','平均双核名义','峰值双核名义','增强超过 15% 期','成交率','减仓成交率','费用 U','其中调拨 U','资金费记账 U'],[[label(j),*vals(usage,[('meanHeld','.2%'),('maxHeld','.2%'),('count','.0f'),('fill','.2%'),('reduce','.2%'),('fees',',.0f'),('transfer',',.0f'),('funding',',.0f')],key=j)]for j in [B,P,*trials]])
    cashRows=pick(memo,phase='full',ref=P,series='raw')
    equalRows=pick(ev('reserve_pair'),phase='full',ref=P,series='raw')
    tbl(['对原 MS168C','加密差 U','半导体差 U','第三仓差 U','总差 U','等名义终值差','同预留终值差','同预留同第三仓','预留残差'],[[label(j),*vals(cashRows,[('coin','+,.0f'),('semiDelta','+,.0f'),('thirdDelta','+,.0f'),('total','+,.0f'),('relative','+.2%')],key=j),*vals(equalRows,[('fixedReserve','+.2%'),('pairedCore','+.2%'),('residual','.1e')],key=j)]for j in trials])
    say('同预留现金按候选每期剩余核心份额乘母版每单位核心净贡献，再分别配母版或候选的第三仓净贡献。等名义按各仓平均名义比例缩放母版已实现净贡献。两者属于静态归因，未假设可以在真实盘面重现同样成交，不用于取代等风险比较。')
    head('四　极端情景与审批')
    scnames=['常规','整体延迟一期','加密半量','第三仓双向半量','旧仓阻塞','去油']
    sc=pick(both(pressureN,'scenes'),series='risk',key=k,phase='full')
    tbl(['MS172A 配平','净年化','回撤','对正式终值','对母版终值','对正式 Calmar 差','1.3 倍峰值','超限日'],[[title,*vals(sc,[('cagr','.2%'),('dd','.3%'),('relative','+.3%'),('vs168','+.3%'),('excessCM','+.3f'),('pressure','.4%'),('hits','.0f')],case=q)]for q,title in zip(priority,scnames)])
    un=pick(get('union'),phase='full')
    tbl(['六标准情景','1.3 倍峰值','1.3 倍超限日','1.5 倍固定本金超限日'],[[label(j)+' '+tag,*vals(un,[('peak','.4%'),('hits','.0f'),('heavy','.0f')],key=j,series=typ)]for tag,typ in [('原','raw'),('配平','risk')]for j in [B,P,k]])
    risk=pick(both(lagO,'risk'),series='risk')
    tbl(['单侧半量补充','退出压力峰值','退出超限日','新增压力峰值','新增超限日'],[[label(j),*[v for q in ['slow','entry']for v in vals(risk,[('peak','.4%'),('hits','.0f')],key=j,case=q)]]for j in [B,P,k]])
    say('1.3 倍情景包括加密 52%、行业杠杆工具 58.5%、SPY 19.5% 不利变化和第三仓 45% 下跌、15% 维持保证金，覆盖实仓、在途、审批、先买及同分钟先买模拟上界。1.5 倍仅为固定本金，按跨场景去重日期比较。达到 100% 表示模型资金缺口，不能解释为实盘强平概率。权益、分腿费用、资格独立与未平义务按原账本复核。')
    tbl(['常规全窗','净值倍数','10% 次数','15% 次数','最长回撤天数','最差日','尾 5% 均损','上行捕获','夏普','年换手'],[[label(j),*vals(main0,[('multiple',',.1f'),('n10','.0f'),('n15','.0f'),('longest','.0f'),('worst','.2%'),('tailLoss','.2%'),('upcapture','.2%'),('sharpe','.3f'),('turn','.2f')],key=j,series='raw',phase='full')]for j in [B,P,*trials]])
    head('五　抗过拟合与反证')
    val=both(checksN,'test')
    who={'172N1':'理论上限 22.5%','172N2':'理论上限 27.5%','172May':'两日回原版','expand':'扩展重选','roll':'滚动重选','main1':'撤主最佳','main3':'撤主前三','stress1':'撤压最佳','stress3':'撤压前三'}
    for ph,name in [('full','全窗'),('post','有 HYPE')]:
        lines=[]
        for tag,title in who.items():
            use='walk' if tag in ('expand','roll')and ph=='full'else ph
            data=pick(val,phase=use,case=tag)
            if data:lines.append([title,*vals(data,[('steps','.0f'),('cagr','.2%'),('dd','.3%'),('baseDD','.3%'),('relative','+.3%'),('excessCM','+.3f')])])
        tbl([name+'，原倍率','全窗切换配置期','年化','回撤','对照回撤','终值差','Calmar 差'],lines)
    say('两日指 2026 年 5 月 12 日和 15 日。两日只把新增杠杆规则切回原版，保留正式半导体分步。撤段保留后续组合状态和所有行情，不直接删除收益。扩展与滚动从 504 期训练开始，隔 21 期，每 126 期重选，首表对比后 884 期。重选含两对照与七条新路径，后两轮依赖原训练期设计，时序结果属于条件诊断。')
    tbl(['时间重选','训练截止','执行始','执行止','选择'],[[v['method'],v['lock'],v['first'],v['last'],label(v['choice'])]for v in table(checksN,'walk')])

    v0=pick(val,phase='full',typ='parent')
    tbl(['撤回至母版','年化','回撤','相对 MS168C 终值','Calmar 差'],[[who[q[7:]],*vals(v0,[('cagr','.2%'),('dd','.3%'),('relative','+.3%'),('excessCM','+.4f')],case=q)]for q in sorted({v['case']for v in v0})])
    say('MS172A 原倍率相对正式版，撤主成本前三段后两档终值小幅转负。两组相邻强度仍领先正式版。撤回与时序选模检验的是原方案，不能直接当成风险配平后的收益。')
    for key0 in [k,P]:
        con=pick(official(ev('concentration')),key=key0)
        tbl([label(key0)+' 分组','正段','负段','有效正段','最大占比','前三占比','负对数增量和'],[[q+' '+name,*vals(con,[('positive','.0f'),('negative','.0f'),('effective','.2f'),('top1','.2%'),('top3','.2%'),('negative_sum','+.4f')],series=v,basis=b)]for v,q in [('raw','原'),('risk','配平')]for b,name in [('events','14 段'),('fixed','63 期'),('year','年度')]])
        win=pick(official(ev('windows')),key=key0);anchors=pick(official(ev('anchors')),key=key0)
        def winratio(v,ph,w,tail):
            return '／'.join(q['wins']+'胜'+q['count']+'窗'for q in pick(win,series=v,phase=ph,width=str(w),tail=str(tail)))
        def passratio(v,ph,w):
            rs=pick(anchors,series=v,phase=ph,width=str(w))
            return format(num(rs[0],'rate'),'.2%')if rs else '不足'
        tbl([label(key0)+' 区段','长度','首对齐','尾对齐','双档达标起点占比'],[[lab+title,w,winratio(v,ph,w,0),winratio(v,ph,w,1),passratio(v,ph,w)]for v,lab in [('raw','原'),('risk','配平')]for ph,title in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]for w in [126,252]])
    say('每种对齐至少四个不重叠窗，要求两档 Calmar 胜率均至少 60%。318 期的有 HYPE 段不足以单独证明跨周期稳定性。不同起点互相重叠。')
    pbo=get('pbo')
    tbl(['试验家族','分段','累计','去重','六块 PBO','八块 PBO'],[[fam,title,r['total'],r['unique'],format(num(only(pbo,scope=f,phase=ph,blocks='6'),'pbo'),'.2%'),format(num(r,'pbo'),'.2%')]for fam,f in [('本轮','local'),('累计','union')]for ph,title in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE'),('late','后 487 期')]for r in pick(pbo,scope=f,phase=ph,blocks='8')])
    say('两对照、七条新路径和两条邻档构成局部家族。历史 675 条加 9 条，双档净收益联合去重。以各原方案低 Calmar 计算 PBO。未逐折重建全部训练配平和条件式选择，PBO 仅为历史诊断。未完成的两项早期试验不虚构净值，累计族 DSR 按 686 项校正。代表自相关修正 DSR 为 '+dual(get('dsr'),'adjusted','.4%',key=k,scope='union',phase='full')+'，衡量单条策略绝对表现，不能证明相对优势。')
    boot=pick(official(ev('sampling')),series='risk',key=k)
    tbl(['MS172A 配对抽样','块长','终值差 2.5% 分位','中位','97.5% 分位','双正比例'],[[name,w,*vals(boot,[('low','+.2%'),('mid','+.2%'),('high','+.2%')],phase=ph,width=str(w)),format(num(only(boot,cost='main',phase=ph,width=str(w)),'joint'),'.2%')]for ph,name in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]for w in [63,126]])
    say('同步循环抽取两成本相对对数收益 5,000 次，不重跑策略选模。原14段撤回、年度、全起点对齐和分仓费用详见附件。')
    gates=get('gates')
    tbl(['验收项','结果','要求'],[[q['item'],q['status'],q['rule']]for q in gates])

    head('六　决定与证据边界')
    say('不晋升。MS172A 对 MS157T 有轻微净增益，无法在双成本下稳定超过 MS168C。第三仓额外主动回收损失过大，暂停该方向。后续优先核对不同规模的未平余额、可立即确认的闲置现金与核心增强的关系。任何尝试仍需把残仓、在途和可成交义务计足。')
    say('验证程序保留四次中止。第一轮合计列曾有浮点运算顺序差异，修正后两成本逐项复现两基准。171P 对小额现金一次性退完触发资金状态冲突，171J 未执行。171P2、171J2 改成在未承诺预留和 2.5 点中取小后乘强度。随后把取消新增与扣减已持有量分列，后者继续受分步限制，171P2 路径再次复核一致。统计程序为首轮没有回收的已验证路径对齐新增的两个零值字段。失败记录和输入摘要全部保留。')
    versions=refs4|idsN|{'parent-'+j:x for j,x in read(checksN/'protocol.json')['parameters']['detail']['parentIds'].items()}|{j:diag(j)for j in ['171P','171J']}
    tbl(['方案','版本'],[[j,v]for j,v in versions.items()])
    locked(home/'report.md','\n\n'.join(md)+'\n')
    locked(cat/'MS172.html',dashboard(sheet))
    seals={d.name:z.verify(d)for d in folders}
    z.write_frozen(home/'state.json',dict(version='MS170-172@0.1.0',goal='连续共振与第三仓退出',baseline=appointed.ID,registry=versions,selected=k,rounds=elected(),evaluation=read(auditN/'results.json')['results'],asof=dates[-1],gates=gates,history='已见',orders=False,promoted=False,seals=seals,findings=['算术均值保留训练表现','未稳胜MS168C','小额残仓放大跨期影响','主动回收拖累正常表现'],next='核实未平余量与真实可用现金的分层管理，不豁免未结义务'))
    z.write_frozen(cat/'MS172.binding.json',dict(seals=seals,failures={p.parent.name:digest(p)for p in home.glob('*/failed_run.json')},report=digest(home/'report.md'),state=digest(home/'state.json'),html=digest(cat/'MS172.html'),code=digest(Path(__file__)),file=Path(__file__).name))
    print('report',digest(home/'report.md'))
if __name__=='__main__':report()

