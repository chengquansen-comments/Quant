"""Offline drill-down, contribution sums and complete J21 history."""
from .z8_j21_alignment import *
from tools.market.jm8_v11 import write_frozen
dest=cat(diag)
names=dict(zip(cols,['加密','V7','第三仓','BTC','ETH','SOL','HYPE','SOXX 信号 · 空头腿','SMH 信号 · 空头腿','SOXX 信号 · 多头腿','SMH 信号 · 多头腿','V7 未分摊','LLY','GLD','SLV','BNO','SPCX','ANT','缩放成本']))
costnames=dict(main='主成本',stress='压力成本')
periods=dict(all='全期',pre='无 HYPE',post='有 HYPE')
notes=[
'优先检验 V7 同时做空 SOXS、做多 SOXL 时的半导体方向敞口，并联测早期回补。第二优先是无 HYPE 段的 SOL 存量风险。第三仓保持观察。J21 仅为历史分解，未改动 J01、正式策略、前瞻或交易权限。',
'主成本 42 次超过 5% 的独立回撤中，22 次最大拖累是加密，19 次为 V7，1 次为第三仓。超过 15% 的 13 次中，V7 主导 7 次，加密主导 6 次。全期这 13 次损失的 53.40% 来自 V7，45.78% 来自加密。全期没有单一仓位始终主导。',
'无 HYPE 段主成本 8 次超过 15% 的回撤，加密占损失 71.88%，SOL 单腿占 45.07%。压力成本对应 9 次、75.03% 和 47.28%。去掉各自最大回撤事件，加密仍占 68.20% / 72.64%。因此需要单独检验早期加密风险，避免用最近行情决定全历史规则。',
'有 HYPE 段两档各有 5 次超过 15% 的回撤，全部由 V7 主导。V7 占下跌净损失 94.43% / 93.39%，占收复阶段净收益 99.01% / 100.39%。去最大事件后，V7 损失占比仍为 95.65% / 94.46%。分段反映时期差异，不能认定由 HYPE 入篮导致。',
'在后段 318 个共同收盘收益日中，152 日的前一目标同时做空 SOXS、做多 SOXL。两者对半导体方向同向。后段 5 次深回撤各自 V7 净损失最大的交易日均处于这个状态。主成本下该状态贡献了这 5 次 V7 净损失的 91.67%，也贡献其恢复的 83.27%。同期 V7 额外倍率的账面增量仅占其净损失约 3.97%。分拆不重新计算成交，不能解释为可节省的损失。',
'有 HYPE 段这 5 次深回撤，首次在共同收盘看到回撤超过 5%、10%、15% 后，距谷底的净损失分别还占总深度的 43.37%、25.06%、5.38%。这是从首次可见点到事后谷底的净变化。未扣下一次挂单延迟、未成交、假信号或反弹损失，不能当作可避免比例。谷底后最多 3 个共同收盘已贡献 V7 恢复的 52.55% / 50.71%。',
'第三仓有独立风险。M40 中 BNO 拖累 5.81 个百分点，组合回撤 6.76%。M42 截至 2026-12-10 仍未恢复，加密拖累 13.55 点，V7 拖累 3.64 点，第三仓抵消 4.12 点，主要来自 LLY。最新未恢复事件不进入完成恢复分母。']
method=[
'J01 为 Z8.J01-vote-style25@0.1.0。J21 为 Z8.J21-legs、Z8.J21-drawdowns、Z8.J21-alignment 各 @0.1.0。2021-10-06 至 2026-12-10，10 万 USDT 复利，单边主压成本 10 / 30 基点。沿用原日级历史时钟、345 报价、部分成交、资金费和库存；不回填新决策时钟。使用日历估值点，不代表盘中最大损失。主压分别识别事件，不能把相同编号强配为同一笔。',
'从最后一个前高到首次收复为一个事件，最低权益首次出现日为谷底。严格超过 5%、10%、15%、20% 的次数逐层包含，另附互斥档。未恢复以样本末日截断。峰至谷、谷至收复用自然日差，中位恢复时间只取完成事件。2025-09-05 收盘为入篮分界。按峰日归段，跨界 M28 和 S28 各算一次。另给分界日重设高水位、逐段按实际日期切开两种口径。',
'损失贡献为峰至谷分腿净损益的相反数除以该次前高权益，正值为损失，负值为抵消。恢复贡献为谷至首次收复的分腿净损益除以同一前高权益，保留收盘越过前高的部分，故总恢复可大于跌幅。汇总占比为逐次百分点相加后除以组合合计，亏损与恢复分母分开。贡献可为负或超过 100%，加总的百分点不是复合收益。',
'加密按原分钟成交、资金费及手续费重建日历净损益。V7 净收益按组合实际记账，内部沿用冻结的 SOXX、SMH 各两条信号腿，标签不是直接买卖同名 ETF。四腿按参考单位净值变动和敞口缩放计算，与子仓净收益的差额归 V7 未分摊，未强分给任何一腿。第三仓为原 195 历史代理，保留原账本对核心缩放费的归属。第三仓与 V7 在共同收盘记账。工具同向分析取上次共同收盘目标，不代表原生合约实际成交。',
'回撤及恢复贡献均为历史诊断，未拟合交易参数，未把后见谷底当日线信号。主压和去单次仅检查来源稳定性。后段深回撤只有 5 次，尚不能据此选定防守门槛。']
def pretty(x):return '—'if x in ('',None)else f'{float(x):.2f}'
def records(folder,n):
    def cv(k,v):
        if not v:return None
        if k in ['id','cost','scope','phase','driver','rebound','driver_leg','rebound_leg']:return v
        try:return float(v)
        except ValueError:return v
    return [{k:cv(k,v) for k,v in t.items()}for t in data(folder,n)]
def render():
    sources={q.name:verified(q)for q in (out,eventsdir,diag)}
    E=[v for v in records(eventsdir,'episodes')if v['scope']=='full']
    S=[v for v in records(eventsdir,'summary')if v['scope']=='full']
    T=[v for v in records(eventsdir,'crossings')if v['scope']=='full']
    V=records(diag,'v7')
    assert len(E)==84 and len(V)==84 and len({e['id']for e in E})==84
    assert {e['id']for e in E if e['cross']}=={'M28','S28'}
    with np.load(out/'daily.npz')as z:
        dates=z['dates'].tolist();curves={c:nav.tolist()for c,nav in zip(cost,z['nav'])}
    payload=dict(E=E,S=S,T=T,V=V,labels=names,cols=cols,dates=dates,curves=curves)
    md=['# J21 · J01 回撤与恢复归因','',*sum(([v,'']for v in notes),[])]
    for c in cost:
        md+=['## '+costnames[c],'','|区间|严格超过|次数|已恢复|跌至谷底中位天数|收复中位天数|加密损失占比|V7 损失占比|第三仓损失占比|','|---|---:|---:|---:|---:|---:|---:|---:|---:|']
        for r in S:
            if r['cost']!=c or r['mode']!='nested':continue
            values=[periods[r['phase']],str(int(r['threshold']))+'%',str(int(r['episodes'])),str(int(r['closed'])),pretty(r['fall_median']),pretty(r['rise_median'])]
            values+=[f"{r[k+'_loss']/r['peak_pp']:.2%}"if r['peak_pp']else '—'for k in sleeves]
            md.append('|'+'|'.join(values)+'|')
        md+=['','### 每次事件，贡献单位为前高权益的百分点','','|序号|前高|谷底|收复|回撤|加密损失|V7损失|第三仓损失|加密恢复|V7恢复|第三仓恢复|','|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|']
        for r in E:
            if r['cost']!=c:continue
            values=[r['id']+('＊'if r['cross']else ''),r['peak'],r['trough'],r['end']if r['recovered']else '未恢复',pretty(r['depth'])+'%']
            values+=[pretty(r[t+'_'+k])if t=='loss'or r['recovered']else '—'for t in ['loss','recover']for k in sleeves]
            md.append('|'+'|'.join(values)+'|')
        md+=['','＊ 该事件在恢复期间跨越入篮日。','']
    md+=['## 计算与局限','',*sum(([v,'']for v in method),[])]
    doc=HEAD+''.join('<p>'+n+'</p>'for n in notes[1:])+'<h2>口径与限制</h2>'+''.join('<p>'+n+'</p>'for n in method)+'</article><script>const data='+json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(',',':'))+';'+JS+'</script></html>'
    atomic_write(diag/'report.md',('\n'.join(md)+'\n').encode())
    atomic_write(diag/'state.json',canonical(dict(version='Z8.J21@0.1.0',goal='逐次归因并识别优先方向',results=notes,baseline=j1,limit=method,orders_enabled=False,forward=0,
        next='按原双成本比较V7空SOXS与多SOXL同向满载时的提前预警、分步减仓及快速恢复，单独验证早期SOL。需等敞口和留现对照。禁止以后段日期作为交易条件。')))
    atomic_write(dest/'J21.html',doc.encode())
    atomic_write(dest/'J21.binding.json',canonical(dict(sources=sources,html=digest(dest/'J21.html'),state=digest(diag/'state.json'),report=digest(diag/'report.md'),renderer=digest(Path(__file__)))))
    print(dest/'J21.html')
HEAD="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>J21 · 每次回撤的来源与恢复</title>
<style>body{font:16px/1.65 system-ui;color:#163442;background:#f3f6f8;max-width:1230px;margin:auto;padding:3vw}header{background:#103644;color:white;border-radius:16px;padding:25px}h1{font-size:clamp(22px,3vw,35px);margin:8px 0}h2{font-size:21px;margin:25px 0 9px}select,button{font:inherit;padding:6px 11px;border-radius:6px;border:1px solid #809ca1;background:white;color:#154655;margin:4px;cursor:pointer}button:hover{background:#daf4ec}small{color:#516677}header b{color:#ffda91}#cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(153px,1fr));gap:9px;margin:12px 0}#cards div{padding:12px;border-radius:10px;background:white}strong{display:block;font-size:22px;color:#00685d}table{width:100%;white-space:nowrap;text-align:right;border-collapse:collapse;background:white;font:14px/1.55 system-ui;font-variant-numeric:tabular-nums}th,td{padding:6px 10px;border-bottom:1px solid #e1e9ed}th{position:sticky;top:0;background:#dae8ef;z-index:1}td:first-child,th:first-child{text-align:left}tr:hover,tr.sel{background:#fff1d7}tr.group{font-weight:bold;background:#e3f3f1}table button{padding:2px 7px;margin:0}section{overflow:auto}#episodes{max-height:380px}#plot{background:white;padding:7px;border-radius:9px}svg{width:100%;max-height:244px}svg text{font:14px system-ui;fill:#214453}article{max-width:960px}summary{cursor:pointer;font-weight:600}details{margin-top:14px}span{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:5px}.bad{color:#9a3915}.good{color:#007565}#toolbar{padding:12px 0}</style>
<header>J21　/　J01 固定账本　/　2021-10-06 至 2026-12-10<h1>每次回撤由谁造成，靠谁恢复</h1><b>早期重点看 SOL，后期重点看 V7 同向敞口。</b>　双成本 · 日历估值 · 历史诊断</header>
<div id="toolbar"><label>账本<select id="cost"><option value="main">主成本</option><option value="stress">压力成本</option></select></label><label>阶段<select id="phase"><option value="all">全期</option><option value="pre">无 HYPE</option><option value="post">有 HYPE</option></select></label><label>深度<select id="threshold"><option>5</option><option>10</option><option selected>15</option><option>20</option></select>%</label><select id="mode"><option value="nested">严格超过</option><option value="band">至下一档，含上限</option></select><button id="reset">全部回撤</button></div>
<div id="cards"></div><section id="sums"></section>
<small>损失为正，抵消损失为负。恢复为正，拖累恢复为负。汇总先把每笔损益除以当次前高权益，再加总百分点。恢复汇总仅计已收复事件。</small>
<h2>01　独立事件 · 点击编号查看分腿</h2><section id="episodes"></section><small>＊ 表示跨越 HYPE 入篮日，按前高所在阶段计一次。未收复事件展示截至样本末日的状态。表内贡献均为前高权益的百分点。</small>
<div id="panel"><h2 id="title"></h2><section id="plot"></section><div id="meta"></div><section id="detail"></section><h2>首次跨过回撤阈值</h2><section id="time"></section><small>若到谷底仍未在共同收盘看到对应回撤，剩余损失记零。共同收盘之后还有执行与流动性延迟。</small></div>
<details><summary>查看筛选事件的分腿汇总</summary><section id="alllegs"></section></details>
<article><h2>02　来源、恢复速度与优化优先级</h2>"""
JS=r"""
const $=x=>document.getElementById(x), L=data.labels;
const fmt=(x,d=2)=>x==null?'—':(Math.abs(x)<.5*10**(-d)?0:x).toFixed(d);
const per=x=>x==null?'—':fmt(100*x)+'%';
const table=(h,r)=>'<table><thead><tr>'+h.split(' ').map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+r.map(x=>'<tr class="'+(x.cls||'')+'">'+x.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
const sum=(a,key)=>a.reduce((n,v)=>n+v[key],0);
let filtered=[];
function render(){
 const c=$('cost').value,p=$('phase').value,t=+$('threshold').value,m=$('mode').value;
 filtered=data.E.filter(r=>r.cost===c&&(p==='all'||r.phase===p)&&(m==='band'?r.bucket===t:r.depth>t));
 const s=data.S.find(r=>r.cost===c&&r.phase===p&&r.threshold===t&&r.mode===m);
 const closed=filtered.filter(r=>r.recovered);
 $('cards').innerHTML=[['独立事件',s.episodes],['已收复',s.closed],['最大深度',s.worst==null?'—':fmt(s.worst)+'%'],['跌至谷底中位天数',fmt(s.fall_median,1)],['收复中位天数',fmt(s.rise_median,1)],['加密与 V7 同损',s.joint]].map(a=>'<div><small>'+a[0]+'</small><strong>'+a[1]+'</strong></div>').join('');
 function total(keys){return table('仓位 下跌贡献合计 损失占比 最大拖累次数 恢复贡献合计 恢复占比 最大恢复次数',keys.map(k=>{
   const loss=sum(filtered,'loss_'+k),gain=sum(closed,'recover_'+k),big=data.cols.indexOf(k)<3?'':'_leg';
   return [L[k],fmt(loss),s.peak_pp?per(loss/s.peak_pp):'—',filtered.filter(r=>r['driver'+big]===k).length,fmt(gain),s.recovery_pp?per(gain/s.recovery_pp):'—',closed.filter(r=>r['rebound'+big]===k).length];
 }))}
 $('sums').innerHTML=total(data.cols.slice(0,3));$('alllegs').innerHTML=total(data.cols.slice(3));
 $('episodes').innerHTML=filtered.length?table('编号 前高 谷底 收复 最大回撤 下跌天数 恢复天数 加密损失 V7损失 第三仓损失 最大拖累 主要恢复仓',filtered.map(r=>['<button onclick="selectEvent(\''+r.id+'\')">'+r.id+(r.cross?'＊':'')+'</button>',r.peak,r.trough,r.recovered?r.end:'未收复',fmt(r.depth)+'%',r.fall,r.recovered?r.rise:'—',...data.cols.slice(0,3).map(k=>fmt(r['loss_'+k])),L[r.driver],L[r.rebound]||'—'])):'该区间没有符合条件的事件。';
 $('panel').hidden=!filtered.length;
 if(filtered.length)selectEvent(filtered.reduce((a,b)=>a.depth>=b.depth?a:b).id);
}
function selectEvent(id){
 const r=filtered.find(v=>v.id===id),v=data.V.find(t=>t.id===id);
 Array.from($('episodes').querySelectorAll('tbody tr')).forEach((el,i)=>el.classList.toggle('sel',filtered[i].id===id));
 $('title').textContent=id+'　'+r.peak+' 至 '+r.end+'　'+(r.recovered?'已收复':'尚未收复');
 const i=data.dates.indexOf(r.peak),j=data.dates.indexOf(r.end),k=data.dates.indexOf(r.trough)-i;
 const q=data.curves[r.cost].slice(i,j+1).map(x=>100*(x/r.peak_nav-1)),mx=Math.max(...q)+1,mn=Math.min(...q)-1;
 const X=i=>53+842*i/(q.length-1),Y=x=>14+146*(mx-x)/(mx-mn);
 let svg='<svg viewBox="0 0 950 207" role="img" aria-label="相对前高的日历净值曲线"><path d="M53 '+Y(0)+'H895" stroke="#859ca4" stroke-dasharray="5 4"/><text x="12" y="'+(Y(0)+5)+'">0%</text>';
 for(let seg of [[0,k,'#be5123'],[k,q.length-1,'#007568']])svg+='<polyline fill="none" stroke-width="2.6" stroke="'+seg[2]+'" points="'+q.slice(seg[0],seg[1]+1).map((y,i)=>X(i+seg[0])+','+Y(y)).join(' ')+'"/>';
 svg+='<circle fill="#b44420" r="4" cx="'+X(k)+'" cy="'+Y(q[k])+'"/><text x="'+Math.max(55,Math.min(690,X(k)-60))+'" y="178">'+r.trough+'　−'+fmt(r.depth)+'%</text><text x="53" y="199">'+r.peak+'</text><text x="813" y="199">'+r.end+'</text></svg>';
 $('plot').innerHTML=svg;
 $('meta').innerHTML='<p>前高 '+fmt(r.peak_nav/10000)+' 万 U，谷底 '+fmt(r.trough_nav/10000)+' 万 U。'+(r.recovered?'从谷底上涨 '+fmt(r.from_low)+'% 收复前高。':'截至期末仍低于前高 '+fmt(-r.over)+'%。')+'</p>'+(v.loss_day&&v.loss_impact>0?'<p>V7 最大单日拖累在 '+v.loss_day+'，损失 '+fmt(v.loss_impact)+' 点。前一共同收盘目标为 SOXS '+per(v.loss_soxs)+'、SOXL '+per(v.loss_soxl)+'、SPY '+per(v.loss_spy)+'，V7 倍率 '+fmt(v.loss_mult)+'。</p>':'');
 const order=[0,3,4,5,6,1,7,8,9,10,11,2,12,13,14,15,16,17,18];
 const mark=(x,pos)=>'<span style="background:'+(x>0===pos?'#b64e28':'#007967')+';opacity:'+Math.min(1,Math.abs(x)/3)+'"></span>'+fmt(x);
 $('detail').innerHTML=table('仓位 下跌贡献 损失占比 恢复贡献 恢复占比 区间净贡献',order.map(i=>{
    const key=data.cols[i],a=r['loss_'+key],b=r['recover_'+key];
    const row=[(i<3?'':'　')+L[key],mark(a,true),per(a/r.depth),r.recovered?mark(b,false):'—',r.recovered?per(b/r.recovered_pp):'—',fmt(b-a)];if(i<3)row.cls='group';return row;
 }));
 $('time').innerHTML=table('严格超过 首次日历日 首次共同收盘 当时回撤 剩余天数 后续净损失点 加密 V7 第三仓',data.T.filter(t=>t.id===id).map(t=>[t.threshold+'%',t.first,t.common||'未见',t.common?fmt(t.at_first_common)+'%':'—',t.days_before_low,fmt(t.after),fmt(t.left_crypto),fmt(t.left_v7),fmt(t.left_third)]));
}
for(const k of ['cost','phase','threshold','mode'])$(k).onchange=render;
$('reset').onclick=()=>{$('phase').value='all';$('threshold').value='5';$('mode').value='nested';render()};
render();"""
if __name__=='__main__':render()
