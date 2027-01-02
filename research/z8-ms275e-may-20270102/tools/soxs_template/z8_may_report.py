"""Build the public continuity and provenance report from sealed simulated ledgers."""
from pathlib import Path
import html,csv,json,hashlib,math
from tools.data_center.storage import atomic_write
from tools.market.jm8_v11 import write_frozen
from .z8_may_fetch import H,A,CAT,read,digest
from datetime import date
D=H/'05-review'
def table(folder,key):return list(csv.DictReader((folder/(key+'.csv')).open(encoding='utf-8-sig')))
def collect():
    dirs=[A,H/'01-factors',*sorted(H.glob('03a-*')),*sorted(H.glob('04a-*')),D]
    assert len(dirs)==13
    seals={}
    for p in dirs:
        pr=read(p/'protocol.json');rs=read(p/'results.json')
        assert digest(p/'protocol.json')==rs['protocol_sha256']
        assert read(CAT/p.name/'backtest_record.json')['artifacts_sha256']['results']==digest(p/'results.json')
        for k,v in rs['artifacts_sha256'].items():assert digest(p/k)==v
        for k,v in pr.get('data_visibility',{}).get('code',{}).items():assert digest(Path(__file__).with_name(k))==v
        seals[p.name]=digest(p/'results.json')
    return seals
def run():
    seals=collect()
    costs=['main','stress'];m=table(D,'metrics')
    keyorder=['proxy','carry','grid','empty','standard']
    desc=['原代理','承接库存','旧规格对照','空仓开账','按首日申请开账']
    def get(k,w):
        rows=[v for v in m if v['key']==k and v['window']==w]
        assert [t['cost']for t in rows]==costs
        return rows
    def pair(rows,field,style='.2%',sub=0):
        return '／'.join(format(float(r[field])-sub,style)for r in rows)
    out=[];doc=[]
    def say(s):out.extend([s,'']);doc.append('<p>'+html.escape(s)+'</p>')
    def title(s):out.extend(['## '+s,'']);doc.append('<h2>'+html.escape(s)+'</h2>')
    def grid(head,body):
        doc.append('<div class="box"><table>')
        for i,line in enumerate([head]+body):
            out.append('| '+' | '.join(map(str,line))+' |')
            if not i:out.append('| '+' | '.join(['---']*len(head))+' |')
            el='td'if i else 'th'
            doc.append('<tr>'+''.join('<'+el+'>'+html.escape(str(s))+'</'+el+'>'for s in line)+'</tr>')
        out.append('');doc.append('</table></div>')
    prefix='MS275E · 2021 年 5 月起连续回测'
    out.extend(['# '+prefix,''])
    say('新研究口径 Z8.MS275E-May-carry@1.1.0。原正式版本 Z8.MS275E@0.1.0 维持。2021-05-03 共同收盘归一，05-04 起计收益，到冻结终点 2026-12-10。1,409 个共同收益期全部使用 MS275E 决策，2,047 个日历收益日，2,947,740 个加密执行分钟。2021-10-06 保留当时的库存、成本、风险和审批状态，不强制调仓或补扣原代理交接费。')
    say('前 109 期补齐后，累计净收益提高，回撤加深。全窗较低 Calmar 从 16.7470 降至 16.7404，新增证据不支持风险调整后收益提高。更新历史计量，不改变正式参数、实盘前态或委托。')
    say('下表左为主成本，右为压力成本。单边费用 10／30 基点。固定 75,000 U 执行，日收益复合为净值指数。回撤包括休市日，Calmar 分母为共同收盘最大回撤。所有样本均为已见历史。')
    title('一　前 109 期与全窗')
    grid(['区间','口径','累计净收益或净值倍数','净年化','日历回撤','Calmar','≥20% 次数','≥20% 天数'],[
        [name,desc[j],pair(r,'multiple','.2%',1) if w=='early'else pair(r,'multiple',',.2f')+' 倍',pair(r,'cagr'),pair(r,'dd'),pair(r,'calmar','.4f'),pair(r,'n20','.0f'),pair(r,'d20','.0f')]
        for w,name in [('early','前 109 期'),('full','全 1,409 期'),('later','后 1,300 期')]for j in (0,1)for r in [get(keyorder[j],w)]])
    say('前 109 期含 156 个自然收益日。短段年化只作换算，主要看累计收益。完整路径最深回撤仍在 2021-09-08 至 09-28。相对旧账本，全窗终值提高 '+pair(get('carry','full'),'relative','+.2%')+'，后 1,300 期从各自 10 月 6 日净值重新归一比较，相对终值为 '+pair(get('carry','later'),'relative','+.2%')+'。全窗收益变化来自早段和连续记账，不是择时参数升级。')
    title('二　仓位、成交与现金')
    grid(['成本','资产','起始数量','10 月 6 日数量','模拟委托','成交笔数','成交金额 U','净付资金费 U'],[
        ['主' if q['cost']=='main' else '压',q['asset'],format(float(q['opening']),'.3f'),format(float(q['ending']),'.3f'),q['ordered'],q['fills'],format(float(q['notional']),',.2f'),format(float(q['funding']),',.2f')]for q in table(D,'coins')])
    grid(['前 109 期','加密净现金 U','半导体净现金 U','第三仓净现金 U','换手／年','平均名义'],[[desc[i],*[pair(r,x,',.1f') for x in ('cashC','cashV','cashT')],pair(r,'turn','.2f'),pair(r,'gross')]for i in (0,1)for r in [get(keyorder[i],'early')]])
    say('使用当时可见的日级闭市输入。BTC 仅按原生轮换，成分币同规则，HYPE 在 2025-09-05 实际获准前始终没有目标。保留三日振幅报价、首挂和后续阶段、整手数量、延迟入账、交易费用和在途风险。模拟成交逐笔复算了穿价、可成交方向、参与量、数量步长与资金费时点。')
    say('半导体沿用原分腿日收益和订阅成本，第三仓沿用有行情依据的日级成交适配。分仓现金按固定规模逐期相加，不能当作指数终值。原第三仓价格库与早期调整价存在少量取整差异，排名沿用连续历史排名价格，结算采用当时开收盘序列。')
    title('三　后续影响与风险')
    grid(['分段','期限','净年化','日历回撤','Calmar','终值较原版'],[[s,r[0]['n'],pair(r,'cagr'),pair(r,'dd'),pair(r,'calmar','.3f'),pair(r,'relative','+.2%')]for w,s in [('dual','无 HYPE'),('post','有 HYPE'),('late','后段'),('native94','原生合约重叠')]for r in [get('carry',w)]])
    say('用 1e-9 名义权重差检查原交接后的 1,300 个决策。两成本各有 90 日的目标出现可见差异，最后为 2022-02-23。HYPE 入篮后目标和分段收益已收敛，早段积累的净值水平差仍保留。')
    risk=table(D,'risk')
    grid(['时段','综合分钟峰值','达到100%期数','超过200%期数'],[[label,pair(rs,'maxPeak'),pair(rs,'warnings','.0f'),pair(rs,'above200','.0f')]for w,label in [('early','补回段'),('later','原执行窗'),('full','全窗')]for rs in [[r for r in risk if r['window']==w]]])
    say('以上是正常挂单路径下的分钟冲击估算，含权益、在途、新仓先成和同分钟先买。补回段在 2021-05-10 决策对应窗口出现一次超过 100% 的预警，表示模型冲击下资金可能不足。保持原研究压力表，不声称复原历史逐日维持保证金分档。本次没有重新开展全族晋升或八环境压力搜索。')
    title('四　开账与执行规格敏感性')
    grid(['方案及独立编号','前 109 期累计','全窗年化','最大回撤','全窗 Calmar'],[[desc[i]+' '+r[0]['strategy'],pair(get(k,'early'),'multiple','.2%',1),pair(r,'cagr'),pair(r,'dd'),pair(r,'calmar','.3f')]for i,k in enumerate(keyorder)for r in [get(k,'full')]])
    say('主方案只承接原 5 月 3 日开账时点已持有的加密名义，并按当时合约数量步长折算。未把旧仓视为新策略持有许可。上游参考净值、原始申请、半导体分腿、日线指标和报价使用当时已知历史，新增策略记忆、在途与第三仓从首日独立开账。未构造 5 月之前的实盘收据。')
    say('旧规格对照只把早段改回旧研究固定过滤器。空仓对照起始加密置零，标准初始化对照按原引擎的首日基础申请折算。开账对照不用于择优。后续按原冻结执行口径，以便把前段变化与整段规则重建区分开。')
    title('五　数据及验证边界')
    say('来自币安 USDⓈ-M 公开月档的交易分钟、主动买量、标记价格和资金费率。交易与标记价均逐分钟连续。4 月用于首挂报价准备，10 月用于重叠检验。BTC、SOL 标记价格月档缺 7 月 1 日及 24 至 27 日，使用 10 份同源日档补齐。63 份月档和 10 份日档均按发布摘要验证。每币新增 224,640 根分钟线及 468 个资金费时点，三币 1,404 个时点。')
    say('资金费历史接口逐条核对费率。历史接口标记价为空时用结算分钟标记开价，10 月三币共 279 条费率与标记价和冻结原源完全一致。BTC、ETH 报价步长为 0.01，SOL 在 2021-05-11 03:30 UTC 从 0.0001 调为 0.001。数量步长按历史成交精度重建为 0.001、0.001、1。最小新开金额为 5 U，保留减仓豁免。未取到同期逐日 exchangeInfo 原始快照。')
    say('发单规则与行情时钟维持研究口径。两币期间没有使用 HYPE 行情。早期第三仓与半导体保持历史代理工具，补回加密成交不代表当时存在全部美股永续合约。Go 与 Python 分别推进控制器、成交和估值，仍共用原始数据及部分上游，因而检验的是实现一致性。')
    gt=table(D,'parity')
    grid(['核对项','样本数 主／压','最大绝对差 主／压','越界数 主／压'],[[tag,pair(v,'n','.0f'),pair(v,'delta','.3g'),pair(v,'failed','.0f')]for k,tag in [('goal','审批目标'),('core','结算持仓'),('inventory','库存数量'),('qty','逐笔成交量'),('price','逐笔成交价'),('cal','日历净值相对误差'),('calRet','日收益'),('calDD','日历回撤')]for v in [[z for z in gt if z['field']==k]]])
    say('所有联调异常与旧规格测试保留。02 系列为接口接续排错，03a 为八条正式研究路径，04a 为 Python 控制器对照。以 05-review 的逐日收益、三仓持仓、逐笔成交、资金费和分窗指标为准。')
    out.extend(['## 公开资料','','归档格式见[币安公开市场数据](https://github.com/binance/binance-public-data)。规格依据包括[最小金额公告](https://www.binance.com/en/support/announcement/detail/1d762daf60dd417f9d8a05d44b06a25c)、[SOL 调整公告](https://www.binance.com/en/support/announcement/detail/790cd97ae5d54cd6897ad4fc81ab477b)和[BTC 价格步长记录](https://www.binance.com/en/support/announcement/detail/81e6795b0bae49828cbd52479094a987)。'])
    atomic_write(H/'report.md','\n'.join(out).encode())
    points={c:[[v['day'],float(v['new']),float(v['old']),float(v['newDD']),float(v['oldDD'])]for v in table(D,'daily')if v['cost']==c]for c in costs}
    atomic_write(CAT/'MS275E-May.html',render(prefix,points,doc).encode())
    labels={k:get(k,'full')[0]['strategy']for k in keyorder}
    state=dict(version=labels['carry'],formal=labels['proxy'],window=['2021-05-03','2026-12-10'],seals=seals,primary='03a-carry',periods=1409,
         coverage=dict(minutes=2947740,funding_events_added=1404),conclusion='移除加密日级成交代理，提升全窗收益估计，回撤加深。无参数调整。',limits='历史数量档由成交精度重建，半导体和第三仓保持原适配。',orders=False,promotion=False)
    write_frozen(H/'state.json',state)
    write_frozen(CAT/'MS275E-May.binding.json',dict(seals=seals,report=digest(H/'report.md'),html=digest(CAT/'MS275E-May.html'),state=digest(H/'state.json'),code=digest(Path(__file__))))
    print(len(seals),'stages sealed')
def render(title,points,doc):
    return '''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'''+title+'''</title>
<style>
*{box-sizing:border-box}body{font:15px/1.74 system-ui,"Microsoft YaHei";margin:0;background:#f4f7f6;color:#193548}main{max-width:1240px;margin:auto;padding:32px 3vw 60px}header{border-top:6px solid #0e7564;padding-top:18px}h1{font-size:clamp(22px,3vw,37px);line-height:1.3;margin-top:8px}h2{font-size:21px;margin:32px 0 12px;border-top:1px solid #cadad8;padding-top:16px}small{color:#496877}p{max-width:1000px}section,.box{background:white;border-radius:8px;border:1px solid #ccdedb;margin:17px 0;overflow:auto}section{padding:17px}table{border-collapse:collapse;text-align:right;white-space:nowrap;width:100%;font-size:13px;font-variant-numeric:tabular-nums}th,td{padding:9px 14px;border-bottom:1px solid #dde8e4}th{background:#153747;color:white}td:first-child,th:first-child{position:sticky;left:0;text-align:left}td:first-child{background:#eef6f4;font-weight:600}tr:hover td{background:#e5f6f0}select{border:1px solid #bad2d1;border-radius:5px;padding:7px;font:inherit;color:inherit}canvas{display:block;width:100%;height:295px;margin-top:12px}#seek{width:100%;accent-color:#067660}#value{font-variant-numeric:tabular-nums}footer{color:#537781}</style>
<main><header><small>MS275E　/　连续执行研究　/　2027-01-02</small><h1>'''+title+'''</h1></header>
<section><select id="c" aria-label="成本"><option value="main">主成本</option><option value="stress">压力成本</option></select>
<select id="w" aria-label="窗口"><option value="109">新增 109 期</option><option value="all">全窗 1,409 期</option><option value="tail">后 1,300 期</option></select>
<select id="m" aria-label="指标"><option value="value">净值倍数 · 对数轴</option><option value="risk">日历回撤</option><option value="rel">相对净值差</option></select>
<canvas id="chart"></canvas><input id="seek" type="range" min="0" max="156" value="156" aria-label="估值日"><div id="value"></div><small>绿色为连续回放，橙色为旧口径。拖动滑块查看逐日结果。切换区间时各自归一并重置高水位，库存保持连续。</small></section>
<article>'''+''.join(doc)+'''</article><footer>冻结历史 · 只读研究 · 不改变正式策略</footer></main>
<script>
const data='''+json.dumps(points,separators=(',',':'))+''',E=id=>document.getElementById(id),s=E('seek'),p=E('chart'),g=p.getContext('2d');
function draw(){
let a=data[E('c').value],w=p.clientWidth,h=p.clientHeight,f=E('m').value,r=window.devicePixelRatio||1,mode=E('w').value;
a=mode==='109'?a.slice(0,157):mode==='tail'?a.slice(156):a;
let end=a.length-1,i=Math.min(end,+s.value);s.max=end;p.width=w*r;p.height=h*r;g.scale(r,r);
let paths=[1,2].map(k=>{let top=a[0][k];return a.map(q=>{top=Math.max(q[k],top);return f==='risk'?(q[k]/top-1)*100:Math.log(q[k]/a[0][k])})});
if(f==='rel')paths=[paths[0].map((v,n)=>Math.expm1(v-paths[1][n])*100)];
let low=Math.min(0,...paths.flat()),high=Math.max(0,...paths.flat()),X=t=>75+(w-88)*t/end,Y=v=>12+(high-v)/(high-low||1)*(h-51);
g.font='12px system-ui';g.textAlign='right';g.fillStyle='#254558';
for(let j=0;j<=4;j++){let q=low+(high-low)*j/4;g.strokeStyle='#dce7e8';g.beginPath();g.moveTo(75,Y(q));g.lineTo(w-13,Y(q));g.stroke();g.fillText(f==='value'?Math.exp(q).toFixed(2)+'×':q.toFixed(2)+'%',70,Y(q)+4);let at=Math.round(end*j/4);if(w>600||j%2===0)g.fillText(a[at][0].slice(0,7),X(at),h-9)}
paths.forEach((v,k)=>{g.lineWidth=1.7;g.strokeStyle=k?'#d97d25':'#087566';g.beginPath();v.forEach((q,t)=>t?g.lineTo(X(t),Y(q)):g.moveTo(X(t),Y(q)));g.stroke()});
g.lineWidth=1;g.strokeStyle='#38556b';g.beginPath();g.moveTo(X(i),10);g.lineTo(X(i),h-32);g.stroke();
E('value').textContent=a[i][0]+'　'+paths.map((v,k)=>(f==='rel'?'相对原版':k?'原版':'连续版')+' '+(f==='value'?Math.exp(v[i]).toFixed(4)+'×':v[i].toFixed(3)+'%')).join('　')}
p.onpointermove=e=>{s.value=Math.round((e.offsetX-75)/(p.clientWidth-88)*s.max);draw()};s.oninput=draw;E('w').onchange=()=>{s.max=2047;s.value=2047;draw()};E('c').onchange=E('m').onchange=draw;window.addEventListener('resize',draw);draw()
</script></html>'''
if __name__=='__main__':run()
