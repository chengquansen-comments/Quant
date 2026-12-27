"""JY aggregate read-only comparison and offline dashboard."""
from .z8_jy_attribution import *
from .z8_wx38_report import render,sel
from tools.data_center.storage import atomic_write,canonical
bundles=[P,T,N,Z,U,Y,Q]
labels={'J01':'正式 J01','JV04':'JV04 上行配额','VE':'WX24-VE','WF':'WX38-WF','WFE':'WX38-WFE','X38':'JX38 慢回收','X40':'JX40 慢联合'}
for k,(a,t) in pairs0.items():labels[k]=k+' · '+a+' + '+t
TEXT="""# JY01–05　第三仓释放的额度为谁创造了收益

维持正式 J01。JY02 值得继续观察，但没有证据表明它与第三仓存在稳定的额外协同。JY03 的 V7 利润保护改善了部分尾部指标，同时损失收益。JY04 历史终值最高，JY05 的最大回撤和深度回撤次数较低。没有候选达到晋级标准。

## 全组合对照

TABLE

数值按主／压力成本排列。指数年化按日历时间，最大回撤和达到 15% 的次数按日历净值，恢复前高后才重新计数。终值差为同窗累计差。1,300 个纽约共同收益期从 2021-10-06 到 2026-12-10，固定 75,000 U 执行规模，保留库存，指数逐期复合。固定规模现金差按期求和，不能与指数增量相加。主压单边 10／30 基点，含模拟资金费、分档、调拨和交易费用。纽约共同收盘与已完成 UTC20 日线决策，08 时起原 345 执行，分钟只估成交。V7 用目标和日收益代理，第三仓按次开代理。未接入真实账户。

JY01 为 JV04 与 JX38 慢回收。JY02–05 的第三仓均为 JX40 慢联合。JV04 使用上行波动率控制配额等原有通道。VE 叠加 WX24 的 V7 新高利润保护。WF 叠加 D25 换仓卖单让价。WFE 再含 JD03 加密多周期背离防守。X38 和 X40 都用 42／126 期慢周期。核心修复时优先保留盈利且仍扩张的旧仓，其他先减半再退出，释放多余预留。X40 另在双核收缩、标的扩张时对已有持仓分步追加，受可用空间与累计实现净利润正余额的一半约束。

## 单项与交互

PAIR

交互按联合终值乘 J01 终值，再除以两个独立版本终值之积，最后减一。正数表示超过两项单独效果相乘。所有比较都是同一历史下的完整三仓重放。两组独立模块和基线共七条路径按两成本逐日核回原净值、日历净值和账本。首次接入缺少第三仓融资情景字段，未生成回报，失败记录保留。复核版明确沿用原标准情景的零额外占用费，交易费、调拨费、加密资金费均保留。

## 入篮前后

ERA

2025-09-05 共同收盘为界，前后分别 982、318 期。期初净值归一，账户和历史仓位连续。两段行情环境不同，不能从差异推断 HYPE 的因果效应。JY02、JY03 在无 HYPE 段双成本均落后单独 X40，后段均领先。JY02 主成本交互从 +0.23% 变成 −0.02%，JY03 从 +0.23% 变成 −0.25%。回报稳定性和协同稳定性需要分别判断。

## 同预留现金与三仓归因

FLOW

表中单位为固定规模累计 U。对每条原始路径，固定每天预留、最终倍率、调拨费和加密限制，将第三仓改持现金，逐日核对两核心损益。V7 原单位损益乘可用本金比例和有效倍率，按两端均值对半分摊乘积交叉项，调拨费另列，正值为节省。V7 的费用只扣一次。分仓贡献与组合逐日对账，表中存在四舍五入差。现金衡量绝对赚取，净值衡量复利，增量接近零时两者可异号。

JY02 相对 JV04 平均少预留 1,096 U，其中第三仓平均实占少 761 U，加密、V7 平均名义分别增加 395、131 U。这是每日平均差。121 个预留更少的共同期对应额外净收益约 4,501 U，82 个预留更多的共同期约 −997 U，其余约 −81 U。预留减少和卖出回款有不同的时点，不能把未成交仓位算作可用资金。

主成本下，JY02 对 JV04 的 V7 净增前段约 1,106 U、后段约 2,625 U，第三仓从 +337 U 变到 −1,373 U。JY03 相对 JY02 的三仓现金合计少约 1,883 U，几乎都来自 V7。其最差 5% 共同期平均损失从 6.95% 降到 6.81%，主成本 15% 回撤仍是 11 次，压力成本从 14 次降到 13 次。JY02 对 JY01 多出的复杂机制只多赚 203 U，压力成本少赚 77 U。

## 反证与滚动复核

TESTS

上表相对各自核心单项，双成本同情景。13 个事前冻结阶段中，按两成本较低的相对核心对数增量排序。只在选中阶段换回原 195，保留同一核心、实际旧仓与利润余额，重新跑完整账。第一大贡献段的决策区间为 2024-05-20 含至 2024-11-11 不含。前三还包括 2025-05-08 至 2025-08-13、2026-04-08 至 2026-07-09。上次 JX 文字报告的截止时间写到 2025-05-08，而其程序 omit658 只撤到 2024-11-11，本次额外重放更长区间。两种截止日期下，JY02、JY03 都落后各自核心。相对 J01 仍可能保有核心本身的增益。

两者的 34／50 快线和利润约束 25%／75% 四个邻域均在双成本下胜各自核心的终值与 Calmar。扩窗从第 504 期开始，前一收盘截止训练，每 126 期在同一核心使用原第三仓或慢联合中选择双成本较低 Calmar 更高者。两组前 3 折保留原第三仓，后 4 折选联合，末折 40 期。连续回放相对核心 JY02 多 2.76%／2.55%，JY03 多 2.52%／2.29%。这只是在已见历史上向前滚动。

包含基线、单项、联合和 8 项邻域的 20 条路径，八块 PBO 为 62.86%，六块 60%。两组自相关修正 DSR 均高，但不能证明相对增益。JY02 对 J01 的 126／252 期首端胜率为主成本 70%／60%、压力 50%／80%，JY03 为 70%／60%、60%／80%。JY02 前三正贡献占比 88.13%／96.15%，JY03 为 86.06%／94.81%。合并双成本交互的 63 期分段循环块重采样 4,000 次，JY02 的 95% 区间为 −1.04% 至 +1.40%，JY03 为 −1.17% 至 +0.81%。五个组合非重叠符号检验经 Holm 校正均未通过。后段只有 2 个完整 126 期和 1 个完整 252 期。独立前瞻为零。

额外将基准两核心按同一比例调低，按实际总名义全窗配平后重放，误差在 0.10 个百分点内。JY02 相对等敞口 JV04 仍高 6.49%／7.41%，JY03 相对等敞口 VE 高 6.30%／7.20%。系数使用全期均值，属于事后诊断。JY04 撤掉已知三个 SOL 贡献日的换仓让价，领先 JY02 的幅度缩至 +0.28%／−0.10%。JY05 延迟后相对同样延迟 J01 落后 2.23%／2.01%。

保留 JY02 与更简单的 JY01 作对照，JY05 作为回撤观察。优先记录新的独立双核修复段，逐笔核对第三仓可归还本金、两核心真实可新增需求、V7 收益与第三仓放弃收益，待跨段和撤回检验成立再考虑升级。"""
HTML="""<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>JY01–05 · 资金流转</title><style>body{max-width:1100px;margin:auto;color:#172f3c;background:#f4f4ef;font:16px/1.75 system-ui;padding:16px}article,header{padding:3%;margin:12px auto;border-radius:16px;background:white}header{background:#133443;color:white}h1{font-size:clamp(21px,4vw,35px)}section{overflow:auto}h3,b{color:#087667}i{color:#b65728;font-style:normal}table{font-size:14px;border-collapse:collapse;text-align:right;white-space:nowrap;width:100%}td{border-bottom:1px solid #dce5df;padding:7px}td:first-child{text-align:left}tr:first-child{background:#e5f2ed;font-weight:bold}select{padding:9px;margin:4px;border:1px solid #bacac4;border-radius:6px}svg{width:100%}small{color:#4c6265}</style><header>QUANT　·　JY01–05　　历史回放<h1>核心仓拿回资金后，多赚了多少？</h1>2021-10-06 — 2026-12-10　｜　75,000 U 执行规模　｜　只读</header><article>
<select id=k>OPTIONS</select><select id=c><option value=main>主成本</option><option value=stress>压力成本</option></select><select id=p><option value=all>全历史</option><option value=pre>无 HYPE</option><option value=post>有 HYPE</option></select>
<h3>累计终值差</h3><b>联合版相对核心单项</b>　<i>第三仓单项相对 J01</i>　深蓝为交互<div id=chart></div><section id=compare></section><h3>同一笔资金的边际贡献 · U</h3><section id=split></section><small>综合收益按指数复合，资金贡献按固定执行规模逐期求和。V7 分成可用本金变化、倍率变化及调拨费节省。</small><h3>执行扰动与同情景对照</h3><section id=test></section><small>半量与阻塞针对 JY02、JY03。下文静态表格汇总两个成本。</small></article><article>NOTES</article><script>
const d=DATA,$=s=>document.getElementById(s),pct=x=>(100*x).toFixed(2)+'%',tbl=(s,r)=>$(s).innerHTML='<table>'+r.map(a=>'<tr>'+a.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table>';
function draw(){const k=$('k').value,c=$('c').value,p=$('p').value,[a,t]=d.pair[k],[l,h]=d.span[p],ok=x=>x.phase===p&&x.cost===c,sub=x=>ok(x)&&x.key===k,z=[k,a,t,'J01'].map(n=>d.nav[c+n].slice(l,h+1).map(x=>x/d.nav[c+n][l])),r=[z[0].map((x,i)=>x/z[1][i]-1),z[2].map((x,i)=>x/z[3][i]-1)];r.push(r[0].map((x,i)=>(x+1)/(r[1][i]+1)-1));let high=Math.max(...r.flat()),low=Math.min(...r.flat()),y=x=>23+150*(high-x)/(high-low);
$('chart').innerHTML='<svg viewBox="0 0 920 212"><path stroke="#999" d="M78 '+y(0)+'H910"/>'+r.map((q,j)=>'<polyline fill="none" stroke-width="1.7" stroke="'+['#087667','#b65728','#1b3854'][j]+'" points="'+q.map((v,i)=>[80+825*i/(h-l),y(v)].join(',')).join(' ')+'"/>').join('')+'<text x="0" y="24">'+pct(high)+'</text><text x="0" y="174">'+pct(low)+'</text><text x="78" y="203">'+d.ds[l]+'</text><text x="812" y="203">'+d.ds[h]+'</text></svg>';
tbl('compare',[['方案','年化','最大回撤','≥15%次数','终值差','上涨捕获','名义','净增 U'],...['J01',a,t,k].map(n=>{let x=d.metrics.find(v=>ok(v)&&v.key===n);return [d.labels[n],pct(x.cagr),pct(x.dd),x.n15,pct(x.relative),pct(x.capture),pct(x.gross),Math.round(x.cashDelta)]})]);
tbl('split',[['来源','加密','V7 本金','V7 倍率','调拨费','第三仓','合计'],...d.split.filter(sub).map(x=>[({marginal:'联合减核心单项',standalone:'第三仓单项减 J01',interaction:'交互'})[x.kind],...['crypto','available','multiplier','resize','third','total'].map(n=>(+x[n]).toFixed(1))])]);
tbl('test',[['场景','相对 J01','相对核心','相对第三仓单项','交互'],...d.effects.filter(sub).map(x=>[({normal:'正常',delay:'延迟一天',half3:'第三仓半量',block3:'第三仓卖出阻塞',half:'加密半量',stuck:'加密换仓阻塞'})[x.case],...[x.vsJ,x.vsCore,x.vsThird,x.interaction].map(pct)])])}
for(let n of ['k','c','p'])$(n).onchange=draw;draw()</script></html>"""
def run():
    V.mkdir(exist_ok=True);seals={t.name:verified(t)for t in bundles};p=read_json(P/'protocol.json')
    p.update(strategy_id='Z8.JY-review',data_visibility=dict(sources=seals.copy(),script=digest(Path(__file__))))
    freeze(V,p)
    met=sel(data(U,'metrics'),case='normal');effects=data(U,'effects');split=data(Q,'split')
    def table(header,rows):
        return '|'+header+'|\n|---|'+'---:|'*header.count('|')+'\n'+'\n'.join('|'+'|'.join(r)+'|'for r in rows)
    def row(name,src,cols,**args):
        both=[sel(src,cost=c,**args)[0]for c in cost]
        return [name]+['／'.join(x[col]if col=='n15'else format(float(x[col]),',.0f'if col in ['cashDelta','crypto','available','multiplier','resize','third','total']else '.2%')for x in both)for col in cols.split()]
    t=table('方案|年化|最大回撤|15% 次数|相对 J01 终值|净现金增量 U',[row(labels[k],met,'cagr dd n15 relative cashDelta',phase='all',key=k)for k in sets])
    def effect(k,ph):
        return row(k,effects,'vsJ vsCore vsThird interaction',phase=ph,key=k,case='normal')
    p0=table('联合方案|相对 J01|相对核心单项|相对第三仓单项|交互',[effect(k,'all')for k in pairs0])
    e=table('时期与版本|相对 J01|相对核心单项|相对第三仓单项|交互',[[n+k]+effect(k,ph)[1:]for ph,n in [('pre','无 HYPE · '),('post','有 HYPE · ')]for k in pairs0])
    f=table('比较|加密|V7 本金|V7 倍率|调拨费节省|第三仓|合计',[row(k+' '+n,split,'crypto available multiplier resize third total',key=k,phase='all',kind=s)for k in focal for s,n in [('marginal','减核心'),('standalone','X40 减 J01'),('interaction','交互')]])
    tests=[];q=data(U,'sensitivity');yy=data(Y,'exclusions')
    for n,s in [('正常','normal'),('延迟一天','delay'),('第三仓半量','half3'),('第三仓卖出阻塞','block3'),('加密半量','half'),('加密换仓阻塞','stuck'),('撤回最佳阶段','drop1'),('撤回前三阶段','drop3'),('撤回更长区间','long')]:
        tests.append([n]+[row(k,q if s.startswith('drop')else yy if s=='long'else effects,'vsCore',key=k,phase='all',case=s)[1]for k in focal])
    txt=TEXT.replace('TABLE',t).replace('PAIR',p0).replace('ERA',e).replace('FLOW',f).replace('TESTS',table('场景|JY02 对 JV04|JY03 对 VE',tests))
    rowsave(V,'comparison.csv',met);rowsave(V,'summary.csv',sel(effects,case='normal'))
    finish(V,dict(orders=False,forward=0,qualified=[]));seals[V.name]=verified(V)
    report=txt+'\n\n## 策略编号与复算\n\n'+'　'.join(k+' = '+v for k,v in ids.items())+'\n\n'+'、'.join('Z8.'+k+'-'+n+'@0.1.0'for k in focal for n in neighbors)+'。对照及撤回参数见各协议。'
    atomic_write(V/'report.md',report.encode())
    state=dict(baseline=j1,goal='识别核心配额与第三仓资金归还的稳定交互',verified='单独第三仓规则的回收收益主要来自V7，联合交互小。',negative='去最佳段JY02和03第三仓增量反转。PBO及集中度未过。',watch=['JY01','JY02','JY05'],qualified=[],orders_enabled=False,forward=0,evidence=seals,completed=list(seals),next='新增独立双核修复期的归还本金、真实成交与核心收益。',limits='已见历史，第三仓和V7代理。')
    atomic_write(V/'state.json',canonical(state))
    obj=dict(labels=labels,pair=pairs0,ds=np.load(study/'clock.npz')['dates'].tolist(),span={ph:[l,h]for ph,l,h in spans},metrics=met,split=split,effects=effects,nav={c+k:loadp(c,k)['nav'].tolist()for c,k in product(cost,sets)})
    doc=HTML.replace('OPTIONS',''.join('<option value="'+k+'"'+(' selected'if k=='JY02'else '')+'>'+labels[k]+'</option>'for k in pairs0)).replace('NOTES',render(txt)).replace('DATA',json.dumps(obj,allow_nan=False,ensure_ascii=False,separators=(',',':')))
    root=cat(V);atomic_write(root/'JY01-05.html',doc.encode());atomic_write(root/'JY01-05.binding.json',canonical(dict(seals=seals,html=digest(root/'JY01-05.html'),state=digest(V/'state.json'),report=digest(V/'report.md'),code=digest(Path(__file__)))))
    print(root,len(doc))
if __name__=='__main__':run()
