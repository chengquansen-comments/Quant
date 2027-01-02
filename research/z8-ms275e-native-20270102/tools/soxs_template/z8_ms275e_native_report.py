"""MS275E native parity report. Public simulated artifacts only."""
from .z8_ms275e_native_diff import *
from tools.data_center.storage import atomic_write
from tools.market.jm8_v11 import write_frozen
import html
def generate():
    seals={p.name:check(p)for p in [*sorted(H.glob('04-*')),D]}
    for p in H.glob('04-*'):
        pr=read(p/'protocol.json')
        for name,digest in pr['data_visibility']['code'].items():assert sha(Path(name))==digest
    rows=loadcsv(D/'overview.csv');checks=loadcsv(D/'checks.csv')
    assert not any(int(t['failed'])for t in checks)
    windows=loadcsv(D/'windows.csv')
    lines=[];page=[]
    def h(s):
        lines.append('## '+s+'\n');page.append('<h2>'+html.escape(s)+'</h2>')
    def para(s):
        lines.append(s+'\n');page.append('<p>'+html.escape(s)+'</p>')
    def table(header,values):
        lines.append('| '+' | '.join(header)+' |')
        lines.append('| '+' | '.join(['---']*len(header))+' |')
        page.append('<div class="grid"><table>')
        for i,row in enumerate([header]+values):
            if i:lines.append('| '+' | '.join(row)+' |')
            tag='th' if not i else 'td'
            page.append('<tr>'+''.join('<'+tag+'>'+html.escape(s)+'</'+tag+'>' for s in row)+'</tr>')
        page.append('</table></div>');lines.append('')
    title='MS275E · QuantSaaS 原生组合与 Python 逐日对账'
    lines.append('# '+title+'\n')
    para('同口径复测通过。主、压成本各核对 2,048 个日历估值点、1,410 个共同收盘、1,409 个共同收益期。两档均无超容差记录。加密委托记录、逐笔模拟成交和结算数量相同。第三仓主成本有三行成交数量存在浮点末位差，未改变策略结论。')
    para('正式版 Z8.MS275E@0.1.0，接口 ms275e-native@1.0.0。固定执行规模 75,000 U，主压单边费用 10／30 基点，基础倍率 1.075。实际执行规模保持固定，模拟净收益按日复合为净值指数。结果不代表真实账户盈亏、真实交易所成交或可扩大的资金容量。')
    h('窗口与收益')
    labels={'full':'含代理全窗','actual':'执行主窗','dual':'无 HYPE','post':'有 HYPE','native94':'原生合约重叠'}
    cost={'main':'主','stress':'压'}
    table(['窗口','成本','期数','原生年化','Python 年化','原生回撤','Python 回撤','原生 Calmar','Python Calmar','原生终值倍数'],[
        [labels[r['phase']],cost[r['cost']],r['n']]+[format(float(r[k]),'.4%')for k in ('go_annual','python_annual','go_calendar','python_calendar')]+[format(float(r[k]),'.5f')for k in ('go_calmar','python_calmar','go_terminal')] for r in windows])
    para('2021-05-03 首个有效共同收盘归一，至冻结终点 2026-12-10。2021-10-06 起为 1,300 期执行主窗，2025-09-05 为 HYPE 获准入篮日，前后分别 982 和 318 期。窗口重置高水位，不重置账户。年化按实际日历天数计算。回撤列包含周末与假日，Calmar 分母为共同收盘最大回撤。')
    h('仓位和执行差异')
    table(['成本','加密委托','逐笔成交','成交总额 U','第三仓非零成交行','最大目标权重差','尾仓数量差','日收益率最大差','最大回撤路径差','最大净值相对差'],[
        [cost[r['cost']],r['orders'],r['fills'],format(float(r['notional']),',.2f'),r['thirdTrades']]+[format(float(r[k]),'.3g')for k in ('worstGoal','qtyDelta','dailyReturn','worstDD','navRel')]for r in rows])
    para('核对标准为数量和权重差不超过 1e-9，现金差不超过 1e-5 U，日收益率与回撤差不超过 1e-10，归一净值相对误差不超过 1e-9。先核时间与方向，再核数量、价格、未成交量与金额。所有容差均在复测前登记。检查表分别保留非零差异行数和越界行数。')
    d0=[v for v in checks if v['cost']=='main'and v['field']=='third_notional'][0]
    para('主成本第三仓最大成交金额差为 '+format(float(d0['max_abs']),'.3g')+' U。压力成本第三仓逐项相同。分仓日损益的最大差分别为 '+'／'.join(format(float(r['cash']),'.3g')for r in rows)+' U。')
    h('计算边界')
    para('SaaS 注册表分别从 RunStep 和 RunBacktest 进入同一 ms275e.Step。共同日内分阶段推进成分币趋势、D06 退让、方向中心、主动回收、被动释放、风险增强和利润保护。每个阶段的原生结果交回适配器计算下一阶段，在途和旧库存随成交延续。独立 BTC 实验和提高杠杆实验均不在本次复测内。')
    para('原生回测使用本地组合流接口，不接受单币 K 线冒充组合。Go 计算分钟穿越、参与量和整手成交，逐次还原库存、交易费用及资金费，重算半导体分腿订阅损益和调拨费用、第三仓损益，以及共同日与日历净值。每档加密验收 2,723,100 分钟。')
    para('共用依赖包括 Python 侧上游子策略和净值份额、原 195 选标、原有通用审批、委托时间和报价规则、半导体分腿收益输入与第三仓成交适配器。加密回放使用同一报价和市场数据，双边成交记录逐笔比较。半导体核对至三腿净敞口、订阅和日结现金，第三仓核对至各标的订单与日结，未独立重建美股盘口排队。前 109 期用原代理持仓及开收盘模拟，单列代理交接，缺失的分钟成交不补造。')
    para('正式实仓只读入口采用本机 SaaS 计算进程。原有收据保留原核验并与 Go 对照，后续相邻收据由原生结果生成并与旧算法比对。不重建接管，不修改已记账的收据，不开启交易。研究输出不含实仓数据。')
    h('反证与修正')
    para('初次对接暴露了旧执行器对成交循环的依赖和双币参考前缀的状态重置要求。前缀与主路径现各用独立状态。01 轮直接取子账结算，无法定位部分费用。02c 拆解主成本后，2021-10-06 暴露交接费漏扣，随后发现预估调拨与实际订阅费混用。03 轮补回交接并按各腿订阅变化只扣一次，04 轮加入第三仓订单采集，完整重跑两端和两档成本。未采用原生失败版本，保留联调记录。')
    para('本次结果仅证明共用输入与上述执行粒度下的实现一致性。没有重新评估参数、独立样本外有效性或生产交易安全。')
    h('复核入口')
    para('05-diff 下 calendar.csv 为逐日收益、净值、回撤和加密库存，positions.csv 为逐共同日目标与三仓现金，crypto_fills.csv 与 third.csv 为成交对照，checks.csv 为字段门槛，windows.csv 为分段结果。04 前缀目录保存双方模拟账本、订单和冻结协议。')
    chart={}
    for row in loadcsv(D/'calendar.csv'):
        chart.setdefault(row['cost'],[]).append([row['date']]+[float(row[k])for k in ('native_nav','python_nav','native_dd','python_dd','native_return','python_return','relative')])
    view=html_page(title,chart,page)
    atomic_write(H/'report.md','\n'.join(lines).encode())
    atomic_write(CAT/'native.html',view.encode())
    state=dict(strategy='Z8.MS275E@0.1.0',interface='ms275e-native@1.0.0',matched=True,scope='相同上游的原生组合复核',windows=windows,overview=rows,seals=seals,orders=False)
    atomic_write(H/'state.json',json.dumps(state,indent=2,ensure_ascii=False).encode())
    write_frozen(CAT/'native.binding.json',dict(seals=seals,html=sha(CAT/'native.html'),report=sha(H/'report.md'),state=sha(H/'state.json'),code=sha(Path(__file__))))
def html_page(title,chart,page):
    return '''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'''+title+'''</title><style>
*{box-sizing:border-box}body{margin:0;background:#f1f5f7;font:15px/1.7 system-ui,"Microsoft YaHei";color:#183448}main{max-width:1210px;padding:32px 3vw;margin:auto}header{border-top:5px solid #176558;padding:22px 0 8px}small{color:#507180}h1{font-size:clamp(24px,3vw,38px);margin:8px 0 15px;line-height:1.35}h2{font-size:21px;margin-top:32px;border-top:1px solid #b9d2d5;padding-top:16px}.grid,section{overflow:auto;background:white;border:1px solid #cbdcdd;border-radius:9px}section{padding:18px}article p{max-width:990px}table{font-variant-numeric:tabular-nums;font-size:13px;white-space:nowrap;border-collapse:collapse;width:100%}td,th{padding:10px;text-align:right;border-bottom:1px solid #e1ebed}th{background:#173849;color:white}td:first-child{text-align:left}tr:hover td{background:#f0f9fb}select,input{color:inherit;font:inherit;margin-right:10px;padding:5px;border:1px solid #acc5ce;border-radius:5px}canvas{height:285px;width:100%;display:block;margin-top:6px}#t{width:100%;accent-color:#097e69}#tip{font-variant-numeric:tabular-nums}
</style><main><header><small>三仓核验　／　2021-05-03 — 2026-12-10</small><h1>'''+title+'''</h1></header><section>
<select id="cost" aria-label="成本"><option value="main">主成本</option><option value="stress">压力成本</option></select>
<select id="field" aria-label="指标"><option value="3">日历回撤</option><option value="1">净值倍数 · 对数轴</option><option value="5">日收益</option><option value="7">净值相对差</option></select>
<input aria-label="估值日" type="date" id="day" min="2021-05-03" max="2026-12-10">
<canvas id="p"></canvas><input type="range" id="t" min="0" max="2047" aria-label="选择日期">
<div id="tip"></div><small>实线为原生，橙色虚线为 Python。两条曲线接近重合，切到净值相对差可查看末位误差。移动指针或拖动滑块查看逐日结果。</small>
</section><article>'''+''.join(page)+'''</article></main>
<script>const series='''+json.dumps(chart,separators=(',',':'))+''',el=id=>document.getElementById(id),p=el('p'),c=p.getContext('2d'),slider=el('t');
slider.value=2047;
function draw(){
let a=series[el('cost').value],j=+el('field').value,index=+slider.value,w=p.clientWidth,h=p.clientHeight,r=window.devicePixelRatio||1;
el('day').value=a[index][0];p.width=w*r;p.height=h*r;c.scale(r,r);
const f=v=>j===1?Math.log10(v):j===3?-100*v:j===7?v*1e15:v*100;
let y=a.map(v=>f(v[j])),lo=Math.min(0,...y),hi=Math.max(0,...y),x=i=>70+(w-90)*i/(a.length-1),Y=v=>15+(hi-v)/(hi-lo||1)*(h-48);
c.font='12px system-ui';c.fillStyle='#325b6b';c.textAlign='right';
for(let i=0;i<=4;i++){let v=lo+(hi-lo)*i/4;c.strokeStyle='#dae6e9';c.beginPath();c.moveTo(70,Y(v));c.lineTo(w-20,Y(v));c.stroke();c.fillText(j===1?(10**v).toFixed(1)+'×':v.toFixed(1)+(j===7?'e−15':'%'),63,Y(v)+4)}
for(let n=0;n<(j===7?1:2);n++){c.lineWidth=n?1:1.8;c.strokeStyle=n?'#db772a':'#12635c';c.setLineDash(n?[5,5]:[]);c.beginPath();a.forEach((v,i)=>i?c.lineTo(x(i),Y(f(v[j+n]))):c.moveTo(x(i),Y(f(v[j+n]))));c.stroke()}
c.setLineDash([]);c.strokeStyle='#334d68';c.beginPath();c.moveTo(x(index),10);c.lineTo(x(index),h-31);c.stroke();let row=a[index],show=v=>j===1?v.toFixed(8):j===7?v.toExponential(4):(v*100).toFixed(7)+'%';
el('tip').textContent=row[0]+'　'+(j===7?'相对差 '+show(row[7]):'原生 '+show(row[j])+'　Python '+show(row[j+1])+'　差值 '+(row[j]-row[j+1]).toExponential(3));
for(let i=0;i<=4;i++){let q=Math.round(2047*i/4);c.fillText(a[q][0].slice(0,7),x(q),h-7)}}
p.onpointermove=e=>{slider.value=Math.round((e.offsetX-70)*2047/(p.clientWidth-90));draw()};slider.oninput=draw;el('field').onchange=el('cost').onchange=draw;el('day').onchange=()=>{let i=series.main.findIndex(v=>v[0]===el('day').value);if(i>=0)slider.value=i;draw()};window.addEventListener('resize',draw);draw();
</script></html>'''
if __name__=='__main__':generate()
