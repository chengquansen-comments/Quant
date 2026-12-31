"""MS139 independent risk assessment and separate gross attribution panel."""
from .z8_mth_review import *
from .z8_mth_nominal import diagnostic
from .z8_mth_sampling import uncertainty
from tools.data_center.storage import atomic_write
from html import escape
def locked(p,body):
    b=body.encode('utf-8')
    if p.exists():assert p.read_bytes()==b
    else:atomic_write(p,b)
def dashboard(sheet):
    series={}
    for c in costs:
        for k in CAND+['E']:
            v=full(c,'E') if k=='E' else load(fit/f'{c}-{k}-E.npz')
            series[k+c]=np.log(v['nav']).round(10).tolist()
    start="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>MS139 · 三仓等风险晋升复核</title><style>
    body{max-width:1080px;margin:auto;background:#f3f5f4;color:#19353d;font:16px/1.75 system-ui,sans-serif;padding:35px 4%}
    h1{font-size:clamp(27px,4vw,40px);letter-spacing:-.02em}h2{font-size:23px;margin:35px 0 8px}
    section{background:white;padding:14px 19px;border-radius:12px;border:1px solid #d6dfdf;overflow:auto;margin:16px 0}
    select{font:inherit;background:white;border:1px solid #9cb1b9;border-radius:7px;margin:4px;padding:5px 10px}
    th,td{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;border-bottom:1px solid #e0e5e3;padding:8px 10px}
    th{color:#637681} td:first-child,th:first-child{position:sticky;left:0;background:white;text-align:left;color:#126054}
    table{font-size:14px;width:100%;border-collapse:collapse}b,small{color:#116156}svg{min-width:660px;width:100%}.warn{color:#a3402b}
    </style><small>Z8　三仓研究　／　MS139　／　只读历史复核</small><h1>在相近风险下，哪些优势仍然成立？</h1>
    <section><b>对照正式 MS109b</b>
    <select id="scope"><option value="late">锁定倍率后 487 期</option><option value="full">全窗</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option><option value="actual">原执行段</option><option value="design">训练期</option></select>
    <select id="cost"><option value="stress">压力成本</option><option value="main">主成本</option></select>
    <select id="mode"><option value="rel">相对终值变化</option><option value="dd">共同收盘回撤</option></select>
    <div id="readout"></div><div id="graph"></div><small>按训练期波动率校准。各段从同一收盘重新计净值，表格中日历回撤另含周末。相对曲线的零线为正式版本。</small></section>"""
    js="""const $=x=>document.getElementById(x);
    function render(){
      const [l,h]=spans[$('scope').value],c=$('cost').value,dd=$('mode').value=='dd';
      let colors={'124E':'#0c755f','134C':'#4463ab','129E':'#bd5b20','E':'#48515a'},base=series['E'+c],list=[];
      for(const k of (dd?['124E','134C','129E','E']:['124E','134C','129E'])){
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
    return start+''.join(sheet)+'<script>const series='+json.dumps(series)+',spans='+json.dumps(segments)+',dates='+json.dumps(dates)+';'+js+'</script></html>'
def report():
    folders=[plan,fit,deep,diagnostic,uncertainty,out]
    assert all(check(p)for p in folders)
    md=['# 三仓晋升复核 · MS139'];sheet=[]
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
    rank=table(out,'rank');v=table(out,'returns');raw=table(out,'rawmetrics');checks=table(out,'verdicts')
    ks=[m['key']for m in rank]
    say('三项通过对正式 MS109b 的等风险业绩主检验，均未通过完整晋升。MS124E 的留后双成本较低 Calmar 居首。MS129E 的原始仓位防守证据更强。MS134C 的恢复机制需单独跟踪。三项均不修改正式策略、参数、检阅或委托。')
    say('按用户指定，Z8 三仓只用等名义敞口解释收益差异。它不进入排序、拦截或总评。其余独立稳健性要求保持。已知上轮部分结果后才变更标准，因此本轮为历史重新评价。')
    tbl(['候选','留后低 Calmar','较弱档 Calmar 增量','主检验','原倍率压力','配平后压力','晋升'],[[cls(q['key']),format(num(q,'low'),'.4f'),format(num(q,'minCMdiff'),'+.4f'),q['economic'],q['rawSafety'],q['fitSafety'],q['final']] for q in rank])
    head('一　怎样比较风险')
    say('沿用 MS138，2021-05-03 至 2024-12-31 共 922 个训练收益期，按组合净日收益样本标准差乘 √252 校准。只调整风险较高一侧的双核心基础请求倍率，每档成本独立，最多修正四次，按风险差最小选取，训练波动率相对误差上限 0.5%。此后锁定倍率至 2026-12-10，后 487 期用于主检验。留后实际风险会漂移，不强行拉齐。')
    say('同一账户按 75,000 U 固定执行规模，10／30 基点主压成本与原资金费，净收益连乘。首 109 期为代理，此后 1,300 期按可用执行数据模拟。采用 SV44-live 精简半导体仓及 plainStep。加密两币参考与最终账本分别延续，HYPE 从 2025-09-05 共同收盘起入篮，分钟仅支持既定成交和估值。正式版保留原油映射。')
    tbl(['候选','倍率','训练相对误差','训练波动','正式训练波动','留后波动','正式留后波动'],[[cls(k),*vals(v,[('scale','.6f'),('error','.3%'),('vol','.2%'),('refVol','.2%')],key=k,ref='E',phase='design'),*vals(v,[('vol','.2%'),('refVol','.2%')],key=k,ref='E',phase='late')]for k in ks])
    for ph,label in [('late','留后 · 487 期'),('full','全窗 · 1,409 期'),('pre','无 HYPE · 1,091 期'),('post','有 HYPE · 318 期')]:
        names=[label,'净年化','日历最大回撤','Calmar','双档较低值','索提诺','相对正式版终值']
        fields=[('cagr','.2%'),('dd','.3%'),('calmar','.3f')]
        rows=[[cls('E'),*vals(raw,fields,key='E',phase=ph),low(raw,key='E',phase=ph),dual(raw,'sortino','.3f',key='E',phase=ph),'—']]
        for k in ks:
            q=dict(key=k,ref='E',phase=ph)
            rows.append([cls(k),*vals(v,fields,**q),low(v,**q),*vals(v,[('sortino','.3f'),('relative','+.3%')],**q)])
        tbl(names,rows)
    say('Calmar 按共同收盘净值计算，最大回撤另含周末。相对终值差按各段起点归一。HYPE 后段包含在留后段中，前段与全窗包含训练历史。分段重置评价高水位，不清空策略状态。')
    tbl(['其他配平对象 · 后段','各自训练误差','候选低 Calmar','相对终值','Calmar 差'],[[cls(k)+' 对 '+cls(b),dual(v,'error','.3%',key=k,ref=b,phase='late'),low(v,key=k,ref=b,phase='late'),*vals(v,[('relative','+.3%'),('excessCM','+.3f')],key=k,ref=b,phase='late')]for b in ['39S','JLR96']for k in ks])
    say('39S 与 JLR96 各自独立校准，只用于交叉复核。对 39S 三者压力档终值均落后，对 JLR96 两档终值均落后。风险调整后改善与终值领先需要分别判断。')
    tbl(['原版同本金 · 全窗','净年化','日历回撤','低 Calmar','平均名义','年单边换手'],[[cls(k),*vals(raw,[('cagr','.2%'),('dd','.3%')],key=k,phase='full'),low(raw,key=k,phase='full'),*vals(raw,[('gross','.2%'),('turn','.2f')],key=k,phase='full')]for k in [*ks,'E','39S','JLR96']])
    tbl(['配平 · 全窗','指数倍数','10% 次数','15% 次数','20% 次数','20% 天数','最长回撤天数','尾部均损','上涨捕获','夏普'],[[cls(k),*vals(v,[('multiple','.1f'),('n10','.0f'),('n15','.0f'),('n20','.0f'),('d20','.0f'),('longest','.0f'),('tailLoss','.2%'),('upcapture','.2%'),('sharpe','.3f')],key=k,ref='E',phase='full')] for k in ks])
    head('二　压力保护是否经得住成交错位')
    risk=table(out,'risk');heav=table(out,'heavy');perf=table(out,'conditions')
    names=['常规','迟一期','加密半量','第三仓半量','阻塞','去油']
    tbl(['1.3 倍压力峰值','口径',*names,'1.5 倍超限日'],[[cls(k),desc,*[dual(risk,'peak','.3%',key=k,series=series,case=x,phase='full') for x in stages],dual(heav,'hits','.0f',key=k,series=series)]for k in ks for series,desc in [('raw','原倍率'),('calibrated','风险配平')]])
    say('1.3 倍压力达到 100% 表示模型资金缺口。包括加密 52%、杠杆半导体工具 58.5%、SPY 19.5% 的逆向冲击与第三仓 45% 损失、15% 维持保证金。按独立情景内最差时点，1.5 倍列按固定本金跨六情景按日期去重。原倍率 MS124E、MS134C 的迟一期和去油仅有日级压力，旧版其他情景和本轮配平后 36 条路径均含分钟压力。原版的缺口不因新倍率改善而注销。')
    tbl(['配平后超限情景','成本','情景','日期','压力类型','峰值','超限日'],[[cls(r['key']),'主'if r['cost']=='main'else'压',names[stages.index(r['case'])],r['day'],r['stage'],format(num(r,'peak'),'.4%'),r['hits']]for r in both(deep,'risk')if r['phase']=='full' and int(r['hits'])])
    say('MS124E 在等风险下常规峰值 101.2147%／101.1404%，调整后仍有缺口。MS134C 从原主成本半量情景 100.059% 降至 99.864%，须把配平倍率与原参数区分。MS129E 维持 1.3 倍测试无缺口，配平后更重的 1.5 倍测试仍有 29／27 个超限日。')
    say('minute_pending 覆盖加密在途和半导体旧义务。minute_buy_first 假设整段加密卖出未执行，保留期初库存和所有买入。模拟压力与真实强平概率不可等同。')
    tbl(['配平后 · 相对同情景正式终值',*names],[[cls(k),*[dual(perf,'relative','+.2%',key=k,series='calibrated',case=x,phase='late') for x in stages]]for k in ks])
    fees=table(out,'fees')
    tbl(['常规执行段','加密成交率','减仓成交率','账本费用 U','资金费净额 U','其中调拨费 U'],[[cls(k),*vals(fees,[('buyAndSell','.2%'),('reduce','.2%'),('fees',',.0f'),('fund','+,.0f'),('transfer',',.0f')],key=k,series='calibrated',case='normal')]for k in ks])
    head('三　收益能否跨行情复现')
    cc=table(out,'concentration');ws=table(out,'windows');ps=table(out,'pbo')
    tbl(['相对正式版','口径','正段','负段','最大占比','前三占比','有效正段','去最佳后','去前三后'],[[cls(k),name,*vals(cc,[('positive','.0f'),('negative','.0f'),('top1','.2%'),('top3','.2%'),('effective','.2f'),('without1','+.3%'),('without3','+.3%')],key=k,series=serie)]for k in ks for serie,name in [('original','原倍率'),('matched','等风险')]])
    say('沿用原有 14 段，对各成本净对数相对财富分解。最大及前三占正贡献上限为 30% 与 60%。剔除列只作会计归因。原候选相对各自母版的实际撤回见 prior_events.csv，对正式版跨油仓映射逐单切回证据仍不足。')
    def rate(k,p,w,t):
        return '／'.join(r['wins']+'/'+r['count']for r in pick(ws,key=k,series='matched',width=str(w),tail=str(t),phase=p))
    tbl(['等风险 Calmar 胜窗','期间','126 首','126 尾','252 首','252 尾'],[[cls(k),lab,*[rate(k,p,w,h)for w in (126,252) for h in (0,1)]]for k in ks for p,lab in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]])
    tbl(['试验族','全窗六块 PBO','全窗八块','无 HYPE 八块','有 HYPE 八块','留后八块'],[[name,*[format(num(only(ps,phase=ph,scope=sc,blocks=b),'pbo'),'.2%')for ph,b in [('full','6'),('full','8'),('pre','8'),('post','8'),('late','8')]]]for sc,name in [('fixed6','六项固定对照'),('local','MS135 局部21项'),('union','累计627项')]])
    say('PBO 与 DSR 复用原固定路径的历史选模族，不将风险配平或压力诊断重复当成新策略。无 HYPE 和有 HYPE 累计族均超 20% 上限。入篮后仅两个 126 期块和一个 252 期块，单项不足四块，不能确认跨期稳定。')
    samp=table(uncertainty,'ranks');delta=table(uncertainty,'comparison')
    tbl(['留后重采样','块宽','三项排第一','高于正式版','对正式低 Calmar 差的 95% 经验范围'],[[cls(k),w,format(num(a,'winner'),'.1%'),format(num(a,'betterThanFormal'),'.1%'),format(num(b,'low'),'+.3f')+' 至 '+format(num(b,'high'),'+.3f')]for k in ks for w in ['63','126']for a in pick(samp,key=k,width=w)for b in pick(delta,key=k,width=w,ref='E')])
    say('留后段三条路径的低 Calmar 很接近。补充按日期同步抽取 63／126 期循环块，每档块宽 3,000 次，共同重算低 Calmar，平手均分。保留原净收益，不重走成交。该项只描述历史排序的敏感性，不能作未来胜率。')
    head('四　名义敞口归因，完全独立于晋升')
    gross=both(diagnostic,'gross')
    tbl(['对正式版 · 仅归因','训练名义差','后段终值差','后段 Calmar 差','后段回撤','正式回撤','后段波动率','正式波动率'],[[cls(k),*vals(gross,[('error','.4%'),('relative','+.2%'),('excessCM','+.3f'),('dd','.2%'),('otherDD','.2%'),('vol','.2%'),('refVol','.2%')],key=k,phase='late')]for k in ks])
    say('按同样的前 922 期将平均名义差压至 0.01 个百分点以内，再锁定到后 487 期。该项归因在独立目录，晋升程序不读取这里的数字。三项相对正式版均承担更小的实际波动，终值均落后。此结果不否决任一候选。')
    cash=table(out,'attribution')
    tbl(['风险配平后对正式版 · 留后','加密现金差 U','半导体差 U','第三仓差 U','合计 U','同预留现金归因'],[[cls(k),*vals(cash,[('crypto','+,.0f'),('semi','+,.0f'),('third','+,.0f'),('total','+,.0f'),('sameReserve','+.2%')],key=k,phase='late',series='matched')]for k in ks])
    say('现金按每期 75,000 U 的净损益差求和。同预留现金归因锁定各自预留、双核路径与费用后将第三仓净收益置零。各窗非零换手区间及其年均数见 attribution.csv。合约内部成交与外层虚拟订阅不能折算为实盘成交笔数。没有日级以外的策略调仓决定。')
    head('五　复核结果与版本')
    tbl(['验收项目',*[cls(k)for k in ks],'依据'],[[a['gate'],*[only(checks,key=k,gate=a['gate'])['verdict']for k in ks],a['rule']]for a in pick(checks,key='129E')])
    say('保留 1.3 倍资金缺口及 1.5 倍相对 MS129E 的原压力比较。原母版检验分别为 MS124E 对 39S、MS129E 和 MS134C 对 MS124E。原归因结论与新对照分列。指标逐项判断，不按通过条数评分。无独立前瞻，不晋升。')
    say('本轮不再调倍率争排名。后续优先记录已冻结候选在新增独立高压时段的成交、未退义务和净收益，尤其是 MS134C 的恢复。等风险测试倍率只用于比较，未作为生产参数。')
    allnames=ALLIDS|versions|{k:diag(k)for k in ['139-nominal-'+q for q in CAND]}
    tbl(['标识','冻结版本'],[[k,v]for k,v in allnames.items()])
    say('规则 z8-risk-review@1.0.0。00-plan 是复核协议，01 是逐档校准，02 为六场景，03 为名义归因，03b 为排名敏感性，04 为独立验收。全部已见历史，未使用私有实盘记录。')
    locked(home/'report.md','\n\n'.join(md)+'\n')
    locked(cat/'MS139.html',dashboard(sheet))
    seals={p.name:z.verify(p)for p in folders}
    z.write_frozen(home/'state.json',dict(version='MS139@0.1.0',standard=standard,goal='同训练风险下的双成本晋升复核',registry=allnames,order=ks,verdicts=rank,notionalGate=False,promoted=False,orders=False,forward=0,asof=dates[-1],seals=seals,issues=['正贡献集中','分段过拟合概率','前瞻不足'],next='独立高压行情与新成交记录'))
    z.write_frozen(cat/'MS139.binding.json',dict(seals=seals,failures={p.parent.name:digest(p)for p in home.glob('*/failed_run.json')},report=digest(home/'report.md'),html=digest(cat/'MS139.html'),state=digest(home/'state.json'),code=digest(Path(__file__)),file=Path(__file__).name))
    print(digest(home/'report.md'))
if __name__=='__main__':report()
