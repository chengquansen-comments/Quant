"""Portable, dependency-free SW04 dashboard. Reads only public aggregate CSVs."""
import csv
import json
from pathlib import Path

J01 = 'Z8.J01-vote-style25@0.1.0'
PREV = 'Z8.SW03-nursery@0.1.1'
FULL = 'Z8.SW02-return@0.1.0'
FOCUS = 'Z8.SW04-confirm5@0.1.0'
LABELS = {FOCUS: 'SW04 联合', J01: 'J01 原版', PREV: 'SW03 修正',
          'Z8.SW04-cash@0.1.0': 'SW04 同预留现金', FULL: '全部归还',
          'Z8.SW02-cash-J01@0.1.0': 'J01 同预留现金',
          'Z8.SW04-delay-cash03@0.1.0': 'SW03 延迟现金',
          **{'Z8.SW04-'+k+'@0.1.0': v for k, v in (
              ('exit-first', '先退后建'), ('release5', '仅释放预留'), ('paper5', '仅培育'),
              ('six', '保留六项'), ('instant', '当日释放'), ('no-idle', '全退被动'),
              ('look4', '确认 4 日'), ('look6', '确认 6 日'), ('keep3', '记忆 3 日'), ('keep7', '记忆 7 日'))}}
CASES = {'normal': '主窗复利', 'fixed': '固定规模', 'native': '原生合约',
         'lag1': '单次延迟', 'delay': '历史延迟', 'half': '核心减仓半成交',
         'stuck': '轮换卖出受阻', 'thin': '成交量减半', 'cross5': '穿价 5 基点',
         'thirdhalf': '第三仓部分减持', 'overlap': '新旧仓重叠'}


def _rows(folder, name, fields):
    path = folder / (name + '.csv')
    if not path.exists() and name not in ('metrics', 'recovery'):
        return []
    with path.open(encoding='utf-8-sig', newline='') as src:
        cols = ('cost scenario key ' + fields).split()
        return [{field: row.get(field, '') for field in cols}
                for row in csv.DictReader(src)
                if row['cost'] in ('main', 'stress') and row['scenario'] in CASES
                and row['key'] in LABELS
                and (name != 'recovery' or row['slice'] == 'all')]


def build(run, dest):
    run, dest = Path(run), Path(dest)
    data = dict(
        base=J01, prev=PREV, full=FULL, focus=FOCUS, labels=LABELS, cases=CASES,
        metrics=_rows(run, 'metrics', 'start end n cagr dd multiple calmar es turn reserve pressure gas third'),
        recovery=_rows(run, 'recovery', 'leg n target_gap actual_gap worse_target_J01 worse_J01 worse_return model'),
        causes=_rows(run, 'cause_summary', 'ref stage leg n worse better worse_1bp reserve_higher '
                     'both_zero same_targets target_worse target_equal target_better peak peak_day'),
        buckets=_rows(run, 'cause_buckets', 'ref stage leg bucket n worse worse_1bp worse_sum'),
        bounds=_rows(run, 'bound_summary', 'leg window cohort n actual_gap floor_R floor_OG floor_O floor_G '
                     'positive_O worse_J01_O'))
    if not any(r['key'] == FOCUS for r in data['metrics']):
        raise ValueError('Missing SW04 primary path')
    payload = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    curves = ''.join(f'<path d="M0 {i+60} Q85 {i+145} 190 {i+46} T430 {i+25}"/>'
                     for i in range(-85, 126, 8))
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(PAGE.replace('__WAVE__', curves).replace('__DATA__', payload).encode('utf-8'))


PAGE = r"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SW04 · 双核心恢复与第三仓培育</title>
<style>
*{box-sizing:border-box}
:root{--ink:#0f3836;--teal:#056f6c;--dim:#536d68;--line:#d9e4dd;--amber:#a85528}
body{margin:0;color:var(--ink);background:#f1f4ef;font:15px/1.68 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
header{color:white;background:#0b3736}
header>div,main,nav>div{max-width:1170px;margin:auto;padding:0 28px}
header>div{position:relative;isolation:isolate;overflow:hidden;padding-block:28px 33px}
header svg{position:absolute;z-index:-1;right:-35px;top:0;width:400px;height:100%}
header p{color:#c6dfd7}
.kicker,.sub{font-weight:650;letter-spacing:.11em;font-size:12px;color:#aedccc}
.sub{color:var(--teal);margin-bottom:5px}
h1,h2,h3{margin:0;line-height:1.38;letter-spacing:-.025em}
h1{font-size:clamp(26px,3.8vw,42px);margin-top:8px}
h2{font-size:23px}h3{font-size:17px}
p{margin:9px 0 0}small,.note,footer{font-size:13px;color:var(--dim)}
nav{background:#fff;border-bottom:1px solid var(--line)}
nav>div,.flex,.filters,.tabs{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
nav>div,.flex{justify-content:space-between}
nav>div{padding-block:14px}
.tabs{gap:4px;background:#edf2ef;border-radius:10px;padding:4px}
button,select{font:inherit;font-size:14px;font-weight:600;border:0;cursor:pointer;padding:6px 13px;border-radius:7px;background:none;color:var(--ink)}
button:hover{background:#dbe9e5}button[aria-pressed=true]{background:var(--ink);color:white}
button:disabled{opacity:.45;cursor:default}
select{max-width:100%;border:1px solid #b8c9c2;background:white}
section{margin:24px auto;border:1px solid var(--line);background:white;border-radius:18px;padding:24px 27px}
.stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:18px 0}
.stats div{padding:15px 16px;background:#ebf4ef;border-radius:12px}
.stats b{display:block;font-size:clamp(21px,2.5vw,29px);line-height:1.42;margin-block:3px}
.stats small{display:block}
.sheet{overflow-x:auto;margin:16px 0 9px}
table{width:100%;border-collapse:collapse;font-size:14px;white-space:nowrap;text-align:right}
th,td{padding:10px 12px;border-bottom:1px solid #eaf0ec}
th{font-size:13px;background:#f3f6f4;color:var(--dim);font-weight:600}
td:first-child,th:first-child{text-align:left;font-weight:650;position:sticky;left:0;z-index:1}
td:first-child{background:white}
tr.focus td{background:#e9f4ef;color:var(--teal);font-weight:650}
tr:last-child td{border:0}
.pos{color:var(--teal)}.neg{color:#a4472b}
.filters{margin-block:15px;gap:12px;font-size:14px}
.call{border-left:3px solid #d69c57;background:#fbf6ea;padding:12px 16px;margin-top:15px;font-size:14px}
summary{cursor:pointer;color:var(--teal);font-size:14px;font-weight:600}
details{margin-top:16px}
.divider{margin-top:21px;padding-top:19px;border-top:1px solid var(--line)}
.bars{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:17px;margin-top:18px}
.bars article{border-left:1px solid var(--line);padding-left:16px}.bars article:first-child{border:0;padding-left:0}
.line{display:grid;grid-template-columns:64px auto 78px;align-items:center;gap:6px;margin-top:12px;font-size:13px}
.line b{text-align:right}.rail{height:10px;background:#edf1ee;border-radius:4px;overflow:hidden}
.rail i{display:block;height:100%;background:var(--teal)}.rail .gold{background:#d79951}
footer{margin:10px 0 36px}
@media(max-width:820px){
main,nav>div,header>div{padding-inline:14px}header svg{opacity:.18}
nav>div,.flex{gap:10px}
section{padding:18px 15px;margin:16px 0;border-radius:14px}h2{font-size:20px}
.stats{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.stats div{padding:10px 12px}
button,select{font-size:13px;padding:6px 9px}th,td{padding:8px 10px}
.bars{grid-template-columns:1fr}.bars article{border:0;padding-left:0}
}
@media print{header{print-color-adjust:exact}button[aria-pressed=false]{display:none}section{break-inside:avoid}.sheet{overflow:visible}th,td{padding:6px}}
</style></head>
<body><header><div>
<svg viewBox="0 0 400 180" aria-hidden="true" fill="none" stroke="#72baab" opacity=".46">__WAVE__</svg>
<div class="kicker">Z8.SW04-confirm5@0.1.0　 /　 历史模拟 · 只读</div>
<h1>双核心恢复与第三仓培育</h1>
<p>追踪复利、预留和逐日缺口，检验连续确认后再试仓的代价。</p>
</div></header>
<nav><div>
<div class="tabs" id="cost" role="group" aria-label="成本"><button value="main">主成本</button><button value="stress">压力成本</button></div>
<label>账本与情景　<select id="scenario"></select></label>
<span class="note" id="period" aria-live="polite"></span>
</div></nav>
<main>
<section>
<div class="sub">01　组合结果</div><h2>SW04 联合版与同情景 J01</h2>
<div id="cards" class="stats" aria-live="polite"></div>
<p id="scope" class="note"></p>
<div id="metrics"></div>
<p class="note">终值差按本行终值倍数除以同情景 J01 的倍数再减一。最大回撤按日历净值，Calmar 按共同收盘，尾损为最差 5% 共同期的平均损失。预留为期均占权益比例。</p>
<details><summary>单项、邻域与各版本标识</summary><div id="extras"></div>
<p class="note">先退后建用来检查跨标的换仓限制。仅释放预留、仅培育与联合版均保留该约束。六项对照不含天然气。同预留现金版沿用相应预留与有效增强申请，复利下账户权益、限额与核心成交仍可能不同。</p><div id="codes" class="note"></div></details>
</section>
<section>
<div class="flex"><div><div class="sub">02　核心恢复</div><h2>按同一新增需求比较缺口</h2></div>
<div class="tabs" id="leg" role="group" aria-label="核心仓位"><button value="crypto">加密</button><button value="V7">V7 半导体</button></div></div>
<p class="note">核心仓选择同时作用于下方三个分析区。仅看该仓许可总名义上升且全部归还版有正向新增需求的决策日。各腿未到位额以该腿需求为上限，缺口率按累计需求加权。</p>
<div class="bars" id="bars" aria-live="polite"></div>
<div id="recovery"></div><p class="note" id="proxy"></p>
<p class="note">恶化按当日未到位额比对照多出期初权益的 1e−8 以上统计。库存按信号锚价核算至下一共同收盘。较小的平均缺口不能保证每次都及时恢复。</p>
</section>
<section>
<div class="sub">03　目标缺口的乐观下界</div><h2 id="boundHeading">只退被动预留能否消除目标缺口？</h2>
<div class="filters"><label>决策年份　<select id="year"></select></label>
<label>原有第三仓　<select id="cohort"><option value="all">全部日期</option><option value="old_zero">旧仓为零</option><option value="old_positive">仍有旧仓</option></select></label></div>
<div id="bounds"></div><p class="note">每个版本按自己的旧仓分类，选子样本后各行的日期与分母可能不同。末列为仅锁旧仓时下界仍高于 J01 实测目标缺口的日数。</p>
<details><summary>如何解释四种下界</summary>
<p>保持当日信号与前日获准倍率不变。先保留全部预留，再假设退还所有被动预留，锁定旧仓与目标的较大值。另列两个独立假设，分别为取消一切新增而继续锁定旧仓，以及假设此前没有旧仓但保留原目标。这两种假设不能相加。</p>
<p class="note">若仍有预留，则无新增 351 申请，前期增强按原规则回落，风险限制只能进一步收紧。若预留为零，宽松取零缺口。下界只刻画当日目标约束，不能当作实际可回收现金、模拟成交或完整反事实路径。</p></details>
</section>
<section>
<div class="sub">04　恶化日拆解</div><h2 id="causeHeading">目标与库存在哪些日子分化？</h2>
<div class="filters">
<label>观察版本　<select id="version"></select></label>
<label>对照　<select id="ref"></select></label>
<div class="tabs" id="stage" role="group" aria-label="缺口阶段"><button value="inventory">期末库存</button><button value="target">许可目标</button></div></div>
<div id="causeCards" aria-live="polite"></div>
<div id="breakdown"></div><div id="buckets"></div>
<p class="note">按当日额外预留分类。未超过对照单列，超过时依次判断是否仍有被动预留、旧仓是否高于目标，否则计入目标。每个日期只进一类。累计恶化额为各期占期初权益比例的正差之和。</p>
<p class="call">同一目标也可能出现不同成交。历史权益、原有持仓、保证金分档和成交条件都可能影响库存缺口。分类说明哪些现象同时出现，不能据此认定因果。</p>
</section>
<footer>基线 Z8.J01-vote-style25@0.1.0　·　SW03 修正版 Z8.SW03-nursery@0.1.1。主 / 压采用原 10 / 30 基点、加密成交量参与率 1% / 0.5%。使用旧日线时钟，不回填新规则。未覆盖的分析标为“—”。已见历史仅供研究，保留原验收限制，无实盘权限。</footer>
</main>
<script>
const D=__DATA__, $=id=>document.getElementById(id);
const state={cost:'main',scenario:'normal',leg:'crypto',stage:'inventory'};
const ids=Object.keys(D.labels), major=ids.slice(0,7), trio=[D.focus,D.base,D.prev];
const valid=x=>x!==''&&x!==undefined&&x!==null&&Number.isFinite(+x);
const fmt=(x,d=0)=>valid(x)?Number(x).toLocaleString('zh-CN',{minimumFractionDigits:d,maximumFractionDigits:d}):'—';
const pct=x=>valid(x)?fmt(x*100,2)+'%':'—';
const sign=(x,unit='%')=>valid(x)?(x>0?'+':'')+fmt(x*100,2)+unit:'—';
function delta(a,b,rev=false){
 if(!valid(a)||!valid(b))return '—';
 const x=a-b, c=x===0?'':(rev?x<0:x>0)?'pos':'neg';
 return '<span class="'+c+'">'+sign(x,' 点')+'</span>';
}
const rel=(a,b)=>valid(a)&&+b>0?a/b-1:null;
const pick=(rows,k)=>rows.find(r=>r.key===k);
const rows=k=>D[k].filter(r=>r.cost===state.cost&&r.scenario===state.scenario&&(!r.leg||r.leg===state.leg));
const empty=s=>'<p class="call">—　'+s+'</p>';
const name=()=>state.leg==='V7'?'V7 半导体':'加密';
const proxy=()=>state.leg==='V7'&&state.scenario!=='native';
function cards(items){return '<div class="stats">'+items.map(([a,b,c])=>'<div><small>'+a+'</small><b>'+b+'</b><small>'+c+'</small></div>').join('')+'</div>'}
function table(labels,body){
 if(!body.length)return empty('该情景未提供这组数据。');
 return '<div class="sheet"><table><thead><tr>'+labels.map(l=>'<th scope="col">'+l+'</th>').join('')+'</tr></thead><tbody>'+
 body.map(r=>'<tr class="'+(r[0]===D.labels[D.focus]?'focus':'')+'">'+r.map(c=>'<td>'+c+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
}
function options(id,labels,fallback){
 const sel=$(id),prior=sel.value;
 sel.replaceChildren();
 for(const [value,text] of Object.entries(labels))sel.add(new Option(text,value));
 sel.value=Object.hasOwn(labels,prior)?prior:Object.hasOwn(labels,fallback)?fallback:Object.keys(labels)[0]||'';
 sel.disabled=Object.keys(labels).length===0;
}
function performance(){
 const data=rows('metrics'), joint=pick(data,D.focus)||{}, base=pick(data,D.base)||{};
 const c=state.scenario;
 $('period').textContent=joint.start&&joint.end?joint.start+' 至 '+joint.end+' · '+joint.n+' 期':'—';
 $('cards').innerHTML=cards([['净年化',pct(joint.cagr),'较 J01 '+delta(joint.cagr,base.cagr)],
 ['最大日历回撤',pct(joint.dd),'较 J01 '+delta(joint.dd,base.dd,true)],
 ['终值倍数',fmt(joint.multiple,2),'较 J01 '+sign(rel(joint.multiple,base.multiple))],
 ['平均预留',pct(joint.reserve),'J01 为 '+pct(base.reserve)]]);
 const desc=c==='native'?'7.5 万 U 固定规模原生合约模拟。仅 94 期，年化易受短窗影响，宜同时看终值和回撤。':
 (c==='fixed'?'7.5 万 U 每期归位，库存连续。终值按净收益复合成指数。':'10 万 U 起统一账户复利。')+
 '长窗 V7 采用日净序列，第三仓用开盘代理，未计入原生第三仓资金费。';
 $('scope').textContent=desc+({delay:'保留历史报价分类和波动的额外移位，现金按有效增强申请回灌。',lag1:'消除历史报价分类和波动的第二次移位，V7 净序列未移位。'}[c]||'');
 const render=ks=>table(['组合','净年化','最大回撤','终值倍数','较 J01 终值差','Calmar','尾损','预留'],
   ks.map(k=>pick(data,k)).filter(Boolean).map(r=>[D.labels[r.key],pct(r.cagr),pct(r.dd),fmt(r.multiple,2),sign(rel(r.multiple,base.multiple)),fmt(r.calmar,2),pct(r.es),pct(r.reserve)]));
 $('metrics').innerHTML=render(major);
 $('extras').innerHTML=render(ids.slice(7));
 $('codes').innerHTML=ids.filter(k=>pick(data,k)).map(k=>D.labels[k]+'　'+k).join('<br>');
}
function recovery(){
 const data=rows('recovery');
 function bar(title,x,cls){
  return '<div class="line">'+title+'<div class="rail"><i class="'+cls+'" style="width:'+(valid(x)?Math.min(100,100*x):0)+'%"></i></div><b>'+pct(x)+'</b></div>';
 }
 $('bars').innerHTML=trio.map(k=>{
    const r=pick(data,k)||{};
    return '<article><h3>'+D.labels[k]+'</h3>'+bar('目标缺口',r.target_gap,'')+bar('库存缺口',proxy()?null:r.actual_gap,'gold')+'</article>';
 }).join('');
 $('recovery').innerHTML=table(['版本','样本日','目标缺口','库存缺口','目标较 J01 恶化日','库存较 J01 恶化日','库存较归还版恶化日'],
 ids.slice(0,12).map(k=>pick(data,k)).filter(Boolean).map(r=>[D.labels[r.key],fmt(r.n),pct(r.target_gap),pct(proxy()?null:r.actual_gap),fmt(r.worse_target_J01),fmt(proxy()?null:r.worse_J01),fmt(proxy()?null:r.worse_return)]));
 $('proxy').textContent=name()+' · '+(proxy()?'长窗只支持模型目标，库存及其恶化日留空。':'目标与期末持仓分列。')+' 图条使用 0 至 100% 的固定刻度。';
}
function bounds(){
 const data=rows('bounds');
 $('boundHeading').textContent=name()+' · 取消新增后，旧仓仍锁住多少额度？';
 const years=[...new Set(data.map(r=>r.window))];
 const labels={};for(const yr of years)labels[yr]=yr==='all'?'全窗':yr+' 年';
 options('year',labels,'all');
 $('cohort').disabled=!data.length;
 const choice=data.filter(r=>r.window===$('year').value&&r.cohort===$('cohort').value);
 $('bounds').innerHTML=data.length?table(['版本','样本日','实际目标缺口','保留原预留','仅退被动','仅锁旧仓','假设旧仓为零','仅锁旧仓仍差于 J01'],
 ids.map(k=>pick(choice,k)).filter(Boolean).map(r=>[D.labels[r.key],fmt(r.n),pct(r.actual_gap),pct(r.floor_R),pct(r.floor_OG),pct(r.floor_O),pct(r.floor_G),fmt(r.worse_J01_O)])):
 empty('只对已提供下界表的主窗复利或固定规模情景展示结果。');
}
function causes(){
 const data=rows('causes');
 $('causeHeading').textContent=name()+' · 目标与库存在哪些日子分化？';
 const versions=ids.filter(k=>pick(data,k));
 options('version',Object.fromEntries(versions.map(k=>[k,D.labels[k]])),D.focus);
 const key=$('version').value;
 const refs=[D.base,D.full].filter(k=>data.some(r=>r.key===key&&r.ref===k));
 options('ref',Object.fromEntries(refs.map(k=>[k,D.labels[k]])),D.base);
 const ref=$('ref').value;
 const test=r=>r.key===key&&r.ref===ref;
 const candidates=data.filter(test), stages=candidates.map(r=>r.stage);
 const stage=stages.includes(state.stage)?state.stage:stages[0];
 for(const el of $('stage').children){
   el.disabled=!stages.includes(el.value);
   el.setAttribute('aria-pressed',String(el.value===stage));
 }
 const r=candidates.find(q=>q.stage===stage);
 $('breakdown').innerHTML='';$('buckets').innerHTML='';
 if(!r){$('causeCards').innerHTML=empty('当前情景未提供逐日恶化拆解。');return}
 $('causeCards').innerHTML=cards([['缺口恶化日',fmt(r.worse),'共 '+fmt(r.n)+' 个恢复日'],['恶化至少 1 基点',fmt(r.worse_1bp),'按当日期初权益'],
 ['双方预留均为零',fmt(r.both_zero),'仅统计恶化日'],['本仓目标相同',fmt(r.same_targets),'仅统计恶化日']]);
 $('breakdown').innerHTML=(stage==='inventory'?'<p class="note">库存缺口恶化时，目标缺口更差 '+fmt(r.target_worse)+' 日、持平 '+fmt(r.target_equal)+' 日、改善 '+fmt(r.target_better)+' 日。双方零预留与目标相同可能重叠。</p>':'<p class="note">正在比较目标缺口，不推断真实退出或库存情况。</p>')+
 (r.peak_day?'<p class="note">单日最大恶化出现在 '+r.peak_day+'，占期初权益 '+pct(r.peak)+'。</p>':'');
 const buckets={no_excess:'预留未超过对照',old:'旧仓高于目标',goal:'目标占用',passive:'仍有被动预留'};
 $('buckets').innerHTML=table(['预留分类','样本日','恶化日','恶化至少 1 基点','累计恶化额'],
 rows('buckets').filter(q=>test(q)&&q.stage===stage).map(q=>[buckets[q.bucket],fmt(q.n),fmt(q.worse),fmt(q.worse_1bp),pct(q.worse_sum)]));
}
function refresh(){
 const series=D.metrics.filter(r=>r.key===D.focus);
 if(!series.some(r=>r.cost===state.cost))state.cost=series[0].cost;
 for(const k of ['cost','leg'])for(const el of $(k).children){
   el.setAttribute('aria-pressed',String(el.value===state[k]));
   if(k==='cost')el.disabled=!series.some(r=>r.cost===el.value);
 }
 options('scenario',Object.fromEntries(Object.entries(D.cases).filter(([value])=>series.some(r=>r.scenario===value&&r.cost===state.cost))),'normal');
 state.scenario=$('scenario').value;
 performance();recovery();bounds();causes();
}
for(const k of ['cost','leg','stage'])for(const b of $(k).children)b.onclick=()=>{state[k]=b.value;refresh()};
for(const id of ['scenario','year','cohort','version','ref'])$(id).onchange=refresh;
refresh();
</script></body></html>
"""

