"""Read-only research report for MS177-179."""
from .z8_mtq_audit import *
from .z8_mtq_lag_r1 import scenario
from .z8_mtq_delay import blocked
from .z8_mtq_extra_all import extra as otherDir
from collections import Counter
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
        for use in ['raw','risk']:
            for sc in ['normal','slow']:
                for j in [B,P,*trials]:
                    x=scenario(c,j,sc,use)[0]
                    put(j+c+use+sc,x)
                    if j not in ctrl:
                        if use=='risk'and float(fit(c,j)['base'])!=1.075:
                            p=load(file(pathN(j),c,j,'matched'if sc=='normal'else'slowfit'))
                        else:p=scenario(c,B,sc,'raw')[0]
                        put('ref'+j+c+use+sc,p)
    start="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>MS177–179 · 三仓等风险晋升复核</title><style>
    body{max-width:1080px;margin:auto;background:#f3f5f4;color:#19353d;font:16px/1.75 system-ui,sans-serif;padding:35px 4%}
    h1{font-size:clamp(27px,4vw,40px);letter-spacing:-.02em}h2{font-size:23px;margin:35px 0 8px}
    section{background:white;padding:14px 19px;border-radius:12px;border:1px solid #d6dfdf;overflow:auto;margin:16px 0}
    select{font:inherit;background:white;border:1px solid #9cb1b9;border-radius:7px;margin:4px;padding:5px 10px}
    th,td{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;border-bottom:1px solid #e0e5e3;padding:8px 10px}
    th{color:#637681} td:first-child,th:first-child{position:sticky;left:0;background:white;text-align:left;color:#126054}
    table{font-size:14px;width:100%;border-collapse:collapse}b,small{color:#116156}svg{min-width:660px;width:100%}.warn{color:#a3402b}
    </style><small>Z8　三仓研究　／　MS177–179　／　只读历史复核</small><h1>旧仓没卖完，双核心还能增强多少？</h1>

    <section><b>选择情景</b>
    <select id="scene"><option value="slow">第三仓卖出半量</option><option value="normal">正常成交模拟</option></select>
    <select id="variant"><option>179X</option><option>177C</option><option>177L</option><option>178D</option><option>178P</option><option>179S</option></select><select id="ref"><option value="168C">母版 MS168C</option><option value="157T">正式 MS157T</option></select>
    <select id="basis"><option value="risk">等风险</option><option value="raw">原方案</option></select>
    <select id="scope"><option value="full">全窗</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option><option value="design">前922期</option><option value="late">后487期</option><option value="may">2026年5月</option></select>
    <select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select>
    <select id="mode"><option value="rel">相对终值差</option><option value="dd">收盘回撤</option></select>
    <div id="readout"></div><div id="graph"></div><small>区段重置高水位，图中为纽约共同收盘。表格日历回撤还包含周末。等风险时按各自训练期配平，与候选对应的正式对照倍率可能不同。</small></section>"""
    js="""const $=x=>document.getElementById(x);
    function render(){
      const [l,h]=spans[$('scope').value],c=$('cost').value,dd=$('mode').value=='dd',k=$('variant').value;
      const b=$('ref').value,trail=c+$('basis').value+$('scene').value;
      const lookup=(j)=>vectors[series[j+trail]];
      let base=lookup(b=='157T'?'ref'+k:b),trial=lookup(k),list=[];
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
    }for(const k of ['cost','scope','mode','variant','basis','ref','scene'])$(k).onchange=render;render();"""
    return start+''.join(sheet)+'<script>const series='+json.dumps(curves)+',vectors='+json.dumps(seq,separators=(',',':'))+',spans='+json.dumps(dict(segments,may=[dates.index('2026-04-30'),dates.index('2026-06-01')]))+',dates='+json.dumps(dates)+';'+js+'</script></html>'

def report():

    folders=[*parentsN,lagQ,otherDir,blocked,auditN]
    assert all(check(p)for p in folders)
    md=['# MS177–179 · 用已释放资金恢复双核心增强'];sheet=[]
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
    sl=lambda n:table(lagQ,n)
    main0=[r for r in ev('metrics')if r['ref']!=P]
    rows=sl('scenarios');allkeys=[B,P,*trials]
    rec=read(auditN/'results.json')['results']
    def mainrow(j,ph='full',mode='raw'):
        q=pick(main0,key=j,series=mode,phase=ph)
        return [label(j),*vals(q,[('cagr','.2%'),('dd','.3%'),('n20','.0f'),('d20','.0f')]),low(q),*vals(q,[('sortino','.3f'),('relative','+.3%')])]
    def pairrow(j,mode,ph='full',typ='risk'):
        x=pick(rows,key=j,case=mode,phase=ph,series=typ)
        return [label(j),*vals(x,[('cagr','.2%'),('dd','.3%'),('calmar','.3f')]),low(x),*vals(x,[('relative','+.3%'),('vsParent','+.3%')])]
    cols=['净年化','日历回撤','20% 次数','20% 天数','较低 Calmar','索提诺','对正式终值']
    pcols=['净年化','日历回撤','主压 Calmar','较低 Calmar','对正式终值','对母版终值']
    say('复核对象为 '+label(k)+'。训练选择依次是 '+'、'.join(label(j)for j in elected())+'。完整验收'+rec['verdict']+'。正式 MS157T、研究母版 MS168C、账户杠杆、检阅和交易权限全部保留。')
    say('第一道限制发生在第三仓未退完时的增强申请。第二道限制在有预留时把双核加预留的总名义限制在 90%。两道限制分开检验。任何残仓均不豁免，资格和实批分别核对。卖单未成交不提前归还本金，第三仓实际余额仍参与费用、收益、后续买卖与压力计算。')
    say('2021-05-03 至 2026-12-10，共 1,409 个共同收益期。前 109 期同一日级代理，后 1,300 期固定 75,000 U 执行规模。逐期净收益复合，年化不能等同于实盘复投容量。主／压力两档为 10／30 基点并含原借贷、资金费、调拨和成交费用。纽约共同收盘和 UTC 20 点原日线时钟，随后执行。分钟仅用于模拟成交和估值。全部历史已见。')
    head('一　正常与卖出受阻要同时看')
    for mode,title in [('normal','常规模拟'),('slow','第三仓卖出半量')]:
        tbl([title+' · 配平',*pcols],[pairrow(j,mode)for j in allkeys])
    say('卖出半量模拟为每次第三仓应退量只卖一半，出现应退时同次不提前用回收款再买。原油仍受既有合约成交、最小量和费用约束。它是持续执行压力，不能解释为单次延误的期望损失。不同版本的相对终值只和同情景对照比较。下表单独衡量各版本从正常到受阻的自身损失。')
    x0=pick(rows,series='risk',phase='full',case='slow')
    tbl(['卖出半量 · 配平','相对自身正常终值','对母版终值','新增高增强日','失去高增强日','加密差 U','半导体差 U','第三仓差 U','同预留终值差'],[[label(j),*vals(x0,[('own','+.2%'),('vsParent','+.2%'),('extra','.0f'),('lost','.0f'),('deltaC','+,.0f'),('deltaS','+,.0f'),('deltaT','+,.0f'),('sameCash','+.2%')],key=j)]for j in allkeys])
    say('高增强日按任一核心的增强倍率超过 1.15 计。新增和失去相对同条件母版。该倍率已过增强容量审核，随后仍有仓龄、半导体和联合审批，最终实际名义与成交另列。按日固定母版第三仓贡献，用候选的可用核心份额缩放母版每单位双核净收益，形成同预留归因。三仓本金在实际回放中只使用一次。')
    head('二　三个版本族的机制')
    tbl(['版本','目标','修改内容'],[
        ['MS157T','正式对照','双核 15% 增强，保留半导体 1.2／1.4 首次分步'],
        ['MS168C','研究母版','63／252 同向上限 25%，分歧 15%。第三仓有占用时不发新增强'],
        ['MS177L','只改申请','第三仓目标为零、旧库存仍正时，按实际占用风险连续扣减，保留 90% 名义限制'],
        ['MS177C','清仓阶段合并风险','同一扣减，改由总账户 1.3 倍冲击不高于 85% 审核新增增强，替换待清仓时的 90% 限制'],
        ['MS178D','缩减时共享','目标低于旧仓才共享剩余风险，按 85% 线下余量与增强增量风险之比释放'],
        ['MS178P','持有时也共享','全部有预留期使用上述连续余量，含第三仓正常持有和新增阶段'],
        ['MS179X','精简至清仓期','仅剩待清库存时去掉预先折扣，保留实际本金与压力容量复核'],
        ['MS179S','统一精简','全部预留状态使用共同压力复核，去掉预先折扣和待退判别']])
    say('MS177 释放比例为 1 减去第三仓剩余风险与完整增强所需增量风险之比，截断至 0 至 1。MS178 先以实仓、净结转及在途构造义务下限，再取原申请与该下限的逐腿较大值。按实际重叠敞口算出基础和增强后压力。以 85% 减基础压力为可用量，除以增强新增压力，截断至 0 至 1。临界分母设极小正数。MS179 直接检验四档容量。')
    say('除 MS177L 外，上述重叠期获准研究分支使用 1.3 倍压力预算代替原预留触发的 90% 名义拦截。保留未分配本金和核心资金比例、原增强 1.1 倍冲击的 85% 检查、95% 半导体和 97.5% 联合审批及应退预留。实际存量本身已超限不会被当成新额度。所有分支均保留 5 点上调及名义增量限制、10 点常规降档和原强制保护。')
    tr=table(rounds[-1],'summary')
    tbl(['训练期','正常配平低 Calmar','半量配平低 Calmar','最弱相对值','正常峰值','半量峰值'],[[label(j),low(tr,series='risk',case='normal',key=j),low(tr,series='risk',case='slow',key=j),format(min(num(q,'calmar')/num(q,'refCM')for q in pick(tr,series='risk',key=j)),'.4f'),*[dual(tr,'stressMax','.3%',case=h,key=j,series='risk')for h in ['normal','slow']]]for j in trials])
    say('只使用截至 2024-12-31 的前 922 期。原与配平、正常和退出半量都计入压力筛选，先少超限、后配平合格。优化两种情景两档 Calmar 相对正式版的最小比值，再比较正常低 Calmar 与索提诺。精简版本在安全等级相同、Calmar 至少保留 99.5%、年化至多低 0.5 点、回撤至多深 0.1 点时优先。实际过线情况以验收表为准。')
    fit0=[fit(c,j)for j in [P,*trials]for c in costs]
    tbl(['风险匹配','候选倍率','正式倍率','误差','正常波动','退出半量波动'],[[label(j),*vals(fit0,[('scale','.6f'),('base','.6f'),('gap','.3%')],key=j),*[dual(rows,'vol',phase='full',series='risk',case=h,key=j) for h in ['normal','slow']]]for j in [P,*trials]])
    say('以正式版净日收益样本标准差为风险标尺。各成本在正常训练窗内只降低风险较高侧的基础倍率，误差容限 0.5%。此后锁定至所有情景，不强求后期或卖出半量时仍同波动。MS168C 保留上轮同标尺校准。')
    head('三　HYPE 入篮前后与归因')
    tbl(['原倍率全窗',*cols],[mainrow(j)for j in allkeys])
    for ph,title in [('pre','无 HYPE · 1,091 期'),('post','有 HYPE · 318 期'),('late','后 487 期')]:
        for case,title2 in [('normal','常规'),('slow','第三仓卖出半量')]:
            tbl([title+' · '+title2+'等风险',*pcols],[pairrow(j,case,ph)for j in allkeys])
    say('2025-09-05 收盘为 HYPE 分界。各段只重置评价高水位，承接仓位和在途。分段差异同时包含行情环境变化。Calmar 以共同收盘计算，另报含周末的日历回撤，两种分母可能不同。')
    tbl(['原倍率全窗','净值倍数','10% 次数','15% 次数','最长回撤天数','最差日','尾 5% 均损','上涨捕获','夏普','年换手'],[[label(j),*vals(main0,[('multiple',',.1f'),('n10','.0f'),('n15','.0f'),('longest','.0f'),('worst','.2%'),('tailLoss','.2%'),('upcapture','.2%'),('sharpe','.3f'),('turn','.2f')],key=j,series='raw',phase='full')]for j in allkeys])
    usage=pick(ev('usage'),phase='full')
    tbl(['原方案执行段','双核平均名义','峰值名义','原增强超过 15% 期','成交率','减仓成交率','费用 U','其中调拨 U','资金费 U'],[[label(j),*vals(usage,[('meanHeld','.2%'),('maxHeld','.2%'),('count','.0f'),('fill','.2%'),('reduce','.2%'),('fees',',.0f'),('transfer',',.0f'),('funding',',.0f')],key=j)]for j in allkeys])
    money=pick(ev('money'),phase='full',series='risk',ref=P)
    cash=pick(ev('reserve_pair'),phase='full',series='risk',ref=P)
    tbl(['正常配平对母版','加密差 U','半导体差 U','第三仓差 U','合计差 U','等名义终值差','同预留终值差','预留残差'],[[label(j),*vals(money,[('coin','+,.0f'),('semiDelta','+,.0f'),('thirdDelta','+,.0f'),('total','+,.0f'),('relative','+.2%')],key=j),*vals(cash,[('fixedReserve','+.3%'),('residual','.1e')],key=j)]for j in trials])
    say('等名义只用各仓平均名义比率缩放母版已实现净贡献，不虚构额外成交，也不作为晋升否决项。现金额为固定执行规模逐日累加，终值为日收益连乘。')
    head('四　退出摩擦与极端压力')
    bands=pick(sl('bands'),phase='full',series='risk',case='slow',key=k)
    tbl(['按母版退出期分层','共同日','额外高增强日','组合差 U','加密差 U','半导体差 U','第三仓差 U'],[[title,*vals(bands,[('n','.0f'),('extra','.0f'),('cash','+,.0f'),('coin','+,.0f'),('semi','+,.0f'),('third','+,.0f')],band=tag)]for tag,title in [('exit','待清仓合计'),('small','其中旧仓低于 0.1%'),('mid','0.1% 至不足 1%'),('large','1% 以上'),('active','第三仓仍有目标'),('free','本金无预留')]])
    say('0.1% 与 1% 是事后金额分层，不触发任何豁免。合计行中的额外高增强日代表候选已获批超过 1.15，母版当期没有。次期现金差包含历史库存与资金反馈。非退出组另列，不应和其中三行重复相加。')
    z0=pick(rows,series='risk',phase='full',case='slow')
    tbl(['卖半量配平','符合新机制期数','允许申请期数','重叠时实批增强期数','重叠时实批高增强期数','平均预留','双核平均名义','1.3 倍峰值','超限日'],[[label(j),*vals(z0,[('eligible','.0f'),('demand','.0f'),('approved','.0f'),('approvals','.0f'),('meanThird','.2%'),('avg','.2%'),('peak13','.3%'),('hits','.0f')],key=j)]for j in trials])
    say('对账以实际最终账本为准。加密参考路径先行仿真。最终路径无占用时，增强资格逻辑直接返回，参考路径的附加诊断列可能残留。因此仅在归因中按最终调用标志清空未使用列，并逐日核对原始持仓、目标和预留。修正不影响任何交易、策略前态或收益，详见 log_check。')
    scnames=['常规','组合晚一期','加密半量','第三仓双向半量','换仓阻塞','去油','第三仓卖出半量','第三仓买入半量']
    sc=both(pressureN,'scenes')
    for mode,title in [('risk','配平'),('raw','原倍率')]:
        q=pick(sc,key=k,phase='full',series=mode)
        tbl([label(k)+' · '+title,'年化','回撤','母版低 Calmar','低 Calmar','对正式终值','对母版终值','1.3 倍峰值','缺口日'],[[name,*vals(q,[('cagr','.2%'),('dd','.3%')],case=tag),format(min(num(r,'cm168')for r in pick(q,case=tag)),'.4f'),low(q,case=tag),*vals(q,[('relative','+.3%'),('vs168','+.3%'),('pressure','.4%'),('hits','.0f')],case=tag)]for tag,name in zip(priority,scnames)])
    un=pick(get('union'),phase='full')
    tbl(['资金压力','口径','1.3 倍峰值','1.3 倍超限日','1.5 倍固定本金超限日'],[[label(j)+' '+title,cap,*vals(un,[('peak','.4%'),('hits','.0f'),('heavy','.0f')],scope=tag,series=mode,key=j)]for tag,cap in [('standard','六标准情景'),('all','含单侧共八项')] for mode,title in [('raw','原'),('risk','配平')] for j in [B,P,k]])
    say('压力覆盖 1,300 个执行期，跨情景按日期去重。1.3 倍冲击包括加密 52%、行业杠杆工具 58.5%、SPY 19.5% 的不利变化及第三仓 45% 下跌和 15% 维持要求。包括审批、持仓、在途、先买与同分钟先买上界。另保留 1.1 倍和 1.5 倍固定本金等分项。达到 100% 表示假设冲击下的模型资金缺口，不能换算真实强平概率。')
    more=both(otherDir,'extra')
    more+=[dict(q,vsParent=q['vs168'])for q in pick(sc,key=k,series='risk') if q['case']in ['single','half3']]
    tbl(['补充配平对母版','延迟一期终值','延期压力峰值','第三仓双向半量终值','半量压力峰值'],[[label(j),*[v for mode in ['single','half3']for v in vals(more,[('vsParent','+.2%'),('pressure','.3%')],case=mode,phase='full',key=j)]]for j in trials])
    delays=pick(both(blocked,'results'),phase='full')
    tbl(['补充退出阻塞','完全阻塞窗口','实际受阻日','对自身正常终值','对正式终值','对母版终值','低 Calmar','资金缺口日'],[[label(j),n,*vals(delays,[('paused','.0f'),('own','+.3%'),('relative','+.3%'),('vsParent','+.3%')],delay=str(n),key=j),low(delays,delay=str(n),key=j),dual(delays,'hits','.0f',delay=str(n),key=j)]for n in [1,2]for j in [B,P,k]])
    say('补充检验在锁定规则后另行编号，只作反证。每段连续卖出需求的前一或两个窗口完全不成交，同一窗口不新买。随后按最新有效目标再算，需求中断重置。与持续卖半量的区别是未平库存可以在恢复窗口真正出清。不能事后按这些结果换掉训练代表。')
    head('五　抗过拟合与反证')
    val=both(checksN,'test')
    who={'179N1':'理论上限 22.5%','179N2':'理论上限 27.5%','179May':'两日回原版','expand':'扩展重选','roll':'滚动重选','main1':'撤主最佳','main3':'撤主前三','stress1':'撤压最佳','stress3':'撤压前三'}
    for ph,name in [('full','全窗'),('post','有 HYPE')]:
        lines=[]
        for tag,title in who.items():
            use='walk' if tag in ('expand','roll')and ph=='full'else ph
            data=pick(val,phase=use,case=tag)
            if data:lines.append([title,*vals(data,[('steps','.0f'),('cagr','.2%'),('dd','.3%'),('baseDD','.3%'),('relative','+.3%'),('excessCM','+.3f')])])
        tbl([name+'，原倍率','全窗切换配置期','年化','回撤','对照回撤','终值差','Calmar 差'],lines)
    say('两日指 2026 年 5 月 12 日和 15 日。两日只把新增杠杆规则切回原版，保留正式半导体分步。撤段保留后续组合状态和所有行情，不直接删除收益。扩展与滚动从 504 期训练开始，隔 21 期，每 126 期重选，首表对比后 884 期。重选含两对照与六条新路径，各路径均预设，完整规则家族来自已见历史，时序结果属于条件诊断。')
    tbl(['时间重选','训练截止','执行始','执行止','选择'],[[v['method'],v['lock'],v['first'],v['last'],label(v['choice'])]for v in table(checksN,'walk')])

    v0=pick(val,phase='full',typ='parent')
    tbl(['撤回至母版','年化','回撤','相对 MS168C 终值','Calmar 差'],[[who[q[7:]],*vals(v0,[('cagr','.2%'),('dd','.3%'),('relative','+.3%'),('excessCM','+.4f')],case=q)]for q in sorted({v['case']for v in v0})])
    say('撤回及时间重选按原倍率，不得充当配平后收益。两成本在不同区段选出贡献最大的事件时，先各自选择，再按两种成本交叉重算。重合的撤回序列不重复计票。')
    def official(x):return [v for v in x if v['ref']!=P]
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
    say('两对照、六条新路径和两条邻档构成局部家族。历史 699 条加 8 条，双档净收益联合去重。以各原方案低 Calmar 计算 PBO。未逐折重建全部训练配平和条件式选择，PBO 仅为历史诊断。未完成的两项早期试验不虚构净值，累计族 DSR 按 709 项校正。代表自相关修正 DSR 为 '+dual(get('dsr'),'adjusted','.4%',key=k,scope='union',phase='full')+'，衡量单条策略绝对表现，不能证明相对优势。')
    boot=pick(official(ev('sampling')),series='risk',key=k)
    tbl(['锁定代表配对抽样','块长','终值差 2.5% 分位','中位','97.5% 分位','双正比例'],[[name,w,*vals(boot,[('low','+.2%'),('mid','+.2%'),('high','+.2%')],phase=ph,width=str(w)),format(num(only(boot,cost='main',phase=ph,width=str(w)),'joint'),'.2%')]for ph,name in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]for w in [63,126]])
    say('同步循环抽取两成本相对对数收益 5,000 次，不重跑策略选模。原14段撤回、年度、全起点对齐和分仓费用详见附件。')
    gates=get('gates')
    tbl(['验收项','结果','要求'],[[q['item'],q['status'],q['rule']]for q in gates])

    head('六　决定与复核边界')
    say('本轮机制侧重退出期间对已释放资金的使用。比较 MS177L、MS177C、MS179X 可见，保留二元 90% 条件时，只改善申请不能恢复大部分额度。统一压力审批具有实质效果，但不证明任意在持阶段都应增强。MS178P 与 MS179S 常规路径重合，在慢退出时不同，PBO 按对应路径去重。')
    say('所有失败保留，候选晋升与实盘授权分开。两成本逐项复现正式和母版常规以及母版持续卖出半量。已核对本金、未平、仓龄、持有资格、实际成交和压力义务。所有诊断只生成研究记录。')
    versions=refs4|idsN|{'parent-'+j:x for j,x in read(checksN/'protocol.json')['parameters']['detail']['parentIds'].items()}|read(blocked/'protocol.json')['parameters']['detail']['versions']
    tbl(['方案','版本'],[[j,v]for j,v in versions.items()])
    locked(home/'report.md','\n\n'.join(md)+'\n')
    locked(cat/'MS179.html',dashboard(sheet))
    seals={d.name:z.verify(d)for d in folders}
    z.write_frozen(home/'state.json',dict(version='MS177-179@0.1.0',goal='剩余风险占用与三仓联合审批',baseline=appointed.ID,registry=versions,selected=k,rounds=elected(),evaluation=read(auditN/'results.json')['results'],asof=dates[-1],gates=gates,history='已见',orders=False,promoted=False,seals=seals,findings=['残仓仍计入风险','二元名义门槛放大阻塞','主动持有阶段普遍增强不稳'],next='优先核实有限期阻塞与尾部压力，维持正式规则'))
    z.write_frozen(cat/'MS179.binding.json',dict(seals=seals,failures={p.parent.name:digest(p)for p in home.glob('*/failed_run.json')},report=digest(home/'report.md'),state=digest(home/'state.json'),html=digest(cat/'MS179.html'),code=digest(Path(__file__)),file=Path(__file__).name))
    print('report',digest(home/'report.md'))
if __name__=='__main__':report()


