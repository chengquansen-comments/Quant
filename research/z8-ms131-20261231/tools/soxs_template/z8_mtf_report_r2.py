"""Chinese evidence report and local interactive chart."""
from .z8_mtf_audit_r1 import *
from .z8_mtf_neighbor import side
from .z8_mtf_event import probe
from html import escape
from tools.data_center.storage import atomic_write
def label(k):return {'39S':'BZW39S','E':'正式 MS109b','31':'BZW31','F':'BZR03-F','JLR96':'JLR96'}.get(k,'MS'+k)
def frozen(p,body):
    raw=body.encode('utf-8')
    if p.exists():assert p.read_bytes()==raw
    else:atomic_write(p,raw)
def chart(sheet,metrics):
    ks=[lead(),*bench,*[t for t in new if t!=lead()],*variants()]
    choices=''.join(f'<option value="{k}">{label(k)}</option>'for k in ks)
    names={'full':'全窗','pre':'无 HYPE','post':'有 HYPE','design':'筛选段','late':'留后段','actual':'原 1,300 期','bz':'BZ 可用期'}
    times=''.join(f'<option value="{q}">{n}</option>'for q,n in names.items())
    curves={c:{k:np.round(np.log(data(c,k)['nav']),10).tolist()for k in ks}for c in costs}
    head="""<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MS131–135 三仓研究</title><style>
    body{background:#f3f5f2;color:#163037;font:16px/1.7 system-ui,sans-serif;max-width:1130px;margin:auto;padding:3% 5% 60px}
    .box{background:white;border:1px solid #d3deda;border-radius:12px;padding:12px 16px;margin:12px 0;overflow:auto}
    table{font-size:14px;width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}th,td{padding:8px;text-align:right;white-space:nowrap;border-bottom:1px solid #e1e7e3}
    th:first-child,td:first-child{position:sticky;left:0;text-align:left;background:white;color:#00695f}th{color:#5e736e}select{font:inherit;margin:4px;border:1px solid #b6c9c4;padding:5px;border-radius:6px;background:white}
    svg{width:100%;min-width:625px}b{color:#006b5c}h2{font-size:22px;margin-top:30px}h1{font-size:clamp(24px,4vw,36px);line-height:1.4}small{color:#58716c}
    </style><body><small>三仓研究　／　MS131 至 MS135　／　历史模拟</small><h1>卖出旧仓后，V7 何时可以加回来？</h1>
    <div class="box">方案 <select id="x">"""+choices+"""</select> 对照 <select id="y">"""+choices+"""</select><select id="c"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="p">"""+times+"""</select>
    <select id="m"><option value="rel">相对收益</option><option value="dd">共同收盘回撤</option></select><p><b id="value"></b></p><div id="plot"></div><small>绿色为所选策略，回撤图的橙色为对照。每段重置评价高水位，表内最大回撤另计周末。</small></div>"""
    js="""const $=s=>document.getElementById(s);
    function draw(){
     const [l,r]=spans[$('p').value],u=curves[$('c').value],x=u[$('x').value],y=u[$('y').value],single=$('m').value=='rel';
     function dd(v){let peak=v[l];return v.slice(l,r+1).map(z=>{peak=Math.max(z,peak);return Math.expm1(z-peak)*100})}
     const a=single?x.slice(l,r+1).map((v,i)=>Math.expm1(v-x[l]-y[l+i]+y[l])*100):dd(x),b=single?[]:dd(y);
     const lo=Math.min(-1,...a,...b),hi=Math.max(1,...a,...b),X=i=>74+854*i/(r-l),Y=t=>16+208*(hi-t)/(hi-lo);
     let svg='<svg viewBox="0 0 990 270" role="img" aria-label="净值差和回撤">';
     for(const m of [lo,0,hi])svg+='<path stroke="#d7e0df" d="M74 '+Y(m)+'H928"/><text font-size="13" x="1" y="'+(Y(m)+5)+'">'+m.toFixed(1)+'%</text>';
     for(let j=0;j<=4;j++){let i=Math.round(j*(r-l)/4);svg+='<text x="'+X(i)+'" y="254" text-anchor="middle" font-size="13">'+dates[l+i]+'</text>'}
     function line(v,col){return '<polyline fill="none" stroke="'+col+'" stroke-width="2" points="'+v.map((w,i)=>X(i).toFixed(1)+','+Y(w).toFixed(1)).join(' ')+'"/>'}
     $('plot').innerHTML=svg+(single?'':line(b,'#c36524'))+line(a,'#047868')+'</svg>';
     $('value').textContent=dates[l]+' 至 '+dates[r]+'　'+(single?'相对终值 '+a.at(-1).toFixed(3)+'%':'收盘最大回撤 '+(-Math.min(...a)).toFixed(2)+'% ／ '+(-Math.min(...b)).toFixed(2)+'%');
    }
    $('y').value='124E';for(const n of ['x','y','c','p','m'])$(n).onchange=draw;draw();"""
    hot={}
    for c in costs:
        hot[c]={}
        for sc in ('normal','half'):
            hot[c][sc]={}
            for q in ('129E','131C','133D','134C','135L','135H'):
                p=side if q in variants() and sc=='half' else None
                mm=load(p/f'{c}-{q}-half-minutes.npz') if p else load(mfile(c,q,sc))
                vals=np.stack([mm['peak_'+name] for name in ['equity','pending','buy_first','tie_first']],1)
                indices=np.argsort(-vals.max(1))[:5]
                hot[c][sc][q]=[[dates[cut+i],*np.round(100*vals[i],6).tolist()]for i in indices]
    head+="""<div class="box"><b>1.3 倍冲击下最接近资金上限的五天</b><br>
    <select id="rk"><option>134C</option><option>129E</option><option>131C</option><option>133D</option><option>135L</option><option>135H</option></select>
    <select id="rs"><option value="half">加密半量</option><option value="normal">常规</option></select>
    <select id="rc"><option value="main">主成本</option><option value="stress">压力成本</option></select>
    <div id="danger"></div><small>风险表按 1,300 个执行期，独立于上图。红色为压力达到 100%。推迟卖出会保留加密旧仓，按固定本金计算。各列峰值可能在不同分钟出现。</small></div>"""
    js+='const hot='+json.dumps(hot)+""";
    function riskPanel(){
     const v=hot[$('rc').value][$('rs').value][$('rk').value];
     $('danger').innerHTML='<table><tr><th>起始日</th><th>模拟持仓</th><th>含在途及旧义务</th><th>全段推迟卖出</th><th>同分钟先买</th></tr>'+
     v.map(t=>'<tr><td>'+t[0]+'</td>'+t.slice(1).map(n=>'<td style="color:'+(n>=100?'#a22b12':'#18484c')+';background:linear-gradient(to right,'+(n>=100?'#ffdfd2':'#dfefea')+' '+Math.min(100,Math.max(0,(n-80)*5))+'%, transparent 0)">'+n.toFixed(4)+'%</td>').join('')+'</tr>').join('')+'</table>'
    }
    for(const n of ['rk','rs','rc'])$(n).onchange=riskPanel;riskPanel();"""
    return head+''.join(sheet)+'<script>const curves='+json.dumps(curves)+',dates='+json.dumps(dates)+',spans='+json.dumps(spans)+';'+js+'</script></body></html>'
def report():
    assert leaders()==['131C','131C','131C','134C'] and base124.check(panel)
    allp=[plan,*stages,d5,dd,side,probe,qa,prefixcheck,audit]
    assert all(check(p)for p in allp)
    k=lead();mt=table(audit,'metrics');md=['# MS131–135　三仓整合五轮复核'];sheet=[]
    def say(t):md.append(t);sheet.append('<p>'+escape(t)+'</p>')
    def head(t):md.append('## '+t);sheet.append('<h2>'+escape(t)+'</h2>')
    def tbl(headers,lines):
        lines=[list(map(str,row))for row in lines]
        md.append('\n'.join(['| '+' | '.join(row)+' |'for row in [headers,['---']*len(headers),*lines]]))
        render=lambda row,tag:'<tr>'+''.join('<'+tag+'>'+escape(u)+'</'+tag+'>'for u in row)+'</tr>'
        sheet.append('<div class="box"><table>'+render(headers,'th')+''.join(render(row,'td')for row in lines)+'</table></div>')
    def dual(rows,name,fmt='.2%',**filters):
        result=[]
        for c in costs:
            r=select(rows,cost=c,**filters);assert len(r)<=1,(name,filters)
            result.append(format(float(r[0][name]),fmt)if r and r[0][name] else '不足')
        return '／'.join(result)
    def show(i,n,p='full',fmt='.2%'):return dual(mt,n,fmt,key=i,phase=p)
    def low(i,p='full',n='calmar'):return format(min(float(t[n])for t in select(mt,key=i,phase=p)),'.4f')
    say('本轮锁定 '+label(k)+'，未达晋升要求。相对防守母版 MS129E 的终值变化为 '+show(k,'129E',fmt='+.3%')+'，相对收益母版 MS124E 为 '+show(k,'124E',fmt='+.3%')+'。以资金缺口和等名义重演为先，保留两份母版及原正式版本。')
    say('2021-05-03 共同收盘至 2026-12-10，共 1,409 个收益期。每格依次为主成本与压力成本，沿用 10／30 基点、实际资金费模型与原费用。按 75,000 U 固定规模模拟执行，各期净收益连乘构造指数。复利倍数未模拟订单随账户指数扩大后的容量。全部历史均已见，独立前瞻为零。')
    head('一　相同窗口、相同本金')
    focus=['E','F','JLR96','31','39S','124E','129E',k]
    tbl(['路径','净年化','日历最大回撤','低 Calmar','索提诺','相对 MS124E 终值','平均总名义'],[[label(i),show(i,'cagr'),show(i,'dd',fmt='.3%'),low(i),show(i,'sortino',fmt='.4f'),show(i,'relative',fmt='+.3%'),show(i,'gross')]for i in focus])
    say('正式 MS109b 保留油仓的原映射。BZR03-F 用于分开油仓映射差异，BZW31 保留原 50% 申请上限。39S 采用 75% 上限，优先退回多余被动预留。MS124E 继承 39S，进一步退回可用现金，增强分歧时按双核名义需求分配。研究基准 JLR96 和正式版本均不变。')
    tbl(['路径','期末指数倍数','10% 次数','15% 次数','20% 次数','20% 天数','最长回撤天数','最差5%均损','上涨捕获','年单边换手'],[[label(i),show(i,'multiple',fmt='.1f'),*[show(i,n,fmt='.0f')for n in ['n10','n15','n20','d20','longest']],show(i,'tailLoss'),show(i,'upcapture'),show(i,'turn',fmt='.2f')]for i in ['E','39S','124E','129E',k]])
    say('Calmar 按共同收盘计算，每组取主压较小者。日历回撤包含周末，索提诺以零为目标。主档最大回撤位于共用代理段，需另看 1,300 期执行段。上涨捕获相对母版。')
    tbl([label(k)+' 终值变化','对 MS124E','对 MS129E','相对 39S','相对正式 MS109b'],[[lab,*[show(k,n,p,'+.3%') for n in ('124E','129E','39S','E')]]for p,lab in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE'),('late','留后段')]])
    say('候选对防守母版的六种执行情景终值均有改善，相对收益母版则都落后。正式 MS109b 的初始平均总名义较低，必须结合同名义结果解释原始差距。')
    head('二　按成交确认恢复额度')
    say('水为真实退出能力。用相邻收盘的净数量减少与前次批准的应减量取小，按上一收盘价计。加密净数量逐期用模拟买卖成交对账。价格漂移、撤单、拟卖未成、超过原减量的超额部分不提供额度。半导体还要求同一工具内层存在相反的净成交。内层与组合层规模不同，内层只作有无确认。')
    say('土和金先保障当前义务。每期先按 MS129E 批准，已持、在途买单、V7 结转与第三仓占用不扣减。仅在有确认时，续持且仍在原目标内的 V7 被拒部分才可恢复。标准第一步不超过该缺口的四分之一及 0.625 个压力百分点，连续有额度时最多翻倍。审批线最高 97.5%，不重开已退出仓位。风险额度不等于可提取现金。')
    say('木为同向续持资格，火为已批准的趋势增强。只改变增量请求，未在币种之间另设优先权。五日趋势对照看方向与该工具五期价格变化是否一致。V7 的外层只做风险订阅，组合层没有逐笔真实委托，不能把内部回放当成实盘回执。')
    ac=table(audit,'actions')
    tbl(['常规 · 1,300 期','确认日','恢复日','相隔超过21期的组数','少批增强日','V7 恢复名义 U','少批名义 U','对 MS129E 终值'],[[label(i),*[dual(ac,t,f,key=i,phase='full',case='normal')for t,f in [('receipts','.0f'),('repaired','.0f'),('clusters','.0f'),('trimmed','.0f'),('extra',',.0f'),('cut',',.0f'),('relative','+.3%')]]]for i in [*new,*variants()]])
    say('恢复名义为固定当日输入，比较应用规则前后批准差异的总和，不能视作净利润。只认 V7 的 131V 有 84／79 个确认日，没有一次实际恢复。131B 与 131C 常规经济路径重合。常规 13／14 个加密减仓确认且同向 V7 受限的日期里，已批可撤的加密可选新增均为零。')
    say('精简版 MS134C 只认加密净减量，当期有效，不连续加速。没有满足条件的需求就不补。没有动用价格过滤器或新增择时。本轮 MS134F 与 MS134C 经济路径相同，常规两档均记录 11 次额度变化，分别只有 10／9 次达到 1 U。1 U 只是展示尺度，不参与策略决策。')
    head('三　逐轮选择与失败项')
    for i,gp in enumerate(groups):
        q=table(stages[i],'design')
        tbl(['第 '+str(i+1)+' 轮','机制','筛选超限日合计','筛选低 Calmar','全窗净年化','全窗回撤','全窗低 Calmar','留后对母版终值'],[[label(t),explain.get(t,'上轮结果'),select(q,key=t)[0]['hits'],low(t,'design'),show(t,'cagr'),show(t,'dd',fmt='.3%'),low(t),show(t,'relative','late','+.2%')]for t in [q[0]['key'],*gp]])
        say('本轮保留 '+label(leaders()[i])+'。'+['未用后段反选。131C 的主成本加密半量回放在 2025-05-08 超线。','132T 的五日确认没有挡住该次超限。132S 和 132X 常规路径与 MS129E 等价。','133D 未用额度最多保留三期，先进先用。恢复覆盖扩大，但 2024-02-29 主成本常规超线。133W 在五期方向转弱时少批可选新增。','134E 只留必要的行情状态，对上轮路径双成本常规与加密半量核对一致。134F 取消连续加速，134C 再仅认加密。按协议优先选通过容差的简化方案，等价路径不重复计入证据。'][i])
    say('只用截至 2024-12-31 的 922 期选方案。两成本分别合并常规与加密半量的日级和分钟超限日期，再加总两档。先少超限，再少最差回撤恶化，再比较原值与逐仓等名义 Calmar 增量的较弱一项、低 Calmar 和低索提诺。精简须无新增缺口，保留低 Calmar 的 99.5%，两档年化降幅各不超过 0.5 点、回撤增幅不超过 0.1 点。第五轮仅作验证。')
    head('四　资金流转与跨阶段表现')
    for ph,title in [('pre','无 HYPE · 1,091 期'),('post','有 HYPE · 318 期'),('actual','原执行段 · 1,300 期'),('late','留后 · 487 期'),('bz','BZ 可用 · 175 期')]:
        tbl([title,'净年化','日历最大回撤','低 Calmar','低索提诺','相对 MS124E 终值'],[[label(i),show(i,'cagr',ph),show(i,'dd',ph,'.3%'),low(i,ph),low(i,ph,'sortino'),show(i,'relative',ph,'+.3%')]for i in ['E','39S','124E','129E',k]])
    say('各条路径前 109 期均使用历史日级代理，2021-10-06 起对照真实可用的市场数据与模拟交易。2025-09-05 共同收盘为 HYPE 分界，分窗重设评价高水位，不清空组合持仓。留后期从 2024 年最后一个共同收盘归一。原油按 BNO 产生信号，BZ 上市后采用期内合约成交和资金费，175 期不能代表全部资产都是原生合约。')
    steps=table(audit,'steps');legs=table(audit,'leg')
    tbl(['相对直接上轮','加密增量 U','半导体增量 U','第三仓增量 U','当步终值差','增强改变期数','选标改变期数'],[[label(i),*[dual(steps,q,f,key=i)for q,f in [('crypto','+,.0f'),('semi','+,.0f'),('third','+,.0f'),('step','+.3%'),('changeBoost','.0f'),('owners','.0f')]]]for i in new])
    tbl([label(k)+' 对 MS124E','加密 U','半导体 U','第三仓 U','净增 U','同预留现金终值差'],[[lab,*[dual(legs,q,f,key=k,phase=p)for q,f in [('crypto','+,.0f'),('v7','+,.0f'),('third','+,.0f'),('total','+,.0f'),('cashRelative','+.2%')]]]for p,lab in [('full','全窗'),('pre','入篮前'),('post','入篮后')]])
    say('现金差按 75,000 U 固定规模各期净损益之差相加。同预留现金对照保持每条路径原本的双核成交、占用和成本，第三仓收益置零后复合，仅供归因。HYPE 两段包含市场变化，分段差异不能直接归因于成分调整。')
    tbl(['相对防守母版','加密 U','V7 U','第三仓 U','净现金差 U','恢复日','相对终值'],[[lab,*[dual(ac,q,f,key=k,phase=p,case='normal') for q,f in [('retCrypto','+,.1f'),('retSemi','+,.1f'),('retThird','+,.1f'),('net','+,.1f'),('repaired','.0f'),('relative','+.3%')]]]for p,lab in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE'),('late','留后')]])
    pc=both(prefixcheck,'channel')
    tbl(['上游申请核对','参考路径恢复期数','组合层恢复期数','终值相对 MS129E','净年化'],[[label(i),*[dual(pc,t,f,key=i,phase='full')for t,f in [('reference','.0f'),('target','.0f'),('relative','+.4%'),('cagr','.3%')]]]for i in [k,'135P']])
    say('初次按组合层首次放行划组时，发现此前已有净值差异，原审计中止。复核定位到前 982 期另有一套生成两币申请的参考计算。11 月 4 日先在参考路径触发，11 月 5 日改变组合申请，11 月 15 日才出现组合直接放行，均在 2021 年。原 MS134C 完整重跑与原账本逐位一致。后验对照 Z8.MS135P@0.1.0 固定前置审批为 MS129E，仅在最终组合恢复，双档仍略有增益。参考路径的恢复次数不能算进真实组合。')
    head('五　持有资格、实仓与成交')
    inv=table(qa,'inventory')
    tbl(['固定上游与路径反馈','双核反事实数','第三仓反事实数','第三仓金额有差异的期数','重启时有旧仓','资金反馈后选标变化期数'],[[lab,*[dual(inv,q,'.0f',case=s)for q in ['coreTrials','thirdTrials','thirdChanges','reentryStock','ownerFeedback']]]for s,lab in [('normal','正常'),('single','延迟一期'),('half','加密半量'),('half3','第三仓半量'),('stuck','旧仓阻塞')]])
    say('固定原始申请与资金授权，空仓、残量、未成交、反向或在途情况不能改变方向或续持资格。重算资金后，上游可用额度可以发生变化。合成序列专测退出、重新启动与反向，实仓控制尚可提交的数量。前 982 期加密取历史两币交接后的申请，余下按仓龄前请求。正常报价沿用原时钟，旧版 39S 仅按既有规则重演。')
    st=table(audit,'stress')
    tbl([label(k)+' 执行情景','相对 MS124E 终值','日历回撤','Calmar','加密成交率','加密减仓成交率','V7 调拨费 U','资金费净贡献 U'],[[lab,*[dual(st,q,f,key=k,case=s)for q,f in [('relative','+.2%'),('dd','.2%'),('calmar','.3f'),('filled','.2%'),('reductions','.2%'),('transfer',',.0f'),('fund','+,.0f')]]]for s,lab in [('normal','正常'),('single','延迟一期'),('half','加密半量'),('half3','第三仓半量'),('stuck','旧仓阻塞'),('omit','去布油')]])
    dif=table(audit,'stress_comparison')
    tbl(['终值相对同情景','MS124E','MS129E','39S','正式 MS109b'],[[lab,*[dual(dif,'relative','+.3%',ref=b,case=s,phase='full')for b in ['124E','129E','39S','E']]]for s,lab in [('normal','正常'),('single','迟一期'),('half','加密半量'),('half3','第三仓半量'),('stuck','阻塞'),('omit','去油')]])
    trades=table(audit,'filled_days')
    tbl(['执行段','加密成交日','V7 内层成交日','第三仓有交易费日','并集日数','年均天数'],[[lab,*[dual(trades,t,'.0f',key=k,phase=p) for t in ['crypto','semiInner','thirdFees','union','annual']]]for p,lab in [('actual','执行段'),('pre','入篮前执行段'),('post','入篮后')]])
    say('各仓按共同区间去重。加密按成交时间，V7 按内层回放成交日，第三仓以交易费发生为代理。组合外层全部实单笔数不可核实。日线外无额外风控决策。各策略各窗口的非零换手天数另见 turn_days.csv。加密订单按既定时钟模拟，分钟仅用于核验。')
    head('六　极端压力与旧仓')
    mm=table(audit,'minutes');peak=table(audit,'peaks')
    tbl(['1.3 倍压力','情景','分钟持仓峰值','含余单及旧义务峰值','含义务超限分钟','全部买入先行峰值'],[[label(i),lab,*[dual(mm,t,f,key=i,case=s,stage=stage)for stage,t,f in [('equity','peak','.3%'),('pending','peak','.3%'),('pending','pendingMinutes','.0f'),('buy_first','peak','.3%')]]]for i in ['E','39S','124E','129E',k]for s,lab in [('normal','正常'),('half','加密半量'),('half3','第三仓半量'),('stuck','阻塞')]])
    tbl(['跨场景同日去重','1.3 倍决策峰值','提交峰值','结算权益峰值','1.5 倍固定本金超限日'],[[label(i),*[dual(peak,n,f,key=i,power=p,stage=q)for q,p,n,f in [('decision','1.3','peak','.2%'),('submission','1.3','peak','.2%'),('equity','1.3','peak','.2%'),('fixed','1.5','hits','.0f')]]]for i in ['E','39S','124E','129E',k]])
    say('1.3 倍冲击时，加密按 52% 逆向波动，杠杆半导体工具按 58.5%，SPY 按 19.5%，第三仓按下跌 45% 及 15% 维持保证金。100% 表示模型资金缺口，不能当作实际强平概率。加密按模拟成交时刻重估库存与资金费，V7 和第三仓按冻结日内义务计，损益日末入账。买入先行只推迟加密卖出。')
    day0=dates.index('2025-05-08')-cut
    def casepoint(i):
        a0=load(mfile('main',i,'half'));v=stresspath('main',i,'half')
        return [label(i),format(v['release'][day0-1,24:27].sum()*S if i!='129E' else 0.,',.1f'),format(a0['v7_gross'][day0],'.3%'),*[format(a0['peak_'+name][day0],'.4%')for name in ['equity','pending','tie_first','buy_first']]]
    tbl(['5 月 8 日 · 主成本半量','前期 V7 多批 U','当期 V7 总名义','按成交持仓','含义务','同分钟买先','全段延后卖出'],[casepoint(i)for i in ['129E','131C','133D',k]])
    say('2025-05-08 的全段推迟加密卖出反事实，固定本金下保留期初全部加密库存，叠加期间买入，独立于含在途的权益压力。即使当期没有买入，该检验仍会保留未平风险。此前一收盘恢复 SOXL 的影响沿 V7 和加密库存传到次日。该压力超线不代表实际成交次序发生了强平。')
    cs=table(probe,'causal')
    tbl(['事后单日撤回','恢复日','下一日','撤回名义 U','原分钟峰值','撤回后分钟峰值','相对原路径终值'],[[label(q),select(cs,key=q)[0]['remove'],select(cs,key=q)[0]['measure'],*[dual(cs,n,fmt,key=q)for n,fmt in [('amount',',.1f'),('peak','.4%'),('without','.4%'),('terminalAfter','+.3%')]]]for q in [k,'133D']])
    say('05c 仅将上表一个决策日切回 MS129E，其他日期沿用原策略，后续重新走完整成交与资金反馈。MS134C 用加密半量情景，MS133D 用常规情景。日期来自已经观察到的超限，不能写入策略或视作前瞻。')
    nb=table(side,'stress')
    tbl(['恢复方式','常规峰值','加密半量峰值','半量超限日','半量峰值前一期多批 V7 名义 U'],[[label(i),dual(nb,'peak','.4%',key=i,case='normal'),dual(nb,'peak','.4%',key=i,case='half'),dual(nb,'hits','.0f',key=i,case='half'),dual(nb,'extraV7',',.1f',key=i,case='half')]for i in [*new,*variants()]])
    say('已在 131C 观察到 2025-05-08 半量成交缺口，因此将原两项步幅扰动加做同场景压力检查。这个附加检查用于解释敏感性，未用于重新选优。1.5 倍为更重压力，固定本金和按结算权益的压力分别留档。')
    rd=table(audit,'risk_days')
    tbl(['1.3 倍分段','常规超限日','加密半量超限日','第三仓半量超限日','阻塞超限日','迟一期日级超限日','去油日级超限日'],[[label(i)+' · '+lab,*[dual(rd,'hits','.0f',key=i,phase=ph,source='all',case=s)for s in ['normal','half','half3','stuck','single','omit']]]for i in ['E','39S','124E','129E',k] for ph,lab in [('pre','入篮前执行段'),('post','入篮后')]])
    say('每格按同场景同日去重，各格可能重叠。四种成交情景有分钟回放，每条 2,723,100 分钟。延迟与去油仅有日级压力。首 109 期不计入压力与资格测试。各时点、日期及峰值见 risk_days.csv、scenario.csv 和 minutes.csv。')
    head('七　同样平均敞口还能赚多少')
    eq=both(dd,'match')

    tbl([label(k)+' 对照','名义残差','相对终值','配平后 Calmar','对照 Calmar','前段终值差','后段终值差'],[[label(b),*[dual(eq,t,f,phase='full',ref=b)for t,f in [('gap','.4%'),('relative','+.3%'),('cm','.4f'),('otherCM','.4f')]],*[dual(eq,'relative','+.3%',phase=p,ref=b)for p in ['pre','post']]]for b in ['124E','129E','39S','E']])
    tbl(['全窗精度','高侧倍率','名义残差','达到容差','无 HYPE 残差','有 HYPE 残差'],[[label(b),dual(eq,'scale','.6f',phase='full',ref=b),dual(eq,'gap','.5%',phase='full',ref=b),dual(eq,'matched','.0f',phase='full',ref=b),*['／'.join(format(abs(float(r['gross'])-float(r['otherGross'])),'.4%')for r in select(eq,ref=b,phase=p))for p in ['pre','post']]]for b in ['124E','129E','39S','E']])
    say('主检验仅按平均名义差选择缩放倍率，从 1.075 向下调整较高一侧，最多六步，重跑目标、库存、费用和审批。0.01 个百分点以内记为 1，超出记 0 并保留最接近值，仅供近似参考。前 109 期不动。分段沿用同一倍率，并未按分段强制配平。')
    static=table(audit,'static')
    tbl(['按三仓分别静态缩放对照','全窗相对终值','前段相对终值','后段相对终值','全窗 Calmar 差'],[[label(b),*[dual(static,'relative','+.3%',key=k,ref=b,phase=p)for p in ['full','pre','post']],dual(static,'delta','+.4f',key=k,ref=b,phase='full')]for b in ['124E','129E','39S','E']])
    say('静态分仓缩放只作归因，不改变原成交或费用路径。晋升以全组合重演为准。')
    say('对防守母版的两档原始平均敞口差均已在容差内，故按冻结规则不调整倍率。相对 MS124E 的压力档误差约 0.01007 个百分点，略高于 0.01，记为不足。等名义对 39S 两档终值落后，对正式 MS109b 也未保住终值。')
    historical=both(parentRun.home/'05b-precision','fine')
    tbl(['与 39S 配平后的终值差','主／压力','名义差'],[[label(i),dual(v,'relative','+.3%',ref='39S',key=i,phase='full'),dual(v,'gap','.5%',ref='39S',key=i,phase='full')]for i,v in [('124E',historical),('129E',historical),(k,eq)]])
    say('两份母版对 39S 的结果来自上轮额外精度检查，容差相同。上轮最多五步，本轮最多六步，最终名义误差分列。')
    head('八　反证与晋升复核')
    pairs=table(audit,'paired_windows')
    tbl(['相对 MS124E 同期','126 期两端','252 期两端'],[[lab,*['／'.join('、'.join(str(sum(int(t['better']) for t in rr))+'/'+str(len(rr))for a0 in ['0','1']for rr in [select(pairs,cost=c,ref='124E',phase=p,n=n,tail=a0)])for c in costs)for n in ['126','252']]]for p,lab in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]])
    say('上表为净收益不降且日历回撤缩小的窗口数，每档分别首尾对齐。下表为共同收盘 Calmar 胜率，首尾不重复计票。')
    win=table(audit,'windows');cc=table(audit,'concentration')
    def count(b,n,t):
        return '／'.join(next(x['wins']+'/'+x['count']for x in win if x['key']==k and x['ref']==b and x['phase']=='full'and x['cost']==c and x['length']==str(n)and x['tail']==str(t))for c in costs)
    tbl([label(k)+' 相对','126 首','126 尾','252 首','252 尾','63 期最大正块','前三正块','有效正块'],[[label(b),*[count(b,n,t)for n in [126,252]for t in [0,1]],*[dual(cc,t,f,key=k,ref=b,method='fixed')for t,f in [('top1','.2%'),('top3','.2%'),('effective','.2f')]]]for b in ['124E','129E','39S','E']])
    omit=both(dd,'restore')
    tbl(['恢复母版 整段申请','终值差','切回后 Calmar','母版 Calmar'],[[lab,*[dual([v for v in omit if v['case']==v['cost']+code],t,f)for t,f in [('relative','+.3%'),('cm','.4f'),('otherCM','.4f')]]]for code,lab in [('event1','原14段最佳'),('event3','原14段前三'),('fixed1','固定63期最佳'),('fixed3','固定63期前三')]])
    say('整段切回时保留当天的库存、在途和资金。两种分段各自以主、压选出的日期交叉回放。另将 2021 年 11 月、2024 年 2 月和 2025 年 5 月同时恢复为母版，终值差为 '+dual(omit,'relative','+.3%',case='known')+'。')
    yr=table(audit,'events')
    tbl(['相对母版','当年终值差','去该年后的终值差'],[[year,*[dual(yr,t,'+.3%',key=k,ref='124E',group=year,method='year')for t in ['relative','without']]]for year in sorted(set(t['group']for t in yr if t['method']=='year'))])
    tbl(['恢复步幅','年化','最大回撤','低 Calmar','正常含义务分钟峰值','超限日'],[[label(q),show(q,'cagr'),show(q,'dd'),low(q),*['／'.join(format(fn(load((d5/f'{c}-{q}-normal-minutes.npz') if q in variants() else mfile(c,q,'normal'))['peak_pending']),fmt)for c in costs)for fn,fmt in [(max,'.3%'),(lambda v:sum(v>=1.),'.0f')]]]for q in ['135L',k,'135H']])
    say('MS135L 和 MS135H 将初始缺口恢复比例从 25% 调到 12.5% 和 37.5%，恢复风险上限同比例变化。两档只验证敏感性。')
    ep=table(audit,'episodes') if (audit/'episodes.csv').exists() else []
    tbl(['对 MS129E · 成本','恢复组起点','下组起点或期末','调整日','期间终值差','剔除后终值差','半导体现金差 U'],[['主' if t['cost']=='main'else '压',t['start'],t['end'],t['days'],format(float(t['relative']),'+.3%'),format(float(t['without']),'+.3%'),format(float(t['v7']),'+,.0f')] for t in ep])
    say('此处将参考路径和最终组合的调整日取并集，按相隔超过 21 个共同期划组，比较从该组首次恢复至下一组前的全部收益差，包含后续资金反馈。剔除列只做对数差归因，前面相对 MS124E 的整段切回才重算组合。')
    fw=both(dd,'walk')
    tbl(['历史选模','对 MS124E 终值','对 MS129E 终值','对39S终值','对正式MS109b终值','选模 Calmar','母版 Calmar'],[[title,*[dual(fw,'relative','+.2%',ref=b,case=tag)for b in ['124E','129E','39S','E']],dual(fw,'calmar','.4f',ref='124E',case=tag),dual(fw,'refCM','.4f',ref='124E',case=tag)]for tag,title in [('expand','扩展'),('roll','滚动')]])
    pbo=table(audit,'pbo')
    tbl(['选模范围','记录数','去重后','六块 PBO','八块 PBO'],[[title+' · '+lab,v['total'],v['unique'],*[format(float(select(pbo,scope=s,phase=p,blocks=n)[0]['pbo']),'.2%')for n in ['6','8']]]for s,title in [('local','本轮含对照'),('union','累计可比族')]for p,lab in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE'),('late','留后')]for v in select(pbo,scope=s,phase=p,blocks='8')])
    say('累计统计归并前序 MS、第三仓 BZW、CE 资格试验及本组。原样重复的双成本日收益联合去重。PBO 用较低 Calmar 对一组策略选模，未复制结构继承、安全过滤及事后研究方向，仅作诊断。全窗数值很低时仍须看阶段分化。校正 DSR 为 '+dual(table(audit,'dsr'),'adjusted','.3%',scope='union',phase='full',key=k)+'，不能证明相对强基线有增益。')
    say('时序重放按扩展或滚动 504 期，隔一期，每 126 期从已构建方案及两个母版中重选。留后窗口虽未用来确定前三轮赢家，但行情与旧研究已知。以 126 期为块做 2,000 次配对循环重采样，全窗相对终值 95% 经验区间下端为 '+dual(table(audit,'bootstrap'),'low','+.2%',key=k,phase='full',length='126')+'，上端为 '+dual(table(audit,'bootstrap'),'high','+.2%',key=k,phase='full',length='126')+'。')
    gates=table(audit,'gates')
    tbl(['验收项目','标准','结果'],[[r['item'],r['reason'],r['verdict']]for r in gates])
    say('有 HYPE 段只有两个完整 126 期块与一个 252 期块。累计八块 PBO 衡量历史试验族选模，无法替代跨期增量验证。预设两项邻域及全部失败路径均保留，没有独立前瞻。')
    say('本轮三个重要限制为原始事件稀少，V7 长窗按冻结内层成交与外层名义执行，以及历史行情已被多轮研究使用。个别判据缺项均不计通过。')
    say('两档加密成交回放，各自 1,299 个相邻决策库存差的最大对账误差低于 5×10⁻¹³ 个币。最后一期的成交计入损益，窗口结束后没有下一次恢复决策。')
    head('九　后续与复核入口')
    say('保留收益与防守母版。后续应先验证压力最高时的 V7 旧义务是否确实解除，按确认过的净风险变化而非单腿卖出量决定能否放宽额外储备。交易或正式迁移没有授权。')
    tbl(['方案','版本'],[[label(tag),version] for tag,version in (fullnames()|{'135P':'Z8.MS135P@0.1.0'}).items()])
    say('00-plan 冻结研究计划，01 至 04 为三轮优化与精简。05 至 08 覆盖两成本回放、成交核对、参数扰动、事件切回、滚动验证、库存独立性和总体审计。05b 补做两个邻档的半量压力，05c 检查两次超限的单日反事实。07b 分离参考路径。08-audit 保留首次审计中止记录，08-audit-r1 为完整结果。')
    series={(q,c):data(c,q)['cal']for q in fullnames()for c in costs}
    lines=['day,'+','.join(i+'-'+c for i,c in series)]
    for i in range(len(next(iter(series.values())))):
        lines.append(str(np.datetime64(dates[0])+np.timedelta64(i,'D'))+','+','.join(format(v[i],'.17g')for v in series.values()))
    frozen(cat/'calendar.csv','\n'.join(lines)+'\n')
    frozen(home/'report.md','\n\n'.join(md)+'\n')
    frozen(cat/'MS135.html',chart(sheet,mt))
    seals={p.name:z.verify(p)for p in allp}
    z.write_frozen(home/'state.json',dict(version='MS131-135@0.1.0',goal='以 MS124E 与 MS129E 为母版验证成交确认后 V7 的恢复权和同名义净收益',registry=fullnames()|{'135P':'Z8.MS135P@0.1.0'},leaders=leaders(),selected=k,baseline=tags['124E'],parameters=asdict(cfg(k)),checks=gates,seals=seals,promoted=False,orders=False,forward=0,
       facts=['131V 在两档常规均未改变最终审批','131C 可恢复少数 V7 新增，但主成本加密半量复现缺口','三期额度在主成本常规超线'],rejected=['卖出旧仓即可等额增加风险','五期趋势过滤可保住极端压力','加密可选增强可直接替换'],next='在旧义务可核实后用组合净风险变化校验，补足独立前瞻',asof=dates[-1]))
    z.write_frozen(cat/'MS135.binding.json',dict(seals=seals,failures={p.parent.name:digest(p)for p in home.glob('*/failed_run.json')},calendar=digest(cat/'calendar.csv'),report=digest(home/'report.md'),html=digest(cat/'MS135.html'),state=digest(home/'state.json'),code=digest(Path(__file__)),file=Path(__file__).name))
    print('report',digest(home/'report.md'),len(md))
if __name__=='__main__':report()
