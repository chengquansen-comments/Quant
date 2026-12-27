"""JY17–22. Historical validation, bound to the successful revisions only."""
from .z8_jy_transfer_check import *
from .z8_wx38_report import render,sel
from tools.data_center.storage import atomic_write,canonical
import json
runs=[P17,B17,A17,D20,B21,D22]
name=dict(native='原生原口径',proxy='重启后保留两仓代理',v7='仅替换 V7 成交',third='仅替换第三仓成交',empty='全现金开账',single='单次平移一期',delay='原复合延迟',coinLag='只延后加密目标',v7Lag='只延后 V7 目标',thirdLag='只延后第三仓委托',half='卖出半量',thin='容量减半',cross5='多穿价 5 基点',stuck='换仓阻塞',venueHalf='第三仓参与率减半',venueFree='放宽第三仓可用量',no3Fund='移除第三仓资金费',trulyNoBNO='剔除 BNO 重排',trulyNoLLY='剔除 LLY 重排',withoutBNO='BNO 期停第三仓额外干预',withoutLLY='LLY 期停第三仓额外干预',noCatch='关闭恢复报价',noCoord='只关闭额外 V7 归还',noRefund='关闭被动预留归还',noThird='恢复第三仓原195',noV7='恢复原 V7',lagV='V7 市场状态滞后')
note="""# JY16、JY16D　长窗领先与原生短窗落后的原因

维持正式 J01。常态保留 JY16 为优先观察，JY16D 的延迟优势只在部分历史成立。短窗落后主要出现在资金归还后加密与 V7 的投资结果。两个版本在同窗代理账本也已落后，改单更激进或提高成交率不足以解决这个问题。

## 一　先统一收益区间

全期 2021-10-06 至 2026-12-10 共 1,300 个共同收益期。无 HYPE 982 期，2025-09-05 收盘后含 HYPE 318 期。原生窗口为 2026-07-29 至 2026-12-10 的最后 94 期。固定 75,000 U 执行规模，逐期净收益复合，名义不随指数放大。主／压单边成本为 10／30 基点，含模拟手续费、资金费与成交约束。下文相对终值为同窗候选末值倍数除以同情景 J01 倍数再减一。累计值不能当成年化或跨期简单相加。

BRIDGE

长窗与原生窗口在相同 94 期逐段核对四币分钟行情和资金费，94 期均一致。长窗连续账本使用 V7 日净收益与第三仓次开代理。另从窗口首日按原引擎重启，先保留两仓代理，再分别切换 V7 七腿账本中的相应合约和第三仓六标的成交代理。两种切换顺序取平均，用可加的对数差分解。

主成本 JY16 的重启口径影响约 +0.534 个对数百分点，切换 V7 和第三仓执行后分别 −0.250、−0.247。JY16D 对应 +0.490、−0.170、+0.024。开账、首日价格锚、重启年龄、未完成委托和历史库存等差异一并归入重启口径，不能仅解释成空仓效应。独立开账仍用可见的原 195 历史排名。

更正上一轮的开账说明。原生原版第三仓空仓，核心按首日目标向零取整预置仓位，未逐笔支付这笔开账的交易费。主成本 J01 约有 SOL 11,248 U、HYPE 3,082 U 和 SOXS 反向名义约 143 U。另做全部从现金开账的对照，正常下单与留余量。相对结论几乎不变。

## 二　真实订单和合约模拟必须分开

没有能把实际账户成交归属给这两个研究候选的记录。这里只用已经归档的真实合约行情模拟下单。既有 Z3.93 对旧策略真实加密委托的首小时校准显示模型存在漏判，不足以证明候选可成交。私有订单及账户对账数据不随研究发布。长窗和原生短窗都没有实盘盈亏承诺。日级收盘决定目标和交易时点，小时不新增交易点，分钟仅用于回放。

FILLS

上表的加密与 V7 按决策锚定价请求名义加权，分子为下一共同收盘前实际模拟成交量按同一锚价估值。第三仓按次开基准价计量，先卖后买，使用原有分段量、步长、资金和滑点。加密全窗口到期成交率另列，迟到的成交不会提前入账。未成交余量和资金占用逐日保存。

主成本原生窗口，J01 累计 +49.46%，JY16 +48.16%，JY16D +47.63%，各自最大回撤约 14.37%。JY16 相对 J01 固定规模少 619.58 U，加密少 402.54 U，V7 少 202.81 U，第三仓少 14.23 U。JY16D 分别为 −883.60、−517.18、−365.52、−0.90 U。加密差额以 SOL 和 ETH 为主。WXC15 两版都只在 12 月 8 日的 HYPE 首挂发生一次有效改价。原报价与候选报价下均有成交，撤掉该次改价约能挽回 27 U。其余大部分加密损益差来自组合库存及可用资本路径。

将每阶段首分钟纳入、允许触价、提高参与上限、首次触价且有对手量就全成，分别重放。即使把首分钟和乐观排队合并，主成本两版仍落后约 0.865% 和 1.225%。V7 的模拟成交率提高不等于组合净值改善。

## 三　延迟时哪一仓放大了损失

DELAY

单次平移沿用 JX95 的单移诊断。旧版复合延迟另列，包含报价分类和波动重复平移。单移对照不是经纪商实际延时分布。短窗拆开延后加密目标、V7 目标、第三仓委托，保留其他时钟；分项有交互，不可相加。长窗 V7 单项改用原 SV12 延迟干预路径并按同日结算，不能与原生的全目标平移直接等同。

单移下主成本原生最大回撤，J01 为 15.06%，JY16 和 JY16D 分别为 18.08% 和 18.42%。JY16D 的全期延迟优势没有在最后 94 期重现。只保留首挂上限、取消提前回流的 JY16D 在正常原生期相对 J01 为 −0.85%；只保留提前回流，取消上限为 −1.27%。上限本身约贡献 +0.04%，提前回流约拖累 0.38%，这个差异只适用于本窗口。

## 四　布油依赖要问三个问题

OIL

按原 J01 当日赢家标记的非布油区间，沿用原来的实际模拟库存，累计相对对数差再复合。关闭布油干预只在 BNO 当选时恢复第三仓原 195 规则，保留其他模块。真正换池则在所有版本同时禁止 BNO 参与每次排名，保留其他标的当日资格、现金选项和原资金逻辑。从开账重跑后各自和同样换池的 J01 比较。

原生窗口只有 BNO 和 LLY 两种赢家。主成本 BNO 当选的 45 期两版分别领先 0.40%、0.32%，余下 49 期分别落后 1.26%、1.54%。LLY 当选日对应的负差主要由核心损益驱动。整池删除 LLY 后，原生两版反而落后约 3.05%、3.07%。没有证据按标的名称制定例外。

## 五　水是否流向有实际机会的核心

WATER

以上以各候选自身关闭额外被动预留归还的版本为对照。保留 JX57 原主动回收、原目标和安全限制。正值表示放回双核心后复合收益更高。原生窗口仅关闭 V7 新增缺口对应的协调开关，影响接近零。关闭全部额外被动归还后，主成本两版相对 J01 的差距缩至约 −0.055%、−0.038%。

同一原生窗口，恢复被动回流让 JY16 每期平均少预留 2,472 U，却少赚 566 U，其中加密 −372 U、V7 −195 U。JY16D 每期平均少预留 3,289 U，少赚 844 U。相对 J01 的净现金落后中，分别约 91% 和 95% 可由这一步的反事实差额解释。这是条件归因，不可与开账和成交的另一种分解叠加。

以双核共同 21／63 均线的修复、扩张、转弱、收缩划分。主成本只在收缩期停用被动归还，JY16 的相对原生差距从 −0.87% 缩至 −0.35%；JY16D 从 −1.23% 缩至 −0.70%。但连续账本同一 94 期按 42／126 划分，收缩期回流贡献转为正，且仅 9 期。按 63 期势能分组，加密正而行业不正的状态在有 HYPE 段共 51 期，全部集中在最后 94 期。这是事后定位，没有跨期独立证据。不能据此写入禁用规则。

## 六　抗过拟合复核

两成本均值按时间配对，按入篮前后独立从首端切 94 期，正常两版都赢 11/13；单移 JY16 赢 7/13，JY16D 赢 9/13。全期重叠 94 期共有 1,207 个起点，最后一期连续结果在主成本历史的约第 3.65、2.24 百分位。重叠窗口不视为独立投票。12 个配对符号检验经 Holm 校正均未达到 5% 显著水平。

主压力两成本的相对对数增量先按日等权，再在相应区间以 63 期循环块重采样 4,000 次。正常全窗 JY16 与 JY16D 的描述性 95% 区间分别为 +11.33% 至 +65.83%、+10.36% 至 +63.11%。在有 HYPE 段仅取非布油日期时，区间分别为 −2.29% 至 +4.17%、−3.86% 至 +5.10%。全窗同时剔除布油和延迟时，两者区间也都跨过零。

上轮完整 62 条路径八块 PBO 为 64.29%，去重后为 54.29%。两版 DSR 较高但前三正贡献占比均超过 60%，压力最大回撤仍高于 J01。本轮仅做冻结方案归因，不把压力情形作为新的独立策略来稀释搜索次数。无布油重排后按前三正贡献块扣除同步差，两版主压仍领先 7.47%／6.53%、6.44%／5.32%。无布油且单移时降至 +0.54%／−0.23%、−0.84%／−0.27%。这里是收益归因扣除，与重排组合的全程再成交分列。

## 研究决定

保留 J01。JY16 继续做常态对照，JY16D 只保留延迟研究身份。优先在新发生的非布油完整周期，记录预留实际释放、两核心实际吸收、新老仓重叠和回流后净贡献。对照先退预留与暂留现金，避免再根据 94 期调时间长度或开关。短窗属于已见历史，没有新增独立前瞻。高复利结果不代表实际账户可扩容收益。

复算只取成功的最终修订。初版协议写出失败、追加撤销的索引与文本注入问题、长窗延迟路径生成错误和成交敏感性插桩错误均有记录。首版原生选择性撤销未正确对齐全局时点，已用修订版替换。长窗隔离 V7 延迟时排除错误的历史收益平移。94 期不足计算多段 63 期离散度，该字段不可用。"""
HTML="""<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>JY16 系列 · 94期成交与资金验证</title><style>body{margin:20px auto;padding:0 14px;max-width:1060px;background:#efefe9;color:#183446;font:16px/1.78 system-ui}header,article{padding:3%;border-radius:12px;background:white;margin-bottom:14px}header{background:#16384a;color:#fff}h1{font-size:clamp(21px,4vw,36px);margin:12px 0}select{padding:9px;margin:3px;border:1px solid #98aea8;border-radius:6px}table{width:100%;border-collapse:collapse;text-align:right;white-space:nowrap;font-size:14px}tr:first-child{background:#e3efeb;font-weight:650}td{border-bottom:1px solid #dce6e0;padding:8px}td:first-child{text-align:left}section{overflow:auto}b,h3{color:#087664}i{color:#b65020;font-style:normal}svg{width:100%}small{color:#53686b}</style>
<header>JY17–22　/　只读历史验证<h1>同样 94 期，差距从哪里来？</h1>2026-07-29 至 2026-12-10　·　执行规模 75,000 U</header><article>
<select id=k><option>JY16</option><option>JY16D</option></select><select id=c><option value=main>主成本</option><option value=stress>压力成本</option></select><select id=s>MODES</select>
<h3>相对同情景 J01 的累计终值差</h3><b>所选情景</b>　<i>原生原口径</i>　深蓝为原生关闭被动回流<div id=chart></div>
<section id=compare></section><small>分仓损益按固定执行规模累计，单位 U。只有相同情景作分母。同一候选关闭开关时正式 J01 保留原口径。</small>
<h3>正常与延迟的资金回流代价</h3><section id=reclaim></section>
<h3>原生按月分解</h3><section id=months></section><small>按决策所属月份。选单次平移时更新为单移结果，其余情景展示正常原生月表。少预留表示相对 J01 每期平均释放的本金。首尾月份不完整。</small>
<h3>同窗连续回放与原生差别</h3><section id=bridge></section>
<details><summary>展开原生全部对照</summary><section id=more></section></details></article><article>NOTES</article>
<script>
const d=DATA,$=id=>document.getElementById(id),pc=x=>(100*x).toFixed(2)+'%',num=x=>(+x).toFixed(1),table=(id,r)=>$(id).innerHTML='<table>'+r.map(t=>'<tr>'+t.map(z=>'<td>'+z+'</td>').join('')+'</tr>').join('')+'</table>';
function draw(){let k=$('k').value,c=$('c').value,s=$('s').value,ok=x=>x.key===k&&x.cost===c,lines=[s,'native','noRefund'].map(t=>d.curves[k+c+t]),lo=Math.min(-.001,...lines.flat()),hi=Math.max(.001,...lines.flat()),y=n=>20+148*(hi-n)/(hi-lo);
$('chart').innerHTML='<svg viewBox="0 0 920 208"><path stroke="#999" d="M90 '+y(0)+'H910"/>'+lines.map((r,j)=>'<polyline fill="none" stroke-width="2" stroke="'+['#087664','#b65020','#193449'][j]+'" points="'+r.map((x,i)=>[90+815*i/94,y(x)].join(',')).join(' ')+'"/>').reverse().join('')+'<text x="6" y="20">'+pc(hi)+'</text><text x="6" y="168">'+pc(lo)+'</text><text x="90" y="198">2026-07-29</text><text x="805" y="198">2026-12-10</text></svg>';
const rows=d.short.filter(ok),head=['情景','候选收益','J01 收益','相对终值','最大回撤','加密差额','V7 差额','第三仓差额'],line=x=>[d.names[x.case],pc(x.gain),pc(x.refgain),pc(x.relative),pc(x.dd),num(x.crypto),num(x.semi),num(x.third)];
table('compare',[head,...rows.filter(x=>[s,'native','noRefund'].includes(x.case)).map(line)]);table('more',[head,...rows.map(line)]);
table('reclaim',[['执行','原版相对 J01','关闭回流后','回流净效果','少预留 U','净增 U'],...d.controls.filter(ok).map(x=>[d.names[x.case],pc(rows.find(t=>t.case===x.case).relative),pc(x.vsJ),pc(x.relative),num(x.release),num(x.cash)])]);
table('months',[['决策月','当选','相对终值','少预留 U','加密差额','V7 差额','第三仓差额'],...d.mth.filter(x=>ok(x)&&x.case===(s==='single'?'single':'native')).map(x=>[x.month,x.issuer,pc(x.relative),num(x.release),num(x.crypto),num(x.semi),num(x.third)])]);
table('bridge',[['全期','前1206期','最后94期连续','同窗重启','原生'],...d.bridge.filter(ok).map(x=>['full','early','continued','proxy','native'].map(z=>pc(x[z])))])}
for(let id of ['k','c','s'])$(id).onchange=draw;draw()</script></html>"""
def run():
    seals={s.name:verified(s)for s in runs}
    E17.mkdir(exist_ok=True);p=read_json(D22/'protocol.json')
    p.update(strategy_id='Z8.JY17-22-review',data_visibility=dict(parents=seals.copy(),script=digest(Path(__file__))))
    freeze(E17,p)
    def pair(src,k,v,**kw):return '／'.join(format(float(sel(src,key=k,cost=c,**kw)[0][v]),'.2%')for c in cost)
    def table(h,rows):return '|'+h+'|\n|---|'+'---:|'*h.count('|')+'\n'+'\n'.join('|'+'|'.join(q)+'|'for q in rows)
    def col(src,v='relative',**kw):return [pair(src,k,v,**kw)for k in names17[1:]]
    b=data(A17,'bridge');q=data(A17,'short');f=data(A17,'fills');a=data(A17,'long');g=data(A17,'groups')
    o=data(D20,'controls');mr=data(D22,'marginal')
    text=note.replace('BRIDGE',table('相对同窗 J01|JY16|JY16D',[[label]+col(b,key0)for label,key0 in [('全 1300 期','full'),('前 1206 期','early'),('最后 94 期连续','continued'),('最后 94 期重启与代理','proxy'),('原生原口径','native')]]+[['原生全现金开账']+col(q,case='empty')]))
    text=text.replace('FILLS',table('94 期模拟|加密及时率|V7 及时率|第三仓成交率|累计收益',[[k]+[pair(f,k,'rate',case='native',leg=n,side=-1)for n in ['crypto','V7','third']]+[pair(q,k,'gain',case='native')]for k in names17]))
    text=text.replace('DELAY',table('相对同情景 J01|JY16|JY16D',[[desc]+col(a,case=s,period=ph)for desc,s,ph in [('全窗正常','normal','all'),('全窗单移','single','all'),('入篮后单移','single','post'),('最后94期连续单移','single','last')]]+[['原生 · '+name[s]]+col(q,case=s)for s in ['native','single','delay','coinLag','v7Lag','thirdLag','half','stuck','cross5']]))
    text=text.replace('OIL',table('非布油口径|JY16|JY16D',[['全期仅非布油日期']+col(g,case='normal',period='all',group='nonBNO'),['含 HYPE 仅非布油日期']+col(g,case='normal',period='post',group='nonBNO')]+[[title]+col(a,case=s,period=ph)for title,s,ph in [('全期从开账移除 BNO','trulyNoBNO','all'),('无 HYPE 从开账移除 BNO','trulyNoBNO','pre'),('有 HYPE 从开账移除 BNO','trulyNoBNO','post'),('全期移除 BNO 并单移','exOilLag','all')]]+[['原生只撤 BNO 当选时第三仓改动']+col(q,case='withoutBNO'),['原生剔除 BNO 重排']+col(q,case='trulyNoBNO')]))
    text=text.replace('WATER',table('开启相对关闭被动回流|JY16|JY16D',[[title]+col(mr,period=ph)for title,ph in [('全期','all'),('无 HYPE','pre'),('入篮后前 224 期','postEarly'),('最后 94 期连续','last')]]+[[title]+col(o,case=s,omit='noRefund')for title,s in [('原生正常','native'),('原生延迟单移','single')]]))
    summary=[]
    for k in names17[1:]:
        for c in cost:
            for s in name:
                x=sel(q,key=k,cost=c,case=s)[0]
                summary.append(x)
    rowsave(E17,'cases.csv',summary);finish(E17,dict(orders=False,forward=0,qualified=[]));seals[E17.name]=verified(E17)
    doc=text+'\n\n## 编号与复现\n\n基线 '+j1+'，候选 Z8.JY16@0.1.0、Z8.JY16D@0.1.0。\n\n'
    for folder in runs:
        r=read_json(folder/'protocol.json');doc+=r['strategy_id']+'@'+r['strategy_version']+'　'+'、'.join(r['variants'].values())+'\n\n'
    state=dict(goal='区分时期、初始持仓、执行、延迟、非布油和被动回流影响',baseline=j1,completed=list(seals),evidence=seals,forward=0,orders_enabled=False,qualified=[],watch=['JY16','JY16D'],result='同窗已落后，原生退还闲置预留对两核心产生负贡献。',negative='更宽松成交和移除布油均未扭转，延迟下两版落后加大。',limits='历史模拟、候选没有归属清晰的真实成交、未获得新独立前瞻。',next='冻结不动，核对新增非布油期间释放和吸收、实际成交与事后回流损益。')
    atomic_write(E17/'state.json',canonical(state));atomic_write(E17/'report.md',doc.encode())
    lines={}
    for c,k,s in product(cost,names17[1:],name):
        z=readshort(c,k,s)['nav']/readshort(c,'J01',s)['nav']-1
        assert abs(z[-1]-float(sel(q,cost=c,key=k,case=s)[0]['relative']))<1.e-9
        lines[k+c+s]=z.round(9).tolist()
    payload=dict(curves=lines,short=summary,bridge=b,controls=sel(o,omit='noRefund'),mth=data(D22,'months'),names=name)
    html=HTML.replace('MODES',''.join('<option value="'+k+'">'+v+'</option>'for k,v in name.items())).replace('NOTE',render(text)).replace('DATA',json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    target=cat(E17);atomic_write(target/'JY17-22.html',html.encode());atomic_write(target/'JY17-22.binding.json',canonical(dict(seals=seals,code=digest(Path(__file__)),html=digest(target/'JY17-22.html'),report=digest(E17/'report.md'),state=digest(E17/'state.json'))))
    print(target,len(html))
if __name__=='__main__':run()
