"""MS154–157. A frozen report with an offline event comparison."""
from .z8_mtk_audit_r1 import *
from .z8_mtk_probe import probeDir
from tools.data_center.storage import atomic_write
from html import escape
def locked(p,body):
    b=body.encode('utf-8')
    if p.exists():assert p.read_bytes()==b
    else:atomic_write(p,b)
def dashboard(sheet):
    curves={}
    for c in costs:
        for k in ['157E','129E','157D2','157D12','E','157T']:
            if k.startswith('157D'):v=load(probeDir/f'{c}-{k}.npz')
            elif k=='157T':v=load(file(staged,c,k,'risk'))
            elif k=='E':v=full(c,'E')
            else:v=series(c,k,'risk')
            curves[k+c]=np.log(v['nav']).round(10).tolist()
    start="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>MS154–157 · 三仓等风险晋升复核</title><style>
    body{max-width:1080px;margin:auto;background:#f3f5f4;color:#19353d;font:16px/1.75 system-ui,sans-serif;padding:35px 4%}
    h1{font-size:clamp(27px,4vw,40px);letter-spacing:-.02em}h2{font-size:23px;margin:35px 0 8px}
    section{background:white;padding:14px 19px;border-radius:12px;border:1px solid #d6dfdf;overflow:auto;margin:16px 0}
    select{font:inherit;background:white;border:1px solid #9cb1b9;border-radius:7px;margin:4px;padding:5px 10px}
    th,td{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;border-bottom:1px solid #e0e5e3;padding:8px 10px}
    th{color:#637681} td:first-child,th:first-child{position:sticky;left:0;background:white;text-align:left;color:#126054}
    table{font-size:14px;width:100%;border-collapse:collapse}b,small{color:#116156}svg{min-width:660px;width:100%}.warn{color:#a3402b}
    </style><small>Z8　三仓研究　／　MS154–157　／　只读历史复核</small><h1>两步增强减少了多少回撤？</h1>
    <section><b>等风险回放</b>
    <select id="scope"><option value="may">2026 年 5 月</option><option value="late">锁定倍率后 487 期</option><option value="full">全窗</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option><option value="actual">原执行段</option><option value="design">训练期</option></select>
    <select id="cost"><option value="stress">压力成本</option><option value="main">主成本</option></select>
    <select id="mode"><option value="dd">共同收盘回撤</option><option value="rel">对 MS109b 终值差</option></select>
    <div id="readout"></div><div id="graph"></div><small>157D2 仅撤回 5 月 15 日的改动，157D12 同时撤回 12 日与 15 日。157T 为事后删减。按训练期波动率校准。各段从同一收盘重新计净值，表格中日历回撤另含周末。相对曲线的零线为正式版本。</small></section>"""
    js="""const $=x=>document.getElementById(x);
    function render(){
      const [l,h]=spans[$('scope').value],c=$('cost').value,dd=$('mode').value=='dd';
      let colors={'157E':'#007361','157D2':'#d37924','157D12':'#a53c50','129E':'#4868a1','157T':'#8469a2','E':'#555a60'},base=series['E'+c],list=[];
      for(const k of ($('scope').value=='may'?['129E','157D12','157D2','157E']:dd?['E','129E','157T','157D12','157E']:['129E','157T','157D12','157E'])){
        const u=series[k+c];let peak=u[l];let v=u.slice(l,h+1).map((x,j)=>{peak=Math.max(x,peak);return Math.expm1(dd?x-peak:x-u[l]-base[l+j]+base[l])*100});
        list.push({v:v,col:colors[k],key:k=='E'?'MS109b':'MS'+k});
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
    folders=[plan,*dirs,compactdir,staged,pressureDir,proofDir,auditDir,probeDir]
    assert all(check(p)for p in folders)
    md=['# MS154–157 · 三轮优化与一轮精简'];sheet=[]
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
    k=lead();assert k=='157E'
    a0=lambda f:table(auditDir,f)
    mt=a0('metrics');cl=a0('calibration');profiles=a0('activity');legs=a0('legs');money=a0('money');cp=a0('compare');gates=a0('gates')
    show=['E','124E','129E','134C','144R',k,'157T']
    def result(j,p='full',how='risk'):
        q=dict(key=j,phase=p,series='raw' if j in ('E','JLR96','39S')else how)
        return [cls(j),*vals(mt,[('cagr','.2%'),('dd','.3%'),('calmar','.3f')],**q),low(mt,**q),*vals(mt,[('sortino','.3f'),('relative','+.3%')],**q)]
    cols=['净年化','日历最大回撤','Calmar','低 Calmar','索提诺','对正式版终值']
    say('MS157E 为本轮复核对象，暂不晋升。它保留第三轮 MS156T 的全部交易决定。相同训练风险下，后 487 期的低 Calmar 为 36.64，正式 MS109b 为 30.02。2026 年 5 月两次首档增强解释了多数回撤改善，撤回此前的最佳收益区间后又落后于 MS129E。')
    say('比较 2021-05-03 至 2026-12-10 的 1,409 个共同收益期。固定 75,000 U 执行，组合净收益连乘，前 109 期共用日级代理，从 2021-10-06 起独立模拟 1,300 期。主／压力成本为 10／30 基点，叠加原费用、借贷、资金费等。Calmar 按共同收盘，日历回撤含周末。已见历史，未接真实账户。')
    head('一　等风险主检验')
    for p,title in [('late','留后 487 期'),('full','全窗'),('pre','无 HYPE · 1,091 期'),('post','有 HYPE · 318 期')]:
        tbl([title,*cols],[result(j,p)for j in show])
    say('用前 922 期净日收益波动率校准，较高一侧的原倍率只下调至相对误差不超过 0.5%，之后锁定。MS157E 两档原始训练误差 0.205%／0.162%，基础倍率均保留 1.075。分段只重置统计高水位，保留承接状态。2025-09-05 之后为 HYPE 段，不能单独归因于该币。MS157T 为事后验证，未参与选优。')
    tbl(['原倍率全窗',*cols],[result(j,'full','raw')for j in ['E','39S','JLR96','124E','129E','134C','144R',k,gkey]])
    tbl(['风险配平全窗','净值倍数','10% 次数','15% 次数','20% 次数','20% 天数','最长回撤天数','尾均损','上行捕获','夏普','年换手'],[[cls(j),*vals(mt,[('multiple','.1f'),('n10','.0f'),('n15','.0f'),('n20','.0f'),('d20','.0f'),('longest','.0f'),('tailLoss','.2%'),('upcapture','.2%'),('sharpe','.3f'),('turn','.2f')],key=j,series='raw'if j=='E'else'risk',phase='full')]for j in show])
    head('二　三轮优化与一轮精简')
    say('本轮以 MS129E 的组合防守和加密、第三仓规则为基础。只在 SV44-live 的两个短模块与 SMH 方向模块内重建交易，仍按 30%／30%／40% 分账，原资格、紧急退出与直接恢复指令保留。半导体内层逐单重演，核对方向净额、融资和调拨，按新净值重算 plainStep。外层承接原始份额和保护许可，未重训上游模型。交易点只用日级决策，分钟仅核实模拟成交和估值。')
    titles=['普通补空','保护后首次补空','半导体增强','结构精简']
    details=['从预热起按真实模拟成交价维护各自的短仓平均价。普通新 REFILL 出现时，154G 按卖空毛浮盈从加仓后的最佳点回吐比例减少请求。154M 只看 SOXS 五期未跌。母版普通补空全为毛浮盈，没有亏损补仓样本。五期走弱只改变一笔，无法证明规律。','155R 在上一轮基础上对保护后首次补空增加五日弱势确认，155S 对首次补空一律分步。每次少做不超过请求 10% 与本腿净值 2.5 点的较小者，普通补空另乘回吐比例，同类五期内重复触发才可加倍。母版原有在途余额、显式 RESTORE 和退出保持。','156T 只在原本获准 1.4 倍的增强段首次给 1.2 倍，连续获准才到 1.4 倍。156Q 以 SMH 站在 20 日线上且均线上升为条件。普通 1 倍、保护 0.5 倍、深跌资格和 1.7 倍硬上限均不改。这里的增强是半导体子仓外层，不改变三仓基础倍率。','157E 改用统一决策表，保留上一轮行为。157S 合并为同一五期判断并删除额外增强分支，157O 只保留普通补空规则。去掉交易条件的两条路径均未保住训练结果。独立等价实现仅维护成交均价、数量、最近最低价、上次收缩记录，无需额外五期价格队列。']
    for n,p in enumerate(dirs):
        trainrows=table(p,'design');selected=leaders()[n]
        say('第 '+str(n+1)+' 轮 · '+titles[n]+'，保留 '+cls(selected)+'。'+details[n])
        tbl(['路径','训练超线日','训练低 Calmar','留后低 Calmar','全窗年化','全窗回撤'],[[cls(j),v['hits'],format(num(v,'low'),'.4f'),low(mt,key=j,series='risk',phase='late'),dual(mt,'cagr',key=j,series='risk',phase='full'),dual(mt,'dd','.3%',key=j,series='risk',phase='full')]for v in trainrows for j in [v['key']]])
    say('选优只看 2024 年底以前。先比较两成本原倍率和配平后的训练资金缺口、配平容差，再比低 Calmar 和低索提诺。第一轮仅在新路径中选观察对象，第二和第三轮允许保留父版。精简要求未增加超限日、低 Calmar 保留 99.5%、年化各档不降低超过 0.5 点、回撤不增加超过 0.1 点。')
    tbl(['训练配平','核准倍率','正式倍率','训练波动差','达标'],[[cls(j),*vals(cl,[('scale','.5f'),('reference','.5f'),('gap','.3%'),('matched','.0f')],key=j)]for j in [*keys4,gkey]])
    same=table(compactdir,'same')
    tbl(['独立复写','每成本收盘数','逐单记录数','补空决策检查','字段数','最大差异'],[['MS157E',*vals(same,[('closes','.0f'),('fills','.0f'),('checks','.0f'),('fields','.0f'),('maxDiff','.0f')],key=k)]])
    say('附加观察 MS157T 沿用母版短仓指令，只保留两步增强。它与母版短模块的指令和内部成交逐单相同。留后低 Calmar 36.62 接近 MS157E 的 36.64，全窗低 Calmar 15.27 低于 15.59。未完成同等级的全部压力和撤回检验，不能直接晋升。')
    head('三　收益变化从哪里来')
    tbl(['原倍率执行段','普通申请','保护后申请','普通缩量','恢复缩量','增强改动日','显式恢复','有成交区间','年均区间'],[[cls(j),*vals(profiles,[(q,'.0f')for q in ['ordinary','recovery','cut','resumeCut','gear','explicit','union','perYear']],key=j,phase='full')]for j in ['129E',*keys4,gkey]])
    say('两个短模块同日可各产生一笔普通或保护后首次请求，按各自前态判断。没有成交、没有新申请的价格漂移不会触发本次补空调整。统计成交区间时加密按模拟成交，半导体按内层成交日，第三仓以交易费为代理，同一共同区间只计一次。原有日线之外没有额外交易决定，组合层真实交易笔数无法从代理重建。')
    def difference(j,what,phase='full'):
        return '／'.join(format(num(only(legs,key=j,cost=c,series='raw',phase=phase),what)-num(only(legs,key='129E',cost=c,series='raw',phase=phase),what),'+,.0f')for c in costs)
    tbl(['对 MS129E · U','SOXX 短模块','SMH 短模块','SMH 方向','共享项','调拨费用差贡献','半导体合计'],[[cls(j),*[difference(j,w)for w in ['soxx','smh','direction','shared','resize','total']]]for j in ['154G','155S','156T','156Q',gkey]])
    tbl(['原倍率对母版','加密 U','半导体 U','第三仓 U','现金合计 U','相同预留现金归因','终值差'],[[lab,*vals(money,[('coin','+,.0f'),('semi','+,.0f'),('third','+,.0f'),('total','+,.0f'),('flat','+.2%')],key=k,series='raw',phase=ph,ref='129E'),dual(cp,'relative','+.3%',key=k,ref='129E',series='raw',phase=ph)]for ph,lab in [('full','全窗'),('pre','入篮前'),('post','入篮后'),('late','留后')]])
    say('现金按 75,000 U 固定规模逐期相加。净值逐期连乘，降低深跌损失会改变复合结果，因此累计现金差与指数终值差可能异号。共享项包含无法分到单腿的融资及组合层调整。相同预留现金列分别保持各自调拨和双核成交，将第三仓净收益置零，仅作会计归因。')
    head('四　回撤改善对两次决策的依赖')
    pr=both(probeDir,'probe')
    tbl(['保留或撤回的首档','留后年化','日历回撤','低 Calmar','20% 次数'],[[lab,*vals(pr,[('cagr','.2%'),('dd','.3%')],phase='late',key=j),low(pr,key=j,phase='late'),dual(pr,'n20','.0f',key=j,phase='late')]for j,lab in [('157E','保留两次'),('157D1','撤 5 月 12 日'),('157D2','撤 5 月 15 日'),('157D12','两次均撤')]])
    say('2026 年 5 月 11 日至 19 日为母版留后最深回撤。仅将其中的两次 1.2 倍首档切回原 1.4，其他信号不变，保留后续库存反馈。两笔一起撤回后低 Calmar 降至 30.38。日期来自事后归因，不进入择时或选优。')
    head('五　压力和反证')
    st=a0('stress');un=a0('stress_union');cc=a0('concentration');val=a0('validation');ws=a0('windows')
    tbl(['情景','等风险全窗年化','回撤','1.3倍峰值','超限日','相对正式版终值'],[[lab,*vals(st,[('cagr','.2%'),('dd','.3%'),('peakRisk','.4%'),('hits','.0f'),('relative','+.2%')],phase='full',case=ss,series='risk')]for ss,lab in zip([*stages,'innerLag','innerPartial'],['正常','延迟一期','加密半量','第三仓半量','换仓阻塞','去油','方向与增强信号滞后','短模块首窗半量'])])
    tbl(['情景范围','1.3 倍超限日','1.5 倍固定本金超限日','1.5 倍峰值'],[[lab,*vals(un,[('hits','.0f'),('heavy','.0f'),('peak15','.3%')],scope=q,series='risk')]for q,lab in [('standard','标准六项'),('all','含两项内层扰动')]])
    say('标准六项与 MS109b 同场景比较。最后两项按历史内层回放规则扰动方向及增强时钟或短模块首窗，比较对象为正式版常规路径，只衡量敏感性。1.3 倍冲击含加密 52%、行业杠杆工具 58.5%、SPY 19.5% 的不利波动，第三仓按 45% 下跌与 15% 维持保证金。加密含在途与推迟卖出上界，其他两仓在压力模型中按当日义务计。100% 为情景资金缺口，无法解释为实际强平概率。')
    tbl(['相对正式版','最大正段','前三正段','有效正段','去最佳后','去前三后'],[[cls(j),*vals(cc,[('top1','.2%'),('top3','.2%'),('effective','.2f'),('remove1','+.3%'),('remove3','+.3%')],key=j,ref='E',series='risk',basis='events')]for j in ['129E','124E','134C','144R',k,gkey]])
    say('原 14 段净对数贡献扣除只作归因。下表对直接母版切回原始决策并重演，不重置库存。主压选择的最大段相同，均为 2023-01-26 至 2023-05-26。')
    tbl(['整段切回','对 MS129E 终值','对 MS129E 的 Calmar 差','对正式版终值'],[[lab,*[dual([r for r in val if r['variant']==r['cost']+n],f,fmt,ref=b,test='withdraw')for b,f,fmt in [('129E','relative','+.2%'),('129E','excessCM','+.3f'),('E','relative','+.2%')]]]for n,lab in [('1','最大正段'),('3','前三正段')]])
    tbl(['原倍率','对 MS129E 终值','对 MS129E 的 Calmar 差','对正式终值','对正式 Calmar 差'],[[lab,*[dual(val,f,fmt,test=typ,variant=name,ref=b)for b in ['129E','E']for f,fmt in [('relative','+.2%'),('excessCM','+.3f')]]]for name,typ,lab in [('157L','neighbor','补空收缩 0.75 倍'),('157H','neighbor','补空收缩 1.25 倍'),('expand','walk','扩展选模'),('roll','walk','滚动选模')]])
    say('时间选择用最初 504 期，隔离 21 期，每 126 期按当时可见的较低 Calmar 选择并重建内层、外层和三仓执行，初始用 MS129E。较早折仍继承已见历史中设计出的结构，仅作诊断。')
    def ratio(b,p,w,tail):
        return '／'.join(z['wins']+'/'+z['count']for z in pick(ws,key=k,series='risk',ref=b,phase=p,width=str(w),tail=str(tail)))
    tbl(['MS157E 对照','阶段','126首','126尾','252首','252尾'],[[cls(b),lab,*[ratio(b,p,w,t)for w in (126,252)for t in (0,1)]]for b in ['E','129E']for p,lab in [('full','全窗'),('pre','入篮前'),('post','入篮后')]])
    pbo=a0('pbo')
    tbl(['选模范围','窗口','记录数','去重','六块 PBO','八块 PBO'],[[lab,period,r['total'],r['unique'],*[format(num(only(pbo,scope=scope,phase=p,blocks=b),'pbo'),'.2%') for b in ['6','8']]]for scope,lab in [('local','本轮含对照'),('union','历史累计')]for p,period in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE'),('late','留后')]for r in pick(pbo,scope=scope,phase=p,blocks='8')])
    say('历史同窗累计 644 项加 9 个新路径、2 个邻档、1 个事后删减，双成本日收益联合去重。PBO 使用原倍率低 Calmar，未模拟整套筛选过程。累计族校正 DSR 为 '+dual(a0('dsr'),'adjusted','.3%',key=k,phase='full',scope='union')+'。单项 DSR 不能证明相对增量。')
    tbl(['验收','结果','标准'],[[v['item'],v['status'],v['rule']]for v in gates])
    head('六　结论与版本')
    say('MS157E 保留为降低深回撤的研究候选。MS157T 仅作精简观察。等名义只归因，独立前瞻不列为门槛。主要反证为收益集中、HYPE 后段、关键日期敏感性及相对母版的滚动表现。保留正式 MS109b 及原检阅，不授权委托。')
    versions=controlsID|ids4|{u:diag(u)for u in ['157T','157T-risk','157D1','157D2','157D12']}
    tbl(['方案','冻结编号'],[[j,v]for j,v in versions.items()])
    say('首轮首次接入没有绑定到实际减速入口，来源检查中止。修正后母版净值、目标、成交与分钟压力逐项复现。汇总涉及母版的旧义务与分腿费用时，原压缩档字段不全，改用核对一致的 MS139 完整账本。中止记录保留，完整证据目录以绑定文件为准。')
    locked(home/'report.md','\n\n'.join(md)+'\n')
    locked(cat/'MS157.html',dashboard(sheet))
    seals={p.name:z.verify(p) for p in folders}
    z.write_frozen(home/'state.json',dict(version='MS154-157@0.1.0',goal='三轮半导体内部结构优化和一轮精简',registry=versions,selected=k,verdict=read(auditDir/'results.json')['results']['verdict'],criteria=standard,forwardGate=False,nominalGate=False,promoted=False,orders=False,asof=dates[-1],history='已见',gates=gates,seals=seals,rounds=leaders(),observations=['157E等价156T','两次首档决定影响留后回撤','实质删减157T为事后对照'],next='验证两步增强能否跨更多独立回撤稳定复现'))
    z.write_frozen(cat/'MS157.binding.json',dict(seals=seals,failures={p.parent.name:digest(p)for p in home.glob('*/failed_run.json')},report=digest(home/'report.md'),html=digest(cat/'MS157.html'),state=digest(home/'state.json'),code=digest(Path(__file__)),file=Path(__file__).name))
    print(digest(home/'report.md'))
if __name__=='__main__':report()
