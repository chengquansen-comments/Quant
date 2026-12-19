"""Z3.84–86 standalone report, all series derived from the verified ledgers."""
from .z3_retry85_check import *
def render():
    verified={t.name:z.pool.shared.old.verified(t) for t in (OUT,CHECK)}
    a=read_json(OUT/'results.json')
    dates=read_json(OUT/'ledger.json')['dates']
    proto=read_json(OUT/'protocol.json')
    check=read_json(CHECK/'results.json')
    assert check['trace']==digest(CHECK/'retries.csv')
    legs=read_json(CHECK/'ledger.json')['components']
    records={}
    for c in COST:
        items=records[c]=[]
        for k in NAMES:
            m=a['results'][k][c]
            def summ(t):
                return dict(cover=t['exit']['coverage'],total=t['all']['coverage'],**{j:t[j] for j in ('calmar','calendar_dd','pnl','turn','fees','dd10','duration','sharpe','sortino','gross','cvar95','cagr','ending')})
            v={tag:summ(t) for tag,t in m.items()}
            v.update(key=k,rt=m['fixed']['retries'],phase=m['fixed']['phase'],capture=m['fixed']['capture'],legs=legs[k][c],
                     common=[a['common'][k][j][c]['pnl'] for j in (ALL,CUT)])
            np.testing.assert_allclose(sum(legs[k][c]),m['fixed']['pnl'],atol=1e-5)
            if k!=LABEL:
                q=a['audits'][k][LABEL]
                v.update(top=q['top'],after=q[c]['top3'],con=q[c]['concentration'],other=check['results'][k][c],annual=check['annual'][k][c])
            if k in CENTERS:
                v.update(dsr=a['dsr'][k][c]['adjusted'],excess=a['excess_dsr'][k][c]['adjusted'],comp=[])
                for ctrl in CONTROLS:
                    t=a['audits'][k][ctrl];q=t[c]
                    v['comp'].append(dict(top=t['top'],after=q['top3'],gates=t['decision']['gates'],match=q['matched']['calmar'],walk=q['walk']['calmar'],
                        omit=min([s['calmar'] for s in q['omit'].values()],default=None),
                        wins=[f"{q['windows'][w]['wins']}/{q['windows'][w]['count']}" for w in ('126-head','126-tail','252-head','252-tail')],
                        joint=[sum(e['joint'] for e in q['windows'][w]['rows']) for w in ('126-head','126-tail','252-head','252-tail')]))
            items.append(v)
    end=ROOT.parent/'backtest_catalog'/(OUT.name+'.html')
    events=[dates[i]+' 至 '+dates[j] for i,j in proto['parameters']['events']]
    neighbors={c:{k:summ(a['results'][k][c]['fixed']) for k in CASES} for c in COST}
    page=PAGE.replace('RECORDS',json.dumps(records,allow_nan=False)).replace('NEARBY',json.dumps(neighbors,allow_nan=False)).replace('EVENTS',json.dumps(events,ensure_ascii=False))
    atomic_write(end,page.encode())
    atomic_write(end.with_suffix('.binding.json'),canonical(dict(report=digest(end),generator=digest(Path(__file__)),evidence=verified,orders_enabled=False)))
    print(end)
PAGE="""<!doctype html><html lang="zh"><meta charset=utf-8><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Z3.85　连续减仓失败与反证</title>
<style>body{max-width:1210px;margin:24px auto;padding:0 16px;background:#f4f6f8;color:#15374b;font:16px/1.68 system-ui}header,section{border-radius:16px;background:white;padding:14px 22px;margin:14px auto}header{background:#12344c;color:white}h1{font-size:27px}h2{font-size:20px;color:#006659}nav{position:sticky;top:0;background:#dfefee;padding:12px;z-index:2}select{background:white;font-size:15px;border:none;padding:9px;margin:4px}div{overflow:auto}table{width:100%;border-collapse:collapse;white-space:nowrap;font-size:14px}th,td{padding:7px;text-align:right;border-bottom:1px solid #dae5e7}th{background:#e4f4f2}td:first-child{text-align:left}tr.active{background:#daefe7;font-weight:bold}tr:hover{background:#fff6d8}summary{cursor:pointer;font-weight:bold;color:#005d55;margin:10px 0}small{color:#486376}svg{min-width:740px;width:100%}</style>
<header>2021-10-06 至 2026-12-18　/　7.5 万 USDT 固定执行规模　/　1,306 个共同收盘收益
<h1>等减仓失败再改价，能否保护组合？</h1>重试更容易成交，但首轮急跌仍会造成损失。撤销前三大贡献段后，Z3.85 基础版净收益差为负，Z3.84 和 Z3.86 仍为正，回撤优势消失。全部仅供研究。</header>
<nav>成本<select id="cost"><option value="main">主 · 10 基点</option><option value="stress">压力 · 30 基点</option></select>验证基准<select id="ref"><option value="0">原挂法</option><option value="1">仅减仓靠近 50%</option><option value="2">双向靠近 50%</option></select></nav><main id="app"></main>
<section><h2>冻结规则</h2><p>正式 Z3.73-20 的仓位不变。减仓覆盖按锚价加权。首挂为北京时间 08 时，美股开盘只重挂尚未到期的余量，下一 08 时失效。成交代理为各阶段开盘价外侧一跳，按被动方向取整，分钟严格穿价且参与量限于 1% 或 0.5%。小时线不决定买卖点。V7 采用日收益代理，成交和显式费用仅统计加密。每天结算后补足或提取现金，库存保留；指数年化以共同收盘收益复合，最大回撤按自然日，Calmar 按共同收盘。</p>
<p>84 对目标未下调、下调、清仓分别靠近 0／25／50%。85 基础仅对上一轮已到期仍有至少一手未成且本轮同币继续减仓时，按失败次数靠近 25／50／75%，不累加旧数量，足额或断档即清零。等两次版推迟一步，开盘版对当前开盘余量提前一步，叠加版从 50% 起步。86 只在价格低于原信号锚时将锚向当前报价代理平移一半，再按原偏离挂单。</p>
<p>先排除126期，首尾分别切分不重叠窗口。504期扩展训练，每126期按双成本较低 Calmar 在原价和本组25／50／75中重选，隔一轮应用。21组八块 PBO 12.86%，含旧报价77组11.43%，合并历史281组至12月10日11.43%。更早搜索不完整，DSR 与 PBO 为诊断。没有独立前瞻或真实盘口排队证据。</p></section>
<script>
const data=RECORDS,adj=NEARBY,ev=EVENTS,names=['原挂法','仅减仓50%','双向50%','84 分级','85 到期重试','85 等两次','85 开盘提前','85 叠加减仓','85 叠加双向','86 移锚'];
const el=i=>document.getElementById(i),pct=v=>v==null?'—':(v*100).toFixed(2)+'%',num=v=>v==null?'—':v.toFixed(3),money=v=>(v>=0.5?'+':'')+Math.round(v).toLocaleString('en-US');
function table(head,rows){return '<div><table><tr>'+head.split(' ').map(x=>'<th>'+x+'</th>').join('')+'</tr>'+rows.map(r=>'<tr class="'+(r[0]===names[4]?'active':'')+'">'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table></div>'}
function draw(){
 const c=el('cost').value,q=data[c],r=Number(el('ref').value),b=q[r],orig=q[0],g=q[4],cash=b.fixed.pnl,base=orig.fixed.pnl;
 let h='<section><h2>01　完整组合 · 对照'+names[r]+'</h2>';
 h+=table('方案 减仓覆盖 总覆盖 未完减仓 重试笔数 重试再失败 重试覆盖 年化 最大回撤 Calmar 现金净差U', q.map((t,i)=>{let y=t.fixed,v=t.rt.retry;return [names[i],pct(y.cover),pct(y.total),t.rt.all.missed,v.requests,v.missed,pct(v.coverage),pct(y.cagr),pct(y.calendar_dd),num(y.calmar),money(y.pnl-cash)]}));
 h+='<p>重试为连续共同决策中同币上轮到期仍未完成、本轮继续减仓的请求，分母随成交路径改变。不是独立危机次数。</p>';
 h+='<details><summary>每个币的重试记录和净盈亏拆分</summary>';
 h+=table('方案 BTC完/总 ETH完/总 SOL完/总 HYPE完/总 BTC差U ETH差U SOL差U HYPE差U 资金费差U 手续费差U',q.map((t,i)=>[names[i],...['BTC','ETH','SOL','HYPE'].map(s=>{let x=t.rt[s];return (x.requests-x.missed)+'/'+x.requests}),...[0,1,2,3,5,6].map(j=>money(t.legs[j]-b.legs[j]))]));
 h+='</details></section><section><h2>02　撤销前三大贡献段 · 相对原挂法</h2><p>在13个预先冻结的危机与恢复段中，按主压平均对数增量排序。仅在所选三段恢复原报价，重放全程，不删市场收益，不清持仓或失败计数。共同列使用原先两套50%对照各自选中的三段。逐成本列改用各自成本的排序。</p>';
 h+=table('方案 全期差U 各自前三撤销后U 撤销后回撤 撤销后Calmar 共同双向U 共同减仓U 逐成本对数U 逐成本现金U',q.slice(1).map((t,i)=>[names[i+1],money(t.fixed.pnl-base),money(t.after.pnl-base),pct(t.after.calendar_dd),num(t.after.calmar),...t.common.map(v=>money(v-base)),money(t.other.log.gain),money(t.other.cash.gain)]));
 h+='<div><svg viewBox="0 0 940 326"><text x="15" y="22">各自前三撤销后的累计现金差（U）</text>';
 q.slice(1).forEach((t,i)=>{let val=t.after.pnl-base,x=val*.127,y=49+31*i;h+='<text x="15" y="'+(y+6)+'">'+names[i+1]+'</text><rect x="'+(400+Math.min(x,0))+'" y="'+(y-9)+'" height="18" width="'+Math.abs(x)+'" fill="'+(x>0?'#087664':'#ba4d2d')+'"/><text x="818" y="'+(y+6)+'">'+money(val)+'</text>'});
 h+='</svg></div><details><summary>各方案撤销时段与正贡献集中度</summary>'+table('方案 第一 第二 第三 最大段 前三段 有效正段 负贡献对数差',q.slice(1).map((t,i)=>[names[i+1],...t.top.map(n=>ev[n]),pct(t.con.top1),pct(t.con.top3),num(t.con.effective),pct(t.con.negative_sum)]))+'</details>';
 h+='<details><summary>按所选对照计算新增贡献并撤销</summary>'+table('方案 参照 增量前三段撤销后U 撤销后回撤 撤销后Calmar 正段数',q.slice(3).map((t,i)=>{let v=t.comp[r];return [names[i+3],names[r],money(v.after.pnl-cash),pct(v.after.calendar_dd),num(v.after.calmar),v.top.length+'段入选']}))+'</details></section>';
 h+='<section><h2>03　抗过拟合 · 对照'+names[r]+'</h2>';
 h+=table('方案 126首尾 252首尾 双胜窗数 等敞口对照Calmar 去最佳最低Calmar 延迟Calmar 滚动Calmar 修正DSR 超额DSR',q.slice(3).map((t,i)=>{let a=t.comp[r];return [names[i+3],a.wins.slice(0,2).join(' · '),a.wins.slice(2).join(' · '),a.joint.join('/'),num(a.match),num(a.omit),num(t.delay.calmar),num(a.walk),pct(t.dsr),pct(t.excess)]}));
 h+='<small>双胜窗指收益不降且回撤降低。修正DSR基于策略净收益，超额DSR针对相对原挂法的逐期净收益差。滚动测试对照 Calmar 为 '+num(b.phase.wf.calmar)+'。</small>';
 h+=table('方案 全期 等名义 延迟 半年 年度 邻档 集中度 撤最佳 滚动 综合约束',q.slice(3).map((t,i)=>[names[i+3],...['full','matched','delay','126','252','neighbors','concentration','omit_best','walk_forward','original_limits'].map(k=>t.comp[r].gates[k])]));
 h+='<details><summary>规模、延迟、篮子、费用和回撤持续时间</summary>'+table('方案 5万Calmar 10万Calmar 复利Calmar 慢成交Calmar 无HYPE差U 有HYPE差U ≥10%段 水下期 尾损 交易费U 平均名义',q.map((t,i)=>[names[i],...['small','large','compound','slow'].map(k=>num(t[k].calmar)),...['pre','post'].map(k=>money(t.phase[k].pnl-b.phase[k].pnl)),t.fixed.dd10,t.fixed.duration,pct(t.fixed.cvar95),Math.round(t.fixed.fees),pct(t.fixed.gross)]))+'</details>';
 h+='<details><summary>全部21个新配置</summary>'+table('版本 减仓覆盖 指数年化 累计指数收益 终值指数U 最大回撤 Calmar 夏普 Sortino 换手倍数 现金净差U',Object.entries(adj[c]).map(([k,v])=>[k,pct(v.cover),pct(v.cagr),pct(v.ending/75000-1),Math.round(v.ending),pct(v.calendar_dd),num(v.calmar),num(v.sharpe),num(v.sortino),num(v.turn),money(v.pnl-cash)]))+'</details></section>';
 el('app').innerHTML=h}
el('cost').onchange=draw;el('ref').onchange=draw;draw()
</script></html>"""
if __name__=='__main__':render()
