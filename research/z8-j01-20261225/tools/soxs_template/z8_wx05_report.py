"""Standalone dashboard and scorecards for the five-element review."""
from .z8_wx05_links_r2 import *
guide=Path('reports/z3/five-elements-cycle-potential-v1.0.md')
dest=cat(details)
notes=[
'继续使用 J01。按职责保留不同备选。JV04 上行是增值观察，JD03 是控制深跌次数时复利代价较小的方案，JD05 更重视尾部和净值稳定，JV11 只作极端防守参考。J01 的主要改进需求是退出时效和旧仓占用。没有候选通过原量化验收，未改变检阅、前瞻或委托。',
'覆盖 59 个主账本版本，两档成本共 118 条普通路径。全部逐点核对原权益、逐日回撤账本、仓位和加密请求金额。J25、J28、J29 与历史 JH 五项涉及单币特例，保留记录但排除在 51 组统一规则的前沿之外。另列早期 88 个 10 万 U 起连续复利版本，其中包括 J01、旧参数及对照，不与主账本混排。',
'木。主周期只出现 15 个不重叠修复起点，其中 7 个在 21 期后外部价格上升。J01 在这 7 个事件前 5 期平均 +2.39%，JD03 +2.38%，JD05 +2.32%，JV11 +3.07%。JV11 初期参与并不差，但成功事件 21 期均值 37.99% 低于 J01 的 38.99%，扩张期正收益捕获也只有 93.22%。它的问题更接近无法充分延续趋势。换到 42/126 期，初段优势消失。木维度不定冠军。',
'火。JV04 上行主 / 压年化为 320.58% / 288.12%，两档高于 J01。无 HYPE 终值落后 0.32% / 1.47%，有 HYPE 领先 4.12% / 4.27%。原审计主成本前三段占正贡献 86.25%，撤回后落后 0.52%。峰值压力从 88.65% 升至 89.72%。保留增值观察，不授予更高风险额度。',
'土。JD01 的主成本水下均方根为 8.17%，JD05 为 8.18%，J01 为 8.68%。JD05 最长连续水下期由 173 天缩至 143 天，但压力成本仍是 252 天。双成本较差值下，JV10 在水下均方根和水下期这张图上处于前沿；其主成本最大回撤 23.61%、终值落后 49.02%，不适合由单张图决定配置。',
'金。主 / 压年化分别少 4.08 / 3.65 个百分点的 JD03，把超过 15% 的回撤从 11 / 13 次压到 8 / 10 次，超过 20% 由 3 / 3 次变为 2 / 3 次。主成本超过 18% 仍为 6 次，优势依赖回撤口径。JD05 更重视深跌，超过 15% 降至 7 / 6 次，最差 5% 期损失为 6.62% / 6.66%。JV11 的超过 20% 回撤为 1 / 2 次，但主成本终值少 63.89%，最大回撤和恢复都没有同步改善。三者有不同的保护价值。',
'水。J01 主成本加密订单完整挂单期成交率 86.48%，下一共同收盘前为 84.89%。只看减仓含清仓，分别为 92.09% 和 90.46%；只看清仓为 99.34% 和 97.13%。在 357 个同时出现买卖请求的决策中，83 个下一收盘前已有买入成交但卖出没有完成。此处不推断严格成交先后。低量环境减仓及时率 86.34%，量能不低于历史均值时 91.68%，有 HYPE 段方向反转。不能用量比直接调整报价。',
'水的公平比较。JV11 主成本减仓及时率 91.56%，高于 J01 约 1.10 点，按共同日期、普通减仓和清仓分类并配平名义后却落后约 0.04 点。J51 从 91.16% 的原始值收窄为共同请求领先 0.05 点，压力领先 0.07 点；但清仓及时率两档都低于 J01。未取得对同币、同单、同盘口的执行优势证据。',
'账户端。J01 主成本平均第三仓预留 17.06% 权益，拆为旧仓与目标的较大者 13.85% 和被动预留 3.21%。旧仓高于第三仓当期目标的部分平均 1.28%，发生于 285 个决策。另有 133 个决策的第三仓旧仓高于当时新增空间。后者是约束收紧下的占用，不等同于违规。预留之外的模型剩余空间也不能当作到账现金。',
'退出压力。2025-07-25 收盘，J01 加密 SOL 目标为零而模拟库存约 49,839 U；整段委托最终已成交，延后部分不在该收盘前释放。2026-06-02 和 11-16 另有约 10,699 U、3,674 U 零目标库存。以上均为历史模拟。主成本若减仓仅允许半量成交，全期终值比正常 J01 少 25.96%，最大回撤 24.37%；若整体晚一个共同决策，分别为 −59.82% 和 29.79%。这些是压力情景，不是发生概率。',
'周期。双核心等权外部价格处于修复、扩张、转弱、收缩时，主成本 J01 随后一个共同期的平均对数收益约 +0.97%、+0.62%、+0.43%、+0.37%。转弱期减仓及时率最低，为 88.39%；扩张期总名义最高，平均 96.01%，最差 5% 期损失 8.54%。水的瓶颈出现在转弱阶段，金的压力在扩张阶段已经形成。',
'势能。外部价格转弱后 21 期内最大上涨和最大下跌幅度均值为 6.81% / 9.34%，收缩后为 9.84% / 9.56%。收缩不保证只有下行风险。这里使用后验且重叠的观察，不能作为买卖点。相似行情模型在 756 个可核对起点上，上行和下行估计的均方误差比当时历史均值分别高 15.77% 和 18.63%。8 段及 16 段近邻对照也未改善。停止使用此模型做配额，保留势能分解和前瞻校验。',
'旧账本。10 万 U 起连续复利口径，Z3.73-20 加 V18 的主成本年化 225.81%、回撤 26.34%，J01 为 276.22%、22.38%。J17 集中度方案年化 270.75%，超过 15% / 20% 回撤 12 / 2 次，J01 为 13 / 3 次。固定本金归位账本与真实连续复利分开解释。早期缺少同口径方向性成交的版本，流动性留空。',
'下一步先在固定 J01 目标下做同币、同日、同名义退出比较，单列卖单未完时的新买占用与第三仓归还时间；再检验能否保留 JD03 的保护而减少错失上涨。势能预测须在独立日期通过后才能进入交易规则。']
method=[
'2021-10-06 至 2026-12-10，主成本与压力成本单边 10/30 基点，考虑资金费与真实模拟库存，固定 75,000 U 执行，每次共同收盘仅调整现金，年化为净收益复合指数。入篮前 982 期、后 318 期，按 2025-09-05 收盘划分。跨段库存延续，区间重设高水位。10 万起复利和原生 94 期另列，长窗 V7 为日净收益，第三仓采用历史开盘代理。',
'普通执行复算核对 118 条路径，另核对 590 条延迟、半量、换仓旧仓受阻、薄成交、穿价 5 基点的冻结记录。压力按原冲击情景下损失与维持保证金估算。日历回撤和共同收盘 Calmar 的高水位口径不同。最长水下日数用 WX04 的 under_days；WX03 的 duration 为峰间隔，多数完整事件多一天，勿混用。',
'比较以每个候选原冻结协议和哈希为准。首次汇总未计被动预留，断言中止，修订后按原始资金分解重跑。首次交叉归因缺少函数导入，已保留中止记录并重跑。历史上已知结果的多目标重评不构成独立样本外证据。各张前沿只比较图内两项，不覆盖其余代价。原有 58 个主账本候选的审计状态全部保留为未通过。'
]
def render():
    sources={q.name:verified(q)for q in (folder,study,report,details,relations)}
    p=read_json(folder/'protocol.json')
    keys=[r['key']for r in data(folder,'index')if r['cost']=='main']
    scores=data(details,'all')
    by={(q['key'],q['cost'],q['phase']):q for q in scores}
    def mini(k):return k.split('@')[0].replace('Z8.','')
    assert set(q['status']for q in data(report,'prior'))=={'未通过'}
    md=['# 五行、周期与势能 · J01 系列重评', '',notes[0],'','## 代表方案','', '主成本，所有收益均为历史模拟。木为 7 次成功修复的前 5 期组合平均收益，土为水下均方根，金为超过 15% / 20% 回撤次数，水为减仓含清仓在下一共同收盘前的名义成交率。','','|方案|木|火·年化|土|金|水|最深回撤|最长水下天数|','|---|---:|---:|---:|---:|---:|---:|---:|']
    line=lambda q,n:f"{float(q[n]):.2%}"
    for k in keys:
        if not mini(k).startswith(('J01-','JV01-up','JV04-up','J48-','J49-','J51-','J54-','JD01-','JD03-','JD05-','JV10-','JV11-')):continue
        r=by[k,'main','all']
        md.append('|'+mini(k)+'|'+'|'.join(line(r,v)for v in ['wood5','cagr','ulcer'])+f"|{r['n15']} / {r['n20']}|"+line(r,'reduce_timely')+'|'+line(r,'dd')+'|'+r['under_days']+'|')
    md+=['','## 分项判断与反证','']+sum(([t,'']for t in notes[1:]+method),[])
    md+=['## 收益与深跌的取舍','','按两档各取较差值，下面三项构成净年化与超过 15% 回撤次数的非支配前沿。其余目标仍须核对。','','|策略|较低年化|较多次数|','|---|---:|---:|']
    for r in data(details,'frontiers'):
        if r['role']=='火金'and r['phase']=='all'and r['front']=='1':md.append(f"|{mini(r['key'])}|{float(r['x']):.2%}|{int(float(r['y']))}|")
    md+=['','## 全部主账本版本','','主 / 压。真实连续复利另见附表。','','|策略与版本|年化|日历回撤|15%次数|20%次数|减仓及时率|','|---|---:|---:|---:|---:|---:|']
    for k in keys:
        pair=lambda n:' / '.join(line(by[k,c,'all'],n)if n not in ('n15','n20')else by[k,c,'all'][n]for c in cost)
        md.append('|'+k+'|'+'|'.join(pair(n)for n in ['cagr','dd','n15','n20','reduce_timely'])+'|')
    md+=['','## 旧版与复核','','早期连续复利样本与参数对照']+['- '+k for k in sorted(set(r['key']for r in data(report,'legacy')))]
    md+=['','WX01、WX02、WX03、WX04、WX05 版本均为 1.0.0。原工作区按次序使用 python -B -m tools.soxs_template.模块名运行 z8_wx01_ledger、z8_wx02_cycle、z8_wx03_review_r2、z8_wx04_frontiers、z8_wx05_links_r2、z8_wx05_report。修订入口需保留两条中止协议。独立复核见 verify_wx.py。']
    def pack(rows,cols):
        names=cols.split()
        def clean(x):
            if x=='':return None
            try:return round(float(x),7)
            except ValueError:return x
        return [names]+[[clean(r[n])for n in names]for r in rows]
    D=dict(keys=keys,notes=notes,roles=pack(data(details,'frontiers'),'phase role key fieldX fieldY x y front'),
      scores=pack(scores,'key cost phase old wood5 wood21 woodHit woodN falseN false5 first5_low cagr multiple relative capture dd es n5 n10 n15 n20 time15 deep under_days ulcer disp stress over85 reduce_timely reduce_fill sell_timely exit_timely exit_fill buy_timely all_fill all_timely reduce_hours exit_hours stale_days stale_peak reduce_delta reduce_common turn gross lock passive recall_mean excess_days light heavy rotation_days rotation_both hhi sharpe sortino calmar'),
      stage=pack(data(report,'phase'),'key cost phase n stage days daily diff tail gross exit'),
      joint=pack(data(relations,'joint'),'key cost phase stage potential origins mean median mfe mae diff'),
      interactions=pack(data(relations,'relations'),'key cost phase water_wood missing_wood wood_fire fire_earth earth_metal metal_water metal_wood wood_earth earth_water water_fire fire_metal n12 n15 n18 n20 n22'),
      shocks=pack(data(report,'stress'),'key cost shock relative cagr dd peak fill'),
      native=pack(data(report,'native'),'key cost ret dd crypto v7 third'),
      legacy=pack(data(report,'legacy'),'key cost phase cagr dd es ulcer n15 n20 wood5 relative'),
      compound=pack(data(report,'compound'),'key cost cagr dd'),
      calibration=pack(data(details,'validity'),'phase k step axis n high low real_high real_low improvement'),
      distribution=pack(data(details,'distribution'),'key phase stage stride count mean median hit mfe mae'),
      robust=pack(data(report,'prior'),'key cost status matched best top3 positive after3 gate_delay gate_126 gate_252 gate_walk_forward'),
      blocks=pack(data(relations,'blocks'),'key cost block ann05 ann95 timely05 timely95'),
      events=pack(data(details,'opportunities'),'key cost day phase objective day5 day21 low high buy_timely'))
    doc=HEAD+'<article>'+''.join('<p>'+q+'</p>'for q in notes)+'<h2>口径与边界</h2>'+''.join('<p>'+q+'</p>'for q in method)+'</article><script>const RAW='+json.dumps(D,ensure_ascii=False,separators=(',',':'))+';'+JS+'</script></html>'
    atomic_write(details/'report.md',('\n'.join(md)+'\n').encode())
    atomic_write(details/'state.json',canonical(dict(version='WX01-05@1.0.0',goals=['生长','增值','承载','安全','流动性'],roles='独立前沿，先验职责，代价与可信度分列',results=notes,limits=method,next=notes[-1],keep=j1,forward=0,orders_enabled=False)))
    atomic_write(dest/'WX01.html',doc.encode())
    atomic_write(dest/'WX01.binding.json',canonical(dict(sources=sources,html=digest(dest/'WX01.html'),report=digest(details/'report.md'),state=digest(details/'state.json'),framework=digest(guide),renderer=digest(Path(__file__)))))
    print(dest/'WX01.html')
HEAD="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>五行 · 周期 · 势能 | J01 研究</title><style>body{font:16px/1.65 system-ui;color:#183544;background:#f4f7f8;max-width:1190px;margin:auto;padding:3vw}header{background:#143b46;color:white;padding:24px;border-radius:14px}header b{color:#ffdc94}h1{font-size:clamp(22px,4vw,36px);margin:8px 0}h2{font-size:20px;margin:25px 0 9px}section{overflow:auto}table{width:100%;font-size:14px;font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap;border-collapse:collapse;background:white}td,th{padding:8px;border-bottom:1px solid #dce8ed}td:first-child,th:first-child{text-align:left}th{background:#dce9ee}tr.focus{background:#dff3ec;font-weight:600}tr:hover{background:#fff1da}select{font:inherit;border:1px solid #719aa3;border-radius:7px;background:white;padding:6px;margin:5px}#menu{position:sticky;top:0;background:#f4f7f8;z-index:2;padding:6px 0}small{color:#456273}.good{color:#056951}.bad{color:#a23d1a}article{max-width:950px}summary{cursor:pointer;margin:14px 0}svg{width:100%;background:white;max-height:250px}svg text{font:15px system-ui;fill:#213942}
header{background:#112f39;border-left:7px solid #cc9450}header b{color:#f4d19d}#menu{padding:6px}select{font-size:14px}.tag{font-size:12px;letter-spacing:2px;color:#a6dad7}h1{letter-spacing:1px}#bars{overflow:auto}svg{min-width:650px;display:block}p{margin:12px 0}td{font-variant-numeric:tabular-nums}article{max-width:930px}small{display:block;margin:6px auto}h2{border-top:1px solid #bdcccd;padding-top:16px}

body{max-width:1270px}#bar{position:sticky;top:0;z-index:5;background:#f4f7f8;padding:9px 0;border-bottom:1px solid #bfd2d4}#grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(175px,1fr));gap:10px;margin:16px 0}.card{background:white;padding:14px;border-top:4px solid var(--color);border-radius:7px;font-size:14px}.card b{display:block;font-size:26px;font-variant-numeric:tabular-nums}.card em{font-style:normal;color:var(--color);font-size:17px;font-weight:700}.card small{font-size:13px}section{overflow:auto}select{max-width:98%}#plot svg{max-height:365px;min-width:680px}th{position:sticky;top:0}#compare,#old,#events{max-height:440px}#compare tr[data-id],circle[data-id]{cursor:pointer}#compare tr[data-id]:hover{background:#ffebcf}#front{padding:9px 15px;border-left:3px solid #b58a3a;background:#fff8e9}summary{font-weight:600;color:#145755}.line{border-left:4px solid #bf6d2e;padding:10px;margin-top:12px;background:#fff9f0}#selected{font-weight:600;color:#106558}h3{font-size:17px;margin-bottom:6px}#alert{color:#ab4920}
</style>
<header><div class="tag">Z8 · WX01 — WX05　/　v1.0　/　2021.10 — 2026.12</div><h1>五行、周期与势能</h1><b>J01 及 58 个同口径候选　·　保留正式 J01</b><br>模拟成交，主账本按 75,000 U 固定执行。历史复核，无实盘或前瞻结论。</header>
<div id="bar">查看 <select id="key"></select><select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="scope"><option value="all">完整历史</option><option value="pre">HYPE 入篮前</option><option value="post">HYPE 入篮后</option></select></div>
<p><span id="selected"></span>　<span id="alert"></span></p>
<div id="grid"></div><small>卡片以 J01 为参考。木只看事后确认的修复样本；水为加密减仓含清仓在下一次共同收盘前的名义成交率。</small>
<h2>01　取舍前沿</h2><select id="role"><option>火金</option><option>火土</option><option>火水</option><option>木</option><option>火</option><option>土</option><option>金</option><option>水</option></select>
<small>本图对两档成本取各指标较差值，只随阶段与前沿类型切换。图上方和右方代表更符合所选目标。橙色为非支配方案，绿色为当前选择，深蓝为 J01。点击数据点查看。旧单币研究不入图。</small>
<section id="plot"></section><div id="front"></div>
<h3>全部主账本方案</h3>按 <select id="sort"><option value="cagr">年化从高到低</option><option value="wood5">修复参与从高到低</option><option value="ulcer">水下负担从低到高</option><option value="n15">深回撤次数从少到多</option><option value="es">尾损从低到高</option><option value="reduce_timely">减仓及时率从高到低</option><option value="stale_peak">清仓遗留峰值从低到高</option></select> 点击行切换。
<section id="compare"></section>
<h2>02　周期与收益来源</h2><select id="period"><option value="21">21 / 63 期</option><option value="5">5 / 21 期</option><option value="42">42 / 126 期</option></select>
<section id="cycle"></section><small>当时状态对应下一期。相对对数贡献按阶段累加，单位为对数百分点。深色表头对应所选方案。</small>
<details><summary>逐次查看主周期修复与回吐</summary><section id="events"></section></details>
<h2>03　势能 · 两个方向分开验证</h2>
<div class="line">相似路径预测未通过校准。以下只供诊断，不能据此切换仓位。</div>
<h3>当时的周期与未来 21 期真实空间</h3><select id="stride"><option value="1">所有起点，窗口重叠</option><option value="21">21 期非重叠抽样</option></select><section id="power"></section>
<h3>相似行情预测复核</h3><section id="valid"></section>
<small>误差改善以预测当时能看到的历史均值为参照，负数表示预测更差。</small>
<h3>所选候选的周期 × 预估势能</h3><select id="cyclephase"><option>修复</option><option>扩张</option><option>转弱</option><option>收缩</option></select><section id="joint"></section>
<small>本表自第 504 期起。按事前预测分类，表内是候选随后实际净值路径的统计。少量起点和重叠窗口不能当成独立周期。</small>
<h2>04　水 · 退出和资金回收</h2><section id="water"></section>
<small>按信号锚价加权，未成交按 24 小时记入限时等待。配对值扣除 J01，以共同日期、同类请求的较小名义加权，单位为百分点。</small>
<h3>市场与账户</h3><section id="account"></section><small>第三仓旧仓高于当期目标的部分为回收需求，预留不能当作可调用现金。换仓未完指同日新买已有成交、减仓在下一共同收盘前未完成。市场代理按四币当时可用数据。</small>
<h2>05　相生与相克</h2><section id="links"></section>
<h2>06　反证与原始验收</h2><small>此节为全期，随策略和成本切换。</small><section id="stress"></section><section id="native"></section><section id="gates"></section><section id="blocks"></section>
<details><summary>早期 88 个版本及对照 · 100,000 U 起连续复利</summary><section id="old"></section><small>旧表无同口径的买卖方向与退出时效。历史参数、单币试验、旧对照仅供存档。</small></details><h2>研究判断</h2>"""
JS="""
const D={keys:RAW.keys},$=s=>document.getElementById(s),val=k=>$(k).value;
for(const [name,table] of Object.entries(RAW)){
 if(['keys','notes'].includes(name))continue;
 D[name]=table.slice(1).map(row=>Object.fromEntries(table[0].map((k,i)=>[k,row[i]])));
}
let label=k=>k.replace('Z8.','').replace('@0.1.0',''),pc=x=>x==null?'—':(100*x).toFixed(2)+'%',pp=x=>x==null?'—':(100*x).toFixed(2),num=x=>x==null?'—':Number(x).toFixed(2);
$('key').innerHTML=D.keys.map((k,i)=>'<option value="'+i+'">'+label(k)+'</option>').join('');
function table(id,heads,rows,ids=[]){
 $(id).innerHTML='<table><tr>'+heads.split(' ').map(x=>'<th>'+x+'</th>').join('')+'</tr>'+rows.map((r,j)=>'<tr'+(ids[j]!=null?' data-id="'+ids[j]+'"':'')+(ids[j]===Number(val('key'))?' class="focus"':'')+'>'+r.map(x=>'<td>'+(x??'—')+'</td>').join('')+'</tr>').join('')+'</table>';
}
let fields={wood5:'成功修复前5期',first5_low:'修复初段平均最低变动',cagr:'净年化',capture:'上涨捕获',ulcer:'水下均方根',under_days:'最长水下天数',n15:'超15%次数',n20:'超20%次数',reduce_timely:'减仓及时率',stale_peak:'零目标残仓峰值'};
const lower=['ulcer','under_days','n15','n20','stale_peak','es'], units=(n,a)=>['under_days','n15','n20'].includes(n)?String(a):pc(a);
function render(){
 const c=val('cost'),phase=val('scope'),k=D.keys[+val('key')],ref=D.keys[0],same=t=>t.phase===phase&&t.cost===c,sel=t=>same(t)&&t.key===k,
 A=D.scores.filter(same),v=A.find(r=>r.key===k),b=A.find(r=>r.key===ref),pair=k===ref?[b]:[b,v];
 $('selected').textContent=k;$('alert').textContent=v.old?'单币历史特例，只作存档':k===ref?'用户指定的正式只读基线':'原验收未通过，仅作研究';
 let cards=[['木','生长','#337543',pc(v.wood5),'成功修复前 5 期 · '+v.woodN+' 次',pc(b.wood5)],['火','增值','#b14328',pc(v.cagr),'指数年化',pc(b.cagr)],['土','承载','#936421',pc(v.ulcer),'日历水下均方根',pc(b.ulcer)],['金','安全','#546066',v.n15+' / '+v.n20,'超 15% / 20% 次数',b.n15+' / '+b.n20],['水','流动性','#17648c',pc(v.reduce_timely),'减仓及时成交',pc(b.reduce_timely)]];
 $('grid').innerHTML=cards.map(r=>'<div class="card" style="--color:'+r[2]+'"><em>'+r[0]+' · '+r[1]+'</em><b>'+r[3]+'</b>'+r[4]+'<small>J01　'+r[5]+'</small></div>').join('');
 const role=val('role'),pts=D.roles.filter(t=>t.phase===phase&&t.role===role),X=pts[0].fieldX,Y=pts[0].fieldY;
 function scale(f,n,start,len){let lo=Math.min(...pts.map(q=>q[f])),hi=Math.max(...pts.map(q=>q[f])),sign=lower.includes(n);return a=>start+len*(sign?hi-a:a-lo)/Math.max(1.e-12,hi-lo)}
 let xx=scale('x',X,110,790),yy=scale('y',Y,280,-230);
 let front=pts.filter(t=>t.front).sort((a,b)=>xx(a.x)-xx(b.x));
 let svg='<svg viewBox="0 0 1000 340" role="img" aria-label="双成本非支配前沿"><text x="20" y="21">'+fields[Y]+(lower.includes(Y)?' ↓':' ↑')+'</text>';
 for(let [f,n,fn]of [['x',X,xx],['y',Y,yy]]){
  let lo=Math.min(...pts.map(q=>q[f])),hi=Math.max(...pts.map(q=>q[f]));
  for(let i=0;i<=4;i++){let a=lo+(hi-lo)*i/4,u=fn(a),v0=units(n,['n15','n20','under_days'].includes(n)?+a.toFixed(1):a);svg+=f==='x'?'<path d="M'+u+' 39V287" stroke="#e5edef"/><text x="'+u+'" y="305" text-anchor="middle">'+v0+'</text>':'<path d="M98 '+u+'H924" stroke="#dfebed"/><text x="86" y="'+(u+5)+'" text-anchor="end">'+v0+'</text>';}
 }
 svg+='<polyline points="'+front.map(t=>xx(t.x)+','+yy(t.y)).join(' ')+'" fill="none" stroke="#d28a3d" stroke-width="2"/>';
 let priority=t=>t.key===k?3:t.key===ref?2:t.front?1:0;
 for(const t of pts.sort((a,b)=>priority(a)-priority(b)))svg+='<circle data-id="'+D.keys.indexOf(t.key)+'" cx="'+xx(t.x)+'" cy="'+yy(t.y)+'" r="'+[4,6,7,8][priority(t)]+'" fill="'+['#acc1c5','#ca772b','#1e385b','#06856e'][priority(t)]+'" stroke="white"><title>'+label(t.key)+' · '+units(X,t.x)+' / '+units(Y,t.y)+'</title></circle>';
 $('plot').innerHTML=svg+'<text x="500" y="332" text-anchor="middle">'+fields[X]+(lower.includes(X)?' ↓':' ↑')+'</text></svg>';
 $('front').textContent='前沿　'+front.map(q=>label(q.key)+' ('+units(X,q.x)+' / '+units(Y,q.y)+')').join('　');
 let sort=val('sort');A.sort((x,y)=>(lower.includes(sort)?1:-1)*(x[sort]-y[sort]));
 table('compare','策略 初段5期 年化 终值倍数 相对终值 上涨捕获 水下负担 最长天数 最大回撤 超15/20% 尾损 压力峰值 减仓及时 清仓及时 换手/年',A.map(t=>[label(t.key)+(t.old?' *':''),pc(t.wood5),pc(t.cagr),num(t.multiple),pc(t.relative),pc(t.capture),pc(t.ulcer),t.under_days,pc(t.dd),t.n15+' / '+t.n20,pc(t.es),pc(t.stress),pc(t.reduce_timely),pc(t.exit_timely),num(t.turn)]),A.map(t=>D.keys.indexOf(t.key)));
 table('cycle','周期 期数 下期对数均值 相对对数贡献 尾损 平均名义 减仓及时率',D.stage.filter(t=>sel(t)&&t.n==val('period')).map(t=>[t.stage,t.days,pc(t.daily),pp(t.diff),pc(t.tail),pc(t.gross),pc(t.exit)]));
 table('events','修复起点 外部21期 组合5期 组合21期 最低变动 最高变动 回吐 买入及时',D.events.filter(t=>t.cost===c&&t.key===k&&(phase==='all'||t.phase===phase)).map(t=>[t.day,...['objective','day5','day21','low','high','giveback','buy_timely'].map(n=>pc(t[n]))]));
 table('power','周期 对象 起点数 期末中位 正收益率 最大上涨均值 最大下跌均值 10%分位 90%分位',D.distribution.filter(t=>t.phase===phase&&t.stride==val('stride')&&[ref,'index'].includes(t.key)).map(t=>[t.stage,t.key==='index'?'外部价格':'J01 主成本',t.count,...['median','hit','mfe','mae','q10','q90'].map(n=>pc(t[n]))]));
 table('valid','方向 相似段数 起点数 预估高组实际 预估低组实际 误差改善',D.calibration.filter(t=>t.phase===phase&&t.step==val('stride')).map(t=>[t.axis==='up'?'上行':'下行',t.k,t.n,pc(t.real_high),pc(t.real_low),pc(t.improvement)]));
 table('joint','预估势能 起点数 期末中位 最大上涨均值 最大下跌均值 相对J01均值',D.joint.filter(t=>sel(t)&&t.stage===val('cyclephase')).map(t=>[t.potential,t.origins,...['median','mfe','mae','diff'].map(n=>pc(t[n]))]));
 table('water','策略 买入及时 普通减仓及时 清仓及时 含清仓及时 卖出全时段 清仓全时段 卖出等待小时 清仓等待小时 同任务差值 配对覆盖',pair.map(t=>[label(t.key),...['buy_timely','sell_timely','exit_timely','reduce_timely','reduce_fill','exit_fill'].map(n=>pc(t[n])),num(t.reduce_hours),num(t.exit_hours),pp(t.reduce_delta),pc(t.reduce_common)]));
 table('account','策略 低量及时 较高量及时 预留 被动预留 旧仓回收需求 超空间天数 零目标遗留天数 遗留峰值 换仓未完/总日',pair.map(t=>[label(t.key),...['light','heavy','lock','passive','recall_mean'].map(n=>pc(t[n])),t.excess_days,t.stale_days,pc(t.stale_peak),t.rotation_both+'/'+t.rotation_days]));
 const rel=D.interactions.filter(r=>same(r)&&(r.key===k||r.key===ref)),main=rel.find(r=>r.key===ref),cur=rel.find(r=>r.key===k);
 let labels=['水生木 修复期买入及时率','木生火 成功修复后21期','火生土 高点至期末回吐','土生金 转弱期尾损','金生水 减仓及时率','金克木 成功修复初段相对差','木克土 修复初段名义增量','土克水 第三仓旧仓回收需求','水克火 扩张买单未成交率','火克金 扩张期正收益捕获'];
 table('links','关系 检验 J01 所选方案',labels.map((t,i)=>[...t.split(' '),pc(main[links[i]]),pc(cur[links[i]])]));
 const keycost=t=>t.cost===c&&t.key===k;
 table('stress','执行情景 指数年化 终值对自身 最大回撤 压力峰值 成交率',D.shocks.filter(keycost).map(t=>[({half:'减仓半量',delay:'晚一天',thin:'参与率减半',cross5:'穿价5基点',stuck:'换仓卖出受阻'})[t.shock],...['cagr','relative','dd','peak','fill'].map(n=>pc(t[n]))]));
 let m=D.native.find(keycost),co=D.compound.find(keycost);
 table('native','10万起复利年化 复利回撤 原生94期累计 原生回撤 加密成交 V7成交 第三仓成交',[[pc(co.cagr),pc(co.dd),pc(m.ret),pc(m.dd),pc(m.crypto),pc(m.v7),pc(m.third)]]);
 table('gates','原验收 等敞口相对终值 前三正贡献占比 撤前三 126期 252期 延迟 时序',D.robust.filter(keycost).map(t=>[t.status,pc(t.matched),pc(t.top3),t.positive>=3?pc(t.after3):'不足三段',t.gate_126,t.gate_252,t.gate_delay,t.gate_walk_forward]));
 table('blocks','块长 年化财富倍率相对J01的95%区间 配对减仓及时率差区间（百分点）',D.blocks.filter(keycost).map(t=>[t.block,pc(t.ann05)+' 至 '+pc(t.ann95),pp(t.timely05)+' 至 '+pp(t.timely95)]));
 table('old','旧版或参数 年化 相对同期J01 最大回撤 水下负担 尾损 超15/20%',D.legacy.filter(same).sort((a,b)=>b.cagr-a.cagr).map(t=>[label(t.key),pc(t.cagr),pc(t.relative),pc(t.dd),pc(t.ulcer),pc(t.es),t.n15+' / '+t.n20]));
}
const links='water_wood missing_wood wood_fire fire_earth earth_metal metal_water metal_wood wood_earth earth_water water_fire fire_metal'.split(' ').filter(x=>x!=='missing_wood');
$('key').value=String(D.keys.findIndex(k=>k.startsWith('Z8.JD03-')));
for(const n of ['key','cost','scope','role','period','stride','cyclephase','sort'])$(n).onchange=render;
document.addEventListener('click',e=>{let r=e.target.closest('[data-id]');if(r){$('key').value=r.dataset.id;render()}});render();"""
if __name__=='__main__':render()
