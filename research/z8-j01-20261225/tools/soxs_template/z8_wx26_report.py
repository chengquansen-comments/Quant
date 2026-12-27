from .z8_wx26_flow_r2 import *
from tools.data_center.storage import atomic_write,canonical
from html import escape
text0=r'''# WX26　波动率、RSI、MACD、Z-score 与成交量

## 决策

保留正式 J01。本轮只验证预测信息，没有新仓位、报价、净值或订单。三市场组合中 MACD 对上涨延续和回调修复最值得继续核对。加密的主动买卖差有研究价值，但不足以把放量、缩量或卖出占优直接用作买卖条件。

## 一　指标与五行的关系

水衡量已兑现的流动性。成交量表示有多少交易发生，不能推出自己的退出已经完成。按币或 ETF 分别计算最近 5 个完整日均成交额除以此前不重叠 21 日均额，取对数后同仓等权。第二项为五期标准化价格推进除以相对量。两者共同组成 Q。币内另用主动买卖差观察冲击方向。五行中的水仍由原账本确认回收和退出缺口衡量。

木衡量净部署。MACD 线与柱描述趋势方向和变化，配合成交量检验启动是否有参与。火衡量实际盈利。RSI 比较平均涨跌，方向性波动更强调大波动。两者可用于描述上涨动力，不能当作两张独立赞成票。土衡量正峰值利润留存。Z-score 描述价格离近期均值多远，仍要核对已有利润和回吐。金衡量计划净缩。下行波动、价格反应和趋势转弱只能作为风险信息，不能据此推断原策略已经卖出。

延续 WX25 的五项并存功能，水、木、火、土、金分别观察随后五期退出兑现、净增名义、净对数贡献为正、保住至少一半的正利润峰值及计划净缩。V7 的长窗功能含名义代理。价格路径另按随后 21 期评价。在 63 期上涨背景里，5 期上涨用上界先达且期末盈利判延续，5 期下跌看能否先收复已知 21 期高点并守正，或先触下界且期末亏损。上下边界以过去 63 个共同收益的样本标准差乘根号 21 确定。未达到目标的样本也留在分母。未决不能直接算作反转。

## 二　统一量化定义

V 使用 21 期上、下行均方根的差除以和，另看五期变化。总波动已在强基准中，表内 V 是方向信息的额外贡献。R 使用合成指数价格的 Wilder RSI14 和五期变化。M 使用 EMA12 与 EMA26 之差及其减去九期信号线后的柱值，均除以当时价格。Z 使用含当日的 21 期对数价格总体标准分及五期变化。Q 用相对成交额及量价效率。周期扰动对照另见协议。

若把同一段对数涨跌用简单求和版 RSI 表示，推进效率 E 等于 2 × RSI / 100 − 1。实际测试用 Wilder 平滑和指数价格，不能直接套用这个等式。历史外推期内，加密、半导体、第三仓的 RSI 与 Z-score 秩相关均约 0.93；方向性波动与 RSI 分别约 0.84、0.82、0.75。相关性描述重叠，额外信息用加入与移除测试判断。

## 三　联合结果

研究样本为 2021-10-06 至 2026-12-10，2025-09-05 收盘后进入有 HYPE 段。前 252 期预热，第 504 期开始每 126 期扩窗重训。所有训练标签在测试前已结束，跨入篮结果剔除。t 判断，t+1 收盘作起点，五行在 t+6、行情在 t+22 评价。主压成本沿用 7.5 万 U 规模的既有模拟，成本只改变原账户输入和标签。四币相同规则。保持现有日线时钟，没有小时择时。

强对照包括仓别、已有名义、5/21/63/252 期标准化动量和总波动、距高、最近五期五行功能。各新增组两列，训练集标准化，岭惩罚为样本量的 0.2 倍。先检验不含量的 16 个子集，再在同一覆盖内比较含空集在内的 32 个子集。每个有效日期等权。改善为 1 减新模型 Brier 误差除对照误差，正值表示更准，绝不是年化或利润改善。组合排名为事后展示。

主成本三市场合并，M 加 Q 对趋势延续改善 1.09%，无 HYPE 和有 HYPE 段分别为 1.18% 和 0.93%。M 加 Z 对修复改善 1.60%，两段为 1.26% 和 2.28%。单独 M 对修复已改善 1.52%。反转任务中 R、M、Z 的组合改善 0.33%。五项全部联合对延续、反转、修复依次为 −0.18%、−0.21%、+0.25%。分仓单独重训的数值与三市场合并模型不可混排。

五项全入对水、木、火、土、金的改善分别为 −0.24%、−0.63%、−0.59%、−0.93%、+0.01%。仅比较加量前后，延续误差全窗下降 0.40%，前段下降 0.96%，后段反而上升 0.77%。120 项不含量的方向检验未找到通过者。成交量相对已有四组的八个主要任务也都未通过跨段、双成本、非重叠、去最大三块、敏感性和多重校正的联合要求。

## 四　放量与主动成交

加密使用币安永续日成交额近似，按完成的 UTC20 原生自然日聚合，四币入篮前不回填。美股以归档股数乘收盘价近似成交额，SOXX 与 SMH 覆盖到 2026-11-30，因此五期任务使用 784 个共同起点，较不含量的口径少两个，21 期主检验的全部起点都有量。第三仓量仅覆盖 LLY、GLD、SLV、BNO，保留第三仓真实篮子价格，另用固定四资产及固定三币复核。不能推定所有历史字段在当时已原样发布。美股数据不推算主动成交。

上涨状态下，半导体放量组延续率 46.70%，未放量 31.98%。入篮前分别 42.86% 和 28.42%，入篮后 51.19% 和 36.36%。加密全窗为 37.23% 与 25.64%，但后段仅 6.25% 与 2.86%，两个组后续市场平均收益均为负。按观察起点分组的比例没有控制趋势强弱，窗口彼此重叠。单独在半导体重训，M 上再加 Q 对延续反而恶化 0.90%。放量和上涨同时发生不能直接证明量有独立预测力。

加密额外使用最近 5 个原生日的主动买卖差，即 2 倍主动买量除以成交量再减 1。响应代理为主动差取反乘其绝对值和相对成交额，再除以 1 加标准化价格推进绝对值。大量卖出而净推进很小时为正。它不是盘口深度，也没有区分挂单撤销。175 个加密回调起点里 170 个主动卖出占优，正负符号严重失衡。

在加密单仓、五项联合基础上加主动差与响应，修复误差下降 7.23%，前段 7.91%、后段 4.47%，压力成本全窗 7.45%。单加主动差为 4.62%，单加响应为 7.33%。事后用 MACD 加主动差和响应对比强基准，改善 9.76%，但 AUC 仅由 0.505 升至 0.546，不能据此推断能抓到有效回补点。五项联合再加主动差的修复检验，撤去最有利三块后优势翻负，成组检验也未通过。

追加严格对照，以风险、MACD、同一原生价格推进与相对量为共同基线。HYPE 入篮首日缺少此前 63 个完整五日主动差，所有对照都剔除该日起点，留下 174 个回调起点，间隔至少 21 期只有 21 个。增加原始主动差及响应后误差下降 5.90%，按币扣除过去 63 日主动差均值后下降 0.41%，再用训练集剔除线性价格和量关联后恶化 0.49%。校正后的证据不足，无法确认独立承接效应。

## 五　边界和复核

WX26A 为价格与波动主分析，B 为加入成交量的扩展，C、D 为事后反证。原 B 输入别名冲突、原 D 的 HYPE 首日预热不足均在计算前被拦截，保留失败记录。使用各自修订版。没有新交易策略、独立前瞻或交易授权，不把预测误差作为 PBO、DSR 或仓位调整依据。下一轮优先在新增独立回调中检验主动卖压能否被吸收，并核对实际退出和回补贡献。'''
template=r'''<!doctype html><html lang="zh-CN"><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>WX26 五行量价研究</title><style>body{margin:auto;background:#f4f5f0;color:#16333b;font:15px/1.75 system-ui;font-variant-numeric:tabular-nums}main{margin:auto;max-width:1100px;padding:15px}header{background:#113c3e;color:white;padding:26px max(16px,calc((100% - 1100px)/2));border-bottom:4px solid #d5a456}h1{margin:4px 0;font-size:clamp(23px,4vw,34px)}h2{font-size:21px;margin:22px 0 6px}section,article{background:white;overflow:auto;border-radius:10px;margin:8px 0}article{padding:20px}nav{background:#f4f5f0;position:sticky;top:0;padding:7px 0}select{padding:6px;font:inherit;color:inherit;border-radius:5px;margin:4px 9px 4px 0}td,th{text-align:right;white-space:nowrap;padding:7px 13px;border-bottom:1px solid #e1ebe8}td:first-child,th:first-child{text-align:left}table{border-collapse:collapse;width:100%}th{background:#deebe7}tr:hover{background:#f9f1e1}.up{color:#007963}.dn{color:#ae4321}.note{background:#e6eeeb;padding:12px;border-left:4px solid #137967}small{color:#53706e}.cards{display:flex;flex-wrap:wrap;gap:8px}.cards div{flex:1;min-width:135px;padding:13px;border-radius:8px;background:white}.cards b{display:block;font-size:20px}details{padding:10px 0}summary{cursor:pointer;color:#067462;font-weight:bold}</style>
<header>QUANT　/　J01　/　WX26<h1>五行、量价与趋势修复</h1>2021-10-06 — 2026-12-10　·　按日线历史外推　·　不改仓位</header>
<main><div class="note">比较五组信息的 32 种组合。正值表示预测误差降低，负值表示恶化。所有结果均为已见历史，尚无通过完整验证的新规则。</div>
<nav><select id="phase"><option value="all">全部时期</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select>
<select id="market"><option value="all">三市场</option><option value="core">双核心</option><option value="crypto">加密</option><option value="v7">半导体</option><option value="third">第三仓</option></select>
<select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select>
<select id="task"><option>修复</option><option>延续</option><option>反转</option><option>水</option><option>木</option><option>火</option><option>土</option><option>金</option></select></nav>
<div class="cards" id="cards"></div>
<h2>01　谁提供了新信息</h2><section id="one"></section>
<small>单加指只加入该组，最后加入指从其余四组到全模型的增量。平均增量按所有加入顺序分配。后两列以基准误差作分母。分市场选项是统一模型的切片。</small>
<details><summary>查看全部 32 个组合</summary><section id="all"></section></details>
<h2>02　放量后的价格表现</h2><section id="vol"></section><small>本节与下表只随时期变化。市场上涨与回落均以 63 期上涨为背景。量比大于 1 归入放量，按各市场独立测量。收益为随后 21 期市场累计均值。</small>
<h2>03　指标之间有多相似</h2><section id="corr"></section>
<h2>04　加密承接检验</h2><section id="flow"></section><small>以 MACD、原生价格推进、相对量与风险控制为对照。首日预热缺口已剔除，按时期和成本切换。此处单独训练加密模型。</small>
<article>NOTES</article></main><script>
let D=PACK,$=k=>document.getElementById(k),val=k=>$(k).value,set=(k,t)=>$(k).innerHTML=t,sel=(a,f)=>a.filter(r=>Object.keys(f).every(k=>r[k]===f[k]));
let p=x=>x===''?'—':(x*100).toFixed(2)+'%',n=x=>x===''?'—':(+x).toFixed(3),g=x=>'<b class="'+(x>0?'up':'dn')+'">'+p(x)+'</b>',lab={V:'V　方向性波动',R:'R　RSI',M:'M　MACD',Z:'Z　Z-score',Q:'Q　成交量与效率',crypto:'加密',v7:'半导体',third:'第三仓',all:'原始主动差与响应',center:'扣除背景',resid:'进一步剔除量价线性部分'};
function tab(h,rows){return '<table><tr>'+h.split('|').map(s=>'<th>'+s+'</th>').join('')+'</tr>'+rows.map(r=>'<tr>'+r.map(s=>'<td>'+s+'</td>').join('')+'</tr>').join('')+'</table>'}
function render(){
let phase=val('phase'),market=val('market'),cost=val('cost'),task=val('task'),t={phase,market,case:cost,task},a=sel(D.s,t).sort((a,b)=>b.gain-a.gain),b=a.find(r=>r.model==='VRMZQ');
set('cards',[['评价日',b.days],['全组改善',g(b.gain)],['全组 AUC',n(b.auc)],['样本内比较首位',a[0].model==='base'?'基准':a[0].model],['首位改善',g(a[0].gain)]].map(r=>'<div>'+r[0]+'<b>'+r[1]+'</b></div>').join(''));
set('one',tab('指标|单加|最后加入|平均增量',sel(D.m,t).map(r=>[lab[r.key],g(r.alone),g(r.added),g(r.value)])));
set('all',tab('组合|市场起点|误差|改善|AUC',a.map(r=>[r.model==='base'?'基准':r.model,r.n,n(r.brier),g(r.gain),n(r.auc)])));
set('vol',tab('市场|背景|放量|起点|不重叠|延续|反转|修复|均值',sel(D.v,{phase}).map(r=>[lab[r.market],r.state==='rise'?'上涨':'回落',+r.high?'是':'否',r.n,r.non,p(r.up),p(r.bear),p(r.repair),p(r.ret)])));
set('corr',tab('秩相关|V 与 R|V 与 M|V 与 Z|R 与 M|R 与 Z|M 与 Z',['crypto','v7','third'].map(m=>[lab[m],...['VR','VM','VZ','RM','RZ','MZ'].map(k=>n(sel(D.r,{phase,market:m,one:k[0],two:k[1]})[0].rho))])));
set('flow',tab('加密修复|起点|去重数|改善|去重后|AUC',sel(D.f,{phase,cost}).map(r=>[lab[r.model],r.n,r.non,g(r.delta),g(r.apart),n(r.auc)])))}
for(let k of ['phase','market','task','cost'])$(k).onchange=render;render()</script></html>'''
def run():
    seals={q.name:verified(q)for q in [P,T,Q,D]}
    protocols=[read_json(p/'protocol.json')for p in (P,T,Q,D)]
    notes=text0+'\n\n## 协议版本\n\n基线 '+j1+'。\n\n'+'\n\n'.join(p['strategy_id']+'@'+p['strategy_version']+'　'+'、'.join(p['variants'])for p in protocols)
    A=dict(s=[r for r in data(T,'scores')if r['case']in cost],m=data(T,'marginal'),r=data(P,'correlation'),v=[r for r in data(T,'conditions')if r['state']in ('rise','pull')],f=[r for r in data(D,'scores')if r['task']=='修复'and r['model']in ('all','center','resid')])
    body=''.join('<h3>'+escape(t.lstrip('# '))+'</h3>'if t.startswith('#')else'<p>'+escape(t)+'</p>'for t in notes.split('\n\n'))
    doc=template.replace('NOTES',body).replace('PACK',json.dumps(A,ensure_ascii=False,separators=(',',':')))
    state=dict(baseline=j1,goal='五行及价格方向下的指标增量与成交量检验',evidence=seals,completed=list(seals),failed=[failed.name,bad.name],result='MACD是修复观察项。五组全入没有通过。',negative='成交量增量跨段不稳定，主动差残差不能证明承接。',limitations='美股成交量归档，第三仓四资产代理，加密回调独立窗口不足。',next='跟踪新回落中的量价冲击及实际成交。',candidates=[],orders_enabled=False,forward=0)
    atomic_write(D/'state.json',canonical(state));atomic_write(D/'report.md',notes.encode())
    folder=cat(D);atomic_write(folder/'WX26.html',doc.encode())
    atomic_write(folder/'WX26.binding.json',canonical(dict(seals=seals,html=digest(folder/'WX26.html'),report=digest(D/'report.md'),state=digest(D/'state.json'),code=digest(Path(__file__)))))
    print(folder)
if __name__=='__main__':run()
