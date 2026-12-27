"""Offline SV04-SV06 dashboard."""
from pathlib import Path
import csv,json
H=Path(__file__).resolve().parent
if (H/'gap').exists():gap,single,combo=H/'gap',H/'single',H/'combo';cat=H/'catalog'
else:
    root=H.parents[1]/'data/local/soxs_template/research'
    gap,single,combo=(root/('z8-sv'+x+'_20261227')for x in ('04','05','06-r2'))
    cat=root.with_name('backtest_catalog')/combo.name
def read(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
def build(dest):
    d=dict(tail=read(gap/'tail.csv'),pay=read(gap/'payoff.csv'),orders=read(single/'sizes.csv'),roles=read(combo/'roles.csv'))
    for k,r in [('v',single),('j',combo)]:
        d[k]=[x for x in read(r/'metrics.csv') if x.get('window','main')=='main' and x['case'] in ('normal','native','fixed','half','stuck','thin','cross5','overlap','delay','lag')]
    d['events']=sorted(read(gap/'daily.csv'),key=lambda z:float(z['net']))
    d['events']=[q for c in ('main','stress')for q in [z for z in d['events'] if z['cost']==c][:8]]
    d['orders']=[x for x in d['orders']if any(t in x['key']for t in ['-flow@','-trim@','-add@'])]
    dest.parent.mkdir(exist_ok=True,parents=True)
    dest.write_bytes(HTML.replace('__DATA__',json.dumps(d,ensure_ascii=False,separators=(',',':'))).encode())
HTML="""<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>半导体仓 · 从开盘损失到维护订单</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f2f4ef;color:#193b3c;font:15px/1.65 system-ui,'Microsoft YaHei',sans-serif;font-variant-numeric:tabular-nums}
header{background:#0b3638;color:#fff}main,.wrap{max-width:1120px;padding:0 22px;margin:auto}header .wrap{padding-block:32px;background:repeating-linear-gradient(115deg,transparent 0 23px,#57999640 24px 25px) right/25% 100% no-repeat}
h1,h2,h3,p{margin:0 0 10px}h1{font-size:clamp(24px,4.3vw,38px);line-height:1.3}h2{font-size:22px}h3{font-size:16px}small,.note{font-size:13px;color:#516969}header small{color:#b6e4d5;letter-spacing:1px}header p{max-width:690px;margin:0}nav{background:white;border-bottom:1px solid #d3ded8}
nav .wrap,.row{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}nav .wrap{padding-block:14px}
button,select{font:inherit;color:inherit;border:1px solid #b2cbc3;border-radius:7px;background:#fff;padding:6px 11px;cursor:pointer}
button[aria-pressed=true]{background:#106763;border-color:#106763;color:white}section{background:white;margin:20px 0;padding:23px 25px;border-radius:14px;border:1px solid #dce3df}
.badge{font-size:13px;color:#08716a;font-weight:700;letter-spacing:1px}.cards{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:14px 0}
.cards>div{background:#e8f3ef;padding:14px;border-radius:10px}.cards b{display:block;font-size:clamp(18px,2.35vw,27px);white-space:nowrap}
.sheet{overflow:auto;margin:14px 0 18px}table{border-collapse:collapse;width:100%;text-align:right;white-space:nowrap}th,td{padding:9px 11px;border-bottom:1px solid #e3e9e6;font-size:14px}th{font-size:13px;color:#56716e;background:#f3f6f4}
td:first-child,th:first-child{text-align:left}tr.pick{background:#e6f5ee;font-weight:650}.pos{color:#087568}.neg{color:#a54424}
.alert{background:#fcf6eb;padding:12px 16px;border-left:4px solid #cb8c48;margin:16px 0}summary{cursor:pointer;color:#08716a;font-weight:600}
.bar{display:grid;grid-template-columns:100px 1fr 80px;align-items:center;gap:10px;margin:10px 0}.bar b{text-align:right}.bar span{height:14px;background:#e6eeea;border-radius:4px;overflow:hidden}.bar i{display:block;height:100%;background:#0c7d71}footer{padding:10px 5px 30px}
@media(max-width:720px){section{padding:16px 12px}.wrap,main{padding-inline:12px}.cards{grid-template-columns:1fr 1fr;gap:7px}.cards>div{padding:10px}h2{font-size:19px}select,button{font-size:13px}.bar{grid-template-columns:82px 1fr 60px;gap:5px;font-size:13px}}
</style><body><header><div class="wrap"><small>SV04 · SV05 · SV06　 /　 历史研究</small><h1>半导体仓的风险与维护成本</h1><p>把开盘前后的损失分开，再追踪同档维护单从 V7 到三仓组合的影响。</p></div></header>
<nav><div class="wrap"><div id="cost"><button value="main">主成本</button> <button value="stress">压力成本</button></div>
<label>规则　<select id="rule"><option value="flow">联合调整</option><option value="add">仅少加</option><option value="trim">仅少减</option></select></label><span class="note">2021-10-06 至 2026-12-10 · 1,300 期</span></div></nav>
<main><section><div class="badge">01　土与金　 /　 原 V7 独立仓</div><h2>最差 65 期，损失发生在什么时候？</h2><div id="tails" class="cards"></div><div id="parts"></div>
<p class="note">按全期收益挑选最差 5%。拆分点是外层开盘调资之前，已含部分盘前成交、资金费与借款。两部分都除以前收权益，条形表示损失份额。</p>
<details><summary>查看最差的 8 个交易期</summary><div id="events"></div></details>
<div class="row" style="margin-top:18px"><h3>超损保护最多承担多少每期成本？</h3><label>损失起赔线　<select id="strike"><option>3%</option><option selected>5%</option><option>7.5%</option><option>10%</option></select></label></div>
<div id="pay"></div><p class="alert">假设每个共同期都能按账本超损额精确获得给付。成本为复利打平上限，单位是每期权益基点。三个时段分别测算，不得相加。未取得真实期权报价，不能解释为可交易收益。</p></section>
<section><div class="badge">02　木与火　 /　 SV05 独立仓</div><h2>改变同档维护，净收益能否增加？</h2><div class="cards" id="single"></div><div id="singleTable"></div>
<p class="note">只在原有长腿同标的、同档、无余单的普通订单上缩量。保留原减仓保护、退出、特殊恢复和开盘限额。名义与净值连续重算。</p>
<details><summary>查看修改过的委托</summary><div id="orders"></div></details></section>
<section><div class="badge">03　水与复利　 /　 SV06 完整组合</div><div class="row"><h2>传导到三仓后，留下多少增量？</h2><label>账本　<select id="mode"><option value="normal">10 万 U 复利</option><option value="fixed">7.5 万 U 归位</option><option value="native">94 期原生合约</option></select></label></div>
<div id="portfolio" class="cards"></div><div id="combo"></div><div id="attr"></div>
<p class="note">相对差以同成本同账本的原版为基准，1 基点为 0.01%。原生短窗优先看累计收益。对数贡献可加。原有资金保护日程与上游份额冻结，核心、调拨与执行按新的路径复算。长窗 V7 为净收益及目标代理。</p>
<details><summary>核对单项、邻域与压力</summary><div id="all"></div><div id="stress"></div></details>
</section><footer class="note">三轮均为已见历史，只有研究权限。原 J01 及 V7 不变。未通过项和前瞻缺口保留在研究报告里。</footer></main>
<script>
const D=__DATA__,el=id=>document.getElementById(id);let cost='main';
const f=(x,d=2)=>x==null||x===''?'—':(+x).toFixed(d),p=(x,d=2)=>x==null||x===''?'—':f(100*x,d)+'%',bp=x=>f(x*10000,Math.abs(x*10000)<.005 && x!=0 ? 4 : 2);
const sign=(x,s='')=>'<span class="'+(x>0?'pos':x<0?'neg':'')+'">'+(x>0?'+':'')+bp(x)+s+'</span>';
const cards=(id,arr)=>el(id).innerHTML=arr.map(([n,v,t])=>'<div><small>'+n+'</small><b>'+v+'</b><small>'+t+'</small></div>').join('');
const table=(id,head,rows)=>el(id).innerHTML='<div class="sheet"><table><thead><tr>'+head.map(t=>'<th>'+t+'</th>').join('')+'</tr></thead><tbody>'+rows.map(([sel,...cells])=>'<tr class="'+(sel?'pick':'')+'">'+cells.map(a=>'<td>'+a+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
const sub=k=>D[k].filter(x=>x.cost===cost);
const label=k=>({flow:'联合调整',trim:'仅少减',add:'仅少加',base:'原版'})[k]||k;
function code(r){return r.key.startsWith('soxs')||r.key.includes('J01-vote')?'base':r.key.split('@')[0].split('-')[1]}
function refresh(){
 for(const b of el('cost').children)b.setAttribute('aria-pressed',b.value===cost);
 const mode=el('mode').value,rule=el('rule').value;
 const t=sub('tail').find(x=>x.window==='all');
 cards('tails',[['平均损失',p(t.loss),'选定尾部样本'],['开盘调资前',p(t.before),'占前收权益'],['开盘调资后',p(t.after),'占前收权益'],['开盘前盈利',t.before_positive+' 期','全期最终落入尾部']]);
 el('parts').innerHTML=['before','after'].map((k,i)=>'<div class="bar"><em>'+(i?'调资后':'调资前')+'</em><span><i style="width:'+100*t[k]/t.loss+'%;background:'+(i?'#c7813b':'#0c7d71')+'"></i></span><b>'+p(t[k]/t.loss,1)+'</b></div>').join('');
 table('events',['期末','调资前','调资后','合计'],sub('events').map(r=>[false,r.day,p(r.before),p(r.after),p(r.net)]));
 table('pay',['保护区间','触发期数','打平成本','撤最大一次','撤前三次'],sub('pay').filter(q=>q.window==='all'&&Math.abs(+q.threshold*100-parseFloat(el('strike').value))<1e-9).map(q=>[q.clock==='whole',({before:'开盘前',whole:'整期',after:'开盘后'})[q.clock],q.hits,f(q.break_even_bp,3),f(q.omit1_bp,3),f(q.omit3_bp,3)]));
 const get=(k,tag)=>sub(k).filter(q=>q.case===tag);
 const pick=rs=>rs.find(q=>code(q)===rule);
 const group=rs=>rs.filter(q=>['base','flow','add','trim'].includes(code(q)));
 const one=get('v','normal'),s=pick(one);
 cards('single',[['净年化',p(s.cagr),'独立 V7'],['相对终值',sign(s.relative),'基点'],['改动日期',s.changed_days+' 日',s.changed+' 笔原意图'],['最长水下',s.underwater+' 期','共同收盘']]);
 const line=q=>[code(q)===rule,label(code(q)),p(q.cagr),p(q.dd,3),f(q.multiple,3),sign(q.relative),f(q.calmar,4),f(q.turn,3)];
 const head=['规则','净年化','最大回撤','终值倍数','终值差 bp','Calmar','年换手倍数'];
 table('singleTable',head,group(one).map(line));
 table('orders',['信号日','原交易日','工具','方向','原量占持仓','暂缓占持仓'],sub('orders').filter(q=>code(q)===rule).map(q=>[false,q.signal,q.day,q.asset,q.side==='add'?'加风险':'减风险',p(q.requested),p(q.withheld)]));
 const multi=get('j',mode),j=pick(multi),y=pick(get('roles',mode));
 cards('portfolio',[[mode==='native'?'累计收益':'净年化',p(mode==='native'?j.multiple-1:j.cagr),'相同本金和成本'],['相对终值',sign(j.relative),'基点'],['目标差异日',j.missing_days+' 日','含权益和持仓漂移'],['谷后三期',sign(y.recovery3),'平均贡献差 · 基点']]);
 table('combo',head,group(multi).map(line));
 table('attr',['净对数差 · bp','加密','半导体','第三仓','合计'],[[true,'相对 J01',sign(j.crypto_log),sign(j.v7_log),sign(j.third_log),sign(Math.log1p(+j.relative))]]);
 table('all',head,get('j','normal').map(line));
 table('stress',head,sub('j').filter(q=>code(q)===rule&&['lag','delay','overlap','thin','cross5','stuck','half'].includes(q.case)).map(q=>{let v=line(q);v[1]=({lag:'状态延迟',delay:'修正延迟',thin:'成交量减半',cross5:'多穿价5基点',stuck:'轮换受阻',overlap:'新旧重叠',half:'维护减半'})[q.case];return v}));
}
for(const b of el('cost').children)b.onclick=()=>{cost=b.value;refresh()};
for(const n of ['rule','mode','strike'])el(n).onchange=refresh;refresh()
</script></body></html>"""
if __name__=='__main__':build(cat/'SV04-06.html')

