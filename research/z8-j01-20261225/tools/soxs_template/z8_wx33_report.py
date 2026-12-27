"""WX33-34 release notes, interactive account and event explorer."""
from .z8_wx33_attribution import *
from .z8_wx33_within import M
from html import escape
import json
from tools.data_center.storage import atomic_write,canonical
TEXT=r'''# WX33 与 WX34　盈利积累后要不要限制风险预算

## 研究决定

保留正式 J01。同步扩张能标出一些大风险，也经常发生在仍有持续盈利的趋势中。留存部分利润并全面压低仓位有实际保险效果，但长期代价过高。只限新增或只限同步扩张时的新增，无法同时保住收益和最大回撤。没有晋级，没有改变正式检阅、策略参数或真实委托。

## WX33　资金份额与风险敞口分开看

采用 2021-10-06 至 2026-12-10 的 1,300 个纽约共同收益期。2025-09-05 收盘切分此前 982 期和此后 318 期，跨界的未来标签剔除。资产入篮时间只是分期标记。7.5 万 U 固定执行规模，跨日持仓连续，外部资金使每期执行规模复位，净收益复合为权益指数。两档单边成本 10／30 基点，原加密 345 报价、分钟成交与资金费、分档和旧仓约束延续。V7 为日损益和目标代理，第三仓为开盘模拟。只用日线决策。

以复合指数表示的某仓目标金额，等于账户权益指数乘两核心中的资本份额、扣除第三仓预留后的可用比例及仓内名义杠杆。逐期按四项变化的 24 种先后顺序取平均。份额再分为两仓收益差产生的漂移和主动调拨。逐项相加与目标金额变化一致。每项正增量相对上期权益计量后汇总，分母是全部正贡献，负贡献另存。它衡量目标扩张来源，不等于订单增量，也不能直接解释成亏损来源。

主成本下加密、V7 的目标扩张正贡献中，仓内名义杠杆占 69.57%／63.77%，复合权益占 13.67%／16.20%，第三仓预留变化占 8.54%／10.67%，份额自然漂移占 7.55%／8.01%，主动调拨占 0.67%／1.35%。全程只有五次主动调拨。折算成复合金额仅用于分析；固定执行账本并未真的用指数放大下单。

过去 21 期本仓净贡献为正、参考份额和仓内杠杆同时上升时，按当日目标观察未来五期。主成本下加密分仓平均最低贡献为 −2.45%，其余盈利日为 −1.23%，期末却为 +3.41% 对 +1.60%。V7 对应最低为 −2.80% 对 −1.64%，期末为 +3.39% 对 +1.50%。这些数字是相对窗口起点组合权益的分仓贡献，不是独立策略收益。未来窗口有重叠，分期、隔一日与去重数据另列。此处按份额划分，预查中的有效预算还受第三仓预留影响，口径不同。

按 J01 共同收盘净值，26 轮触及 10% 的回撤中，1 轮不足 21 期历史，其余 25 轮只有 12 轮的主损失仓在峰值当天同步扩张。事后用同阶段相似名义和行情波动的日期对照，再控制利润及趋势，结论随配对改变。有 HYPE 段加密同步扩张的平均账户名义为 96.63%，最邻近三组对照仍仅约 57.27%。缺少真正可比的同敞口历史，不能把条件差解释成因果。因此另做完整组合恒定缩放对照。

## WX34　如何分开本金与盈利

用候选本身每个已结算共同期的净损益归因，按期初复合权益把分仓贡献链接起来。过去 21 期的可留利润取组合净新增与两核心正贡献之和的较小值，负数归零。按两仓正贡献比例分配，两者合计不得超过组合新增利润。未平仓的估值变化包含在内。这个量是风险预算的计算依据，并非可提取现金，也不新增第三仓权利。

主版将可留利润的 50% 除以对应仓当期资本预算，作为目标折扣。折扣上限 20%，每天增减至多 5 个百分点。到期或利润回吐后逐步恢复，任何时候只恢复到原允许目标。25% 与 75% 是留存率反证，另核 5、63 期观察窗及单仓版本。账户利润按各候选实际回放结果独立更新，未用未来收益。

T 全面缩仓，按折扣调整两仓目标，包含已有仓。N 只限新增，加密逐币保留原目标与已持有名义中较低的一项，原有减仓仍执行。V7 只有全仓净扩张被限制，工具换向仍可交易，历史持仓用上一模拟名义代替真实逐腿漂移。G 仅在本仓盈利、参考份额与折扣前杠杆同时上升时增加限制，其他时段逐步解除，执行同 N。三个版本皆保留原第三仓分配与既有风控。缩仓未成交不预先释放额度。

## 双成本回放

TABLE

表内为主成本／压力成本。年化按日历天数，最大回撤及次数按完整日历指数和各自前高计算，次数严格超过对应阈值，回到前高才结束，不能跨档相加。Calmar 与滚动胜率按共同收盘计算。分段只重置高水位，不重开账户。终值差为累计相对变化。

T 主成本把超过 20% 的回撤从 3 次压至 0 次，压力成本从 3 次压至 1 次。主成本处在至少 15% 回撤中的日数从 147 降至 59，最差 5% 共同期平均损失从 6.95% 降至 6.19%。但 T 上涨捕获率降至 92.14%，无 HYPE 段终值少 23.25%，有 HYPE 段少 17.53%。N 两段少 13.07% 与 14.31%，G 少 7.69% 与 7.50%。强势行情中压低再投资持续产生机会成本。

## 保护在哪里有效

用 J01 自己的高点、谷底和恢复日对齐，主成本 T 在 26 轮重大回撤的 25 轮下降段相对少亏，22 轮恢复段落后。2026-05-11 至 05-19，J01 跌 19.10%，T 跌 15.62%；到 05-22 的恢复期，J01 涨 24.32%，T 涨 20.47%。阶段收益要相乘，不能直接相加。

将每个共同收益期只归入一个区间，主成本 T 在这些重大回撤及其恢复段的累计相对终值为 +24.34%，其余 396 期为 −49.10%。两者相乘后全期终值差为 −36.71%。压力成本对应约 +24.30% 和 −49.00%。其他时期包含小回撤，不能全称为上涨。未恢复事件截至样本末日。这组划分用到了事后谷底，不能提前选择有保护价值的日子。

## 风险匹配与抗过拟合

两核心分别恒定缩放 J01 目标并重新成交，平均分仓名义差控制在账户 0.02 个百分点内。主成本与 T 等敞口的对照年化 285.67%，最大回撤 20.81%；T 年化 282.26%，最大回撤 19.48%。相较恒定对照，T 额外降低最大回撤约 1.33 个百分点，终值仍少 4.50%／6.14%。N 和 G 主成本比各自等敞口对照少 11.13% 和 7.00%，最大回撤也更深。按 J01 相同第三仓输入锁定预留和第三仓名义后，T 主成本终值仍落后 J01 35.94%。该控制只用于归因。

T 全期共同收盘 Calmar 主压为 14.49／12.40，略高于 J01 的 14.43／12.29。126 期首尾对齐胜率两档均 50%；252 期主成本均 60%，压力成本 60%／40%。16 个版本八块 PBO 为 55.71%，六块 50%，纳入此前 WX24、WX29—32 同窗路径的八块敏感性为 52.86%。高 DSR 不证明有相对增量。13 个事前分段中 T 仅 3 段相对为正，N 仅 1 段，G 仅 2 段。撤销前三个排名段并从开账重放，T 主压终值仍落后 40.11%／40.17%，N 和 G 的前三段包含非正段，不能称为三个正事件。

六次扩窗都按双成本较低 Calmar 选中 T，连续重放的验证段终值相对 J01 少 22.59%／23.37%，压力成本 Calmar 反而落后。延迟一个决策时，T 的日历回撤扩大到 29.46%／31.67%。V7 成交受阻场景仅近似限制比例变化，不是实际订单队列。已见历史并无独立前瞻，不满足正式替换要求。没有自动委托。

## 下一步

不继续微调盈利留存率。更有价值的检验是同样的盈利与行业敞口下，是否有独立于盈利金额的风险恶化证据。以这些规则作为保护成本对照，优先识别可以提前停止扩张的时段，同时核算正常上涨代价。'''
HTML=r'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>WX33—34 · 盈利沉淀</title><style>
*{box-sizing:border-box}body{margin:0;background:#f4f5ef;color:#15383d;font:15px/1.75 system-ui;font-variant-numeric:tabular-nums}header{background:#103a40;color:white;padding:28px max(4vw,calc((100% - 1130px)/2));border-bottom:4px solid #c99d52}h1{font-size:clamp(24px,4vw,36px);margin:4px 0}main{max-width:1160px;margin:auto;padding:12px 16px 36px}select{font:inherit;color:inherit;background:white;padding:6px;margin:4px;border:1px solid #98b0ac;border-radius:6px}nav{position:sticky;top:0;background:#f4f5f1f5;padding:8px 0}article,section{background:white;border-radius:10px;overflow:auto;margin:10px 0}article{padding:18px}h2{font-size:20px;margin:23px 0 6px}table{width:100%;border-collapse:collapse;white-space:nowrap;font-size:14px;text-align:right}td,th{padding:7px 12px;border-bottom:1px solid #e2eae9}td:first-child,th:first-child{text-align:left}th{background:#e1ece9}tr.sel{background:#def2e9}tr:hover{background:#f9f1df}.cards{display:flex;gap:10px;flex-wrap:wrap}.cards div{padding:11px;flex:1;background:white;min-width:135px;border-radius:9px}b{color:#087360;display:block;font-size:21px}.note{padding:13px;background:#e6eeeb;border-left:4px solid #017a67}svg{min-width:640px;width:100%}small{color:#536e70}.row{display:flex;height:16px;margin:6px 0;border-radius:6px;overflow:hidden}.bar{padding:14px}.legend{display:inline-block;margin-right:10px;border-bottom:3px solid}summary{cursor:pointer;font-weight:bold}</style>
<header>QUANT　/　J01　/　WX33 — WX34<h1>盈利积累后，要不要放慢再投资？</h1>1,300 个共同收益期　·　75,000 U 固定执行规模　·　历史模拟</header>
<main><div class="note">维持 J01。全面缩仓在重大回撤区间内有效，但在其他时期损失更大。只限新增也未通过等敞口检验。</div>
<nav><select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="phase"><option value="all">全期</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select><select id="key"><option value="T">T 全面缩仓</option><option value="N">N 仅限新增</option><option value="G">G 同步扩张才限制</option></select><select id="sc"><option value="normal">正常</option><option value="delay">延迟一期</option><option value="half">半成交</option><option value="stuck">换仓受阻</option></select></nav>
<div class="cards" id="cards"></div><section id="compare"></section><small>场景只改变上方卡片与表格。日历回撤包含休市日，Calmar 用共同收盘净值。下方按正常回放。</small>
<h2>01　相对 J01 的累计终值变化</h2><section id="graph"></section>
<h2>02　名义目标增长来自哪里</h2><section class="bar" id="parts"></section><small>各项仅累加正变化，分母为所有正变化之和。资金份额漂移与主动调拨分开。这里的权益增长按复合指数折算。</small>
<h2>03　盈利后份额和杠杆同步上升</h2><section id="conditional"></section><small>原 J01 过去 21 期盈利，等待一次共同收盘再看 5 期。最差点、最好点、期末值均按起点组合权益归一。日期有重叠。</small>
<h2>04　同敞口与同预留对照</h2><section id="ctrl"></section>
<h2>05　逐轮检查保护成本</h2><section id="episodes"></section><small>以 J01 峰值所在阶段筛选。下降和反弹均为各自区间简单收益。末列按整轮相对复利计，未收复时截至期末。</small>
<h2>06　全期检验</h2><section id="checks"></section><small>不重叠窗口按两端分别切分。最后两列分别为相对恒定敞口对照的终值差与撤销前三排名段后相对原 J01 的终值差。</small>
<details open><summary>完整研究与验证口径</summary><article>NOTES</article></details></main>
<script>
const d=PACK,$=k=>document.getElementById(k),v=k=>$(k).value,set=(k,t)=>$(k).innerHTML=t,p=x=>x==null||x===''?'—':(+x*100).toFixed(2)+'%',n=t=>(+t).toFixed(2);
let sel=(a,f)=>a.filter(r=>Object.keys(f).every(k=>r[k]===f[k]));
function tab(h,a){return '<table><tr>'+h.split('|').map(q=>'<th>'+q+'</th>').join('')+'</tr>'+a.map(r=>'<tr class="'+(r[0]===d.labels[v('key')]?'sel':'')+'">'+r.map(q=>'<td>'+q+'</td>').join('')+'</tr>').join('')+'</table>'}
function show(){
 let cost=v('cost'),phase=v('phase'),key=v('key'),m=sel(d.metrics,{cost,phase,case:v('sc')}),r=m.find(x=>x.key===key);
 set('cards',[['年化',p(r.cagr)],['最大回撤',p(r.dd)],['超过15%次数',r.n15],['相对终值',p(r.relative)],['上涨捕获',p(r.capture)]].map(a=>'<div>'+a[0]+'<b>'+a[1]+'</b></div>').join(''));
 set('compare',tab('方案|年化|最大回撤|超10%|超15%|超20%|深跌天数|终值差|Calmar|平均名义',m.map(q=>[d.labels[q.key],p(q.cagr),p(q.dd),q.n10,q.n15,q.n20,q.time15,p(q.relative),n(q.calmar),p(q.gross)])));
 let [l,h]=phase==='all'?[0,1300]:phase==='pre'?[0,982]:[982,1300],a=d.line[cost][key].slice(l,h+1),y=a.map(z=>z/a[0]-1),s=Math.max(.01,...y.map(Math.abs));
 set('graph','<svg viewBox="0 0 960 230"><path stroke="#91a6a4" d="M88 105H910"/><text x="8" y="24">'+p(s)+'</text><text x="8" y="190">'+p(-s)+'</text><polyline stroke-width="2" stroke="#027b6c" fill="none" points="'+y.map((q,i)=>(88+822*i/(h-l))+','+(105-80*q/s)).join(' ')+'"/><text x="88" y="216">'+d.ds[l]+'</text><text x="825" y="216">'+d.ds[h]+'</text></svg>');
 let colors=['#21648a','#7b8fa4','#9c5670','#c79843','#047567'],ks=['wealth','drift','transfer','available','lever'];
 set('parts',sel(d.share,{cost,phase}).map(r=>'<strong>'+(r.market==='v7'?'V7':'加密')+'</strong><div class="row">'+ks.map((k,i)=>'<div style="background:'+colors[i]+';width:'+p(r[k])+'"></div>').join('')+'</div>'+ks.map((k,i)=>'<span class="legend" style="border-color:'+colors[i]+'">'+['复合权益','自然漂移','主动调拨','预留释放','仓内杠杆'][i]+' '+p(r[k])+'</span>').join('')+'<br>').join('<br>'));
 set('conditional',tab('核心|状态|起点|平均目标|最差点均值|最好点均值|期末均值|最差5%平均损失',sel(d.out,{cost,phase}).map(r=>[r.market==='v7'?'V7':'加密',r.state==='together'?'同步扩张':'其他盈利日',r.n,...[r.meanTarget,r.down,r.up,r.gain,r.tail].map(p)])));
 set('ctrl',tab('对照|年化|回撤|超15%|相对 J01|预留',sel(d.ctrl,{cost,phase}).filter(r=>r.key===key||r.key==='J'&&r.case==='primary').map(r=>[r.key==='J'?'J01':{primary:'候选',frozen:'固定原预留',matched:'恒定缩放'}[r.case],p(r.cagr),p(r.dd),r.n15,p(r.relative),p(r.reserve)])));
 set('episodes',tab('峰值|谷底|J01 下跌|候选下跌|J01 初三期|候选初三期|整轮相对收益',sel(d.ep,{cost,key}).filter(r=>phase==='all'||(r.peak<'2025-09-05')===(phase==='pre')).map(r=>[r.peak,r.low,p(r.baseDrop),p(r.drop),p(r.baseBounce),p(r.bounce),p(Math.expm1(r.delta))])));
 set('checks',tab('候选|126首|126尾|252首|252尾|等敞口|撤前三',sel(d.audit,{cost}).map(r=>[d.labels[r.key],...['126-head','126-tail','252-head','252-tail','match','omit'].map(k=>p(r[k]))])))
}
for(let k of ['cost','phase','key','sc'])$(k).onchange=show;show()</script></html>'''
labels=dict(J='J01',T='T 全面缩仓',N='N 仅限新增',G='G 同步扩张',C='仅加密新增',V='仅V7新增',N5='N 5期',N63='N 63期',G5='G 5期',G63='G 63期')
for k in 'TNG':
    labels[k+'lo']=k+' 留存25%';labels[k+'hi']=k+' 留存75%'
def run():
    D.mkdir(exist_ok=True)
    seals={p.name:w.verified(p)for p in [A,B,C,M,E]}
    plan=w.read_json(B/'protocol.json')
    plan.update(strategy_id='Z8.WX33-34-review',data_visibility=dict(sources=seals.copy(),script=w.digest(Path(__file__))))
    plan['parameters']['decomposition']='按基线高水位未收复前跌幅是否达到10%拆分，每个收益期只出现一次。只用于归因。'
    w.freeze(D,plan)
    audit=[];records=[];metrics=w.data(C,'metrics');ep=w.data(E,'events')
    def rows(v,**kw):return [q for q in v if all(q[k]==str(val)for k,val in kw.items())]
    for c in w.cost:
        for k in centers[1:]:
            m=rows(w.data(C,'summary'),cost=c,key=k)[0]
            m.update(match=rows(w.data(C,'matched'),cost=c,key=k,kind='constant')[0]['delta'],omit=rows(w.data(C,'omissions'),rank=c,cost=c,key=k,n=3)[0]['relative'])
            audit.append(m)
            b=load(B/f'{c}-normal-J.npz');v=load(B/f'{c}-normal-{k}.npz')
            r=np.diff(np.log(v['nav']/b['nav']));kind=np.zeros(len(r),int)
            for x in rows(ep,cost=c,key=k):
                i,h,u=[ds.index(x[n])for n in ['peak','low','end']]
                assert not kind[i:u].any()
                kind[i:h]=1;kind[h:u]=2
            for key0,ix in [('loss',kind==1),('recover',kind==2),('inside',kind>0),('outside',kind==0),('all',kind>=0)]:
                records.append(dict(cost=c,key=k,period=key0,n=ix.sum(),delta=r[ix].sum(),relative=np.expm1(r[ix].sum())))
    w.rowsave(D,'cycle.csv',records);w.rowsave(D,'validation.csv',audit)
    w.finish(D,dict(orders=False,qualified=[],forward=0));seals[D.name]=w.verified(D)
    table='|方案|年化|日历回撤|超过15%次数|超过20%次数|终值差|\n|---|---:|---:|---:|---:|---:|\n'
    for k in keys:
        r=[rows(metrics,key=k,cost=c,case='normal',phase='all')[0]for c in w.cost]
        table+='|'+labels[k]+'|'+'|'.join(' / '.join(a[t]if t in ['n15','n20']else format(float(a[t]),'.2%')for a in r)for t in ['cagr','dd','n15','n20','relative'])+'|\n'
    text=TEXT+'\n\n## 研究编号\n\n'+'、'.join(w.read_json(p/'protocol.json')['strategy_id']+'@1.0.0'for p in [A,M,B,C,E,D])+'。\n\n'+'\n\n'.join(labels[k]+'　'+ids[k]for k in keys)
    atomic_write(D/'report.md',text.replace('TABLE',table).encode())
    state=dict(goal='分解资金扩张并验证利润留存的实际价值',baseline=j,versions=ids,completed=list(seals),evidence=seals,decision='维持J01',verified='收益漂移与杠杆分层核回。全面缩仓降低深度和频次。',negative='重大回撤之外的机会成本超过保护增益。只限新增未通过匹配对照。',limitations='历史重用，V7名义代理，缺少独立前瞻。',next='检验风险恶化相对单纯近期盈利的独立价值，先看可交易净增量。',forward=0,candidates=[],orders=False)
    atomic_write(D/'state.json',canonical(state))
    payload=dict(ds=ds,labels=labels,metrics=metrics,ctrl=w.data(E,'metrics'),share=w.data(A,'contribution'),ep=ep,audit=audit,
        out=[v for v in w.data(A,'outcomes')if v['state']in ['together','other']and v['L']=='21'and v['H']=='5'and v['lag']=='1'and v['apart']=='0'],
        line={c:{k:(load(B/f'{c}-normal-{k}.npz')['nav']/load(B/f'{c}-normal-J.npz')['nav']).tolist()for k in centers[1:]}for c in w.cost})
    body=''.join('<h3>'+escape(t.lstrip('# '))+'</h3>'if t.startswith('#')else'<p>'+escape(t)+'</p>'for t in text.replace('TABLE','详见上方可切换表格。').split('\n\n'))
    doc=HTML.replace('NOTES',body).replace('PACK',json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    dest=w.cat(D);atomic_write(dest/'WX33-34.html',doc.encode())
    atomic_write(dest/'WX33-34.binding.json',canonical(dict(seals=seals,html=w.digest(dest/'WX33-34.html'),state=w.digest(D/'state.json'),report=w.digest(D/'report.md'),code=w.digest(Path(__file__)))))
    print(dest,len(doc))
if __name__=='__main__':run()
