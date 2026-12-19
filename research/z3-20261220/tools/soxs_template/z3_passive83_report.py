"""Chinese offline interactive report and data integrity binding for Z3.82/83."""
from .z3_passive83_check import SENS,CASES2
from .z3_passive83 import *
import csv,io
def render():
    evidence={u.name:z.pool.shared.old.verified(u) for u in (R,OUT,SENS)}
    a=read_json(OUT/'results.json')
    b=read_json(R/'results.json')['results']
    check=read_json(SENS/'results.json')
    costs=read_json(R/'ledger.json')
    years=check['annual']
    dest=ROOT.parent/'backtest_catalog'/(OUT.name+'.html')
    buf=io.StringIO()
    w=csv.writer(buf)
    w.writerow(['成本','原信号日','标的及方向','请求数量（减仓为负）','锚价','已成数量','已成金额','未成数量','未成锚价金额','挂单时开盘','估值末价','有效分钟','到期前穿价','理论净差U','50%新增成交收益','50%共同成交变化','100%新增成交收益','100%共同成交变化'])
    for c,rows in costs.items():
        for q0 in rows:
            w.writerow([c,q0['day'],q0['bucket'],q0['qty'],q0['anchor'],q0['filled'],q0['actual'],q0['left'],q0['left']*q0['anchor'],q0['entry'],q0['mark'],q0['minutes'],int(q0['touched']),q0['cost'],*[q0[str(level)][k] for level in [50,100] for k in ('extra','common')]])
    atomic_write(R/'requests.csv',buf.getvalue().encode('utf-8-sig'))
    views={}
    for c in COST:
        data=views[c]={}
        for k in (LABEL,*CASES):
            region,depth=CASES.get(k,('baseline',0))
            v=a['results'][k][c]
            view=data[region+str(depth)]={'key':k,'region':region,'depth':depth}
            for tag,q in v.items():
                view[tag]={t:q[t] for t in ('cagr','calendar_dd','calmar','sharpe','sortino','pnl','turn','fees','cvar95','duration','dd10','gross','complete','pending','ending','total')}
                view[tag].update(cover=q['all']['coverage'],exit=q['exit']['coverage'])
            view.update(pre=v['fixed']['phase']['pre']['pnl'],post=v['fixed']['phase']['hype']['pnl'],hold=v['fixed']['phase']['held']['calmar'],capture=v['fixed']['capture'])
            if k in CENTERS:
                tests=a['audits'][k];m=tests[c]
                view.update(win=[str(m['windows'][tag]['wins'])+'/'+str(m['windows'][tag]['count']) for tag in ['126-head','126-tail','252-head','252-tail']],
                    joint=[m['windows'][tag]['rows'].count(None)+sum(row['joint'] for row in m['windows'][tag]['rows']) for tag in ['126-head','126-tail','252-head','252-tail']],
                    gates=tests['decision']['gates'],concentration=m['concentration'],matched=m['matched']['calmar'],walk=m['walk']['calmar'],
                    omit=min([q['calmar'] for q in m['omit'].values()],default=None),dsr=a['dsr'][k][c]['adjusted'],
                    excess=check['excess_dsr'][c][k]['adjusted'],events=m['events'])
            if k in CASES2:
                view['replay']={t:dict(pnl=q['stats']['pnl'],dd=q['stats']['calendar_dd'],calmar=q['stats']['calmar']) for t,q in check['results'][k][c].items()}
                if k!=LABEL:view['annual']=years[c][k]
    doc=PAGE.replace('FILLDATA',json.dumps(views,allow_nan=False)).replace('ORDERDATA',json.dumps(b,allow_nan=False))
    atomic_write(dest,doc.encode())
    atomic_write(dest.with_suffix('.binding.json'),canonical(dict(status='research_only',evidence=evidence,script=digest(Path(__file__)),report=digest(dest),csv=digest(R/'requests.csv'))))
    print(dest)
PAGE="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name=viewport content="width=device-width,initial-scale=1">
<title>Z3.82 / Z3.83 ｜ 成交覆盖与机会成本</title>
<style>body{font:16px/1.7 system-ui;color:#162f45;background:#f0f4f6;margin:24px auto;padding:0 12px;max-width:1180px}
header,section{background:#fff;border-radius:16px;padding:16px 24px;margin:14px 0}header{background:#123451;color:#fff}h1{font-size:26px}h2{color:#00665b;font-size:20px}nav{background:#deecef;padding:10px;position:sticky;top:0}select{padding:8px;border:0;border-radius:6px;font-size:15px;margin:0 10px 0 5px}
table{width:100%;white-space:nowrap;border-collapse:collapse;font-size:14px}div{overflow:auto}td,th{padding:7px;text-align:right;border-bottom:1px solid #d9e5e6}th{background:#e4f2f2}td:first-child{text-align:left}tr.active{background:#d6f5eb;font-weight:bold}tr:hover{background:#fff4cf}summary{cursor:pointer;font-weight:bold;color:#00665b;margin:10px 0}small{color:#486273}svg{width:100%;min-width:620px}b{color:#006b5b}</style>
<header>7.5 万 USDT　/　2021-10-06 至 2026-12-18　/　纽约共同收盘
<h1>多成交的收益能抵消让价吗？</h1>减仓改善更明显，但集中在少数危机。双向靠近一半后，成交覆盖约 90%，最大回撤略降。撤销前三个贡献段后，增量消失。保留正式 Z3.73-20 报价。</header>
<nav>成本<select id="c"><option value="main">主 · 10 基点</option><option value="stress">压力 · 30 基点</option></select>调整范围<select id="g"></select></nav><main id="out"></main>
<section><h2>复核范围</h2>
<p>加密日级信号与仓位预算冻结。北京 08:00 首挂，美股开盘只改尚未成交余量，最迟下一北京时间 08:00 失效，周末不续。候选在既有时点把原限价向该阶段首分钟开盘价外侧一跳靠近指定比例，向被动侧取整。例：卖价原为 32.19，当时被动卖价代理为 27.45，50% 档约为 29.82。100% 档仍须穿价，不能保证成交。另设只缩小信号价偏离的对照。无主动成交、实时盘口、真实排队或实盘委托。</p>
<p>加密单按分钟严格穿价、单边可用量的 1%／0.5% 限制，剔除各段首尾分钟。V7 用冻结日收益代理，成交指标和显式费用只计加密。每个共同收盘后将现金补足或取出至指定本金，保留实际模拟库存。指数年化与回撤来自收益率连乘，现金净差为全期净盈亏差。最大回撤用自然日权益，Calmar 用共同收盘。</p>
<p>事件单位为冻结的 13 个危机和恢复段。126、252 首尾分别统计，预热排除 126 个收益后，余 46、172 期。时序滚动从 504 期训练开始，每 126 期按双成本较低 Calmar 在同组 25%、50%、75% 和原规则中选择，隔一期生效。固定 50% 与滚动结果分列。更早搜索并非全部可恢复。没有独立前瞻，单币定制和附加压力诊断均不用于晋升。</p></section>
<script>
const D=FILLDATA,O=ORDERDATA,labels={all:'双向',add:'仅加仓',cut:'仅减仓',first:'仅首挂',open:'仅开盘改价',anchor:'仅缩小原偏离'};
for(const x of ['BTC','ETH','SOL','HYPE'])for(const y of ['add','cut'])labels[x+'-'+y]=x+(y==='add'?' 加仓':' 减仓');
const el=s=>document.getElementById(s),pct=x=>x==null?'—':(100*x).toFixed(2)+'%',n=x=>x==null?'—':x.toFixed(3),u=x=>x==null?'—':Math.round(x).toLocaleString('en-US'),sign=x=>(x>=.5?'+':'')+u(x);
function tab(head,rows){return '<div><table><tr>'+head.split(' ').map(x=>'<th>'+x+'</th>').join('')+'</tr>'+rows.map(row=>'<tr class="'+(row[0]==='50%'?'active':'')+'">'+row.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table></div>'}
el('g').innerHTML=Object.keys(labels).map(k=>'<option value="'+k+'">'+labels[k]+'</option>').join('');
function show(){
 const c=el('c').value,t=D[c],o=O[c],group=el('g').value,b=t.baseline0,g=t[group+'50'],f=g.fixed,z=b.fixed;
 const buckets=Object.keys(labels).filter(k=>k.includes('-')),sides=['add','cut','all'];
 let h='<section><h2>01　'+labels[group]+' · 调整幅度对比</h2>';
 h+=tab('靠近幅度 成交覆盖 减仓覆盖 整单成交 指数年化 最大回撤 Calmar 净差U ≥10%回撤 最长水下期 尾损', [0,25,50,75,100].map(r=>{let a=r?t[group+r].fixed:z;return [r+'%',pct(a.cover),pct(a.exit),pct(a.complete),pct(a.cagr),pct(a.calendar_dd),n(a.calmar),sign(a.pnl-z.pnl),a.dd10,a.duration,pct(a.cvar95)]}));
 h+='<p>覆盖按原信号锚价加权，整单成交按笔数。不同路径会改变下一轮请求。50% 表示报价距离变化，与仓位大小无关。</p></section>';
 h+='<section><h2>02　Z3.82 原规则到期未成交</h2><p>事后参考值假设到期余量在首挂时就能按开盘价取得，持有至订单到期，计入期间资金费和一侧费用。正差是错失收益，负差为避免的亏损。仅在事后才能识别这部分订单，不可作为可实现利润。重复请求按各自不重叠的生命周期估值，不代表不同持仓。</p>';
 h+=tab('组别 请求 有余量 部分成交 未穿价 覆盖 余量名义U 错失U 避免U 净差U 每万U净差', [...buckets,...sides].map(k=>{let a=o[k];return [labels[k],a.requests,a.missed,a.partial,a.never_touched,pct(a.coverage),u(a.residual),u(a.benefit),u(a.avoided),sign(a.total),n(a.cost_per_10k)]}));
 h+='</section><section><h2>03　同笔请求和完整路径的区别</h2><p>固定原始请求逐笔重挂到 50% 档，分出新成交部分至到期的净收益，以及原来能成交部分因改价和资金费产生的差额。最后两列来自独立完整回放，重新计算持仓、后续请求和费用。各组不能相加。</p>';
 h+=tab('组别 同请求覆盖 新成交U 共同成交差U 同请求净差U 单组完整净差U 完整回撤', [...buckets,...sides].map(k=>{let a=o[k]['50'];return [labels[k],pct(a.cover),sign(a.extra),sign(a.common),sign(a.net),sign(o[k].closed),pct(t[k+'50'].fixed.calendar_dd)]}));
 h+='<div><svg viewBox="0 0 800 295"><text x="15" y="18">各组独立改价的全期净现金变化（U）</text>';
 let scale=260/Math.max(...buckets.map(k=>Math.abs(o[k].closed)));
 buckets.forEach((k,i)=>{let x=o[k].closed,y=42+32*i;h+='<text x="16" y="'+(y+6)+'">'+labels[k]+'</text><rect x="'+(390+Math.min(x*scale,0))+'" y="'+(y-9)+'" width="'+Math.abs(x*scale)+'" height="19" fill="'+(x>0?'#007867':'#b95038')+'"/><text x="690" y="'+(y+6)+'">'+sign(x)+'</text>'});
 h+='</svg></div></section><section><h2>04　'+labels[group]+' · 50% 档的稳健性</h2>';
 h+=tab('账本 原覆盖 新覆盖 原年化 新年化 原回撤 新回撤 原Calmar 新Calmar',Object.entries({fixed:'7.5万固定',small:'5万固定',large:'10万固定',compound:'7.5万复利',delay:'延迟一天'}).map(([k,l])=>[l,pct(b[k].cover),pct(g[k].cover),pct(b[k].cagr),pct(g[k].cagr),pct(b[k].calendar_dd),pct(g[k].calendar_dd),n(b[k].calmar),n(g[k].calmar)]));
 h+='<p>HYPE 入篮前净差 '+sign(g.pre-b.pre)+' U，入篮后 '+sign(g.post-b.post)+' U。等平均敞口原版 Calmar '+n(g.matched)+'。后段原版 / 固定 50% / 滚动选择 Calmar 为 '+[b.hold,g.hold,g.walk].map(n).join(' / ')+'。</p>';
 let q=g.concentration;
 h+=tab('126首 126尾 252首 252尾 最大正段 前三正段 有效正段 负对数差 去最佳最低Calmar',[[...g.win,pct(q.top1),pct(q.top3),n(q.effective),pct(q.negative_sum),n(g.omit)]]);
 h+='<p>双成本验证：'+Object.entries({full:'全期',matched:'等名义',delay:'延迟',126:'半年',252:'年度',neighbors:'邻档',concentration:'集中度',omit_best:'撤销最佳',walk_forward:'时序',original_limits:'收益与回撤'}).map(([k,l])=>l+' '+g.gates[k]).join(' ｜ ')+'</p>';
 h+='<p>56 组报价八块 PBO 8.57%，合并历史 260 条可恢复路径为 12.86%（至 12 月 10 日）。净收益修正 DSR '+pct(g.dsr)+'，附加诊断中相对原版的日超额修正 DSR '+pct(g.excess)+'。前者包含底层策略本身的表现。未取得独立前瞻。</p>';
 h+='</section><section><h2>05　集中度反证</h2><p>表中分别撤回 2022-11-07 一次改价、撤回三个最大正贡献事件段、排除各段前五分钟成交。净差对比同假设下的原规则。各方案撤回的三段可以不同。</p>';
 h+=tab('50%档 原净差U 撤回单日U 撤回前三U 排除前五分钟U 2022年U 2025年U',['all','add','cut','ETH-cut','SOL-cut'].map(k=>{let a=t[k+'50'];return [labels[k],sign(a.fixed.pnl-z.pnl),...['single','top3','skip5'].map(v=>sign(a.replay[v].pnl-b.replay[v].pnl)),sign(a.annual['2022']),sign(a.annual['2025'])]}));
 h+='<details><summary>全部试验及相邻报价</summary>'+tab('版本 收益指数年化 累计指数收益 回撤 Calmar 夏普 Sortino 覆盖 平均敞口 上涨捕获 换手倍数 交易费U',Object.values(t).map(a=>{let x=a.fixed;return [a.key,pct(x.cagr),pct(x.total),pct(x.calendar_dd),n(x.calmar),n(x.sharpe),n(x.sortino),pct(x.cover),pct(x.gross),pct(a.capture),n(x.turn),u(x.fees)]}))+'</details></section>';
 el('out').innerHTML=h}
el('g').onchange=show;el('c').onchange=show;show()
</script></html>"""
if __name__=='__main__':render()
