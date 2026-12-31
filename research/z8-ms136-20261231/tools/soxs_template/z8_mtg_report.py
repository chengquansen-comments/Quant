"""Standalone Chinese report and frozen interactive tests for MS136–138."""
from .z8_mtg_review_r1 import *
from .z8_mtg_gross import diagnostic
from .z8_mtg_cost import probe
from html import escape
from tools.data_center.storage import atomic_write
def write(p,s):
    raw=s.encode('utf-8')
    if p.exists():assert p.read_bytes()==raw
    else:atomic_write(p,raw)
def options(keys):
    return ''.join('<option value="'+k+'">'+cls(k)+'</option>'for k in keys)
def dashboard(sheet):
    grid=defaultdict(list)
    for row in table(stats,'grid'):
        if row['key']!='129E':continue
        name='-'.join(row[v]for v in ['ref','phase','width','cost'])
        grid[name].append([int(row['wins']),int(row['count']),int(row['valid'])])
    html="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>三仓抗过拟合复核 · MS136–138</title><style>
    body{margin:auto;padding:32px 4vw;max-width:1100px;background:#f0f4f5;color:#1c3442;font:16px/1.65 system-ui,sans-serif}
    h1{font-size:clamp(25px,3.6vw,38px);line-height:1.3}h2{margin-top:38px;font-size:23px}b,small{color:#12625f}
    section{border-radius:12px;background:white;border:1px solid #cddce1;overflow:auto;margin:14px 0;padding:16px}
    table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}
    th,td{padding:8px;text-align:right;white-space:nowrap;border-bottom:1px solid #e1e8eb}th{color:#44677a}td:first-child,th:first-child{position:sticky;left:0;background:#fff;text-align:left;color:#12625f}
    select{font:inherit;margin:0 8px 6px 0;border:1px solid #a5bfc5;border-radius:6px;padding:5px}input{width:min(465px,80%);accent-color:#13645f}svg{min-width:620px;width:100%}</style>
    <small>MS136–138　／　三仓　／　历史复核</small>
    <h1>MS129E 的优势能跨越不同起点吗？</h1>
    <section>比较 <select id="b">"""+options(['E','39S','124E','JLR96'])+"""</select>
    <select id="part"><option value="full">全窗</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option><option value="actual">原执行段</option><option value="late">留后段</option></select>
    <select id="n"><option>126</option><option>252</option></select>期
    <p id="text"></p><div id="graph"></div>
    <input id="slider" type="range" min="0" value="0"><p id="readout"></p>
    <small>横轴为首个完整窗口相对分段起点的偏移天数。绿色为主成本，橙色为压力成本，虚线为 60% 胜率。每种偏移内部不重叠，各偏移之间共享行情。少于四个完整窗口只展示，不计通过。</small></section>"""
    js="""const $=s=>document.getElementById(s);
    function draw(reset){
      let tag=$('b').value+'-'+$('part').value+'-'+$('n').value;
      let a=grid[tag+'-main'],b=grid[tag+'-stress'],n=a.length;
      if (reset) $('slider').value=0;
      $('slider').max=n-1;
      let p=Number($('slider').value),v=q=>q[0]/q[1],x=i=>48+894*i/Math.max(n-1,1),y=r=>216-195*r;
      let valid=0,pass=0;
      for(let i=0;i<n;i++)if(a[i][2]&&b[i][2]){valid++;if(Math.min(v(a[i]),v(b[i]))>=.6)pass++}
      $('text').textContent=valid?'双成本同时达标的起点占 '+(100*pass/valid).toFixed(1)+'%　（'+pass+' / '+valid+'）':'完整窗口不足四个，无法验收。';
      $('readout').textContent='偏移 '+p+' 期　主成本胜 '+a[p][0]+' / '+a[p][1]+'　压力成本胜 '+b[p][0]+' / '+b[p][1]+'　'+(a[p][2]&&b[p][2]?(Math.min(v(a[p]),v(b[p]))>=.6?'通过':'未通过'):'样本不足');
      let s='<svg viewBox="0 0 980 258" role="img" aria-label="起点与胜率">';
      for(const j of [0,.3,.6,1])s+='<path d="M48 '+y(j)+' H942" stroke="'+(j==.6?'#98561b':'#c7d7d9')+'" stroke-dasharray="5 4"/><text x="2" y="'+(y(j)+4)+'" font-size="13">'+Math.round(j*100)+'%</text>';
      for(const j of [0,.25,.5,.75,1]){let t=Math.round(j*(n-1));s+='<text x="'+x(t)+'" y="243" text-anchor="middle" font-size="13">'+t+'</text>'}
      for(const [set,col] of [[a,'#047567'],[b,'#c86926']])s+='<polyline stroke="'+col+'" fill="none" stroke-width="2.2" points="'+set.map((q,i)=>x(i)+','+y(v(q))).join(' ')+'"/>';
      $('graph').innerHTML=s+'<path stroke="#1b3346" d="M'+x(p)+' 18 V222"/></svg>';
    }
    for(let n of ['part','n','b']) $(n).onchange=()=>draw(true);$('slider').oninput=()=>draw(false);draw(true);"""
    return html+''.join(sheet)+'<script>const grid='+json.dumps(grid)+';'+js+'</script></html>'
def run():
    packs=[plan,one,stats,two,tests,probe,three,diagnostic,summary]
    assert all(check(x) for x in packs)
    mt=table(stats,'metrics');s=[];md=['# MS136–138　三仓抗过拟合复核']
    def say(v):
        s.append('<p>'+escape(v)+'</p>');md.append(v)
    def section(v):
        s.append('<h2>'+escape(v)+'</h2>');md.append('## '+v)
    def tbl(names,rows):
        rows=[list(map(str,row))for row in rows]
        assert all(len(r)==len(names)for r in rows)
        md.append('\n'.join('| '+' | '.join(r)+' |'for r in [names,['---']*len(names),*rows]))
        def cells(v,t):return '<tr>'+''.join('<'+t+'>'+escape(i)+'</'+t+'>'for i in v)+'</tr>'
        s.append('<section><table>'+cells(names,'th')+''.join(cells(r,'td')for r in rows)+'</table></section>')
    def pairval(rows,name,f='.2%',**kw):
        out=[]
        for c in costs:
            row=pick(rows,cost=c,**kw)
            assert len(row)==1,(name,kw,len(row))
            q=row[0][name];out.append(format(float(q),f) if q else '不足')
        return '／'.join(out)
    def dual(rows,tags,**kw):
        return [pairval(rows,n,f,**kw)for n,f in tags]
    def mval(k,ph,n,f='.2%'):return pairval(mt,n,f,key=k,phase=ph)
    def low(k,ph):return format(min(float(t['calmar'])for t in pick(mt,key=k,phase=ph)),'.4f')
    say('结论　MS129E 仍适合做防守对照。它通过六种执行情景的 1.3 倍压力测试，在相近历史波动下优于正式 MS109b，但对 MS124E 的长期代价集中在少数时段。等名义和分阶段过拟合检验仍未通过。本轮无晋升、无交易、无参数寻优。')
    say('2021-05-03 至 2026-12-10 共 1,409 个纽约共同收益期。各格为主／压成本，10／30 基点与原始费用和资金费。75,000 U 固定执行规模，各期收益连乘。回撤含周末，Calmar 按共同收盘。前 109 期为代理，后 1,300 期模拟交易。上游使用精简半导体 SV44-live 和 plainStep，保留两币前置参考。正式 MS109b 保留油仓原映射。历史均已见。')
    section('对照与分段')
    for ph,name in [('full','全窗'),('pre','无 HYPE · 1,091 期'),('post','有 HYPE · 318 期')]:
        tbl([name,'净年化','日历最大回撤','较低 Calmar','索提诺','对正式 MS109b 终值','平均名义'],[[cls(k),mval(k,ph,'cagr'),mval(k,ph,'dd','.3%'),low(k,ph),mval(k,ph,'sortino','.3f'),mval(k,ph,'relative','+.2%'),mval(k,ph,'gross')]for k in ALL])
    tbl(['全窗','净值倍数','10% 次数','15% 次数','20% 次数','20% 天数','最长回撤天数','尾部均损','上涨捕获','年换手'],[[cls(k),*[mval(k,'full',n,f)for n,f in [('multiple','.1f'),('n10','.0f'),('n15','.0f'),('n20','.0f'),('d20','.0f'),('longest','.0f'),('tailLoss','.2%'),('upcapture','.2%'),('turn','.2f')]]]for k in ALL])
    say('2025-09-05 收盘为成分分界，各段重置评价高水位，保留持仓与资金连续性。分段同时反映市场变化。净值倍数未模拟交易规模随净值扩大。尾部为最差 5% 收益的平均损失，上涨捕获相对正式 MS109b。各窗非零换手日和年均天数见指标表，组合外层未保留全部实际订单，不能当实盘成交次数。')
    section('第一轮　起点和选择方式')
    refs=['E','39S','124E','JLR96']
    points=table(stats,'phase');fixed=table(stats,'fixed')
    def offset(k,b,w,ph='full'):
        t=pick(points,key=k,ref=b,width=str(w),phase=ph)[0]
        return (t['both']+'/'+t['usable']+'  '+format(float(t['fraction']),'.1%')) if int(t['usable'])else '证据不足'
    def win(k,b,w,tail):
        return '／'.join(t['wins']+'/'+t['count'] for t in pick(fixed,key=k,ref=b,phase='full',width=str(w),tail=str(tail)))
    tbl(['MS129E 对照','126 首','126 尾','252 首','252 尾','126 达标起点','252 达标起点'],[[cls(b),*[win('129E',b,w,tail)for w in (126,252)for tail in (0,1)],offset('129E',b,126),offset('129E',b,252)]for b in refs])
    tbl(['比较对象','全窗 126','全窗 252','入篮前 126','入篮前 252'],[[cls(k)+' 对 '+cls(b),*[offset(k,b,w,p)for p in ['full','pre']for w in [126,252]]]for k in CAND for b in ['E','39S']])
    say('首尾均按不重叠窗口内 Calmar 胜负计数。改变第一个完整窗口起点后，各成本胜率同时至少 60% 才算该起点达标。各起点并非独立样本，不能加总。入篮后只有 2 个完整 126 期窗口和 1 个 252 期窗口，均不足四个。全窗对 39S 看似稳定，但主成本 126 期尾对齐只赢 6/11，压力档 252 期尾对齐只赢 2/5。')
    walk=both(one,'walk');folds=read(one/'protocol.json')['parameters']['details']['folds']
    tbl(['选模','对正式终值','对 39S 终值','对 MS124E 终值','对 MS129E 终值','选模 Calmar'],[[name,*[pairval(walk,'relative','+.3%',method=mode,part='joint',ref=b)for b in ['E','39S','124E','129E']],pairval(walk,'calmar','.3f',method=mode,part='joint',ref='E')]for mode,name in [('expand','扩展'),('rolling','滚动')]])
    tbl(['训练起点 · 滚动','训练末日','验证开始','验证末日','扩展选择','滚动选择'],[[q['trainStart'],q['trainEnd'],q['start'],q['end'],cls(p['key']),cls(q['key'])] for p,q in zip(folds['expand'],folds['rolling'])])
    say('起始 504 期训练，隔离 21 期，每 126 期根据三候选的较低 Calmar 重选。验证从 '+dates[525]+' 起，最末 2 期计入合并结果，不单独年化。按实际模拟库存衔接。两种方式均未选 MS129E，也均未超越一直使用 MS124E。选择范围是事后确定的历史候选，不能视作独立前瞻。')
    section('第二轮　收益由多少段行情提供')
    cc=table(tests,'concentration');pp=table(tests,'paired');intervals=table(tests,'intervals')
    tbl(['MS129E 对照','正贡献段','负贡献段','最大占比','前三占比','有效正段','去前三净值差'],[[cls(b),*dual(cc,[('positive','.0f'),('negative','.0f'),('top1','.2%'),('top3','.2%'),('effective','.2f'),('remove3','+.2%')],key='129E',ref=b,basis='event')]for b in refs])
    tbl(['MS129E 对照','主档终值差','压档终值差','126期重采样下界','126期重采样上界','联合 p','Holm 校正 p'],[[cls(b),format(float(t['main']),'+.2%'),format(float(t['stress']),'+.2%'),*dual(intervals,[('low','+.2%'),('high','+.2%')],key='129E',ref=b,phase='full',width='126'),format(float(t['p']),'.4f'),format(float(t['holm']),'.4f')] for b in refs for t in pick(pp,key='129E',ref=b)])
    say('按原 14 段分组，首段为代理。去前三为扣除净对数贡献的归因。用 63 和 126 期配对循环块各抽样 5,000 次，表列 126 期经验 95% 区间。原事件双成本一起翻转符号，取两档累计对数差的较小者作单侧检验，对 13 个比较做 Holm 校正。对正式 MS109b 的原始 p 值较小，校正后高于 0.05。事件未必独立且符号对称性未证实，校正也未涵盖历次选模。')
    rr=table(summary,'withdraw')
    tbl(['切回 MS124E','起点','终点','相对 MS129E 终值','段内影响','后续影响','切回后对 MS124E','半导体现金差 U'],[[t['event'],t['start'],t['end'],*dual(rr,[('turnBack','+.3%'),('direct','+.3%'),('later','+.3%'),('relative','+.3%'),('cashDeltaSemi','+,.0f')],event=t['event'])]for t in pick(rr,cost='main')])
    cost=table(probe,'cost')
    tbl(['2024-01-24 至 05-20','含旧义务峰值','超限天数','超限分钟','仅持仓峰值'],[[cls(k),*dual(cost,[('peak','.3%'),('hits','.0f'),('overMinutes','.0f'),('held','.3%')],key=k,phase='within')]for k in ['129E','137B06','124E']])
    say('逐段只去掉 MS129E 相对 MS124E 的审批改动，重演两币参考和全部后续成交。段内与后续按乘法合成。只有 137B06 切回后，两档终值及 Calmar 都反超收益母版。该段的事后分钟复核显示，2024-02-29 的缺口也随之回归。该段不可设为交易例外。')
    section('第三轮　先定风险预算，再看后段')
    vol=both(three,'match');gross=both(diagnostic,'gross');orig=table(summary,'matched')
    level=[('scale','.5f'),('error','.4%'),('matched','.0f'),('relative','+.3%'),('excessCM','+.4f'),('dd','.3%'),('otherDD','.3%')]
    tbl(['前 922 期校准','调后倍率','训练误差','达到容差','后 487 期终值差','Calmar 差','候选回撤','对照回撤'],[[lab+' 对 '+cls(b),*dual(rows,level,phase='late',ref=b)]for lab,rows,ls in [('波动',vol,['E','39S','124E']),('名义',gross,['E','39S'])]for b in ls])
    tbl(['同一后段','候选年化波动','对照年化波动','候选平均名义','对照平均名义','有 HYPE 终值差'],[[lab+' 对 '+cls(b),*dual(rows,[('vol','.2%'),('refVol','.2%'),('gross','.2%'),('refGross','.2%')],phase='late',ref=b),pairval(rows,'relative','+.3%',phase='post',ref=b)]for lab,rows in [('波动',vol),('名义',gross)] for b in ['E','39S']])
    say('训练截止 2024-12-31，每档仅按训练风险差确定倍率，后段不再调整。波动相对误差容差 0.5%，名义容差 0.01 个百分点。1 表示满足，0 仅作近似。波动匹配降低历史标准差较高一侧的核心请求。名义匹配降低名义较高一侧的请求。二者均重算跨仓影响。相同训练窗的名义匹配是在看过波动结果后补做的归因，不追认验收。')
    say('两种配平都只看前 922 期。对正式 MS109b，后段按训练期波动率匹配，MS129E 终值领先 4.30%／4.28%。按训练期名义匹配，终值落后 7.63%／7.31%，日历回撤却浅 1.08／1.13 个百分点，Calmar 仍较高。这与配平方式改变后承担的实际波动和敞口有关。对 39S 的压力成本训练名义误差约 0.0262 点，超过 0.01 点，结果仅供参考。')
    tbl(['原全窗等名义复核','全窗终值差','名义残差','候选 Calmar','对照 Calmar'],[[cls(k)+' 对 '+cls(b),*dual(orig,[('relative','+.3%'),('gap','.5%'),('cm','.3f'),('otherCM','.3f')],key=k,ref=b,phase='full')]for k in CAND for b in (['39S'] if k=='124E'else ['E','39S','124E'])])
    say('全窗名义匹配复用 MS130、MS135 的完整成交模拟。对 MS124E 的压力成本档误差超出容差，因此只有近似值。训练波动匹配可以保留不同名义量，单靠此结果不能证明相同资金占用下的独立增益。')
    stress=table(summary,'stress');severe=table(summary,'severe')
    scenarios=[('normal','常规'),('half','加密半量'),('half3','第三仓半量'),('stuck','旧仓阻塞'),('single','延迟一期'),('omit','去油')]
    tbl(['MS129E 情景','1.3 倍日级峰值','分钟峰值','合并超限日','日历回撤','对同情景正式终值'],[[name,*dual(stress,[('dayPeak','.3%'),('maxMinute','.3%'),('hits','.0f'),('dd','.2%'),('relative','+.2%')],key='129E',case=case,phase='full')]for case,name in scenarios])
    tbl(['压力与参数','常规分钟峰值','加密半量分钟峰值','1.5 倍固定本金超限日','情景数'],[[cls(k),*[pairval(stress,'maxMinute','.3%',key=k,case=sc,phase='full')for sc in ['normal','half']],*dual(severe,[('fixedHits','.0f'),('scenes','.0f')],key=k)]for k in ['E','39S','124E','129E','134C','130L','130H']])
    say('上轮未做的 MS129E 延迟及去油分钟回放已补齐，原逐日净值、目标、账本、审批逐值一致。本轮另将两项邻档补做半量。MS130L 与 MS130H 分别把预留强度改为半倍与 1.5 倍，最多降 2.5 点。邻档只有两个场景，超限日不能与六场景直接比较。')
    say('1.3 倍冲击按加密 52%、杠杆半导体工具 58.5%、SPY 19.5% 的不利波动和第三仓 45% 损失、15% 维持保证金估计。分钟按加密回放计，同期半导体与第三仓按既有义务估计。峰值覆盖在途、全段延后卖出及同分钟先买。100% 为模型资金线，不能解释为实际强平概率。')
    section('验收与证据边界')
    pf=table(stats,'pbo')
    tbl(['试验范围','全窗八块','全窗六块','无 HYPE 八块','有 HYPE 八块','留后八块'],[[lab,*[format(float(pick(pf,scope=sc,phase=p,blocks=n)[0]['pbo']),'.2%')for p,n in [('full','8'),('full','6'),('pre','8'),('post','8'),('late','8')]]]for sc,lab in [('fixed6','六项固定对照'),('local','上一轮21项'),('union','历史627项')]])
    ds=table(stats,'dsr')
    say('历史族按双成本日收益去重后全窗 581 条。累计口径复用上轮已核验结果。六项固定对照以双成本较低 Calmar 排序再测。MS129E 累计族自相关调整 DSR 为 '+pairval(ds,'adjusted','.3%',scope='union',phase='full',key='129E')+'。DSR 衡量收益统计强度，无法代替对强基线的增量检验。')
    gates=table(summary,'gates')
    tbl(['MS129E 验收','要求','结果'],[[r['item'].replace('-E-','-MS109b-').removesuffix('-E')+(' 对 MS109b' if r['item'].endswith('-E')else ''),r['rule'],r['status']] for r in gates])
    say('保留正式 MS109b、研究基准 JLR96、收益母版 MS124E、防守母版 MS129E 及 MS134C。优先冻结前瞻，记录高压力减仓和未退义务的真实持续时间，等待独立行情验证。此轮没有新增正式版本或执行权限。')
    section('复现说明')
    allnames=ALLIDS|ids()|{v:diag(v)for v in ['138-gross-E','138-gross-39S']}
    tbl(['登记或研究编号','版本'],[[q,v]for q,v in allnames.items()])
    say('01 为时间外推，01b 为起点与统计复核。02-events-r1 逐段回放，02b 是统计归因，02c 是事后核对危机成本。03 为训练配平与真实时钟压力，03b 为附加名义对照。04-review-r1 为验收。原事件表的现金差与名义字段重名，原总表压力峰值与净值峰日字段重名，均保留原协议和中止记录，分开字段后重跑。')
    write(home/'report.md','\n\n'.join(md)+'\n')
    write(cat/'MS138.html',dashboard(s))
    seals={p.name:z.verify(p)for p in packs}
    z.write_frozen(home/'state.json',dict(version='MS136-138@0.1.0',goal='验证 MS129E 防守代价与两成本稳健性',registry=allnames,selected='129E',qualified=False,promoted=False,orders=False,forward=0,asof=dates[-1],checks=gates,seals=seals,findings=['相对正式策略的跨起点表现好于相对收益母版','切回2024年初的保护段可提升终值但恢复缺口','同波动优于正式，同名义证据不足以支持晋升'],next='独立前瞻检验高压减仓与旧义务解除，避免按历史日期调整'))
    z.write_frozen(cat/'MS138.binding.json',dict(seals=seals,failures={p.parent.name:digest(p)for p in home.glob('*/failed_run.json')},report=digest(home/'report.md'),html=digest(cat/'MS138.html'),state=digest(home/'state.json'),code=digest(Path(__file__)),file=Path(__file__).name))
    print(digest(home/'report.md'))
if __name__=='__main__':run()
