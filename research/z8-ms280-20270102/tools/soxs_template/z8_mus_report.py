"""Build a standalone Chinese review and bind the immutable artifacts."""
import html,hashlib,json,csv,os
from pathlib import Path
from tools.data_center.storage import atomic_write
from tools.market.jm8_v11 import write_frozen
root=Path('data/local/soxs_template')
home=root/'research/z8-ms280-283-btc-leverage_20270102';cat=root/'backtest_catalog'/home.name
P=home/'00-design';D=home/'01d-screen';M=home/'02-match';T=home/'03-execution';Q=home/'02b-statistics';V=home/'04-review';C=home/'05-leg'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def table(p,name):
    with (p/(name+'.csv')).open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def find(rows,**kw):
    r=[v for v in rows if all(v[k]==u for k,u in kw.items())]
    assert len(r)==1,(len(r),kw)
    return r[0]
ids=read(P/'protocol.json')['variants']
models=read(P/'protocol.json')['parameters']['models']
F,B,L,J=primary=['275E','280B','281L','282J']
costs=['main','stress']
modes=['raw','risk']
def fmt(x,typ='pct'):
    if x==''or x is None:return '—'
    if typ=='s':return str(x)
    if typ=='u':return f'{float(x):+,.0f}'
    if typ=='cm':return f'{float(x):.3f}'
    if typ=='f':return f'{float(x):.5f}'
    if typ=='d':return f'{float(x):+.3f}'
    return f'{float(x):+.2%}' if typ=='rel' else f'{float(x):.2%}'
def pair(rs,key,typ='pct'):return '／'.join(fmt(r[key],typ)for r in rs)
def both(rows,k,**kw):return [find(rows,key=k,cost=c,**kw)for c in costs]
def lower(rs):return min(float(r['calmar'])for r in rs)
def run():
    seals={}
    for p in (P,D,M,T,Q,V,C):
        results=read(p/'results.json')
        assert sha(p/'protocol.json')==results['protocol_sha256']
        assert read(cat/p.name/'backtest_record.json')['artifacts_sha256']==dict(protocol=sha(p/'protocol.json'),results=sha(p/'results.json'))
        for f,v in results['artifacts_sha256'].items():assert sha(p/f)==v
        for f,v in read(p/'protocol.json')['data_visibility']['code'].items():assert sha(Path(__file__).with_name(f))==v
        seals[p.name]=sha(p/'results.json')
    met=table(Q,'metrics');rob=table(Q,'robust');acts=table(Q,'mechanism');fit=table(M,'fit')
    verdict=table(V,'verdict');ext=table(V,'extreme');hyp=table(V,'hype')
    h={k:sum(int(r['passes'])for r in hyp if r['key']==k)for k in models if k!=F}
    assert all(find(verdict,key=k)['verdict']=='未通过' for k in primary[1:])
    rows=[];blocks=[];body=[]
    def paragraph(text):
        rows.append(text+'\n');body.append('<p>'+html.escape(text)+'</p>')
    def section(t):
        rows.append('## '+t+'\n');body.append('<h2>'+t+'</h2>')
    def grid(headers,data):
        lines=[headers]+data
        rows.extend(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |'])
        rows.extend('| '+' | '.join(map(str,r))+' |' for r in data);rows.append('')
        body.append('<div class="scroll"><table>')
        for i,line in enumerate(lines):
            tag='th' if i==0 else 'td'
            body.append('<tr>'+''.join('<'+tag+'>'+html.escape(str(x))+'</'+tag+'>'for x in line)+'</tr>')
        body.append('</table></div>')
    title='MS280–283 · 独立 BTC、双核倍率与趋势增强'
    rows.append('# '+title+'\n')
    paragraph('维持正式 MS275E。三组预先指定的研究对照都触发有 HYPE 段否决。提高双核基础倍率拉高了历史净年化，也显著加深回撤。单独引入 BTC 让压力成本回撤略浅，但主成本 Calmar 和双档终值下降。')
    paragraph('主成本／压力成本分别按单边 10／30 基点，采用 75,000 U 固定模拟执行规模。指数收益按每日净收益复合，已计资金费、交易、借贷和调拨。现金差是固定规模逐期损益之和。所有结果均来自已见历史，不代表实际收益或未来容量。')
    paragraph('2021-05-03 到 2026-12-10 共 1,409 期。最初 109 期代理保持一致。主窗从 2021-10-06 共同收盘归一，共 1,300 期。按 813 期开发，后 487 期只作检验。2025-09-05 获准入篮，前 982 期与后 318 期连续记账，重置评价高水位。仅按日级时钟决策，分钟只核验成交、计价和压力。沿用原共同收盘、加密 UTC 20 点截止及短市规则。')
    paragraph('Calmar 采用共同收盘净年化除以共同收盘最大回撤。表中回撤按含周末的日历路径，较低值为两档 Calmar 较小者。终值差为同期净值倍数之比减一。')
    def overview(ph,mode,keys):
        out=[]
        for k in keys:
            r=both(met,k,phase=ph,mode=mode)
            out.append(['MS'+k,pair(r,'cagr'),pair(r,'dd'),pair(r,'calmar','cm'),fmt(lower(r),'cm'),pair(r,'relative','rel'),pair(r,'sortino','cm'),pair(r,'n20','s'),pair(r,'d20','s')])
        grid(['版本','净年化','日历回撤','Calmar','较低值','对正式终值','索提诺','20%次数','20%天数'],out)
    section('一　原倍率与等风险')
    overview('actual','raw',primary+['283A','283E','283AB','283EB'])
    paragraph('MS280B 只把轮换换成独立趋势。MS281L 提高双核基础与趋势增强上限。MS282J 同时应用两项。MS283A 只改基础，MS283E 只改增强，AB 与 EB 分别加入独立 BTC。均保留原上游份额、半导体精简决策、第三仓回收、硬审批、旧仓及在途占用。')
    paragraph('MS217W 继承机制应用在 MS275E 篮子之后。BTC 的 20 日和 63 日累计对数收益同时为正才允许启动，单期最多加八分之一档或退四分之一档。短弱中强仅允许续持半档，中期失效向零减。跌压 1.25 到 3 逐步收紧，硬防守可清零。满档申请为受保护加密额度的三分之一，再乘 252 日与 63 日下行均方根之比，系数不超过 1。只使用余额，先扣其他币目标与未退库存加在途的较大者。原生 BTC 轮换名义被替换，周期作用不变。')
    grid(['代表','开发期主压波动','校准后基础倍率','配平误差','后487期波动','正式同期波动'],[
        ['MS'+k,pair(r,'target'),pair(r,'level','f'),pair(r,'error','rel'),pair(r,'lateVol'),pair(r,'lateRef')]for k in primary for r in [both(fit,k)]])
    paragraph('正式版原倍率 1.075。只用训练期共同收盘净收益样本标准差，每档独立校准双核基础倍率，保持上限及 BTC 规则，误差限 0.5%。配平后实际重走组合。名义匹配仅做损益归因，未把全期收益线性缩放当作等风险回测。')
    overview('actual','risk',primary)
    section('二　无 HYPE 与有 HYPE')
    for phase,name in [('dual','无 HYPE 982 期'),('post','有 HYPE 318 期')]:
        for mode,label in [('raw','设定倍率'),('risk','等风险')]:
            paragraph(name+' · '+label)
            overview(phase,mode,primary)
    grid(['代表','口径','主压终值差','Calmar 差','日历回撤差','主成本落后项','压力成本落后项'],[
        ['MS'+k,tt,pair(r,'relative','rel'),pair(r,'excessCM','d'),pair(r,'deltaDD','rel'),r[0]['failed']or '无',r[1]['failed']or '无']for k in primary[1:]for mode,tt in [('raw','原倍率'),('risk','等风险')] for r in [both(hyp,k,mode=mode)]])
    paragraph('有 HYPE 段只做否决。四格分别要求终值和共同收盘 Calmar 不低，日历回撤不增加。回撤差正值表示加深。未按该段反选倍率。')
    section('三　杠杆路径与审批')
    paragraph('原倍率的双核基础从 1.075 提至 1.50，条件趋势总上限从 1.45 提至 2.25。上限对应具有趋势资格的核心，还要经过实际空间、加仓步速和 85% 风险约束。以下列出可申请与实际批准的最大倍率，均不等于组合总杠杆。')
    grid(['版本','基础','趋势上限','提出峰值','批准加密峰值','批准半导体峰值','高于1.45期数','BTC目标期','BTC持仓期','BTC平均名义'],[
        ['MS'+k,*models[k][:2],pair(r,'peakOffer','cm'),pair(r,'cryptoPeak','cm'),pair(r,'semiPeak','cm'),pair(r,'over145','s'),pair(r,'final','s'),pair(r,'held','s'),pair(r,'mean')]for k in primary+['283A','283E','281Lmax','282Jmax']for r in [both(acts,k,mode='raw',phase='actual')]])
    paragraph('持仓期和平均名义按共同决策时点进入审批前的模拟库存统计。')
    grid(['候选及版本','基础','趋势上限','独立 BTC 强度','主压年化','日历回撤','较低 Calmar','等风险较低值','配平合格档数','HYPE 达标格数'],[
        [ids[k],u,v,t if btc else '轮换',pair(r,'cagr'),pair(r,'dd'),fmt(lower(r),'cm'),fmt(lower(rr),'cm'),sum(int(n['passed'])for n in both(fit,k)),str(h.get(k,'—'))] for k,(u,v,btc,t) in models.items()for r in [both(met,k,phase='actual',mode='raw')]for rr in [both(met,k,phase='actual',mode='risk')]])
    paragraph('邻档和拆分仅用于初筛。等风险后若条件与校准倍率相同则复用同一路径，不能重复计作新证据。独立 BTC 强度是相对原独立申请的乘数。')
    section('四　收益从哪里来')
    import numpy as np
    navrows=table(Q,'nav')
    datekeys=[t['day']for t in navrows if t['key']==F and t['mode']=='raw' and t['cost']=='main']
    ddpart=[]
    for c in costs:
        rr=find(met,key=L,cost=c,mode='raw',phase='actual')
        i=109+datekeys.index(rr['peak']);h0=109+datekeys.index(rr['trough'])
        assert rr['peak']=='2022-11-15' and rr['trough']=='2022-12-28'
        for k in primary:
            with np.load(D/(c+'-'+k+'-raw.npz'))as ledger:
                nav0=ledger['nav'];block=ledger['rows'][i:h0]
                cash0=block[:,:3].sum(0)*75000
                ddpart.append(['MS'+k,'主' if c=='main' else '压',fmt(nav0[h0]/nav0[i]-1,'rel'),*[fmt(v,'u')for v in cash0],*[fmt(v)for v in block[:,4:7].mean(0)]])
    paragraph('事后归因取杠杆版自己的主窗最深回撤，两个成本均从 2022-11-15 到 2022-12-28。以下对其余版本也固定这两个端点。现金损益按期相加，不能直接相加为复合跌幅。')
    grid(['版本','成本','区间回报','加密 U','半导体 U','第三仓 U','平均加密名义','平均半导体名义','平均第三仓名义'],ddpart)
    paragraph('半导体在该段贡献了大部分额外损失，主成本平均名义从 41.2% 升至 58.8%。同一主窗中，MS281L 和 MS282J 最终批准的条件增强都没有超过原 1.45 倍上限。单独提高基础倍率的 MS283A 与 MS281L 的回撤接近。')
    contr=table(C,'contributions')
    for ph,tag in [('actual','主窗'),('dual','无 HYPE'),('post','有 HYPE')]:
        out=[]
        for k,ref in [(B,F),(L,F),(J,F),(J,L),(J,B)]:
            r=both(contr,k,ref=ref,phase=ph)
            out.append(['MS'+k+' 对 '+ref]+[pair(r,t,'u')for t in ('btc','eth','sol','hype','semi','third','net')])
        grid([tag+' · 净现金 U','BTC','ETH','SOL','HYPE','半导体','第三仓','合计'],out)
    grid(['原倍率','相对正式终值','Calmar 差','加密净差 U','半导体净差 U','第三仓净差 U'],[
        ['MS'+k,*[pair(r,q,f)for q,f in [('relative','rel'),('deltaCM','d'),('crypto','u'),('semi','u'),('third','u')]]]for k in [B,L,J,'283A','283E']for r in [both(table(Q,'pairs'),k,phase='actual',mode='raw',ref=F)]])
    join=[r for r in table(Q,'interaction')if r['phase']=='actual' and r['mode']=='raw']
    paragraph('用联合版相对杠杆版的终值比，除以独立 BTC 版相对正式版的终值比，再减一，主窗交互效应为 '+pair(join,'ratio','rel')+'。Calmar 的对应差中差为 '+pair(join,'contrast','d')+'。现金归因按实际模拟成交、费用及资金费重算，交易差异和资金反馈一并保留。')
    section('五　极端风险与执行')
    paragraph('原倍率及配平各重走常规、延迟一期、加密半量、第三仓半量、旧仓积压、去布油、第三仓仅卖慢和仅买慢八个环境。正式版复用冻结同口径压力，延迟来自 06b 修订交接。加密每条验收路径 2,723,100 分钟。核对提交、权益、未平和在途、新仓先买与同分钟买先卖后。半导体与第三仓按日结算及承诺义务计压，未同步重放所有资产的每个盘中跳空。')
    paragraph('压力是模型资金需求占比。1.3 倍综合和 1.5 倍固定本金分别列示。达到 100% 记预警，任一超过 200% 即否决。预警日按同日去重。模型占用超过 100% 表示冲击下存在缺口，不能把通过 200% 上限解释为没有强平风险。')
    for mode,txt in [('raw','原倍率'),('risk','等风险')]:
        grid([txt,'综合峰值','综合预警日','固定峰值','固定预警日','超200%日','最坏场景主／压','日期主／压'],[
            ['MS'+k,pair(r,'peak'),pair(r,'days','s'),pair(r,'heavy'),pair(r,'fixedDays','s'),pair(r,'over','s'),pair(r,'scene','s'),pair(r,'day','s')]for k in primary for r in [both(ext,k,mode=mode)]])
    stress=table(V,'stress')
    for k in primary[1:]:
        grid(['MS'+k+' 对正式','终值差','Calmar 差','日历回撤','先买压力','在途压力','同分钟压力'],[
            [label,pair(r,'relative','rel'),pair(r,'deltaCM','d'),pair(r,'dd'),pair(r,'buyFirst'),pair(r,'pending'),pair(r,'tie')]for sc,label in [('normal','常规'),('single','延迟一期'),('half','加密半量'),('half3','第三仓半量'),('stuck','积压'),('omit','去布油'),('slow','第三仓仅卖慢'),('entry','第三仓仅买慢')] for r in [both(stress,k,mode='raw',scene=sc,phase='actual')]])
    section('六　历史稳健性与反证')
    grid(['版本','口径','126期首对齐胜率','252期首对齐胜率','最大正段','前三正段','有效正段数','撤最佳','撤前三'],[
        ['MS'+k,label,pair(r,'win126start'),pair(r,'win252start'),pair(r,'top1'),pair(r,'top3'),pair(r,'effective','cm'),pair(r,'remove1','rel'),pair(r,'remove3','rel')]for k in primary[1:]for mode,label in [('raw','原倍率'),('risk','等风险')]for r in [both(rob,k,mode=mode)]])
    paragraph('上表按预先划分的 13 个事件组统计对正式的对数相对收益。撤回列以正式同期收益替换，不推断后续库存。另做了 BTC 交易规则的整账本切回，下表在有足够正贡献段时，将该段独立 BTC 切回原轮换，保留相同杠杆，重走资金、库存和成交反馈。其他机制未做整账本事件切回。')
    grid(['切回 BTC','同杠杆对照','成本','撤回段数','剩余终值差','Calmar 差'],[
        [r['key'],r['ref'],r['cost'],r['n'],fmt(r['relative'],'rel'),fmt(r['cmDelta'],'d')]for r in table(C,'withdraw')])
    grid(['检验窗','搜索记录','不同路径','八块 PBO'],[[r['phase'],r['records'],r['unique'],fmt(r['pbo'])]for r in table(Q,'pbo')])
    paragraph('历史 1,653 条记录加本次 17 组原倍率和 17 组等风险，按各区间双成本日收益去重。DSR 再计六条历史中断。PBO 针对整个研究族，不能当作单个候选失效概率。按 21 期同步抽块 5,000 次给出主窗 Calmar 差的分布。时序检查固定开发前 813 期，后 487 期在 126 期分块中观察。扩展和滚动选模使用 21 期间隔，分别评价各折，未把不同候选的库存拼接成可交易组合。')
    grid(['版本','DSR 自相关修正','抽块 Calmar 胜率','差值 2.5% 分位','差值 97.5% 分位','邻档通过率'],[
        ['MS'+k,pair(dsr,'adjusted'),pair(z,'p'),pair(z,'low','d'),pair(z,'high','d'),pair(nbr,'rate')]for k in primary[1:]for dsr in [both(table(Q,'dsr'),k,phase='actual',mode='raw')]for z in [both(table(Q,'bootstrap'),k,phase='actual')]for nbr in [both(table(V,'neighbors'),k,mode='raw')]])
    for ph,title0 in [('late','后 487 期'),('native94','原生合约重叠 94 期'),('full','含共同代理 1,409 期')]:
        paragraph(title0+' · 原倍率')
        overview(ph,'raw',primary)
    section('七　结论与证据')
    grid(['版本','四格达标','通过','未通过','缺证','研究判断'],[[r['key'],str(h[r['key']])+'/4',r['passed'],r['failed'],r['missing'],r['verdict']]for r in verdict])
    paragraph('压力及样本检验均不降低 HYPE 门槛。倍率相邻档与消融保留为诊断，未做完整执行验收。正式策略、检阅、接管账本和订单均保持原样。初次接口的总上限与增幅换算、旧精简核漏掉步进后裁剪、浮点末位复现问题均保留失败凭证。最终版保持原始逐值断言，额外验证同输入执行账本，全部冻结路径可独立复查。')
    paragraph('完整数据在 02b-statistics、04-review、05-leg。首次 109 期代理与执行期分列，验证结论来自已见历史。未对真实盘口队列和实际账户容量作承诺。')
    nav={k:[] for k in primary}
    for r in table(Q,'nav'):
        if r['cost']=='main' and r['mode']=='raw':nav[r['key']].append([r['day'],float(r['value'])])
    assert all(len(t)==1301 for t in nav.values())
    chart=htmlview(title,body,nav)
    atomic_write(home/'report.md','\n'.join(rows).encode('utf8'))
    atomic_write(cat/'MS283.html',chart.encode('utf8'))
    state=dict(baseline=ids[F],models={k:ids[k]for k in models},selected=primary,hype=h,seals=seals,
        frozen_end='2026-12-10',goal='按正式双成本波动配平并提高共同收盘Calmar，HYPE段四格不落后',
        conclusion='保留正式 MS275E，三个代表均违反 HYPE 底线。',orders=False,promoted=False,
        next='若另立假设，优先验证基础放大在风险高峰的收缩，独立BTC需先证明对留现和原生轮换的净增量。')
    atomic_write(home/'state.json',json.dumps(state,ensure_ascii=False,indent=2).encode())
    binding=dict(seals=seals,report=sha(home/'report.md'),state=sha(home/'state.json'),html=sha(cat/'MS283.html'),code=sha(Path(__file__)))
    write_frozen(cat/'MS283.binding.json',binding)
    print('bound',binding['report'],flush=True)

def htmlview(title,body,nav):
    import math
    # Only daily research series, no network dependencies.
    data=json.dumps({k:[[d,round(v,10)]for d,v in series] for k,series in nav.items()},separators=(',',':'))
    return '''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'''+title+'''</title>
<style>
*{box-sizing:border-box}body{font:15px/1.75 system-ui,"Microsoft YaHei",sans-serif;margin:0;color:#193445;background:#f4f6f7}main{max-width:1250px;margin:auto;padding:32px 3vw 65px}header{border-top:5px solid #117468;padding-top:22px}small{color:#51747d;letter-spacing:.08em}h1{font-size:clamp(23px,3.2vw,40px);line-height:1.3;margin:8px 0 24px}h2{font-size:23px;margin:37px 0 16px;padding-top:14px;border-top:1px solid #aec7ca}p{max-width:1040px}article>:first-child{font-weight:600;color:#0b645c}section,.scroll{border:1px solid #cbdadd;background:white;border-radius:10px;margin:15px 0;overflow:auto}section{padding:16px}table{font-size:13px;font-variant-numeric:tabular-nums;border-collapse:collapse;white-space:nowrap;width:100%;text-align:right}th{background:#213b50;color:white;font-weight:500}td,th{padding:10px 12px;border-bottom:1px solid #e4ebed}td:first-child,th:first-child{text-align:left;position:sticky;left:0}td:first-child{font-weight:600;background:#f1f7f7}tr:hover td{background:#e7f4f1}select{padding:7px;font:inherit;border:1px solid #bacdd2;border-radius:5px;background:white;color:inherit}label{margin:4px 10px;display:inline-block}canvas{width:100%;height:315px;display:block;touch-action:pan-y}#tip{font-variant-numeric:tabular-nums;min-height:30px;color:#234257}footer{margin-top:30px;color:#52717e}
</style><main><header><small>三仓研究　／　2027.01.02　／　固定执行 75,000 U</small><h1>'''+title+'''</h1></header>
<section><select aria-label="区间" id="phase"><option value="all">主窗 1,300 期</option><option value="pre">无 HYPE 982 期</option><option value="post">有 HYPE 318 期</option></select>
<select aria-label="指标" id="value"><option value="dd">共同收盘回撤</option><option value="nav">净值倍数 · 对数轴</option></select>
<span id="legend"></span><canvas id="plot"></canvas><div id="tip"></div><small>主成本 · 设定倍率 · 移动指针查看当日数据。分段从期初重置高水位。回撤表另含周末。</small></section>
<article>'''+''.join(body)+'''</article><footer>仅供研究　/　已见历史　/　无委托权限</footer></main>
<script>
const data='''+data+''',names={'275E':'正式','280B':'独立 BTC','281L':'杠杆','282J':'联合'},colors=['#102e4d','#008772','#cc671e','#8851af'],keys=Object.keys(names),by=id=>document.getElementById(id),p=by('plot'),ctx=p.getContext('2d');
keys.forEach((k,i)=>{let el=document.createElement('label');el.style.color=colors[i];el.innerHTML='<input type="checkbox" checked id="opt'+i+'"> '+k+' '+names[k];by('legend').appendChild(el)});
function render(pos){
const w=p.clientWidth,h=p.clientHeight,r=window.devicePixelRatio||1;p.width=w*r;p.height=h*r;ctx.scale(r,r);
const phase=by('phase').value,dd=by('value').value=='dd',l=phase=='post'?982:0,u=phase=='pre'?982:1300;
let paths=keys.map(k=>{let x=data[k].slice(l,u+1),top=x[0][1];return x.map(a=>{top=Math.max(a[1],top);return dd?(a[1]/top-1)*100:Math.log10(a[1]/x[0][1])})});
let all=paths.flat(),hi=dd?0:Math.ceil(Math.max(...all)),lo=dd?Math.floor(Math.min(...all)/5)*5:Math.floor(Math.min(...all)),X=i=>54+(w-69)*i/(u-l),Y=v=>10+(h-48)*(hi-v)/(hi-lo),i=pos==null?u-l:Math.min(u-l,Math.max(0,Math.round((pos-54)/(w-69)*(u-l))));
ctx.font='12px system-ui';ctx.fillStyle='#46627a';ctx.textAlign='right';ctx.lineWidth=1;
for(let z=hi;z>=lo;z-=dd?5:1){ctx.strokeStyle='#dde7ec';ctx.beginPath();ctx.moveTo(54,Y(z));ctx.lineTo(w-15,Y(z));ctx.stroke();ctx.fillText(dd?z+'%':10**z+'×',50,Y(z)+4)}
let a=w<580?2:5;for(let t=0;t<=a;t++){let j=Math.round((u-l)*t/a);ctx.textAlign=t===a?'right':(t===0?'left':'center');ctx.fillText(data[keys[0]][l+j][0].slice(0,7),X(j),h-10)}
let tip=[data[keys[0]][l+i][0]];paths.forEach((arr,n)=>{if(!by('opt'+n).checked)return;ctx.strokeStyle=colors[n];ctx.lineWidth=n===0?2:1.4;ctx.beginPath();arr.forEach((v,j)=>j===0?ctx.moveTo(X(j),Y(v)):ctx.lineTo(X(j),Y(v)));ctx.stroke();tip.push('<span style="color:'+colors[n]+'">'+keys[n]+' '+(dd?arr[i].toFixed(2)+'%':(10**arr[i]).toFixed(2)+'×')+'</span>')});
ctx.strokeStyle='#678299';ctx.lineWidth=.7;ctx.beginPath();ctx.moveTo(X(i),10);ctx.lineTo(X(i),h-38);ctx.stroke();by('tip').innerHTML=tip.join('　');
}
p.addEventListener('pointermove',e=>render(e.offsetX));document.querySelectorAll('select,input').forEach(el=>el.onchange=()=>render());window.addEventListener('resize',()=>render());render();
</script></html>'''
if __name__=='__main__':run()
