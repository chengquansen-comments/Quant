"""Frozen historical diagnostics for JF29–32. No trading actions."""
from .z8_jf31_volume import *
dest=cat(audit)
notes=[
'四项主检验均未通过。保留 J01，JV01 上行继续观察。当前最值得跟踪的是反弹延续后的主动买卖差。首次反弹的证据不支持提前加仓，旺火转虚也不支持机械减仓。研究只检验可辨识性，没有新增交易路径或独立前瞻。',
'JF29 延用 21 日推进效率 E，即对数涨幅除以逐日对数变化绝对值之和。把两个相隔 5 日的窗口记成 B+C 和 C+A，B 是移出、C 是重叠、A 是新增。新增贡献取两种次序的平均，即 [E(C+A)−E(C)+E(B+C+A)−E(B+C)]/2。移出贡献是总变化减新增贡献，保留符号。比较绝对值判定哪一项主导。两项相加逐行等于 E 的变化。',
'复用旺火和虚火标签。两窗都涨且上行波动增大时，效率提高且下行波动不增为旺火，效率下降且下行波动也增加为虚火。先固定各状态首日，再看新增贡献主导的样本。旺火后 5 期均值 +2.18%，虚火 −0.35%；旧数据移出主导时变为 −0.17% 与 +1.59%。这组分解具有解释力。把它加入已知动量、效率和波动变化后，未来涨跌概率的样本外预测误差增加 0.48%，四个邻域均未改善。历史价差不能直接用作仓位收益。',
'JF30 相对成交量为最近 5 日平均基础币成交量除以此前不重叠的 21 日平均量。量价效率用标准化净推进及路径效率分别除以相对量。主动买卖差为 2 × 主动买入数量 / 总量 − 1，另测其相对前窗的变化。完整量价组提高了涨跌排序能力，但概率误差增加 1.24%。主检验要求两者都改善。仅在原旺火和虚火日核对，误差仍增加 1.51%。',
'JF31 反弹事件要求近 21 根下跌、近 5 根上涨。最近 6 根最低收盘为锚。随后 10 个共同期内的每个加密原生日收盘均守住该锚且期末高于信号价，才标记为止跌；任何一次收破记为再破，其他列为待定。此为固定观察期内的标签，不能识别永久底部。全部符合条件的预测样本包括同一反弹的连续日期。独立首日另行过滤，结果差异很大。',
'十期止跌的扩展训练 AUC 从 0.555 提高到 0.616，概率误差下降 0.83%，但 63 期块的 95% 区间为 −4.74% 至 +6.18%。去掉三个最有利日期后剩 +0.02%，训练与测试共同剔除 ETH 或 SOL 均转负。只看不重叠首日，误差增加 4.37%，AUC 仅 0.478。改用只在首日训练的模型仍未改善误差。',
'区分总量与主动方向。在分解模型上加入量价效率组，止跌 AUC 为 0.568；换成主动买卖差、其变化及相对价格效率的偏差为 0.617。事后简化为仅在基础模型上加主动买卖差及其变化，连续反弹日 AUC 从 0.572 升至 0.652，误差下降 3.69%，但两阶段分别为 −0.36% 和 +9.09%，63 期块区间仍跨零。每个去重反弹只看首次延续日，日期数降至 41，AUC 为 0.539。不能用持续期的成绩替代首次回补时的判断。',
'固定每轮反弹首日后，放量组在入篮前有 63 个币种事件、30 次确认，入篮后有 22 个币种事件、仅 1 次确认且 18 次再破。同期剔除 HYPE 仍只确认 1/16。后段的 22 个事件只占 13 个不同日期。以低点为界改用等长窗口比较，入篮后低点后放量组确认 3/23，不放量组 14/37。将此信息加到含低点位置的价格模型，误差增加 1.99%。不能把放量等同于买盘确认。',
'JF32 在过去 5 个共同决策内出现过旺火且 21 日仍涨的条件下，观察未来 5 个共同期是否下跌。转虚组 54 个日期，下跌比例 50.93%，同期未转虚条件首日为 53.52%。转虚组未来均值 +0.82%，中位 −0.01%。完整模型相对基础模型误差增加 5.32%，63 与 126 期块均显示负改善。未找到支持直接退出的证据。',
'结论边界。JF29、JF30 按历史中已知的同向上涨且上行波动增加日预测未来 5 期收涨，未分型日保留；JF31 对全部反弹预测止跌；JF32 预测旺火后的收跌。每项有不同目标，AUC 仅可在同一任务内比较。新模型不因 AUC 上升而自动通过概率误差、跨阶段和扰动检验。后续只将持续反弹日主动买卖差作为待观察假设，按每轮首次延续日积累独立新样本。']
method=[
'BTC、ETH、SOL、HYPE 采用完全相同的窗口、公式、训练系数和判据。原价格沿用 JF21，成交量来自冻结的币安 U 本位永续合约分钟记录，按 UTC 20 时聚合成完整日线。分钟数据不决定交易时点。三币成交量从 2021-10-07 起，HYPE 首个完整日为 2025-07-02，正式入篮前只预热。最后一个不完整小时不参与。已核对原始行情摘要、主动买量不大于总量和每日总量为正。近似名义量用分钟开收均价乘数量，仅作单位敏感性。',
'纽约共同交易日样本从 2021-10-06 至 2026-12-10；主规格第一个具备完整成交量输入的共同日是 2021-11-02。2025-09-05 收盘分段，样本标签不跨界。提前收盘取已完成的上一根日线。观察统计使用全历史，按每个币种每种事件首日先去除前向重叠，再在同日同类等权。日期数不能视为独立行情数。按币种事件计数的比例与按日期等权的概率分列。',
'滚动预测首次测试从第 504 个收益期后开始，每 126 期重估。扩展训练和滚动 504 期均要求训练标签在测试之前已知。岭线性概率模型按日期等权，在训练段内标准化，输出限制在 0 至 1。基础模型含近期与窗口动量、均线差、波动、方向偏向、推进效率及变化、前高回撤、反弹高度和原状态。分解、量价及主动买卖特征分层加入。Brier 改善 = 1 − 新均方概率误差 / 对照误差，正数越大越好。AUC 是正例排在负例前的加权概率，平局各半。另列历史发生率基准。',
'同日四币一起按 63、126 个共同期循环块重采样各 5000 次。逐币剔除重拟合，逐年去掉预测起止在该年的样本。16/26 日与间隔 3/7 日为邻域，另测惩罚强度、日期对齐和近似名义量。跨期标签重叠，分块区间不作多重选择后的置信保证。成交量前后分割、主动方向简化、首日与持续日细分均为事后诊断。原 J01、JV01 的分腿贡献只用于归因，未估算新策略的年化或回撤；交易策略 PBO 与 DSR 不适用。',
'原始输入汇总因计数模块未导入中止，账户归因首次执行时日期和资产索引次序错误中止；两次均保留失败协议，按既定规则重跑修订入口。在固定首日后再分量组的复核采用独立编号，不混用按每个条件独立取首日的统计。']
def render():
    dest=cat(audit)
    sources={p.name:verified(p)for p in [panel,trial,audit,diagnosis,confirm,lowpath]}
    assert not any(read_json(audit/'results.json')['results']['passed'].values())
    obj=dict(compare=jd.data(audit,'comparisons'),ci=jd.data(audit,'blocks'),gates=jd.data(audit,'gates'),
      models=[x for x in jd.data(trial,'results')if x['n']=='21'and x['g']=='5'and x['train']=='0'and x['pen']=='0.05' and x['subset']=='all'and int(x['h'])==tasks[x['task']]],
      flow=jd.data(diagnosis,'ablation'),bottom=jd.data(lowpath,'summary'),cases=jd.data(confirm,'fixed'),status=jd.data(diagnosis,'status'),
      split=jd.data(confirm,'split'),quality=jd.data(panel,'quality'))
    md=['# JF29–32 · 新增力量、成交量与趋势辨识','',notes[0],'','## 四项主检验','','扩展训练。AUC 越高越好，Brier 改善为正表示概率误差下降。','','|研究|阶段|测试日|原 AUC|新 AUC|误差改善|63 期块 95% 区间|','|---|---|---:|---:|---:|---:|---|']
    for ph,title in [('all','全期'),('pre','入篮前'),('post','入篮后')]:
        for row in obj['compare']:
            if row['case']!='expanding'or row['phase']!=ph:continue
            name=row['name'];b=next(q for q in obj['ci']if q['name']==name and q['phase']==ph and q['block']=='63')
            md.append(f"|{name}|{title}|{row['days']}|{float(row['a0']):.3f}|{float(row['a1']):.3f}|{float(row['improve']):+.2%}|{float(b['lower']):+.2%} 至 {float(b['upper']):+.2%}|")
    md+=['','## 结果与反证','']+sum(([q,'']for q in notes[1:]),[])+['## 方法与局限','']+sum(([q,'']for q in method),[])
    md+=['## 研究版本与复算','','原始方案与补充诊断均为 0.1.0。','']+['- '+v for p in (panel,diagnosis,confirm,lowpath)for v in read_json(p/'protocol.json')['variants']]
    md+=['','原始环境按顺序运行 python -B -m tools.soxs_template.模块名。模块依次为 z8_jf29_forces_r2、z8_jf30_models、z8_jf32_audit、z8_jf32_diagnostics_r2、z8_jf32_cohorts、z8_jf31_volume、z8_jf32_report。需要保留两个中止入口及原协议、上游冻结数据和原依赖。离线核对运行 verify_jf32.py。']
    atomic_write(audit/'report.md',('\n'.join(md)+'\n').encode())
    atomic_write(audit/'state.json',canonical(dict(goal='统一四币检验效率变化、成交量、止跌与转虚',design=comparisons,results=notes,failed=list(comparisons),next=notes[-1],limits=method,forward=0,orders_enabled=False)))
    html=HEAD+'<article>'+''.join('<p>'+s+'</p>'for s in notes)+'<h2>方法与局限</h2>'+''.join('<p>'+s+'</p>'for s in method)+'</article><script>const D='+json.dumps(obj,ensure_ascii=False,separators=(',',':'))+';'+JS+'</script></html>'
    atomic_write(dest/'JF32.html',html.encode())
    atomic_write(dest/'JF32.binding.json',canonical(dict(sources=sources,html=digest(dest/'JF32.html'),report=digest(audit/'report.md'),state=digest(audit/'state.json'),renderer=digest(Path(__file__)))))
    print(dest/'JF32.html')
HEAD="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>JF29–32 · 成交量与趋势辨识</title><style>body{font:16px/1.65 system-ui;color:#183544;background:#f4f7f8;max-width:1190px;margin:auto;padding:3vw}header{background:#143b46;color:white;padding:24px;border-radius:14px}header b{color:#ffdc94}h1{font-size:clamp(22px,4vw,36px);margin:8px 0}h2{font-size:20px;margin:25px 0 9px}section{overflow:auto}table{width:100%;font-size:14px;font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap;border-collapse:collapse;background:white}td,th{padding:8px;border-bottom:1px solid #dce8ed}td:first-child,th:first-child{text-align:left}th{background:#dce9ee}tr.focus{background:#dff3ec;font-weight:600}tr:hover{background:#fff1da}select{font:inherit;border:1px solid #719aa3;border-radius:7px;background:white;padding:6px;margin:5px}#menu{position:sticky;top:0;background:#f4f7f8;z-index:2;padding:6px 0}small{color:#456273}.good{color:#056951}.bad{color:#a23d1a}article{max-width:950px}summary{cursor:pointer;margin:14px 0}svg{width:100%;background:white;max-height:250px}svg text{font:15px system-ui;fill:#213942}
header{background:#112f39;border-left:7px solid #cc9450}header b{color:#f4d19d}#menu{padding:6px}select{font-size:14px}.tag{font-size:12px;letter-spacing:2px;color:#a6dad7}h1{letter-spacing:1px}#bars{overflow:auto}svg{min-width:650px;display:block}p{margin:12px 0}td{font-variant-numeric:tabular-nums}article{max-width:930px}small{display:block;margin:6px auto}h2{border-top:1px solid #bdcccd;padding-top:16px}

#events{max-height:320px}#events th{position:sticky;top:0}h3{font-size:17px}svg{max-height:293px}#menu{box-shadow:0 2px 0 #112f3910}#gates{max-height:420px}
</style><header><div class="tag">JF29 — JF32　 /　 统一四币　 /　 历史时序外推</div><h1>放量反弹，能否守住前低？</h1><b>止跌排序有改善，首次反弹的概率判断仍不可靠。四项均未达标。</b></header>
<div id="menu"><select id="ph"><option value="all">全历史</option><option value="pre">HYPE 入篮前</option><option value="post">HYPE 入篮后</option></select><select id="block"><option>63</option><option>126</option></select> 期重采样块</div>
<h2>01　四项主检验</h2>柱为 Brier 误差相对改善，正值更好。横线是日期分块 95% 区间。<div id="bars"></div><section id="compare"></section>
<small>扩展训练首 504 期后开始测试，入篮分界为 2025-09-05 收盘。JF29 和 JF30 按顺序加入分解、成交及主动方向，JF31 和 JF32 是完整模型对基础模型。</small>
<h2>02　旺火、虚火和转虚</h2>先锁定每类事件的首日，再按贡献或成交量归类。未来收益为 5 个共同期的币价变化。<br>
<select id="n"><option value="21,5">21 日 / 5 日间隔</option><option value="16,5">16 / 5</option><option value="26,5">26 / 5</option><option value="21,3">21 / 3</option><option value="21,7">21 / 7</option></select>
<select id="grp"><option value="new">新增主导</option><option value="old">移出主导</option><option value="all">不分来源</option><option value="high">放量</option><option value="low">未放量</option><option value="new_high">新增主导且放量</option><option value="new_low">新增主导未放量</option></select>
<section id="strength"></section>
<h2>03　反弹状态与成交量</h2>固定 21 / 5 日窗口。10 个共同期内跌破低点即为再破，守住且期末收涨为止跌，其余为待定。
<select id="assets"><option value="all">当期在篮币</option><option value="legacy">固定前三币</option><option value="rising">63 日市场上涨</option><option value="falling">63 日市场下跌</option><option value="omit-BTC">剔除 BTC</option><option value="omit-ETH">剔除 ETH</option><option value="omit-SOL">剔除 SOL</option><option value="omit-HYPE">剔除 HYPE</option></select>
<section id="stop"></section>
<small>确认数按币种事件计，确认率先在同一日期等权，再跨日平均。低点后放量使用低点前后等长窗口。各分组日期可能相交。</small>
<h2>04　首日与持续反弹的区别</h2>
<select id="train"><option value="0">扩展训练</option><option value="504">滚动 504 期</option></select><select id="stage"><option value="all">全部合格日</option><option value="first">首次满足</option><option value="onset">去重首日</option><option value="later">持续日</option></select>
<section id="model"></section><small>完整模型与分解模型均含价格对照。主动方向简版只在基础模型上加入主动买卖差及其变化。持续日的预测从当日开始，不能视为同笔交易延迟后的利润。</small>
<h2>05　逐次查看反弹</h2><select id="coin"><option value="all">全部标的</option><option>BTC</option><option>ETH</option><option>SOL</option><option>HYPE</option></select><select id="flag"><option value="all">全部事件</option><option value="high">放量</option><option value="low">未放量</option></select>
<section id="events"></section>
<h2>06　稳健性</h2>全期。每格为通过项数 / 总数，分块检查使用两种块长。<section id="gates"></section>
<h2>判断与证据</h2>"""
JS="""
const $=k=>document.getElementById(k), pc=v=>v===''||v==null?'—':(100*Number(v)).toFixed(2)+'%',num=v=>v===''||v==null?'—':Number(v).toFixed(3);
function table(id,head,rows){$(id).innerHTML='<table><tr>'+head.split(' ').map(i=>'<th>'+i+'</th>').join('')+'</tr>'+rows.map(row=>'<tr>'+row.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</table>'}
const names={JF29:'新增与移出',JF30:'加入量价',JF31:'识别止跌',JF32:'转虚后收跌'};
function render(){
let [ph,block,horizon,grp,assets,train,stage,coin,flag]=['ph','block','n','grp','assets','train','stage','coin','flag'].map(k=>$(k).value),[n,g]=horizon.split(','),match=t=>t.phase===ph;
let a=D.compare.filter(t=>match(t)&&t.case==='expanding'),ci=k=>D.ci.find(r=>match(r)&&r.name===k&&r.block===block);
let lim=Math.max(.01,...a.flatMap(r=>[Math.abs(ci(r.name).lower),Math.abs(ci(r.name).upper)])),pos=u=>530+270*Number(u)/lim;
let b='<svg viewBox="0 0 970 236" role="img" aria-label="概率误差的相对改善与区间"><path d="M530 4V211" stroke="#728993"/>';
a.forEach((r,i)=>{let y=29+i*51,o=ci(r.name),z=pos(r.improve);b+='<text x="8" y="'+(y+6)+'">'+r.name+'　'+names[r.name]+'</text><rect fill="'+(r.improve>0?'#178077':'#bd542c')+'" x="'+Math.min(530,z)+'" y="'+(y-12)+'" width="'+Math.abs(530-z)+'" height="24"/><path d="M'+pos(o.lower)+' '+y+'H'+pos(o.upper)+'" stroke="#203849" stroke-width="2"/><circle fill="#133342" cx="'+z+'" cy="'+y+'" r="4"/><text x="862" y="'+(y+5)+'">'+pc(r.improve)+'</text>'});
$('bars').innerHTML=b+'<text x="239" y="227">'+pc(-lim)+'</text><text x="520" y="227">0%</text><text x="776" y="227">'+pc(lim)+'</text></svg>';
table('compare','研究 测试日期 原AUC 新AUC 原概率误差 新概率误差 相对改善 95%下界 95%上界',a.map(r=>[r.name,r.days,num(r.a0),num(r.a1),num(r.before),num(r.after),pc(r.improve),pc(ci(r.name).lower),pc(ci(r.name).upper)]));
table('strength','状态 事件 日期 收涨比例 平均收益 中位收益 平均最低 平均最高 剔除极值后',D.split.filter(r=>match(r)&&r.group===grp&&r.n===n&&r.g===g&&r.tag!=='bounce').map(r=>[({strong:'旺火',weak:'虚火',transition:'旺转虚',other:'此前旺火未转虚'})[r.tag],r.rows,r.dates,...['up','ret','median','low','high','exbig'].map(k=>pc(r[k]))]));
table('stop','条件 事件 日期 确认数 再破数 待定数 确认率 再破率 收益均值',D.bottom.filter(r=>match(r)&&r.subset===assets).map(r=>[({window:['未放量','放量'],low:['低点后未放量','低点后放量'],flow:['主动差未改善','主动差改善'],buy:['主动卖出占优或相等','主动买入占优']})[r.measure][r.above],r.rows,r.dates,r.stops,r.broke,r.rows-r.stops-r.broke,pc(r.chance),pc(r.breaks),pc(r.ret)]));
let set=D.flow.filter(r=>match(r)&&r.train===train&&r.test===stage&&r.fit==='all'),ref=set.find(r=>r.method==='base');
let labels={base:'基础',update:'新增移出',effort:'分解和量价效率',flow:'分解和主动方向',full:'完整',simple:'主动方向简版',age:'基础和持续时间',agefull:'完整和持续时间',rate:'历史发生率',taker:'分解和主动差',shift:'分解和主动差变化'};
table('model','止跌模型 日期 AUC 概率误差 相对基础改善 0.5界限准确率',set.map(r=>[labels[r.method],r.days,num(r.auc),num(r.brier),pc(1-r.brier/ref.brier),pc(r.hit)]));
let list=D.cases.filter(r=>(ph==='all'||(ph==='pre'?r.i<982:r.i>=982))&&(coin==='all'||r.name===coin)&&(flag==='all'||(flag==='high'?r.volume5>1:r.volume5<=1))).sort((a,b)=>b.i-a.i);
table('events','标的 信号日 终点 量比 低点后量比 主动差 未来10期 结果',list.map(r=>[r.name,r.day,r.end,num(r.volume5),num(r.volume),pc(r.active),pc(r.ret),Number(r.stop)?'止跌':Number(r.broke)?'再破':'待定']));
let cols={main:'主检验',blocks:'置信区间',neighbor:'邻域',year:'逐年',asset:'逐币',remove3:'去前三日',onset:'去重首日',quote:'近似名义量',penalty:'惩罚扰动',regular:'时钟'};
table('gates','检验 JF29 JF30 JF31 JF32',Object.keys(cols).map(k=>[cols[k],...Object.keys(names).map(t=>{let v=D.gates.find(r=>r.name===t&&r.gate===k);return v?v.pass_count+'/'+v.total+(v.passed==='1'?' ✓':' ×'):'—'})]));
}
for(let s of ['ph','block','n','grp','assets','train','stage','coin','flag'])$(s).onchange=render;render();"""
if __name__=='__main__':render()
