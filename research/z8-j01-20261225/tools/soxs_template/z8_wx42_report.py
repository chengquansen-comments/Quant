"""WX42–44. Evidence-bound Chinese report and interactive diagnostic."""
from .z8_wx42_bounded import *
from .z8_wx38_report import render,sel
from tools.data_center.storage import atomic_write,canonical
packs=[P42,Q43,S44,F44,C44,K44]
labels={'J':'正式 J01','base':'价格与敞口','imbalance':'WX42 失衡','transmit':'WX43 传导','potential':'WX44 势能','joint':'联合','flat-joint':'联合等敞口','both-veto':'绝对幅度确认','crypto-rank':'只调加密','v7-rank':'只调 V7','kernel-base':'相似窗口基准','kernel-joint':'相似窗口联合','flat-kernel':'相似窗口等敞口','risk':'仅风险','fast':'联合 5 期','slow':'联合 63 期','small':'上限 10%','large':'上限 30%','base-veto':'简单模型确认','v7-veto':'仅 V7 确认','crypto-veto':'仅加密确认','flat-veto':'确认等敞口'}
for k in models:labels.setdefault('flat-'+k,labels[k]+'等敞口')
note="""# WX42 至 WX44　预警能否指导减仓

维持正式 J01。五行可用于解释亏损来源和指出需要核验的风险。本轮不把五行失衡、周期传导和势能直接转换成两核心的统一折扣。没有新候选通过验收。

## 两套时间口径

完整账本从 2021-10-06 至 2026-12-10，共 1,300 期。前 504 期全部沿用 J01。以下主表只看 2023-10-09 起真正允许干预的 796 期，以 2025-09-05 收盘分成无 HYPE 478 期和有 HYPE 318 期。时段收益用各段首尾净值计算，日历回撤从该段起点重新计高水位，底层持仓和资金连续。事件预警保留原高水位，按共同收盘判断，和日历回撤次数口径不同。两段市场环境也有变化，不能推断 HYPE 的因果效应。

TABLE

上表均为主成本。分段列和终值列均是相对同窗 J01 的末值比减一。原始收益指数用固定 75,000 U 执行规模逐期复合，不能据此推算大规模可实现收益。完整 1,300 期主成本 J01 年化 317.57%，联合版 281.86%，日历最大回撤均为 22.31%，15% 回撤由 11 次变 7 次。整段最大回撤出现在干预前。

## WX42　预警覆盖的局限

在原模拟 J01 上，以现有敞口、距高回撤、5／21／63 期组合与两核心动量及波动为简单基准。追加流动性回收、未平、净新增、已获利润、利润留存、净减仓计划和它们的组合，检验火旺后留存不足、退出不畅和防守滞后。所有原始职责均来自当时已完成的同一影子账本。

诊断定义为未来 21 期最大下行的预测值达到该模型训练样本的上四分位。在一轮回撤中，首次跌到 10% 前第 2 至第 5 个共同收盘出现过预警记一轮。主成本简单模型前后分别覆盖 3/5 和 9/11，联合模型覆盖 4/5 和 7/11，其中在本轮峰值当时或更早就警示的共 10 轮。面对 15% 回撤，联合版仅覆盖 1/3 和 3/4。按同一观察窗，联合版对任意普通日期也有 50.63% 和 59.87% 的覆盖率。覆盖不代表有足够可减仓位或一定成交。

所有具备完整未来 21 期的起点中，联合模型警示时，后面触及相对起点下跌 10% 的占 12.71%，未警示时占 5.07%。同期触及上涨 10% 的却分别为 76.24% 和 48.31%。上下触及可以同时发生。警示期的双向波动和机会都大，不能仅看一个方向。该统计有重叠，独立性检验另用非重叠窗口。

## WX43　短期是否传导至中长期

对双核心 5、21、63 期上下行波动不对称、净推进效率、快慢力量差、同步和跨仓共振做增量检验。每 126 期向前扩窗，训练自索引 64 起，最后一项标签结束日严格早于切点。对未来最大下行、最大上行和期末净对数收益分别建模。双成本在同一时点先平均误差差额，按段首取互不重叠窗口，段末另验。

5、21、63 期分别只有 158、37、12 个主窗口。联合模型预测最大下行的误差小于简单基准的次数为 66、12、3。另把前 5 期或 21 期影响剔除，单独预测第 6 至 21 期和第 22 至 63 期。传导模型的下行均方误差相对简单基准，主成本前后两段在第 6 至 21 期分别增加 72.62% 和 11.92%，第 22 至 63 期仅下降 0.34% 和 1.19%。36 项常规检验和 6 项后段检验各自做 Holm 多重校正，无通过项。时序相关仍可能存在。

## WX44　把预测变成行动

势能使用三仓已释放流量、利润留存、已有名义、第三仓占用和短期新增。核心名义低于一倍的部分只作代理，不能视作真实闲置资金。原始预测以训练标准化和固定岭惩罚 0.2 计算。下行和上行各在训练分布中取分位，取双成本平均差的正部乘 20%，作为加密和 V7 目标折扣。首步及每次最多 2.5 个百分点，同向首步后观察一期，再确认才继续。风险回落逐步恢复至当时许可。日线时钟沿用已完成 UTC20 与纽约共同收盘，北京时间 08 时起按原加密规则模拟，分钟行情只估计成交。主压单边成本 10／30 基点，含资金费。V7 为日收益与目标代理，第三仓按开盘代理。

联合版使主成本 15% 日历回撤从 8 次减至 4 次，但等平均名义的恒定折扣也只有 4 次，最大回撤还更低。两者平均总名义分别为 74.65% 与 74.67%。相对固定折扣，联合版主压终值分别少 13.37% 和 14.27%。无 HYPE 段少 18.39%／19.54%，有 HYPE 段多 6.16%／6.56%。只对 796 期匹配，不能视作每段也已配平。所有五个主模型分别匹配的误差均在 0.1 个百分点以内。常数系数为事后归因，重新成交时从首个可干预日一次设置。

主成本联合版相对等敞口对照，在 J01 下跌日仅多 0.67 个净对数百分点，上涨日少 15.02 个。按仓归因，加密 −11.38、V7 −2.70、第三仓 −0.27 个净对数百分点，按各期三仓实际贡献比例分摊复利。相对正式 J01，联合版下跌日多 48.87，上涨日少 95.16，其中从前高以下起步的上涨日损失 61.42 个净对数百分点。最严重的问题是错失恢复。

2025-10-09 收盘后联合版折扣为零。下一共同收盘 J01 跌 16.71%，V7 贡献约 −16.02 个百分点，加密约 −0.70 个百分点。风险分位 65.50%，上涨机会分位 81.93%，联合版承受同样损失。压力成本、延迟一日、半量成交、旧仓阻塞下联合版也均落后同情形 J01。新先成峰值只是压力代理，不能换算成强平概率。

## 两轮追加反证

第一轮要求原始预计下行大于上行且净预测为负才允许减仓。双核心终值仍落后 33.59%／34.26%。只减加密或只减 V7 也没有保住收益。上述方案在看过首轮结果后冻结，仅作反证。

第二轮针对线性外推缺陷。796 个主成本决策中，联合版有 141 次最大上涨预测为负，65 次最大下跌幅度预测为负，原始幅度没有物理意义。保留失败数据，再以训练样本的高斯相似度加权，直接对实际路径幅度做凸组合，三项预测满足边界。使用同一执行规则，主成本两段下行误差相对原联合模型降低 69.39% 和 34.21%，但相对同类简单模型前段改善 6.09%，后段恶化 0.67%。组合终值落后 J01 18.50%／20.03%，也低于相应固定折扣。修正预测边界后，指导能力仍未得到验证。

## 稳健性与后续

合计 18 个干预及 J01，按双成本较低 Calmar 做族内审计。八块 PBO 14.29%，六块升至 55%，切分敏感。主联合版 126 期首端胜率双成本均为 2/6，末端均为 1/6。252 期只有 3 窗且均未胜出。21 期分组前三正贡献占 66.03%／67.12%，撤去前三后仍落后。DSR 衡量自身收益的显著性，不能证明相对 J01 有增量。此族统计不含更早历史研究，所有滚动、追加验证都属于已见历史。独立前瞻为零。

研究判断仅否决本轮共同折扣机制。下一轮应把回撤拆为暴露于单日跳跌的既有仓位、下跌后可撤的新增预算、恢复阶段受阻的机会三个部分。优先检验无需预测涨跌的单日风险上限能否保护 V7 和加密，同时允许趋势和正常恢复。先算可避免损失与所需代价，再决定是否值得提出新规则。"""
HTML="""<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>WX42–44 · 五行与回撤</title><style>body{background:#eeefea;color:#192d39;font:16px/1.8 system-ui;max-width:1060px;margin:20px auto;padding:0 12px}article,header{background:white;padding:3%;border-radius:14px;margin:14px 0}header{background:#123545;color:white}h1{font-size:clamp(22px,4vw,36px);margin:8px 0}h3{color:#126762}select{border:1px solid #b0c4bd;border-radius:6px;padding:9px;margin:3px;font-size:15px}section{overflow:auto}table{border-collapse:collapse;width:100%;white-space:nowrap;font-size:14px;text-align:right}td{padding:6px;border-bottom:1px solid #dce3dd}td:first-child{text-align:left}tr:first-child{background:#e6f2ef;font-weight:650}small{color:#50706b}svg{width:100%;display:block}strong{color:#087d76}em{color:#b34d26;font-style:normal}summary{cursor:pointer}</style><header>QUANT　/　WX42 — WX44　　历史回放　　只读<h1>预警之后，减仓值得吗？</h1>同一套 J01 账本，比较风险、恢复代价与等敞口对照。正式策略维持原样。</header><article><select id=c><option value=main>主成本</option><option value=stress>压力成本</option></select><select id=p><option value=all>滚动检验 · 796 期</option><option value=pre>无 HYPE · 478 期</option><option value=post>有 HYPE · 318 期</option><option value=history>完整历史 · 1300 期</option></select><select id=k><option value=joint>联合</option><option value=imbalance>失衡</option><option value=transmit>传导</option><option value=potential>势能</option><option value=base>价格与敞口</option><option value=both-veto>绝对幅度确认</option><option value=kernel-joint>相似窗口联合</option></select>
<h3>相对 J01 的累计终值差</h3><strong>动态干预</strong>　<em>固定折扣</em>　<small>各段从零开始。固定折扣按 796 期平均名义匹配。</small><div id=lines></div><section id=main></section><small>回撤按日历净值，尾损按共同收盘最差 5% 的平均损失。全历史前 504 期未干预。</small>
<h3>风险提醒后 21 期，哪个方向先被忽略？</h3><section id=events></section><small>联合岭模型，分别统计上、下触及 10% 的比例。两者可以同时发生。完整历史只统计开始预测后的日期。</small>
<h3>J01 滚动期最差十个共同收益期</h3><section id=worst></section><small>按成本重排，分段时只显示该段入选日期。仓别是对 J01 单期简单收益的贡献，折扣为当期联合版两核心目标折扣。</small>
<details><summary>展开所有方案与对照</summary><section id=more></section></details></article><article>REPORT</article><script>
const d=DATA,$=id=>document.getElementById(id),pct=n=>(n*100).toFixed(2)+'%',tbl=(id,r)=>$(id).innerHTML='<table>'+r.map(v=>'<tr>'+v.map(a=>'<td>'+a+'</td>').join('')+'</tr>').join('')+'</table>';
function redraw(){let c=$('c').value,p=$('p').value,k=$('k').value,f=d.flat[k],[l,h]=d.span[p],m=d.table.filter(q=>q.cost===c&&q.phase===p),v=[k,f].map(t=>{let a=d.path[c+t];return a.slice(l,h+1).map(z=>z/a[l]-1)}),lo=Math.min(-.001,...v.flat()),hi=Math.max(.001,...v.flat()),y=a=>24+150*(hi-a)/(hi-lo);
$('lines').innerHTML='<svg viewBox="0 0 900 210"><path stroke="#aaa" d="M85 '+y(0)+'H890"/>'+v.map((q,i)=>'<polyline fill="none" stroke-width="1.9" stroke="'+['#087d76','#b34d26'][i]+'" points="'+q.map((a,j)=>[85+800*j/(h-l),y(a)].join(',')).join(' ')+'"/>').join('')+'<text x="0" y="24">'+pct(hi)+'</text><text x="0" y="174">'+pct(lo)+'</text><text x="85" y="204">'+d.ds[l]+'</text><text x="790" y="204">'+d.ds[h]+'</text></svg>';
let cols=['策略','年化','终值差','最大回撤','15% 次数','尾损','上涨捕获','平均名义','Calmar'],line=x=>[d.names[x.key],pct(x.cagr),pct(x.relative),pct(x.dd),x.n15,pct(x.es),pct(x.capture),pct(x.gross),(+x.calmar).toFixed(2)];
tbl('main',[cols,...['J',k,f].map(a=>line(m.find(x=>x.key===a)))]);tbl('more',[cols,...m.map(line)]);
tbl('events',[['联合预警','起点数','下触 10%','上触 10%','平均期末对数收益'],...d.alert.filter(q=>q.cost===c&&q.phase===(p=='history'?'all':p)).map(q=>[+q.fired?'有':'无',q.n,pct(q.loss10),pct(q.gain10),pct(q.net)])]);
tbl('worst',[['收盘','J01','加密贡献','V7 贡献','第三仓贡献','联合折扣','联合收益','相似窗口联合'],...d.tail.filter(q=>q.cost===c&&q.end>d.ds[l]&&q.end<=d.ds[h]).map(q=>[q.end,...['baseline','crypto','v7','third','cut','joint','kernel-joint'].map(t=>pct(q[t]))])])}
for(let id of ['p','k','c'])$(id).onchange=redraw;redraw()</script></html>"""
def run():
    seals={a.name:verified(a)for a in packs}
    R44.mkdir(exist_ok=True);p=read_json(S44/'protocol.json')
    p.update(strategy_id='Z8.WX42-44-review',data_visibility=dict(parents=seals.copy(),script=digest(Path(__file__))))
    p['variants']={k:v for a in packs for k,v in read_json(a/'protocol.json')['variants'].items()}
    freeze(R44,p)
    tab=[r for a in [S44,C44,K44]for r in data(a,'metrics')if r['case']=='normal']
    ds=np.load(P42/'paths.npz')['ds'].tolist()
    flat={k:'flat-'+k for k in models}|{'kernel-joint':'flat-kernel','both-veto':'flat-veto'}
    lines={};keys=list(flat)+list(flat.values())
    span={ph:[l,h]for ph,l,h in periods0+[('history',0,1300)]}
    for c in cost:
        ref=load44(c,'J')['nav']
        for k in keys:
            folder0=C44 if 'veto'in k else K44 if 'kernel'in k else S44
            path=np.load(folder0/f'{c}-normal-{k}.npz')['nav']/ref
            for ph,(l,h)in span.items():
                x=sel(tab,cost=c,key=k,phase=ph)[0]
                assert abs(path[h]/path[l]-1-float(x['relative']))<1.e-9
            lines[c+k]=path.round(10).tolist()
    table='|版本|年化|日历最大回撤|15% 次数|终值差|无 HYPE|有 HYPE|\n|---|---:|---:|---:|---:|---:|---:|\n'
    for k in ['J']+models+['flat-joint','crypto-rank','v7-rank','both-veto','kernel-base','kernel-joint','flat-kernel']:
        a,b,e=[sel(tab,cost='main',key=k,phase=ph)[0]for ph in ['all','pre','post']]
        table+='|'+'|'.join([labels[k],format(float(a['cagr']),'.2%'),format(float(a['dd']),'.2%'),a['n15']]+[format(float(x['relative']),'.2%')for x in [a,b,e]])+'|\n'
    text=note.replace('TABLE',table.rstrip())
    rowsave(R44,'comparison.csv',[{t:r[t]for t in ['cost','phase','key','cagr','multiple','relative','dd','n5','n10','n15','n20','time15','duration','ulcer','calmar','sharpe','sortino','es','worst','capture','gross','turn','fees','fund','newFirst']}for r in tab])
    finish(R44,dict(forward=0,orders=False,qualified=[]));seals[R44.name]=verified(R44)
    md=text+'\n\n## 冻结版本\n\n'+j1+' 为正式对照。\n\n'
    for a in packs:
        p=read_json(a/'protocol.json');md+=p['strategy_id']+'@'+p['strategy_version']+'　'+'、'.join(p['variants'])+'\n\n'
    state=dict(baseline=j1,goal='检验五行失衡、周期传导和势能的独立预测与可实现价值',completed=list(seals),evidence=seals,forward=0,orders_enabled=False,qualified=[],
      verified='预警后上触与下触都更多。共同折扣损失集中于恢复期，等名义对照更强。',negative='分位、绝对确认、拆仓、相似历史均不能保住收益。',limits='已见历史，极端事件与252期窗口不足，线性原始预测越界，交易代理。',next='三仓风险来源分解，单日冲击敞口和恢复期机会分列，先查可避免损失上界。')
    atomic_write(R44/'state.json',canonical(state));atomic_write(R44/'report.md',md.encode())
    payload=dict(span=span,flat=flat,table=tab,names=labels,path=lines,ds=ds,tail=data(K44,'tails'),alert=sel(data(F44,'signals'),key='joint',mode='all'))
    html=HTML.replace('REPORT',render(text)).replace('DATA',json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    root=cat(R44);atomic_write(root/'WX42-44.html',html.encode());atomic_write(root/'WX42-44.binding.json',canonical(dict(seals=seals,code=digest(Path(__file__)),html=digest(root/'WX42-44.html'),report=digest(R44/'report.md'),state=digest(R44/'state.json'))))
    print(root,len(html))
if __name__=='__main__':run()
