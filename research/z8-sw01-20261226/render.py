"""Render SW01 offline from the sealed CSVs. Python standard library only."""
import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
if (HERE / "run").is_dir():
    RUN, DEST = HERE / "run", HERE / "catalog"
else:
    base = HERE.parents[1] / "data/local/soxs_template"
    RUN, DEST = (base / d / "z8-sw01_20261226" for d in ("research", "backtest_catalog"))


def inputs():
    sealed = json.loads((RUN / "results.json").read_bytes())["artifacts_sha256"]
    data = {}
    for name in ("water", "coverage", "attribution", "assets", "cycle", "events"):
        p = RUN / (name + ".csv")
        assert hashlib.sha256(p.read_bytes()).hexdigest() == sealed[p.name]
        with p.open(encoding="utf-8-sig", newline="") as f:
            data[name] = [r for r in csv.DictReader(f)
                          if r.get("window") in ("pre", "post", "all")
                          and r.get("q", "0.9") == "0.9" and r.get("fast", "21") == "21"]
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")


HTML = r"""<!doctype html>
<html lang="zh-CN"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>J01 三仓观察 · 储备与生长</title>
<style>
*{box-sizing:border-box}
:root{--navy:#103936;--sea:#087773;--sand:#ac632c;--rust:#ad4539;--line:#dbe3df;--soft:#526d6b}
body{margin:0;background:#f4f5ef;color:var(--navy);font:15px/1.65 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
main,header>div,nav>div{max-width:1140px;margin:auto;padding:0 28px}
header{background:#0b3736;color:#fffef8}
header>div{padding-block:30px 34px;position:relative;isolation:isolate;overflow:hidden}
header svg{position:absolute;right:-40px;top:0;width:430px;height:100%;z-index:-1}
header p{color:#c4dfd6;margin:0}
h1,h2,h3{margin:0;line-height:1.35;letter-spacing:-.02em}
h1{font-size:clamp(26px,4vw,43px);margin:10px 0}
h2{font-size:23px}h3{font-size:17px}
small,.note,footer{font-size:13px;color:var(--soft)}
.kicker{font-size:12px;letter-spacing:.13em;font-weight:700;color:#abd8c7}
nav{background:white;border-bottom:1px solid var(--line)}
nav>div,.flex,.tabs{display:flex;align-items:center;gap:14px;flex-wrap:wrap;justify-content:space-between}
nav>div{padding-block:15px}
.tabs{gap:3px;background:#edf1ed;border-radius:10px;padding:4px;justify-content:flex-start}
button{color:var(--soft);font:inherit;font-weight:600;border-radius:7px;cursor:pointer;background:none;border:0;padding:6px 14px;font-size:14px}
button:hover{background:#dce9e4}button[aria-pressed=true]{background:var(--navy);color:white}
button:focus-visible,summary:focus-visible{outline:3px solid #ecaa42}
section{margin:26px auto;border-radius:18px;background:white;border:1px solid var(--line);padding:26px 28px}
.eyebrow{font-size:12px;letter-spacing:.12em;color:var(--sea);font-weight:700;margin-bottom:6px}
.flex{gap:12px}
p{margin:.65em 0 0}
#period{font-size:13px;color:var(--soft)}
.grid{display:grid;grid-template-columns:1.25fr 1fr;gap:25px;margin:20px 0}
.big{font-size:42px;letter-spacing:-.035em;font-weight:650;color:var(--sea);line-height:1.4}
.mini{display:grid;grid-template-columns:1fr 1fr;background:#eef5f1;border-radius:15px;padding:16px 20px;gap:15px;align-content:center}
.mini b{display:block;font-size:22px}
.line{display:grid;grid-template-columns:78px auto 70px;align-items:center;gap:10px;margin:10px 0;font-size:14px}
.line b{text-align:right}.track{height:13px;background:#eff2ed;border-radius:3px;overflow:hidden}
.fill{display:block;height:100%;background:var(--sea);border-radius:3px}
.amber{background:#da964f}
.foot{border-top:1px solid var(--line);padding-top:14px;margin-top:14px}
summary{cursor:pointer;color:var(--sea);font-size:14px;font-weight:bold}
details{margin-top:16px}
.scroller{overflow-x:auto;margin:16px 0 8px}
table{width:100%;border-collapse:collapse;white-space:nowrap;text-align:right;font-size:14px}
th,td{padding:10px 14px;border-bottom:1px solid #edf0ed}
th{font-size:13px;font-weight:500;color:#43645e;background:#f2f6f4}
th:first-child,td:first-child{text-align:left;position:sticky;left:0;font-weight:700}
td:first-child{background:white}tr:last-child td{border:0}
.neg{color:var(--rust)}.pos{color:#006e62}
.call{border-left:3px solid #d6924a;padding:12px 15px;background:#fbf6ea;margin-top:16px;font-size:14px}
.roles{display:grid;grid-template-columns:repeat(3,1fr);gap:20px;margin-top:18px}
.roles div{border-top:2px solid #98c2b6;padding-top:12px}
.roles p{font-size:14px;color:var(--soft)}
.heat td:not(:first-child){border:3px solid white;text-align:center;font-weight:700;padding:13px 8px}
.heat th{text-align:center}.heat small{display:block;font-weight:400}
footer{padding:0 3px 32px}
@media(max-width:770px){
main,header>div,nav>div{padding-inline:14px}
header svg{opacity:.2}header p{font-size:14px}
.grid,.roles{grid-template-columns:1fr;gap:14px}
section{margin:16px auto;padding:18px 15px;border-radius:13px}
button{padding:5px 9px;font-size:13px}
h2{font-size:20px}th,td{padding:9px 10px}
.mini{padding:15px;gap:12px}.mini b{font-size:19px}
#period{width:100%}
}
@media print{body{background:white}section{break-inside:avoid}header{print-color-adjust:exact}.scroller{overflow:visible}th,td{padding:5px}button[aria-pressed=false]{display:none}}
</style></head>
<body><header><div>
<svg viewBox="0 0 400 180" aria-hidden="true" fill="none" stroke="#72baab" opacity=".46">__LINES__</svg>
<div class="kicker">Z8.SW01@1.0.0　 /　 历史模拟 · 只读</div>
<h1>J01 三仓观察 · 储备与生长</h1>
<p>战略上追踪收益来源如何更新，交易上检验额度能否及时归还。</p>
</div></header>
<nav><div><div class="tabs" id="cost" role="group" aria-label="成本"></div><div class="tabs" id="window" role="group" aria-label="样本期"></div><span id="period" aria-live="polite"></span></div></nav>
<main>
<section>
<div class="flex"><div><div class="eyebrow">01　水 · 交易层</div><h2>被动预留能覆盖多少收缩？</h2></div>
<div class="tabs" id="h" role="group" aria-label="共同交易日期限"></div></div>
<div class="grid"><div id="bars" aria-live="polite"></div><div id="metrics" class="mini"></div></div>
<div class="note foot" id="water"></div>
<details><summary>如何读覆盖率与缺口</summary>
<p class="note">每天从第三仓预留中扣除旧仓与目标的较大值，得到被动预留。事后需求取未来所选期限内，第三仓预留相对当天的最大下降。事前参照取同期限、此前已经结束的历史下降量的 90 分位。逐日起点取被动预留和对应需求的较小值，合计后除以需求总额。缺口为正差的全起点均值，按权益计。</p>
<p class="note">检验从 2023-10-09 开始，剔除跨越 HYPE 入篮分界的区间。相邻起点可能重叠。历史分位可能高于当日预留，预留收缩也会受标的自身信号影响。缺少实际保证金、在途义务和资金到账凭证，不能推算可动用现金或建议现金比例。</p></details>
</section>
<section>
<div class="eyebrow">02　木 · 战略层</div><h2>谁有资格参评，谁真正进入模拟持仓？</h2>
<div class="roles"><div><h3>V7　行业更新</h3><p>SOXX 与 SMH 提供行业信号。换样由指数提供者负责，缺逐时成分资料，无法单独计量换样贡献。</p></div><div><h3>加密　生态内更新</h3><p>HYPE 在 2025-09-05 首次有非零目标。只有一次纳入案例，四币统一按入篮后的资格统计。</p></div><div><h3>第三仓　跨市场候选</h3><p>195 在指定六项中月度筛选。全窗只有四项能参评。新增标的和储备管理均须服从双核心恢复。</p></div></div>
<div class="scroller" id="assets"></div>
<p class="note" id="assetnote"></p>
<p class="call">池内排名和外部发现要分开验证。未入选、退市与失败队列尚不完整，漏选率、误选率和成材率仍不可识别。</p>
</section>
<section>
<div class="eyebrow">03　火 · 土 · 金</div><h2>盈利由谁贡献，同跌由谁承担？</h2>
<div class="scroller" id="attribution"></div><p class="note" id="attributeNote"></p>
<p class="call" id="joint"></p>
</section>
<section>
<div class="eyebrow">04　周期与势能</div><h2>不同市场阶段的下一期贡献</h2>
<p class="note">每格为平均净贡献，单位为账户基点。颜色深浅表示绝对值大小，负数以橙色标出。按 21 / 63 期均线分组。</p>
<div class="scroller heat" id="cycle"></div>
<p class="note">V7 看半导体，加密看当时篮子，第三仓看双核心混合市场。各行日期不同，结果受平均仓位影响。市场周期与标的生命周期分开判断。</p>
<details><summary>查看修复后的 21 期机会捕获</summary><div class="scroller" id="events"></div>
<p class="note">价格收复快线且快线不高于慢线，每次隔离 21 期。成功组按外部市场 21 期后上涨定义。仓位贡献按区间净现金损益除以固定规模计算。上行与下行是外部市场在事件期间相对起点的最大涨幅和最大跌幅，各自对全部事件取均值。小样本只作事后观察。</p></details>
<p class="call">WX02 相似历史预测未通过校准。756 个起点的上行和下行均方误差比历史均值基准高 15.77% 和 18.63%。不据此调整仓位。</p>
</section>
<footer>基线 Z8.J01-vote-style25@0.1.0　·　旧共同日线时钟　·　固定 75,000 U，每期外部归位、库存连续。主 / 压按 10 / 30 基点与 1% / 0.5% 成交量参与假设。V7 采用日级净损益，第三仓采用次开盘代理。所有结果来自已见历史，未通过项保留。无委托权，不自动晋升。</footer>
</main><script>
const data=__DATA__;
const state={cost:"main",window:"all",h:"5"};
const $=id=>document.getElementById(id);
const money=x=>Number(x).toLocaleString("zh-CN",{maximumFractionDigits:0,signDisplay:"exceptZero"});
const pct=x=>x===""?"—":(100*Number(x)).toFixed(2)+"%";
const colored=(x,fmt=money)=>'<span class="'+(+x<0?'neg':+x>0?'pos':'')+'">'+fmt(x)+'</span>';
const rows=k=>data[k].filter(x=>x.cost===state.cost&&(state.window==='all'&&k==='events'||x.window===state.window));
function table(id,head,body){
  $(id).innerHTML='<table><thead><tr>'+head.map(s=>'<th scope="col">'+s+'</th>').join('')+'</tr></thead><tbody>'+
    body.map(r=>'<tr>'+r.map(s=>'<td>'+s+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
}
function group(key,labels){
  Object.entries(labels).forEach(([value,label])=>{
    const el=document.createElement('button');
    el.textContent=label;
    el.value=value;
    el.onclick=()=>{state[key]=value;refresh()};
    $(key).appendChild(el);
  });
}
group('cost',{main:'主成本',stress:'压力成本'});
group('window',{all:'全窗',pre:'HYPE 入篮前',post:'入篮起'});
group('h',{1:'1 期',5:'5 期',21:'21 期',63:'63 期'});
function bar(label,x,fill){
  return '<div class="line"><span>'+label+'</span><div class="track"><i class="fill '+fill+'" style="width:'+100*x+'%"></i></div><b>'+pct(x)+'</b></div>';
}
function refresh(){
  for(const key in state)for(const el of $(key).children)el.setAttribute('aria-pressed',String(el.value===state[key]));
  const w=rows('water')[0],h=rows('coverage').find(r=>r.h===state.h);
  const a=rows('attribution'),third=a.find(r=>r.leg==='第三仓');
  $('period').textContent=third.start+' 至 '+third.end+' · '+third.n+' 期';
  $('bars').innerHTML='<small>未来 '+h.h+' 个共同交易日 · 事后金额覆盖率</small><div class="big">'+pct(h.real_cover)+'</div>'+
    bar('实际收缩',h.real_cover,'')+bar('事前参照',h.plan_cover,'amber')+
    '<p class="note">共 '+h.n+' 个可验起点，'+h.positive+' 个发生预留收缩。收缩时，'+pct(h.full_given_positive)+' 的起点可由被动预留足额覆盖。</p>';
  $('metrics').innerHTML=[['起点平均被动预留',pct(h.mean_passive)],['平均未覆盖额占权益',pct(h.mean_gap)],['平均预留收缩',pct(h.mean_draw)],['收缩未超参照比例',pct(h.calibration)]].map(([k,x])=>'<div><small>'+k+'</small><b>'+x+'</b></div>').join('');
  $('water').textContent='当前样本段全部决策日的平均预留为 '+pct(w.reserve)+'，其中被动预留占权益 '+pct(w.passive)+'。旧仓超过目标共 '+w.recall_days+' 期，次开盘净回收覆盖请求的 '+pct(w.recall_covered)+'。模拟回收无法证明核心已收到可用资金。预留收缩不等同于核心实际需求。';
  table('assets',['标的','可观察期','可参评月','第一名次数','有目标期','期末持有期','分项损益 U'],
    rows('assets').map(r=>[r.name,r.eligible_days,r.eligible_months||'—',r.rank1||'—',r.target_days,r.held_days,+r.eligible_days?colored(r.cash):'未具资格']));
  $('assetnote').textContent='可观察期按加密入篮或第三仓具备 126 期收益历史计。加密不参加第三仓排名。第三仓月度排名含建账月，按本段内的排名日统计。第三仓分项损益汇总后另扣调拨费 '+money(Math.abs(w.resize)).replace('+','')+' U。';
  table('attribution',['仓位','净损益 U','平均名义','持有期','尾部平均贡献','双核心同亏时 U'],a.map(r=>[r.leg,colored(r.cash),pct(r.mean_position),r.held_days,colored(r.tail_mean,pct),colored(r.both_cash)]));
  $('attributeNote').textContent='平均名义除以固定期初规模，V7 按目标代理。尾部取该段组合最差的 5% 共同期，共 '+third.tail_n+' 期。净损益按期相加，缺少同预留现金对照，不能推断移除某仓后的账户变化。';
  $('joint').textContent='双核心同时亏损的 '+third.both_down+' 期中，第三仓有 '+Math.round(third.both_positive*third.both_down)+' 期盈利，合计 '+money(third.both_cash)+' U。分段表现有差异，稳定对冲能力仍待验证。';
  const stages=['修复','扩张','转弱','收缩'];
  table('cycle',['仓位',...stages],a.map(r=>[r.leg,...stages.map(s=>{
    const z=rows('cycle').find(t=>t.leg===r.leg&&t.stage===s);
    if(!z.n||+z.n===0)return '—';
    const v=10000*z.mean_return;
    return '<div style="padding:10px 4px;border-radius:6px;background:rgba('+(v<0?'217,127,59':'25,149,131')+','+Math.min(.36,.04+Math.abs(v)/250)+')">'+(v>0?'+':'')+v.toFixed(1)+'<small>'+z.n+' 期</small></div>';
  })]));
  table('events',['仓位','成功 / 失败','成功组贡献','失败组贡献','上行空间','下行空间'],a.map(r=>{
    const t=rows('events').filter(z=>z.leg===r.leg),y=t.filter(z=>z.success==='1'),n=t.filter(z=>z.success==='0');
    const avg=(z,key)=>z.length?pct(z.reduce((sum,row)=>sum+Number(row[key]),0)/z.length):'—';
    return [r.leg,y.length+' / '+n.length,avg(y,'total21'),avg(n,'total21'),avg(t,'up'),avg(t,'down')];
  }));
}
refresh();
</script></body></html>
"""


def render():
    lines = "".join(f'<path d="M0 {i+58} Q85 {i+140} 195 {i+50} T415 {i+24}"/>'
                    for i in range(-80, 121, 9))
    output = HTML.replace("__LINES__", lines).replace("__DATA__", inputs())
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST / "SW01.html").write_bytes(output.encode("utf-8"))


if __name__ == "__main__":
    render()

