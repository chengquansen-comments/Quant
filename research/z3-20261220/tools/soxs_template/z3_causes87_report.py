"""Offline report from frozen evidence only."""
from .z3_causes87_attribution import *
def render():
    evidence={folder.name:z.pool.shared.old.verified(folder) for folder in (OUT,ATTR)}
    a=read_json(OUT/'results.json')
    dates=read_json(OUT/'ledger.json')['dates']
    pr=read_json(OUT/'protocol.json')
    attribution=read_json(ATTR/'results.json')
    assert attribution['orders']==digest(ATTR/'cuts.csv')
    groups=[dates[i]+' 至 '+dates[j] for i,j in pr['parameters']['events']]
    data={}
    for c in COST:
        def mini(v):
            return dict(cover=v['exit']['coverage'],all=v['all']['coverage'],**{q:v[q] for q in ('pnl','calmar','cagr','calendar_dd','turn','fees','dd10','duration','gross','sharpe','sortino','cvar95','total')})
        allstats={k:mini(v[c]['fixed']) for k,v in a['results'].items()}
        rows=[]
        for k in NAMES:
            t=a['results'][k][c]
            row={name:mini(v) for name,v in t.items()}
            row.update(key=k,counts=t['fixed']['retries'],phase=t['fixed']['phase'],capture=t['fixed']['capture'],
                common=[a['common'][k][control][c]['pnl'] for control in [A,B]])
            if k!=LABEL:
                m=a['audits'][k][LABEL]
                row.update(top=m['top'],after=m[c]['top3'],con=m[c]['concentration'],alt=a['sensitivity'][k][c])
            if k in CENTERS:
                row.update(dsr=a['dsr'][k][c]['adjusted'],excess=a['excess_dsr'][k][c]['adjusted'],comp=[])
                for ctrl in CONTROLS:
                    m=a['audits'][k][ctrl];q=m[c]
                    row['comp'].append(dict(top=m['top'],after=q['top3'],gates=m['decision']['gates'],match=q['matched']['calmar'],walk=q['walk']['calmar'],
                        omit=min([y['calmar'] for y in q['omit'].values()],default=None),
                        wins=[f"{q['windows'][w]['wins']}/{q['windows'][w]['count']}" for w in ['126-head','126-tail','252-head','252-tail']],
                        joint=[sum(s['joint'] for s in q['windows'][w]['rows']) for w in ('126-head','126-tail','252-head','252-tail')]))
            rows.append(row)
        data[c]=dict(rows=rows,all=allstats,attr=attribution['results'][c],sens=a['sensitivity'],categories=CATS,support=pr['parameters']['support'][c])
    out=ROOT.parent/'backtest_catalog'/(OUT.name+'.html')
    atomic_write(out,PAGE.replace('DATAHERE',json.dumps(data,allow_nan=False)).replace('CALENDAR',json.dumps(groups,ensure_ascii=False)).encode())
    atomic_write(out.with_suffix('.binding.json'),canonical(dict(script=digest(Path(__file__)),report=digest(out),evidence=evidence,status='research_only')))
    print(out)
PAGE="""<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Z3.87—89　哪些减仓值得提前成交</title>
<style>body{font:16px/1.75 system-ui;color:#16344c;max-width:1190px;margin:24px auto;background:#f2f5f7;padding:0 13px}section,header{padding:16px 22px;margin:16px 0;background:white;border-radius:14px}header{background:#103452;color:white}h1{font-size:25px}h2{color:#006655;font-size:20px}nav{background:#dbecea;padding:10px;position:sticky;top:0}select{padding:9px;margin:4px;font-size:15px;background:white;border:none;border-radius:8px}div{overflow:auto}table{width:100%;white-space:nowrap;border-collapse:collapse;font-size:14px}th,td{padding:7px;border-bottom:1px solid #d7e4e7;text-align:right}td:first-child{text-align:left}th{background:#e3f3ef}tr:hover{background:#fff1cf}summary{cursor:pointer;font-weight:bold;color:#006758;margin:10px 0}small{color:#51697c}svg{min-width:740px;width:100%}tr.focus{background:#eaf3fd;font-weight:600}</style>
<header>执行研究　/　2021-10-06 至 2026-12-18　/　7.5 万 USDT 固定执行
<h1>整个加密仓归零和单币退出，执行收益方向相反</h1>整仓退出贡献最大，集中在少数危机。只改善所有归零单，撤销前三段后净差转负。Z3.89 积极版的回撤略浅，但收益未同时胜过两个强对照。维持原挂法。</header>
<nav>成本<select id="cost"><option value="main">主 · 10 基点</option><option value="stress">压力 · 30 基点</option></select>对照<select id="ref"><option value="0">正式原挂法</option><option value="1">Z3.84 分级</option><option value="2">Z3.86 移锚</option></select></nav><main id="out"></main>
<section><h2>研究口径</h2>
<p>目标归零优先。非零目标下降时，把权重对数降幅拆成下行预算、币种趋势及其余部分。最大正降幅决定主因，普通类还包括目标未降时的被动再平衡。其他部分含底层信号、资金配额和保证金门控，不能都归为主动择时。多项同降时另按正降幅比例缩小各自的报价调整。</p>
<p>保持正式 Z3.73-20 日线目标及加仓报价。87 分组仅让本类减仓报价向该阶段开盘价外侧一跳靠近50%。88 按应减数量除以当前实持数量，乘50%。89 积极版取84与86中更接近市场的减仓价，保守版取更远者。北京08首挂，美股开盘只改未成交余量，次日08失效。周末不续，成交严格穿价并按分钟可用量1%／0.5%限制。V7冻结日收益，成交指标限加密。历史模拟不包含实时排队。</p>
<p>固定规模于共同收盘后调现金保留库存，指数复合年化和自然日最大回撤与现金净差分别核算。窗口及Calmar按共同收盘。预热126期，首尾独立列示。504期起训、126期重选，原价和邻档参与，隔一轮生效。47条新路径八块PBO为2.86%，含旧报价124条为12.86%，合并历史328条为11.43%。更早搜索不完整，独立前瞻未完成。</p></section>
<script>
const D=DATAHERE,ev=CALENDAR,L=['原挂法','84 分级','86 移锚','87 任何单币归零','87 普通减仓','87 预算收缩','87 趋势调整','87 仅整仓归零','87 仅局部退出','87 目标未降','87 其余主动下调','88 缺口比例','89 积极','89 保守'];
const el=i=>document.getElementById(i),pc=x=>x==null?'—':(x*100).toFixed(2)+'%',n=x=>x==null?'—':x.toFixed(3),u=x=>x==null?'—':(x>=0.5?'+':'')+Math.round(x).toLocaleString('en-US');
function tab(head,rows){return '<div><table><tr>'+head.split(' ').map(x=>'<th>'+x+'</th>').join('')+'</tr>'+rows.map(r=>'<tr class="'+([L[7],L[12]].includes(r[0])?'focus':'')+'">'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table></div>'}
function show(){
const c=el('cost').value,ref=Number(el('ref').value),d=D[c],a=d.rows,b=a[ref],raw=a[0].fixed.pnl,attr=d.attr,ctrl=b.fixed.pnl;
let html='<section><h2>01　四类减仓的执行收益 · 相对原挂法</h2><p>独立净差只改这一类的价格。平均贡献遍历四类报价措施的24种加入顺序，消除重复计账，可加总至仅减仓靠近50%的总差额。按分类后的请求重新成交，不用事后是否成交决定挂法。</p>';
html+=tab('分类 请求 未完成 原类内覆盖 新类内覆盖 独立净差U 平均贡献U 按比例净差U',d.categories.map((key,j)=>{let x=a[j+3],name=x.key;return [L[j+3],d.support[key].n,d.support[key].miss,pc(a[0].counts[key].coverage),pc(x.counts[key].coverage),u(x.fixed.pnl-raw),u(attr.full[name].share[0]),u(j?d.all['Z3.87-share-'+key+'-50@0.1.0'].pnl-raw:x.fixed.pnl-raw)]}));
html+='<p>直接分解 Z3.84 增益。所有归零单贡献 '+u(attr.risk.first[0])+' U，其余目标下调贡献 '+u(attr.risk.second[0])+' U。前者再分为整仓归零 '+u(attr.flat.first[0])+' U、局部退出 '+u(attr.flat.second[0])+' U。两层各自按两种执行次序平均。</p>';
html+='<details><summary>撤回同一批事件后的四类平均贡献</summary>'+tab('类别 全期U 撤销84前三U 撤销86前三U',a.slice(3,7).map((x,i)=>[L[i+3],...[attr.full,attr[a[1].key],attr[a[2].key]].map(v=>u(v[x.key].share[0]))]))+'</details></section>';
html+='<section><h2>02　完整回放 · 相对'+L[ref]+'</h2>'+tab('版本 减仓覆盖 指数年化 最大回撤 Calmar 现金净差U ≥10%回撤段 水下期 尾损',a.map((t,i)=>{let v=t.fixed;return [L[i],pc(v.cover),pc(v.cagr),pc(v.calendar_dd),n(v.calmar),u(v.pnl-ctrl),v.dd10,v.duration,pc(v.cvar95)]}));
html+='<details><summary>账户规模、延迟和资产阶段</summary>'+tab('版本 5万Calmar 10万Calmar 复利Calmar 慢成交Calmar 延迟Calmar 无HYPE差U 有HYPE差U',a.map((t,i)=>[L[i],...['small','large','compound','slow','delay'].map(tag=>n(t[tag].calmar)),...['pre','post'].map(tag=>u(t.phase[tag].pnl-b.phase[tag].pnl))]))+'</details></section>';
html+='<section><h2>03　最大贡献事件撤销 · 相对原挂法</h2><p>13个危机和恢复段按双成本平均净对数贡献从高到低排列，最多撤销前三个正段。段内恢复原挂法，所有日期保留，重新计算后续库存、费用与成交。共同口径用84或86的前三段。若不足三段，列实际撤销数。</p>';
html+=tab('版本 全期净差U 撤销数 撤销后净差U 撤销后回撤 共同84段U 共同86段U 单成本对数U 单成本现金U',a.slice(1).map((t,i)=>[L[i+1],u(t.fixed.pnl-raw),t.top.length,u(t.after.pnl-raw),pc(t.after.calendar_dd),...t.common.map(v=>u(v-raw)),u(t.alt.log.pnl-raw),u(t.alt.cash.pnl-raw)]));
html+='<div><svg viewBox="0 0 940 408"><text x="12" y="21">各自正贡献段撤销后的累计现金差（U）</text>';
let scale=290/Math.max(...a.slice(1).map(t=>Math.abs(t.after.pnl-raw)));
a.slice(1).forEach((t,i)=>{let v=t.after.pnl-raw,y=43+i*28;html+='<text x="12" y="'+(y+6)+'">'+L[i+1]+'</text><rect x="'+(490+Math.min(v*scale,0))+'" y="'+(y-9)+'" width="'+Math.abs(v*scale)+'" height="18" fill="'+(v<0?'#b84528':'#007864')+'"/><text x="825" y="'+(y+6)+'">'+u(v)+'</text>'});
html+='</svg></div><details><summary>事件日期、正贡献集中度</summary>'+tab('版本 第一 第二 第三 最大占比 前三占比 有效正段 负对数差',a.slice(1).map((t,i)=>[L[i+1],...[0,1,2].map(j=>ev[t.top[j]]||'不足'),pc(t.con.top1),pc(t.con.top3),n(t.con.effective),pc(t.con.negative_sum)]))+'</details></section>';
html+='<section><h2>04　直接对照 '+L[ref]+' · 反证与滚动验证</h2><p>此处按相对所选基准的额外收益重新排序，段内切回所选基准。双胜窗数为收益不降且回撤减小，按半年首尾、年度首尾顺序列示。</p>';
html+=tab('版本 撤销数 撤销后差U 撤销后回撤 126首尾 252首尾 双胜窗数 等名义基准Calmar 滚动Calmar',a.slice(3).map((t,i)=>{let v=t.comp[ref];return [L[i+3],v.top.length,u(v.after.pnl-ctrl),pc(v.after.calendar_dd),v.wins.slice(0,2).join(' · '),v.wins.slice(2).join(' · '),v.joint.join('/'),n(v.match),n(v.walk)]}));
html+='<p>固定对照测试段 Calmar 为 '+n(b.phase.wf.calmar)+'。</p>'+tab('双成本 全期 等名义 延迟 126 252 邻档 集中度 撤最佳 时序 收益风险',a.slice(3).map((t,i)=>[L[i+3],...['full','matched','delay','126','252','neighbors','concentration','omit_best','walk_forward','original_limits'].map(k=>t.comp[ref].gates[k])]));
html+='<details><summary>全部配置、邻档和费用</summary>'+tab('版本 减仓覆盖 年化 累计指数收益 回撤 Calmar 夏普 Sortino 名义 换手 交易费U 净差U',Object.entries(d.all).map(([k,v])=>[k,pc(v.cover),pc(v.cagr),pc(v.total),pc(v.calendar_dd),n(v.calmar),n(v.sharpe),n(v.sortino),pc(v.gross),n(v.turn),Math.round(v.fees),u(v.pnl-ctrl)]))+'</details></section>';el('out').innerHTML=html}
el('cost').onchange=show;el('ref').onchange=show;show()
</script></html>"""
if __name__=='__main__':render()
