"""Build the self-contained Z3.80/81 capacity report from verified output."""
from .z3_size80_audit import *
def render():
    z.pool.shared.old.verified(RUN)
    result=read_json(RUN/'results.json')
    ledger=read_json(RUN/'ledger.json')
    stats=result['results']
    values={}
    for mode,b in product(MODES,SIZES):
        modekey=mode+str(b)
        group=values[modekey]={}
        for v in CAPS:
            k=name(mode,b,v)
            u=group[v]={}
            for c,t in stats[k].items():
                w=ledger['paths'][k][c];y=np.array(w['nav'])
                assert abs(y[-1]-t['ending'])<1e-6
                dd=np.array(w['calendar'])
                assert abs(max(1-dd/np.maximum.accumulate(dd))-t['calendar_dd'])<1e-10
                u[c]={a:x for a,x in t.items() if isinstance(x,(int,float))}
                u[c].update(cover=t['all']['coverage'],exit=t['exit']['coverage'],pre=t['phases']['pre']['cagr'],post=t['phases']['post']['cagr'],
                   late=t.get('delay',{}).get('calmar'),wf=t['phases']['wf']['calmar'])
                if v in LEVEL:
                    u[c]['dsr']=result['dsr'][k][c]['adjusted']
                    u[c]['audit']={}
                    for ctrl in (0,20):
                        if ctrl==v:continue
                        a=result['audits'][k][name(mode,b,ctrl)]
                        j=a[c];cc=j['concentration']
                        u[c]['audit'][ctrl]=dict(cal=j['matched']['calmar'],top=cc['top1'],three=cc['top3'],effective=cc['effective'],neg=cc['negative_sum'],
                            omit=min(j['omit'].values(),default=None),gates=a['decision']['gates'],
                            win=[str(j['windows'][h]['wins'])+'/'+str(j['windows'][h]['count']) for h in ['126-head','126-tail','252-head','252-tail']],
                            joint=[sum(q['joint'] for q in j['windows'][h]['rows']) for h in ['126-head','126-tail','252-head','252-tail']])
        sel=result['walk'][name(mode,b,20)]
        group['walk']=[sel[c]['calmar'] for c in COST]
        group['choices']=[[ledger['dates'][int(i)],v] for i,v in sorted(sel['picks'].items(),key=lambda t:int(t[0]))]
        group['pbo']=result['pbo'][name(mode,b,20)]['pbo']
    detail={k:[a['pbo'],sum(i['rank_fraction']==.5 for i in a['splits'])] for k,a in result['pbo'].items() if k in ('6','8','history6','history8')}
    html=PAGE.replace('DATAHERE',json.dumps(values,allow_nan=False)).replace('PBOHERE',json.dumps(detail))
    out=RUN.parent.parent/'backtest_catalog'/(RUN.name+'.html')
    atomic_write(out,html.encode())
    atomic_write(out.with_suffix('.binding.json'),canonical(dict(report=digest(out),result=digest(RUN/'results.json'),code=digest(Path(__file__)),status='research_only')))
    print(out,detail)
PAGE="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Z3.80 与 Z3.81 ｜ 预算与执行规模</title>
<style>body{font:16px/1.7 system-ui;color:#18334b;background:#f4f7fa;max-width:1220px;margin:30px auto;padding:0 16px}header{background:#143451;padding:24px;color:white;border-radius:15px}h1{font-size:26px}h2{font-size:20px;color:#007260}section{background:white;border-radius:12px;padding:10px 20px;margin:16px 0}nav{padding:12px;background:#e4eeef;position:sticky;top:0;z-index:1}select{padding:8px;border:0;margin:3px 10px 3px 3px;color:#123f50;font-size:15px}div{overflow:auto}table{border-collapse:collapse;white-space:nowrap;width:100%;font-size:14px}th,td{padding:7px;text-align:right;border-bottom:1px solid #d5e3eb}th{background:#e8f2f3}tr:hover{background:#fff1ce}tr.focus{color:#006452;background:#e0f7eb;font-weight:bold}td:first-child{text-align:left}small{color:#506478}svg{min-width:690px;width:100%}summary{color:#006452;font-weight:bold;cursor:pointer}</style>
<header>QuantSaaS　/　2021-10-06 至 2026-12-18　/　1306 个共同收盘收益
<h1>额外预算与执行规模：两种账本的取舍</h1>正式 Z3.73-20 保持不变。高预算在小规模下提高收益，也扩大回撤。固定执行规模的指数年化不能当作固定本金的实际现金回报。</header>
<nav>本金<select id="size"><option>50000</option><option selected>75000</option><option>100000</option><option>200000</option><option>500000</option><option>1000000</option></select> 成本<select id="cost"><option value="main">主 · 10 基点</option><option value="stress">压力 · 30 基点</option></select> 账本<select id="mode"><option value="fixed">81 · 固定执行</option><option value="compound">80 · 连续复利</option></select> 参照上限<select id="ref"><option selected>20</option><option>0</option></select></nav>
<main id="panel"></main>
<section><h2>复核口径</h2>
<p>10 万为策略预授权的原始保证金参考值。下单前限仓使用模拟账户当时权益。固定账本在每个纽约共同收盘结算后补足或取出盈亏，持仓数量不变。指数按各期净收益率连乘，期内每日按当期起点估值。固定本金净盈亏为各期现金盈亏之和，资金划转无利息或费用。现金回撤按共同收盘累计现金盈亏的最高点回落计算。</p>
<p>加密仓按日决策，北京08点被动报价。分钟数据仅模拟成交。主／压成本使用1%／0.5%分钟量参与上限。成交覆盖是成交数量按信号锚价加权占请求额之比，整笔成交率按笔数。V7 沿用冻结日收益代理，因此成交覆盖、显式交易费用、换手与剩余请求仅指加密。未含真实排队、冲击成本或大规模V7成交限制。正预算是原动态乘数上限，0%仍保留下行减仓。</p>
<p>按2025-09-05实际入篮切分。自然日最大回撤与共同收盘 Calmar 分列。窗口首尾各切非重叠样本，前126期不计，126日余46期，252日余172期。滚动训练从504期开始，每126期按双成本较低Calmar重新选档，隔一天连续回放。跨规模试验族包含108条预算路径，早期历史族按同窗至12月10日合并，历史搜索仍有缺口。独立前瞻尚未完成。</p></section>
<script>
const data=DATAHERE, pbo=PBOHERE, levels=[0,10,20,30,40,50,60],all=[-1,0,5,10,15,20,30,40,50,60],sizes=[50000,75000,100000,200000,500000,1000000];
const el=id=>document.getElementById(id),pct=n=>n==null?'—':(100*n).toFixed(2)+'%',n=x=>x==null?'—':x.toFixed(3),u=x=>x==null?'—':Math.round(x).toLocaleString('en-US'),tag=v=>v<0?'Z2':v+'%';
const table=(h,rows)=>'<div><table><tr>'+h.split(' ').map(x=>'<th>'+x+'</th>').join('')+'</tr>'+rows.map(row=>'<tr class="'+(row[0]=='20%'?'focus':'')+'">'+row.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table></div>';
function draw(){
const size=el('size').value,c=el('cost').value,mode=el('mode').value,ref=Number(el('ref').value),a=data[mode+size],v=i=>a[i][c],set=levels.filter(i=>i!==ref);
let h='<section><h2>01　两种账本的加密成交覆盖率</h2><div><svg viewBox="0 0 920 250">';
for(let y=20;y<=80;y+=15)h+='<path d="M60 '+(220-(y-20)*3)+'h810" stroke="#cddfe6"/><text x="12" y="'+(225-(y-20)*3)+'">'+y+'%</text>';
for(const [j,m] of ['fixed','compound'].entries()){const color=j?'#b76424':'#007b6b';const pts=levels.map((i,k)=>[80+128*k,220-(data[m+size][i][c].cover*100-20)*3]);h+='<text fill="'+color+'" x="'+(60+j*180)+'" y="22">'+(j?'连续复利':'固定执行')+'</text><polyline stroke="'+color+'" fill="none" stroke-width="3" points="'+pts.map(x=>x.join(',')).join(' ')+'"/>';pts.forEach(([x,y],k)=>h+='<circle fill="'+color+'" cx="'+x+'" cy="'+y+'" r="4"/>'+(j?'':'<text x="'+(x-10)+'" y="245">'+tag(levels[k])+'</text>'))}
h+='</svg></div></section><section><h2>02　'+el('mode').selectedOptions[0].text+'　/　'+u(+size)+' U　/　'+el('cost').selectedOptions[0].text+'</h2>';
h+=table('上限 指数年化 最大回撤 Calmar 夏普 Sortino 加密覆盖 减仓覆盖 整笔成交 净盈亏U 现金回撤U',all.map(i=>{const t=v(i);return [tag(i),pct(t.cagr),pct(t.calendar_dd),n(t.calmar),n(t.sharpe),n(t.sortino),pct(t.cover),pct(t.exit),pct(t.complete),u(t.pnl),u(t.cash_drawdown)]}));
h+='<details><summary>收益、持仓、费用及分段</summary>'+table('上限 累计指数收益 终值指数U 名义均值 尾损 水下期 ≥10%段数 上涨捕获 换手倍数 成交费U 资金费U 无HYPE年化 有HYPE年化',all.map(i=>{const t=v(i);return [tag(i),pct(t.total),u(t.ending),pct(t.gross),pct(t.cvar95),t.duration,t.dd10,pct(t.capture),n(t.turn),u(t.fees),u(t.funding),pct(t.pre),pct(t.post)]}))+'</details></section>';
h+='<section><h2>03　所有规模 · 年化 / 最大回撤 / 成交覆盖</h2>'+table('上限 '+sizes.map(x=>x/10000+'万').join(' '),levels.map(i=>[tag(i),...sizes.map(b=>{const t=data[mode+b][i][c];return [t.cagr,t.calendar_dd,t.cover].map(pct).join(' / ')})]))+'</section>';
h+='<section><h2>04　相对'+ref+'%的稳定性</h2>'+table('上限 126首尾 252首尾 收益回撤双胜数 等名义参照Calmar 延迟Calmar 修正DSR 最大贡献 前三 有效段 负贡献 去最佳最低Calmar',set.map(i=>{const t=v(i),q=t.audit[ref];return [tag(i),q.win.slice(0,2).join(' · '),q.win.slice(2).join(' · '),q.joint.join('/'),n(q.cal),n(t.late),pct(t.dsr),pct(q.top),pct(q.three),n(q.effective),pct(q.neg),n(q.omit)]}));
h+='<p>参照延迟 Calmar '+n(v(ref).late)+'。固定参照后段 Calmar '+n(v(ref).wf)+'，滚动选档 '+n(a.walk[c==='main'?0:1])+'。各训练截止日及所选上限 '+a.choices.map(x=>x[0]+' '+x[1]+'%').join('，')+'。</p>';
const gates=['full','matched','delay','126','252','neighbors','concentration','omit_best','walk_forward','original_limits'];
h+=table('双成本 全期 等名义 延迟 126 252 近邻 集中度 去最佳 滚动 收益及回撤',set.map(i=>[tag(i),...gates.map(g=>v(i).audit[ref].gates[g])]));
h+='<p>本档9组八块 PBO '+pct(a.pbo)+'。全族6/8块 PBO '+pct(pbo['6'][0])+' / '+pct(pbo['8'][0])+'；合并历史6/8块 '+pct(pbo.history6[0])+' / '+pct(pbo.history8[0])+'。历史诊断不替代前瞻。</p></section>';
el('panel').innerHTML=h}
document.querySelectorAll('select').forEach(x=>x.onchange=draw);draw()
</script></html>"""
if __name__=='__main__':render()
