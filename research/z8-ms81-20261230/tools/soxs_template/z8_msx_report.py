"""MS81–90. Read-only evidence, reproducible charts and decision register."""
from .z8_msx_audit import *
from .z8_msx_collateral import F
from .z8_msx_minute import M
from .z8_msx_review import W,V,registry,nav
from html import escape
def write(path,text):
    raw=text.encode()
    if path.exists():assert path.read_bytes()==raw
    else:atomic_write(path,raw)
def nm(k):
    return {'D':'MS02','A':'MS01','41':'MS02','R':'正式 R','JLR96':'JLR96'}.get(k,'MS'+k)
def figure(tags):
    page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>MS81–90 三仓极端风险与稳健性</title><style>body{font:16px/1.75 system-ui,sans-serif;margin:auto;max-width:1160px;padding:24px 5% 66px;background:#f3f6f6;color:#122f42}h1{font-size:clamp(22px,4vw,36px)}h2{font-size:22px;margin-top:32px}.card{background:white;padding:15px 18px;border-radius:10px;overflow:auto;border:1px solid #d8e6e6}table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}td,th{padding:8px 10px;white-space:nowrap;text-align:right;border-bottom:1px solid #e2ebeb}td:first-child,th:first-child{position:sticky;left:0;background:white;text-align:left;color:#006b65}select{font-size:15px;border-radius:6px;border:1px solid #acbfbd;padding:7px;color:#214b51;margin:3px}small{color:#557282}#s{font-weight:650;color:#006f68;margin:13px 2px}svg{min-width:640px;width:100%}</style><body>
    <small>MS81–90　／　历史模拟　／　2026-12-10 截点</small><h1>提前限制双核新增，能否同时保住收益？</h1><div class="card">
    <select id="k" aria-label="策略">"""
    keys=['85','90',*refs,*[k for k in centers if k!='85']]
    choices=''.join('<option value="'+k+'">'+nm(k)+'</option>'for k in keys)
    page+=choices+"""</select><select id="ref" aria-label="参照"><option value="69L">对 MS69L</option><option value="69J">对 MS69J</option><option value="84">对 MS84</option><option value="85">对 MS85</option><option value="R">对 R</option><option value="JLR96">对 JLR96</option></select><select id="cost" aria-label="成本"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="win" aria-label="区间"><option value="full">主窗</option><option value="pre">入篮前</option><option value="post">入篮后</option></select>
    <select id="mode" aria-label="曲线"><option value="rel">相对收益</option><option value="dd">共同收盘回撤</option></select><div id="s"></div><div id="plot"></div><small>绿色为所选策略。相对收益在零线上方代表领先。切换回撤后，橙线表示对照。图按共同收盘重新计算，表内最大回撤另含周末。</small></div>"""
    curves={c:{k:np.round(np.log(nav(c,k)['nav']),9).tolist()for k in keys}for c in COST}
    js="""const $=id=>document.getElementById(id);
    function draw(){
      const c=raw[$('cost').value],v=c[$('k').value],w=c[$('ref').value],[l,h]=spans[$('win').value];
      let base=$('mode').value=='rel';function underwater(a){let peak=a[l];return a.slice(l,h+1).map(z=>{peak=Math.max(peak,z);return 100*Math.expm1(z-peak)})}
      let ref=base?[]:underwater(w);
      const r=base?v.slice(l,h+1).map((t,i)=>100*Math.expm1(t-w[i+l]-v[l]+w[l])):underwater(v);
      const lo=Math.min(-1,...r,...ref),hi=Math.max(1,...r),X=i=>64+865*i/(h-l),Y=t=>20+208*(hi-t)/(hi-lo);
      $('s').textContent=dates[l]+' 至 '+dates[h]+(base?'　相对终值 '+(r.at(-1)>0?'+':'')+r.at(-1).toFixed(2)+'%':'　收盘最大回撤 '+(-Math.min(...r)).toFixed(2)+'% 与 '+(-Math.min(...ref)).toFixed(2)+'%');
      let g='<svg viewBox="0 0 990 276" role="img" aria-label="相对财富曲线">';
      for(const t of [lo,0,hi])g+='<path stroke="'+(t===0?'#8ba4ae':'#e4eeee')+'" d="M64 '+Y(t)+'H929"/><text x="2" y="'+(Y(t)+4)+'" font-size="12">'+t.toFixed(1)+'%</text>';
      for(let i=0;i<=4;i++){let d=Math.round(i*(h-l)/4);g+='<text x="'+X(d)+'" y="258" text-anchor="middle" font-size="13">'+dates[l+d]+'</text>'}
      if(!base)g+='<polyline fill="none" stroke="#c57431" stroke-width="1.8" points="'+ref.map((t,i)=>X(i).toFixed(1)+','+Y(t).toFixed(1)).join(' ')+'"/>';
      $('plot').innerHTML=g+'<polyline fill="none" stroke="#007b73" stroke-width="2" points="'+r.map((t,i)=>X(i).toFixed(1)+','+Y(t).toFixed(1)).join(' ')+'"/></svg>'}
    for(const k of ['k','ref','cost','win','mode'])$(k).onchange=draw;draw()"""
    return page+''.join(tags)+'<script>const raw='+json.dumps(curves)+',dates='+json.dumps(dates)+',spans='+json.dumps(spans)+';'+js+'</script></body></html>'


def report():
    seals={p.name:valid(p)for p in [D,P,E,U,A,M,F,V,W]}
    CAT.mkdir(exist_ok=True,parents=True)
    md=['# MS81–90　三仓新增风险审批与抗过拟合复核'];sheet=[]
    def say(x):md.append(x);sheet.append('<p>'+escape(x)+'</p>')
    def head(x):md.append('## '+x);sheet.append('<h2>'+escape(x)+'</h2>')
    def tbl(cols,lines):
        cells=[list(map(str,row))for row in lines]
        md.append(h.prev.tablemd(cols,cells));sheet.append(h.prev.tablehtml(cols,cells))
    def dual(table,column,fmt='.2%',**kwargs):
        v=[next((r.get(column,'')for r in table if r['cost']==c and all(r.get(k)==target for k,target in kwargs.items())),None)for c in COST]
        assert all(x is not None for x in v),(column,kwargs)
        return '／'.join(format(float(x),fmt)if x!=''else '不足'for x in v)
    def csv(p,t):return rec(p/(t+'.csv'))
    observed=csv(A,'metrics')+csv(W,'metrics')
    def result(k,n,ph='full',fmt='.2%'):return dual(observed,n,fmt,key=k,phase=ph)
    def relative(k,ph='full',b='69L'):return result(k,b,ph,'+.3%')
    def lower(k,ph='full'):return format(min(float(r['calmar'])for r in observed if r['key']==k and r['phase']==ph),'.4f')
    main=['69L','69J','85','90','84','R','JLR96']
    order=[*refs,*centers,'90']
    assert champion()=='85' and picks()==['85','84']
    say('结论　保留 MS69L 作研究母版、MS69J 作收益对照。新增方案中优先观察 MS85，MS90 仅用于检验结转义务。没有版本通过晋升标准。正式 R、JLR96、默认检阅及委托均不变。')
    say('2021-05-03 收盘归一至 2026-12-10，共 1,409 个共同收益期。下表依次为主成本和压力成本，费率档为 10 与 30 基点。固定 75,000 U 执行，以每日收益连乘构造净值指数，按实际日数年化。指数倍数和年化不等于按净值无限放大订单后的账户收益。首 109 期为代理，2021-10-06 按库存差计费衔接原 1,300 期。全部为已见历史，独立前瞻为零。')
    head('一　哪条路径最接近目标')
    say('按双成本中较低的共同收盘 Calmar 排名。回撤另用含周末的日历净值，次数与累计天数分列。比较要求主窗、入篮前和入篮后三个窗口，两档成本分别不降低净年化、共同收盘 Calmar，且不加深日历回撤。')
    tbl(['策略','净年化','日历最大回撤','共同收盘 Calmar','较低值','20% 回撤次数','20% 天数','对母版终值'],[[nm(k),result(k,'cagr'),result(k,'dd',fmt='.3%'),result(k,'calmar',fmt='.4f'),lower(k),result(k,'n20',fmt='.0f'),result(k,'d20',fmt='.0f'),relative(k)] for k in order])
    say('MS85 的全窗年化较母版增加 1.51／0.80 个百分点，深回撤少 2／1 天，次数相同。全窗终值对 MS69J 为 '+relative('85',b='69J')+'。MS69J 有更高的较低 Calmar，常规分钟压力及日级风险仍有缺口。MS84 用更高的收益代价换取更多余量。')
    tbl(['策略','期末指数倍数','平均总名义','年换手倍数','最长回撤期','尾损','最差单期','相对母版上涨捕获'],[[nm(k),result(k,'multiple',fmt='.1f'),result(k,'gross',fmt='.3%'),result(k,'turn',fmt='.2f'),result(k,'longest',fmt='.0f'),result(k,'tailLoss'),result(k,'worst'),result(k,'upcapture')]for k in main])
    head('二　HYPE 入篮前后的风险与收益')
    for ph,title in [('pre','无 HYPE · 1,091 期'),('post','有 HYPE · 318 期')]:
        tbl([title,'净年化','日历最大回撤','较低 Calmar','对母版终值','对 MS69J 终值'],[[nm(k),result(k,'cagr',ph),result(k,'dd',ph,'.3%'),lower(k,ph),relative(k,ph),relative(k,ph,'69J')]for k in main])
    say('以 2025-09-05 共同收盘分界，分段重设评价高水位，保留原库存、在途、资金份额及状态。分段同时改变了成分和行情环境，无法归因于某一个币。所有成员沿用母版同一套信号、资格与执行约束，本轮只调整共同新增许可。')
    money=csv(A,'cash')
    tbl(['MS85 对母版模拟现金差，U','加密','半导体','第三仓','合计'],[[label,*[dual(money,n,'+.2f',key='85',case='normal',phase=ph) for n in ['crypto','v7','third','total']]] for ph,label in [('original','原 1,300 期'),('dual','其中入篮前 982 期'),('post','其中入篮后 318 期')]])
    say('前段收益主要来自半导体。后段两核心同时少赚，第三仓贡献接近零。2025 年 9 月 16 日至 19 日的恢复阶段值得保留作反例。仅按币名做豁免没有证据基础。逐日对照见 04-audit/timing.csv。')
    head('三　风险约束改在哪里')
    say('母版的双核目标、三期需求衰减、第三仓归还、增强分步恢复和报价时钟全部沿用。MS85 只在原许可已经限制 V7 新增时，把两核心新增一起送入原 90% 压力预算，按可用额度等比例放行。旧仓和待履行义务占用本金，同向重叠只计一次，反向换仓保留旧腿。已超限时只限制新增，无法强制未成交卖单退出。无需新增跨日状态、交易信号或可调阈值。')
    say('MS87 只把共同审批结果作用于 V7。MS90 在看到 MS85 的剩余缺口后追加，把当日可知的 V7 结转净义务也计入。该补测试验单独冻结，未参与原六项筛选。')
    union=csv(W,'union')
    def hazard(k,s,p='1.3',v='peak',fmt='.2%'):return dual(union,v,fmt,key=k,stage=s,power=p)
    riskkeys=['69L','69J','85','90','84']
    tbl(['1.3 倍冲击','决策峰值','提交峰值','固定本金峰值','结算权益峰值','1.5 倍固定本金超限日'],[[nm(k),*[hazard(k,s) for s in ('decision','submission','fixed','equity')],hazard(k,'fixed','1.5','hits','.0f')]for k in riskkeys])
    say('在 1,300 期上逐日合并六个执行场景，同日只计一次。压力按损失与维持保证金相对可用权益估算，100% 表示模型缺口。四时点单列，避免重复计入重叠风险。1.3 倍下 MS85 通过四时点检查，1.5 倍下仍多次超限。另存 1.1 倍及各场景逐日记录，见 08-review/union.csv、dates.csv。')
    say('1.3 倍情景对加密施加 52% 不利冲击，半导体杠杆工具为 58.5%，SPY 为 19.5%，第三仓按 45% 跌幅与 15% 维持保证金。压力比率是设定冲击下的资金占用，不代表交易所真实强平记录或概率。')
    intr=csv(W,'minute')
    def minute(k,s,t,n='peak',fmt='.3%'):return dual(intr,n,fmt,key=k,stage=t,case=s)
    tbl(['1.3 倍分钟复核','情景','持仓峰值','含旧义务及余单','含义务超限分钟','期间全部买入先行'],[[nm(k),title,minute(k,s,'equity'),minute(k,s,'pending'),minute(k,s,'pending','pendingMinutes','.0f'),minute(k,s,'buy_first')]for s,title in [('normal','原成交'),('half','加密减半'),('half3','第三仓半量'),('stuck','换仓阻塞')]for k in (riskkeys[:4] if s=='normal' else ['69L','85','90'])])
    say('MS89 每条路径复核 2,723,100 个分钟。以模拟成交时刻更新加密实持、费用和资金费，盘中分母只逐分钟反映加密盈亏，V7 按日批准额、第三仓按承诺额，二者日末入账。分钟数据不产生交易信号。MS69J 仅重演常规分钟，四个场景均测了 MS69L、MS85、MS90。分钟数反映持续时间，同一危机内的分钟不能当独立事件。')
    say('加密半量时，MS85 的剩余缺口在 2024-02-29，峰值处来自 V7 旧义务，新增加密余单贡献为零。MS90 消除该口径超限，但压力档全窗终值回落。另把整个共同期间所有买入放到所有卖出前，沿用固定本金，2025-05-09 起算的区间主成本仍超过 100%。这是替换成交顺序的上界压力实验。')
    head('四　放慢执行、撤回贡献与等敞口')
    execution=csv(W,'execution')
    tbl(['相对同情景 MS69L 终值','MS69J','MS85','MS90','MS84'],[[label,*[dual(execution,'relative','+.3%',key=k,case=case)for k in ['69J','85','90','84']]]for case,label in [('normal','原 1,300 期'),('half','加密减半'),('half3','第三仓半量'),('stuck','换仓阻塞'),('single','延后一期'),('exOil','剔除布油'),('native','原生合约 94 期')]])
    say('原生短窗独立重开。MS85 相对母版持平，无法支持其极端保护有效。单次推迟一期后，MS85 两档成本均转负。')
    eq=fromboth(U,'equal')+fromboth(V,'equal')
    tbl(['平均总名义匹配','名义差','终值差','候选 Calmar','对手 Calmar','达到容差 0.001'],[[nm(k)+' 对 '+nm(b)+' '+label,*[dual(eq,field,fmt,key=k,ref=b,phase=ph) for field,fmt in [('gap','.4%'),('relative','+.3%'),('cm','.4f'),('otherCM','.4f'),('matched','.0f')]]] for k,b in [('85','69L'),('85','69J'),('90','69L'),('84','69L')] for ph,label in [('full','全窗'),('pre','前'),('post','后')]if any(t['key']==k and t['ref']==b and t['phase']==ph for t in eq)])
    say('数值 1 表示达标。高名义侧最多四步缩放，原始差距在 0.10 个百分点内时不强制重放。MS85 对母版全窗原差已在容差内。另按三仓分别静态配平，终值差为 '+dual(csv(A,'sleeves'),'relative','+.3%',key='85',phase='full')+'，仅作归因。全组合匹配后仍落后 MS69J。')
    restores=fromboth(U,'restore')+fromboth(V,'restore')
    tbl(['按对应日期恢复母版许可','MS85','MS90','MS84'],[[label,*[dual(restores,'relative','+.3%',key=k,case=s,phase='full')for k in ['85','90','84']]]for s,label in [('main1','主档最佳一段'),('stress1','压档最佳一段'),('main3','主档前三段'),('stress3','压档前三段'),('crisis','2024 年 11 月'),('bothEvents','2024 年 2 月与 11 月')]])
    say('撤段保留原持仓和后续成交的连续演化。MS85 扣去最佳一段尚为正，撤前三段双负。原 14 段内正贡献占比过度集中，跨 2024-11-11 两段合并后更明显。')
    events=csv(W,'events')
    tbl(['MS85 对 MS69L','正贡献段','负贡献段','有效正段','最大占比','前三占比'],[[label,*[dual(events,t,f,key='85',ref='69L',group=g)for t,f in [('positive','.0f'),('negative','.0f'),('effective','.2f'),('top1','.2%'),('top3','.2%')]]] for g,label in [('block','原 14 段'),('merged','合并同次行情')]])
    head('五　抗过拟合与晋升审计')
    windows=csv(W,'windows')
    def win(k,w,tail):
        return '／'.join(next(r['wins']+'/'+r['count'] for r in windows if r['ref']=='69L'and r['cost']==c and r['key']==k and r['width']==str(w)and r['tail']==str(tail))for c in COST)
    tbl(['对母版 Calmar 胜窗','126 首','126 尾','252 首','252 尾'],[[nm(k),*[win(k,w,t)for w in [126,252]for t in [0,1]]]for k in ['69J','85','90','84']])
    pbo=csv(W,'pbo')
    tbl(['含补测路径','记录数','去重数','六块 PBO','八块 PBO'],[[label+' · '+title,rr['total'],rr['unique'],*[format(float(next(r['pbo']for r in pbo if r['scope']==s and r['phase']==ph and r['blocks']==n)),'.2%')for n in ['6','8']]]for s,label in [('local','本轮含母版与对照'),('all','历史累计')]for ph,title in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]for rr in pbo if rr['scope']==s and rr['phase']==ph and rr['blocks']=='8'])
    say('八块 PBO 衡量整族选择偏差，不能解释成单个版本失败的概率。按两档日收益路径共同去重，等价实现不重复投票。最初 04-audit 与追加 08-review 结果均保留。MS85 双成本全窗校正 DSR 均超过 95%，该指标衡量自身表现，不能证明相对强母版有增益。')
    boot=csv(A,'bootstrap')
    tbl(['配对重采样 · MS85','增量为正比例','2.5% 分位','97.5% 分位'],[[label,*[dual(boot,n,f,key='85',length='126',phase=ph)for n,f in [('positive','.1%'),('low','+.3%'),('high','+.3%')]]]for ph,label in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]])
    fw=fromboth(U,'walk')
    say('对两路径的对数收益差做 2,000 次循环区块重采样，主表区块长 126 期。全窗相对终值区间包含零。按历史较低 Calmar 自第 504 期后每 126 期选择，隔一期、保留库存。扩展训练与滚动训练的终值相对母版分别为 '+dual(fw,'relative','+.4%',method='expand',ref='69L',key='combined')+' 和 '+dual(fw,'relative','+.4%',method='roll',ref='69L',key='combined')+'。这些都使用已见历史。')
    say('85%、90%、95% 为原许可线的邻档对照，MS85 在 85% 版本相对母版为 '+relative('85a')+'，95% 为 '+relative('85b')+'。两个邻档仅一个双成本较优，不能据此事后改用 95%。')
    checks=csv(A,'review')
    tbl(['冻结筛选','三窗','全窗 Calmar','等名义','延迟','撤最佳','邻档','四时点无缺口','滚动与扩展','独立前瞻'],[[nm(r['key']),*[r[t] for t in ['threeWindows','strict','matched','delay','withoutBest','neighbor','noGap','walk','independent']]]for r in checks])
    say('未进入专项复验的项目无对应证据。按 z2-robustness@1.0.0，八块 PBO 至多 20%，DSR 至少 95%，两种长度非重叠窗胜率至少 60%，最大与前三正贡献至多 30% 和 60%，邻域通过率至少 70%。撤最佳、延后、等敞口、按时序验证和独立前瞻仍须同时成立。没有豁免。')
    head('六　现金与五行复核')
    capital=csv(F,'capital')
    tbl(['MS88 · 相同母版订单','平均额外占用 U','净年化','日历最大回撤','Calmar'],[[t,*[dual(capital,a0,fmt,key='69L',mode=b,phase='full')for a0,fmt in [('extra','.0f'),('cagr','.2%'),('dd','.2%'),('cm','.4f')]]]for b,t in [('carry','盈利留存至 10%'),('fixed','固定另备 10%')]])
    say('MS88 固定成交路径，模拟盈利留存并优先弥补亏损，现金不计息，按全部占用本金评价。加钱能缓解资金缺口，但不满足年化约束。仍依赖固定规模补差假设。')
    say('木与火对应趋势建立和扩张，本轮保留原始需求。土负责容纳已有义务，金在双核争用时限制新增，水要等成交后才归还。MS85 的主要代价出现在恢复期。MS90 多计入一层结转义务后，遇到反弹时的机会成本继续增加。5、21、42 期归因和资金流见 04-audit/cycle.csv 与 five.csv。')
    head('七　研究状态与版本')
    say('下一步优先隔离换仓问题。在相同日级目标下，以卖出已确认的释放额决定可执行新增，分别核查卖单未成交、部分成交、跨日重报与反弹踏空。需同步的三仓成交时钟、逐笔可用权益及真实未平义务，另需冻结后的独立行情。停止靠反复微调这两个历史缺口的阈值争取晋升。')
    labels={**roles,'69L':'母版','69J':'收益对照','JLR96':'正式研究基准','R':'独立正式对照','90':'事后追加净结转与联合审批'}
    tbl(['编号','策略与版本','角色'],[[nm(k),v,labels[k.rstrip('ab')]+{'a':' · 85%','b':' · 95%'}.get(k[-1],'')] for k,v in registry.items()]+[['MS88','Z8.MS88-carry@0.1.0、Z8.MS88-fixed@0.1.0','资金占用诊断'],['MS89','Z8.MS89-intraday@1.0.0','分钟压力核验']])
    say('MS81 关闭改动时逐值复现 MS69L。MS82 至 MS87 各自预设两个相邻线，MS90 另列。00-map 到 08-review 均含不可变协议、输入与结果摘要。04-audit 主试验和 08-review 补测的 daily.csv 可分别复算净值。')
    write(H/'report.md','\n\n'.join(md)+'\n')
    write(CAT/'MSX.html',figure(sheet))
    state=dict(stage='MS81-90',version='1.0.0',goal='保留两档收益与回撤，降低极端缺口，限制复杂度',baseline=registry['69L'],reference=registry['69J'],candidate=registry['85'],diagnostic=registry['90'],registry=registry,
        findings=['统一审批只改善全窗及前段','计入额外义务消除半量分钟缺口，全部买入先行仍超限'],rejected=['放宽阈值选优','补充抵押无成本','三窗一致改善'],steps=seals,checks=checks,decision='不晋升，不改登记、检阅及委托',independent=0,as_of=dates[-1],next='按同目标复核卖出确认后放行新增的成交时序',blockers=['跨仓同步分钟权益与可核实成交','独立前瞻','危机覆盖不足'])
    writer.write_frozen(H/'state.json',state)
    binding=dict(seals=seals,minute=M.name,failures={f.parent.name:digest(f)for f in H.glob('*/failed_run.json')},html=digest(CAT/'MSX.html'),report=digest(H/'report.md'),state=digest(H/'state.json'),file=Path(__file__).name,code=digest(Path(__file__)))
    writer.write_frozen(CAT/'MSX.binding.json',binding)
    print(binding['html'],len(md),flush=True)
if __name__=='__main__':report()
