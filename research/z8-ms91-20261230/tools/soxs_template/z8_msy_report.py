"""MS91–102. Read-only evidence, reproducible charts and decision register."""
from .z8_msy_audit import *
from .z8_msy_removal import Q
from html import escape
def write(path,text):
    raw=text.encode()
    if path.exists():assert path.read_bytes()==raw
    else:atomic_write(path,raw)
def nm(k):
    return {'D':'MS02','A':'MS01','41':'MS02','R':'正式 R','JLR96':'JLR96'}.get(k,'MS'+k)
def figure(tags):
    page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>MS91–102 三仓三轮研究与晋升审查</title><style>body{font:16px/1.75 system-ui,sans-serif;margin:auto;max-width:1160px;padding:24px 5% 66px;background:#f3f6f6;color:#122f42}h1{font-size:clamp(22px,4vw,36px)}h2{font-size:22px;margin-top:32px}.card{background:white;padding:15px 18px;border-radius:10px;overflow:auto;border:1px solid #d8e6e6}table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}td,th{padding:8px 10px;white-space:nowrap;text-align:right;border-bottom:1px solid #e2ebeb}td:first-child,th:first-child{position:sticky;left:0;background:white;text-align:left;color:#006b65}select{font-size:15px;border-radius:6px;border:1px solid #acbfbd;padding:7px;color:#214b51;margin:3px}small{color:#557282}#s{font-weight:650;color:#006f68;margin:13px 2px}svg{min-width:640px;width:100%}</style><body>
    <small>MS91–102　／　历史模拟　／　2026-12-10 截点</small><h1>精简三仓后，能守住风险调整收益吗？</h1><div class="card">
    <select id="k" aria-label="策略">"""
    keys=[lead(),*baselines,*[k for k in newkeys if k!=lead()]]
    choices=''.join('<option value="'+k+'">'+nm(k)+'</option>'for k in keys)
    page+=choices+"""</select><select id="ref" aria-label="参照"><option value="69J">对 MS69J</option><option value="69L">对 MS69L</option><option value="94">对 MS94</option><option value="98">对 MS98</option><option value="99">对 MS99</option><option value="85">对 MS85</option><option value="R">对 R</option><option value="JLR96">对 JLR96</option></select><select id="cost" aria-label="成本"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="win" aria-label="区间"><option value="full">主窗</option><option value="pre">入篮前</option><option value="post">入篮后</option><option value="original">原 1,300 期</option></select>
    <select id="mode" aria-label="曲线"><option value="rel">相对收益</option><option value="dd">共同收盘回撤</option></select><div id="s"></div><div id="metric" style="font-variant-numeric:tabular-nums"></div><div id="plot"></div><small>绿色为所选策略。相对收益在零线上方代表领先。切换回撤后，橙线表示对照。图按共同收盘重新计算，表内最大回撤另含周末。</small></div>"""
    curves={c:{k:np.round(np.log(data(c,k)['nav']),9).tolist()for k in keys}for c in COST}
    js="""const $=id=>document.getElementById(id);
    function draw(){
      const c=raw[$('cost').value],v=c[$('k').value],w=c[$('ref').value],[l,h]=spans[$('win').value];
      let base=$('mode').value=='rel';function underwater(a){let peak=a[l];return a.slice(l,h+1).map(z=>{peak=Math.max(peak,z);return 100*Math.expm1(z-peak)})}
      let ref=base?[]:underwater(w);
      const r=base?v.slice(l,h+1).map((t,i)=>100*Math.expm1(t-w[i+l]-v[l]+w[l])):underwater(v);
      const lo=Math.min(-1,...r,...ref),hi=Math.max(1,...r),X=i=>64+865*i/(h-l),Y=t=>20+208*(hi-t)/(hi-lo);
      $('s').textContent=dates[l]+' 至 '+dates[h]+(base?'　相对终值 '+(r.at(-1)>0?'+':'')+r.at(-1).toFixed(2)+'%':'　收盘最大回撤 '+(-Math.min(...r)).toFixed(2)+'% 与 '+(-Math.min(...ref)).toFixed(2)+'%');
      let rr=score[$('k').value+'-'+$('cost').value+'-'+$('win').value];$('metric').textContent=rr;
      let g='<svg viewBox="0 0 990 276" role="img" aria-label="相对财富曲线">';
      for(const t of [lo,0,hi])g+='<path stroke="'+(t===0?'#8ba4ae':'#e4eeee')+'" d="M64 '+Y(t)+'H929"/><text x="2" y="'+(Y(t)+4)+'" font-size="12">'+t.toFixed(1)+'%</text>';
      for(let i=0;i<=4;i++){let d=Math.round(i*(h-l)/4);g+='<text x="'+X(d)+'" y="258" text-anchor="middle" font-size="13">'+dates[l+d]+'</text>'}
      if(!base)g+='<polyline fill="none" stroke="#c57431" stroke-width="1.8" points="'+ref.map((t,i)=>X(i).toFixed(1)+','+Y(t).toFixed(1)).join(' ')+'"/>';
      $('plot').innerHTML=g+'<polyline fill="none" stroke="#007b73" stroke-width="2" points="'+r.map((t,i)=>X(i).toFixed(1)+','+Y(t).toFixed(1)).join(' ')+'"/></svg>'}
    for(const k of ['k','ref','cost','win','mode'])$(k).onchange=draw;draw()"""
    score={r['key']+'-'+r['cost']+'-'+r['phase']:'净年化 {:.2%}　日历最大回撤 {:.3%}　Calmar {:.4f}　索提诺 {:.4f}'.format(*[float(r[t])for t in ['cagr','dd','calmar','sortino']])for r in table(A2,'metrics')}
    return page+''.join(tags)+'<script>const raw='+json.dumps(curves)+',dates='+json.dumps(dates)+',spans='+json.dumps(spans)+',score='+json.dumps(score,ensure_ascii=False)+';'+js+'</script></body></html>'

def report():
    ll=leaders();k=lead()
    assert ll==['94','98','102']
    seals={p.name:valid(p)for p in [PLAN,INPUTS,*map(dest,newkeys),T,G,A2,A3]}
    CATY.mkdir(exist_ok=True,parents=True)
    md=['# 三仓策略 MS91–102　十二轮研究与晋升审查'];sheet=[]
    def say(t):md.append(t);sheet.append('<p>'+escape(t)+'</p>')
    def head(t):md.append('## '+t);sheet.append('<h2>'+escape(t)+'</h2>')
    def tbl(cols,rows):
        cells=[list(map(str,v))for v in rows]
        md.append(h.prev.tablemd(cols,cells));sheet.append(h.prev.tablehtml(cols,cells))
    def two(rows,col,fmt='.2%',**kw):
        vv=[]
        for c in COST:
            vals=sub(rows,cost=c,**kw)
            assert len(vals)<=1,(col,kw,len(vals))
            val=vals[0][col]if vals else ''
            vv.append(format(float(val),fmt) if val else '不足')
        return '／'.join(vv)
    metrics=table(A2,'metrics')
    def show(n,col,ph='full',f='.2%'):return two(metrics,col,f,key=n,phase=ph)
    def low0(n,field='calmar',ph='full'):return format(min(float(v[field])for v in sub(metrics,key=n,phase=ph)),'.4f')
    obs=['69J','69L','85','90','94','98','99','102','R','JLR96']
    focus=['69J','69L','85','102']
    say('研究决议　保留 MS69J 为较高 Calmar 对照，MS102 为精简观察，MS85 继续作执行压力对照。本轮没有候选同时通过收益、回撤、稳健性和资金安全门槛。正式登记、默认检阅与交易均不变。')
    say('三组各做三轮优化和一轮精简。MS94 把存量和新增放在同一压力预算下，MS98 缩短加密底部恢复及半导体减速的状态记忆，MS102 取消币间额外上行倾斜。后段收益改善，压力档全窗最大回撤仍加深约 0.014 个百分点。')
    say('2021-05-03 收盘归一至 2026-12-10，共 1,409 个收益期。斜线左为主成本，右为压力成本，分别按 10、30 基点档并保留原费用、资金费与调拨。按 75,000 U 固定规模执行，每期净收益连乘成年化指数，实际规模随复利扩大后的容量未经验证。无独立前瞻。')
    head('一　按双成本较低 Calmar 复核')
    say('Calmar 用共同收盘最大回撤，日历回撤另计周末。Sortino 以零为目标，日均净收益除以负收益平方在全部共同期内的均值开方，再乘 √252。分段重新定评价高水位，库存和未完成义务保持连续。')
    tbl(['策略','净年化','日历最大回撤','较低 Calmar','索提诺','20% 次数','20% 天数','年换手倍数'],[[nm(i),show(i,'cagr'),show(i,'dd',f='.3%'),low0(i),show(i,'sortino',f='.4f'),show(i,'n20',f='.0f'),show(i,'d20',f='.0f'),show(i,'turn',f='.2f')]for i in obs])
    tbl(['策略','期末指数倍数','共同收盘 Calmar','总名义','第三仓名义','最长回撤','尾部5%均损','最差一期','对 J 上涨捕获'],[[nm(i),show(i,'multiple',f='.1f'),show(i,'calmar',f='.4f'),show(i,'gross'),show(i,'third'),show(i,'longest',f='.0f'),show(i,'tailLoss'),show(i,'worst'),show(i,'upcapture')]for i in focus])
    say('J 指 MS69J。MS102 相对 MS69J 全窗终值 '+show('102','69J',f='+.3%')+'，相对 MS69L 为 '+show('102','69L',f='+.3%')+'，相对 MS85 为 '+show('102','85',f='+.3%')+'。主档最大回撤发生在 2021-09 的代理期，故同时报告原执行段。')
    head('二　每轮的假设和复核')
    say('先按常规、加密成交减半、第三仓成交半量三个情景中 1.3 倍压力达到 100% 的日期数排序。各成本内按日期去重，再相加。其次看全窗、入篮前、入篮后有多少窗双成本四指标全部守住 MS69J，随后取较低 Calmar、较低索提诺。入选只决定下一阶段的研究起点。')
    changes=table(A2,'change')
    for count in range(3):
        chosen=ll[count];subset=newkeys[4*count:4*count+4]
        tbl(['第 '+str(count+1)+' 组','改变','比较起点','净年化','最大回撤','低 Calmar','低索提诺','压力缺口日','守住窗数'],[[nm(i)+(' · 精简'if i==subset[-1]else''),labels[i],nm(sub(changes,key=i)[0]['ref']),show(i,'cagr'),show(i,'dd',f='.3%'),low0(i),low0(i,'sortino'),-rank(i)[0],str(rank(i)[1])+'/3']for i in subset])
        say(['组选 MS94。MS91 已把当日可知的 V7 次日净义务纳入全部审批，在加密半量时仍有一处提交缺口。MS92 与 MS93 分别给待退风险、加密旧仓留缓冲。MS94 用同一 95% 许可线的倒数折算已有名义，去掉独立缓冲幅度。所有方案只约束真实新增，同向重合只计一次，反向旧腿和在途义务未提前释放。','组选 MS98。MS95 改变半导体失速时的减速范围，MS96 让加密底部额外恢复只留当期一档，MS97 合并两项。MS98 从 MS96 出发，把 V7 附加减速也改成当期首档，取消减速记忆。两个首档各保留原先第一步限额。','组选 MS102。MS99 把上行倾斜限为当期一档，MS100 把回收需求从两条历史向量改为一条半衰向量，MS101 联合。MS102 在 MS99 上完全删去额外倾斜，保留原有三期资金回收。删减减少币间转配和相关状态，BTC、入篮资格、底部防守及对称规则保持。'][count])
    say('MS102 没有沿用 MS100 的第三仓改动。与 MS69J 相比，净结转与存量审批替代原额度计算，加密去掉底部跨期累积与独立上行偏移向量，半导体去掉一条附加减速记忆。旧状态仍在其他环节使用的字段不计入删减。置换、空篮、单币、历史不全、截断与预算守恒见 B-signals。')
    head('三　收益来自哪个阶段')
    for ph,lab in [('pre','无 HYPE · 1091 期'),('post','有 HYPE · 318 期'),('original','原执行 · 1300 期')]:
        tbl([lab,'净年化','日历最大回撤','低 Calmar','低索提诺','相对 MS69J 终值'],[[nm(i),show(i,'cagr',ph),show(i,'dd',ph,'.3%'),low0(i,ph=ph),low0(i,'sortino',ph),show(i,'69J',ph,'+.3%')]for i in [*focus,'98','99']])
    say('首 109 期是代理，2021-10-06 按原库存差与费用衔接，2025-09-05 为 HYPE 入篮边界。后段只有 318 期，126 期与 252 期非重叠窗口分别只有 2 个与 1 个。入篮前后跨越市场环境，不能直接归因于 HYPE。')
    say('取消额外倾斜后，有 HYPE 段 MS102 的终值和索提诺都超过 MS69J，最大回撤却从 '+show('69J','dd','post','.3%')+' 升至 '+show('102','dd','post','.3%')+'。前段仍落后。')
    tbl(['对 MS69J 现金差，U','加密','半导体','第三仓','合计'],[[label,*['／'.join(format(sum(float(sub(metrics,key=k,phase=ph,cost=c)[0][n])-float(sub(metrics,key='69J',phase=ph,cost=c)[0][n])for n in fields),'+.1f')for c in COST)for fields in [('cashC',),('cashV',),('cashT',),('cashC','cashV','cashT')]]] for ph,label in [('full','全窗'),('proxy','代理'),('dual','原执行入篮前'),('post','有 HYPE')]])
    diag=[]
    for c in COST:
        dif=np.diff(np.log(data(c,k)['nav']/data(c,'98')['nav']))
        top=np.argsort(-dif)[:3]
        diag.append([c,format(np.expm1(sum(dif)),'+.3%'),format(np.expm1(sum(dif)-sum(dif[top])),'+.3%'),'、'.join(dates[t+1]for t in top)])
    tbl(['MS102 对 MS98','取消额外倾斜','扣前三正日','贡献日期按收益日结束计'],diag)
    say('上表是事后对数贡献诊断，直接扣除三天的相对贡献。下文对 MS69J 的整段撤回另做连续账本重放。不可把三天视作三次独立危机。')
    deletion=both(Q,'restore')
    tbl(['相同的 MS98 底座','原始终值差','恢复最佳段','恢复前三段'],[['仅删除额外倾斜',two(deletion,'fullDelta','+.3%',case='main1'),two(deletion,'relative','+.3%',case='main1'),two(deletion,'relative','+.3%',case='main3')]])
    say('17-removal 是看过结果后追加的归因。用原 14 段重新计算相对 MS98 的贡献，主压两档选中的区域相同。仅在对应区间将加密申请换回 MS98，其余输入和连续账本保持不变。')
    head('四　极端压力和成交顺序')
    union=table(A2,'union');minute=table(A2,'minute')
    def hazard(i,s,n='peak',f='.2%',power='1.3'):return two(union,n,f,key=i,stage=s,power=power)
    tbl(['策略','1.3 倍决策','提交','固定本金','结算权益','1.5 倍固定本金超限日'],[[nm(i),*[hazard(i,s)for s in ['decision','submission','fixed','equity']],hazard(i,'fixed','hits','.0f','1.5')]for i in ['69J','69L','85','90',k]])
    say('在 1,300 期原执行段按日期合并常规、加密半量、第三仓半量、阻塞、迟一期、去布油。1.3 倍下，加密按 52% 不利变动，半导体杠杆工具 58.5%，SPY 19.5%，第三仓按下跌 45% 加维持保证金。100% 表示假设冲击下资金不足，不能据此推算真实强平概率。')
    def mm(s,n,col='peak',f='.3%'):return two(minute,col,f,key=k,case=s,stage=n)
    tbl(['MS102 · 1.3 倍','分钟持仓峰值','含旧义务及在途','含义务超限分钟','全部买入先行'],[[label,mm(s,'equity'),mm(s,'pending'),mm(s,'pending','pendingMinutes','.0f'),mm(s,'buy_first')]for s,label in [('normal','常规'),('half','加密成交减半'),('half3','第三仓半量'),('stuck','换仓阻塞')]])
    say('每条复核 2,723,100 分钟。按加密模拟成交时刻重估持仓、费用和资金费，V7 用当日获准名义，第三仓按义务，两者收益日末入账。全买先行独立地把区间内加密卖出置后，分母为固定本金。分钟只核算，不产生交易点。V7 冻结内部逐腿回报，不能视作三仓真实逐笔成交。')
    detailrows=[]
    for c in COST:
        for s in ['half','half3','stuck']:
            x=eng.load(T/f'intra-{c}-{s}.npz')
            for t in np.flatnonzero(x['peak_pending']>=1):
                detailrows.append([c,s,dates[CUT+t],format(x['pending_held'][t],'.3%'),format(x['pending_pre'][t]-x['pending_held'][t],'.3%'),format(x['peak_pending'][t]-x['pending_pre'][t],'.3%'),format(x['peak_pending'][t],'.3%')])
    tbl(['成本','情景','起算收盘','同刻持仓压力','加上 V7 旧义务','加上币买单','合计'],detailrows)
    say('所有含义务超限都集中在同一共同收盘后的区间。加密半量、第三仓半量和阻塞分别记作 half、half3、stuck。峰值处多出的风险来自 V7 旧义务，当时加密在途买单附加压力为零。仅重排加密买卖先后无法覆盖这一风险。')
    ex=table(A2,'execution')
    tbl(['MS102 相对同场景终值','对 MS69J','对 MS69L','对 MS85','对 MS69J 的 Calmar 差'],[[title,*[two(ex,'relative','+.3%',key=k,case=s,ref=b)for b in ['69J','69L','85']],two(ex,'delta','+.4f',key=k,case=s,ref='69J')]for s,title in [('normal','原执行段'),('single','迟一期'),('half','加密半量'),('half3','第三仓半量'),('stuck','换仓阻塞'),('exOil','去布油'),('native','独立原生 94 期')]])
    say('独立重开的 94 期原生窗口两档均领先，但 1,300 期原执行段、执行推迟和加密半量下的终值均落后 MS69J。短窗不可与原段相加。')
    head('五　匹配敞口和稳健性')
    eq=both(G,'equal')
    tbl(['MS102 等敞口复算','剩余名义差','终值差','MS102 Calmar','对照 Calmar'],[[nm(i)+' '+label,*[two(eq,t,f,ref=i,phase=ph)for t,f in [('gap','.4%'),('relative','+.3%'),('cm','.4f'),('otherCM','.4f')]]]for i,ph,label in [('69J','full','全期'),('69J','pre','入篮前'),('69J','post','入篮后'),('69L','full','全期'),('85','full','全期')]])
    say('对高名义一方重算许可和成交，最多四次，平均总名义相差不超过 0.10 个百分点即停止。逐仓静态名义归因另存 sleeves.csv。')
    replays=both(G,'restore')
    tbl(['按区间恢复 MS69J','相对终值','恢复后 Calmar','对照 Calmar'],[[label,*[two(replays,v,f,case=s,phase='full')for v,f in [('relative','+.3%'),('cm','.4f'),('otherCM','.4f')]]]for s,label in [('main1','主成本最佳段'),('stress1','压成本最佳段'),('main3','主成本前三段'),('stress3','压成本前三段'),('crisis','2024 年 11 月'),('both','2024 年 2 月与 11 月')]])
    ev=table(A2,'concentration')
    tbl(['对 MS69J','正段','负段','有效正段','最大占比','前三占比'],[[nm(i),*[two(ev,v,f,key=i,ref='69J',group='original')for v,f in [('positive','.0f'),('negative','.0f'),('effective','.2f'),('top1','.2%'),('top3','.2%')]]]for i in ['94','98','99','102']])
    windows=table(A2,'windows')
    def win(i,w,t):
        return '／'.join(next(x['wins']+'/'+x['count'] for x in windows if x['key']==i and x['ref']=='69J'and x['cost']==c and x['phase']=='full' and x['window']==str(w)and x['tail']==str(t))for c in COST)
    tbl(['非重叠胜窗 · 对 MS69J','126 首','126 尾','252 首','252 尾'],[[nm(i),*[win(i,w,t)for w in (126,252)for t in (0,1)]] for i in ['69L','85','94','98','99',k]])
    pbo=table(A2,'pbo')
    tbl(['试验族','路径条数','去重后','六块 PBO','八块 PBO'],[[label+' · '+title,v['total'],v['unique'],*[format(float(sub(pbo,scope=s,phase=ph,blocks=n)[0]['pbo']),'.2%')for n in ['6','8']]] for s,label in [('batch','本轮含邻档及 J'),('all','历史累计')]for ph,title in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]for v in sub(pbo,scope=s,phase=ph,blocks='8')])
    say('PBO 针对策略族选模，按两成本逐期收益共同去重，以较低 Calmar 评分。该统计不能完整模拟分组继承和安全筛选。正式复核参考包含失败和旧试验的累计族，不能只择取局部值。自相关校正 DSR 为 '+two(table(A2,'dsr'),'adjusted','.3%',scope='all',phase='full',key=k)+'，衡量单条路径收益证据。')
    fw=both(G,'walk')
    say('504 期起隔一期，每 126 期在 MS69J 与 12 条主线上按已知双成本较低 Calmar 重新选择，重放连续组合。相对 MS69J，扩展训练终值 '+two(fw,'relative','+.3%',key='combined',ref='69J',method='expand')+'，滚动训练 '+two(fw,'relative','+.3%',key='combined',ref='69J',method='roll')+'。已见历史的时序检验仍受事后研究选择影响。')
    boot=table(A2,'bootstrap')
    tbl(['126 期配对区块','优于 MS69J 的比例','2.5% 分位','97.5% 分位'],[[text,*[two(boot,f,t,key=k,ref='69J',phase=ph)for f,t in [('positive','.1%'),('low','+.3%'),('high','+.3%')]]] for ph,text in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]])
    say('按对数收益差循环抽样 2,000 次，报告相对终值。仅为历史敏感性检验。MS102a 将共同许可改到 90%，MS102b 放到 100%，相对 MS69J 全窗终值分别为 '+show('102a','69J',f='+.3%')+' 和 '+show('102b','69J',f='+.3%')+'。后者没有预留压力余量，只用来测边界，不参与选优。')
    head('六　晋升复核及下一步')
    audit=table(A3,'gates')
    tbl(['验收项','判据','结论'],[[x['item'],x['criteria'],x['result']]for x in audit])
    say('下一步建议先核实半导体旧义务的释放时间。仅按实际卖出与结算确认更新可用预算，未核实之前完整保留。冻结 MS102 与 MS69J 同目标的纸面比较，重点观察其他月份的独立退出、加密恢复与双核新旧仓重合。单次历史缺口不足以支持放宽上限。')
    head('附　复现索引')
    tbl(['版本','说明'],[[t,labels.get(i,'正式或研究对照' if i in baselines else '相邻参数敏感性')]for i,t in allnames().items()])
    say('00-plan 和 01 至 12 为主协议、各轮版本和复核。B-signals 为信号核验。13-tests 至 17-removal 保存成交、对照、路径、稳健性与事后归因。每个目录均带协议和文件摘要。仅作研究，未使用实际账户输入。')
    write(Y/'report.md','\n\n'.join(md)+'\n')
    write(CATY/'MSY.html',figure(sheet))
    state=dict(goal='三组各三次优化和一次精简，追求双成本收益与风险改进',version='MS91-102@1.0.0',as_of=dates[-1],windows=spans,baseline=bench['69J'],registry=allnames(),leaders=ll,selected=vnames[k],config=asdict(saved(k)),promoted=False,review=audit,forward=0,
               gains=['取消倾斜后入篮后收益与索提诺上升，换手减少','保留旧义务后识别日内缺口'],rejected=['稳定超越双成本母版','单凭日级无缺口即可晋升','撤除额外倾斜的增量分布均匀'],bottleneck=['缺独立行情','缺三仓同步逐笔权益'],next='检验旧义务的实际结算确认与新增许可',seals=seals)
    writer.write_frozen(Y/'state.json',state)
    writer.write_frozen(CATY/'MSY.binding.json',dict(seals=seals,failures={p.parent.name:digest(p)for p in Y.glob('*/failed_run.json')},html=digest(CATY/'MSY.html'),report=digest(Y/'report.md'),state=digest(Y/'state.json'),file=Path(__file__).name,code=digest(Path(__file__))))
    print(len(seals),len(md),digest(Y/'report.md'))
if __name__=='__main__':report()
