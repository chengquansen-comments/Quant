"""Produce a self-contained R10 report and offline evidence of the weekend drawdown."""
from .z8_r10_audit import *
from html import escape
import json,hashlib
CAT=HOME.parent/'backtest_catalog'/A.name

def records(n):
    with (A/(n+'.csv')).open(encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def emit(file,data):
    x=data.encode('utf-8')
    if file.exists():assert file.read_bytes()==x
    else:atomic_write(file,x)
def proof():
    m=np.load(OUT/'market.npz');cases=[]
    for c in FEE:
        z=np.load(RUN/f'R-{c}.npz');ds=z['dates'].tolist();d=m['times'].tolist()
        i=ds.index('2021-01-08');j=d.index(ds[i]);h=d.index(ds[i+1])
        assert d[j+1]=='2021-01-09'and d[h]=='2021-01-11'
        w=z['rows'][i,13:16];nav=z['nav'][i];peak=z['cal'][j+1]
        others=z['rows'][i,1:3]*nav/peak;px=m['quotes'][:,:3]
        loss=w*(px[h]-px[j+1])/px[j]*nav/peak
        assert abs(loss.sum()+others.sum()-(z['cal'][h]/peak-1))<1.e-12
        pre=np.array(ds[:-1])<'2021'
        assert not np.any(z['trace'][pre][:,[0,2,3,11,13,14,18,20,21]])
        assert not np.any(z['rows'][pre][:,[13,15,16]])
        row=dict(cost=c,decision=ds[i],peak=d[j+1],low=d[h],cryptoWeights=w.tolist(),crypto=loss.tolist(),semi=float(others[0]),third=float(others[1]),
                 drawdown=float(1-z['cal'][h]/peak),preDecisions=int(pre.sum()),ETHactive=int((z['rows'][pre,14]>1.e-10).sum()),
                 otherActive=0,transferFee=float(z['bridge'].sum()))
        x=np.load(V/f'{c}-cool.npz');y=np.load(D/f'{c}-cool-late.npz')
        same=all(np.array_equal(x[n][:1199],y[n][:1199])for n in ['x','exp'])
        row.update(noEarlyV7DelayContrast=bool(same))
        assert same
        cases.append(row)
    return cases
def text_table(headers,rows):
    return '\n'.join('| '+' | '.join(row)+' |'for row in [headers,['---']*len(headers),*rows])
def html_table(headers,rows):
    return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+escape(x)+'</th>'for x in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+escape(x)+'</td>'for x in row)+'</tr>'for row in rows)+'</tbody></table></div>'
def report():
    CAT.mkdir(exist_ok=True,parents=True)
    assert verify(A)=='825154649b9b641ce948923411fd83ad8644555364fe55341b985208ab148f96'
    checks=proof()
    write_frozen(CAT/'attribution.json',checks)
    t={(a['key'],a['cost'],a['window']):a for a in records('metrics')}
    def pair(k,q,name,fmt='.2%'):
        return ' / '.join(format(float(t[k,c,q][name]),fmt)for c in FEE)
    def cell(k,q='all'):
        return [pair(k,q,'cagr'),pair(k,q,'dd'),pair(k,q,'calmar','.2f'),pair(k,q,'n20','.0f'),pair(k,q,'days20','.0f')]
    labels=['组合','年化','日历最大回撤','共同收盘 Calmar','≥20% 次数','≥20% 天数']
    rows=[[variants[k],*cell(k)]for k in ['R','B','Rhold','Rcash','Rfull','Rwait']]
    parts=[('solo','2021 年前，仅 ETH'),('early','全部代理期'),('original','原冻结窗口'),('originalPre','冻结窗口入篮前'),('HYPE','HYPE 入篮后'),('semi','2017-01-03 起'),('warm','2018-01-04 起')]
    sections=[[label,pair('R',q,'n','.0f').split(' / ')[0],*cell('R',q)[:3],pair('R',q,'relB')]for q,label in parts]
    years=[[str(y)+(' 部分'if y in [2016,2026]else ''),*[' / '.join(format(float(t[k,c,str(y)]['multiple'])-1,'.2%')for c in FEE) for k in ('R','B')],pair('R',str(y),'dd'),pair('R',str(y),'relB')]for y in range(2016,2027)]
    trials=[[variants[k],uid(k),*cell(k)[:3]]for k in variants]
    tests=[[a['cost'],a['width'],'尾'if a['tail']=='True'else'首',a['wins']+'/'+a['count'],a['status']]for a in records('windows')if a['window']=='all']
    tables=[('十年组合',labels,rows),('R 的时间分段',['窗口','期数','年化','日历最大回撤','共同收盘 Calmar','相对 JLR96 终值'],sections),('逐年复核',['自然年','R 收益','JLR96 收益','R 日历最大回撤','相对终值'],years),('非重叠窗口检验',['成本','期长','对齐端','Calmar 胜数','门槛'],tests),('版本及压力测试',['方案','版本','年化','日历最大回撤','共同收盘 Calmar'],trials)]
    title='R 三仓十年回测 · 2021 年前仅持 ETH'
    intro='2016-12-09 至 2026-12-10，2,513 个共同收益日，金额按 75,000 U 固定执行。表内斜线左侧为主成本，右侧为压力成本。所有结论仅适用于历史模拟。'
    points=[
        ('结论','按两档较低的共同收盘 Calmar 排名，十年 JLR96 为 14.53，R 为 14.34。R 相对终值 '+pair('R','all','relB')+'。2017 年 R 的相对终值为 '+pair('R','2017','relB')+'，从满 252 期预热后起算，R 的相对终值变为 '+pair('R','warm','relB')+'。排名对起点敏感，不能据此替换正式版本。'),
        ('一币阶段','两档各核对 1,022 个决策，634 次持有 ETH，BTC、SOL、HYPE 的实际模拟仓位及目标全为零。ETH 自身额度不接收其他币份额，允许留现金。BTC 只参与市场周期和相对强弱。早段对照 Rfull 把原腿倍增再过风险审批，最大回撤升至 '+pair('Rfull','all','dd')+'。Rhold 以一倍 ETH 请求替换原信号，仍经过组合审批。'),
        ('最大回撤','2021-01-09 至 01-11，1 月 16 日恢复。1 月 8 日主成本加密配置为 ETH 57.46%、SOL 81.39% 的账户名义。以周六峰值净值为分母，ETH 贡献 −10.65 点、SOL −17.16 点、半导体 +0.46 点，第三仓为零。计周末的最大回撤 '+pair('R','all','dd')+'，只看共同收盘则为 '+pair('R','all','commonDD')+'。同一轮水下期间只计一次。'),
        ('尾部风险','十年 R 的共同期最差收益 '+pair('R','all','worst')+'，最差 5% 期平均损失 '+pair('R','all','es95')+'。代理期主压各 5 期的模拟压力达到 100%，2021-04-15 峰值 113.44% / 112.94%。这是联合冲击下的风险缺口，不代表历史发生强平。'),
        ('资金与成本','R 平均总名义 '+pair('R','all','gross')+'，JLR96 为 '+pair('B','all','gross')+'。按全样本均名义线性缩放 JLR96 后，R 相对终值 '+pair('R','all','relativeMatched')+'，只作归因，未重放限额与成交。R 年换手 '+pair('R','all','turn','.2f')+' 倍。固定规模的每期损益除以 75,000 后连乘，不模拟资金随指数扩大的容量。'),
        ('稳健性','R 的 126 期首尾胜率、主成本 252 期胜率均未达 60%。相对 JLR96 的前三个正贡献自然年占 75.56% / 82.06%。扣最大正贡献年后相对终值 −18.28% / −17.93%。年度撤销只扣对数贡献，未重做逐事件交易。全期拆分没有独立前瞻，未用历史择优。'),
        ('验证边界','12 条本地路径八块 PBO 为 35.71%，六块为 40%。其中包含压力情景、相同后段和无早段差异的 V7 延迟路径，DSR 与 PBO 仅诊断。原 638 路径 PBO 62.86% 及反证继续保留。半量减仓在代理期改善结果，不能据此修改真实执行。全年份逐年固定检验，缺独立滚动选模、完整延迟、同风险成交重放和全历史原生合约。'),
        ('历史扩展','Z8.R10-R@0.1.0 对照 Z8.R10-B@0.1.1。原策略分别为 Z8.JLC60-R@0.1.0、Z8.JLR96@0.1.0。前 1,213 期为研究代理。2016-12-09 起直至 2017-01-03 前半导体额度留现金。半导体使用 Z8.R10-V-cool@0.1.0 或 Z8.R10-V-guarded@0.1.0，原策略从 2017 年开始重算。252 期共同收益不足时双核各半、暂停额外增强。之后按 252 期倒波动、35% 至 65% 及双月 25 点偏离调拨。'),
        ('行情与成交','早期采用 Coinbase ETH-USD、BTC-USD 小时记录聚合成 UTC 20 日线，ETH 15 天、BTC 17 天少于 24 根，日末截点完整，缺小时未补造。日线决策，下一北京 08:00 现货开盘代理全额成交。2021-01-04 首个共同决策恢复 BTC、ETH、SOL，沿用冻结参考篮子及比例保护。使用币安现货开盘和原价格带。2025-09-05 才纳入 HYPE。'),
        ('代理限制','早期未重建完整 345 订单、所有上游影子限额和永续资金费。第三仓月选 LLY、GLD、SLV、BNO 正分最高者，使用复权报价和次美股开盘，按实际存量与核心需求计算余量。加密及第三仓主压单边 10 / 30 基点，半导体内含原成本，另计外层变化。2021-10-06 按初始名义差扣费约 6.05 / 17.64 基点，再承接 1,300 期冻结路径。指数连续，仓龄与库存按冻结状态切换，不能视作十年逐笔实盘。'),
        ('复核记录','第一版 B 因月中更新强度而未通过，Rswap 在部分退出时违反本金检查。0.1.1 只修正这两个对照，保留失败记录和原有门槛，其余 20 条成本路径逐数组复算一致。RdelayV 的区别出现在交接以后，在早段没有生效。所有正式登记、检阅、委托均未修改。')]
    doc=['# '+title,intro]
    for i,(head,line)in enumerate(points):
        doc+=['## '+head,line]
        if i in (0,1,2,5,10):
            label,keys,values=tables[[0,1,2,5,10].index(i)]
            doc+=['### '+label,text_table(keys,values)]
    emit(A/'report.md','\n\n'.join(doc)+'\n')
    page=['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+title+'</title>',
          '<style>body{margin:0 auto;padding:30px 5%;max-width:1150px;background:#f4f6f8;color:#12263b;font:16px/1.75 system-ui,sans-serif}h1{font-size:clamp(26px,4vw,39px);line-height:1.3}h2{font-size:20px;margin-top:25px}p{margin:8px 0 15px}.card,.scroll{overflow:auto;background:white;padding:13px 20px;border-radius:10px;margin:16px 0}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}td,th{text-align:right;border-bottom:1px solid #e7eef0;white-space:nowrap;padding:8px 12px;font-size:14px}td:first-child,th:first-child{text-align:left}tbody tr:first-child{font-weight:700;color:#036c6b}th{color:#4c6570}button{padding:7px 13px;border:1px solid #b6cfce;font-size:14px;border-radius:5px;background:white;color:#065c66;cursor:pointer}button.on{background:#065c66;color:white}svg{min-width:650px;width:100%}small{color:#486577}b{color:#006c70}</style>',
          '<small>QUANT · R10　/　历史研究　/　2026-12-29</small><h1>'+title+'</h1><p>'+intro+'</p>',
          '<div class="card"><b>双成本较低 Calmar　R 14.34　·　JLR96 14.53</b><p>'+points[0][1]+'</p></div>']
    for i,(head,line) in enumerate(points):
        if i:page+=['<h2>'+head+'</h2><p>'+line+'</p>']
        if i==0:
            page+=['<div class="card"><button id="main" class="on" onclick="choose(0)">主成本</button> <button id="stress" onclick="choose(1)">压力成本</button><div id="graph"></div><small>净值按对数刻度绘制。回撤含周末。虚线为 2021-10-06 的交接点。蓝绿为 R，橙色为 JLR96。</small></div>']
        if i in (0,1,2,5,10):
            title0,keys,vals=tables[[0,1,2,5,10].index(i)]
            page+=['<h2>'+title0+'</h2>'+html_table(keys,vals)]
    curves=[]
    for c in FEE:
        a=np.load(A/f'{c}-curves.npz')
        lines=[]
        for k in ('R','B'):
            m=a[k];xs=np.linspace(73,972,len(m))
            for ys in [190-22*np.log10(m),250+470*(1-m/np.maximum.accumulate(m))]:
                lines.append(' '.join(f'{x:.1f},{v:.1f}'for x,v in zip(xs,ys)))
        curves.append(lines)
    page.append("""<script>const curves="""+json.dumps(curves)+""";
function choose(i){
 let v='<svg viewBox="0 0 1000 442" role="img" aria-label="三仓净值和日历回撤">';
 for(let [y,lab]of [[190,'1'],[146,'100'],[102,'1万'],[58,'100万'],[250,'0%'],[297,'−10%'],[344,'−20%'],[391,'−30%']])v+='<text x="5" y="'+(y+5)+'" fill="#486577" font-size="14">'+lab+'</text><path d="M73 '+y+'H972" stroke="#dedfe5"/>';
 for(let y=2017;y<=2026;y++)v+='<text x="'+(78+(y-2017)*90)+'" y="426" fill="#486577" font-size="14">'+y+'</text>';
 v+='<path d="M507 19V406" stroke="#8399a1" stroke-dasharray="4 4"/>';
 v+='<text x="85" y="20" font-size="15">净值倍数</text><text x="85" y="231" font-size="15">日历回撤</text>';
 for(let j of [2,3,0,1])v+='<polyline fill="none" stroke="'+(j<2?'#047470':'#db8841')+'" stroke-width="1.55" points="'+curves[i][j]+'"/>';
 document.getElementById('graph').innerHTML=v+'</svg>'; for(let [j,n] of ['main','stress'].entries())document.getElementById(n).className=i===j?'on':'';
}choose(0)</script></html>""")
    emit(CAT/'R10.html',''.join(page))
    write_frozen(CAT/'R10.binding.json',dict(report=digest(A/'report.md'),html=digest(CAT/'R10.html'),attribution=digest(CAT/'attribution.json'),script=digest(Path(__file__)),
             seals={p.name:verify(p)for p in [A,V,D,RUN,OUT]},failed=digest(PREV/'failed_run.json')))
    print(digest(CAT/'R10.binding.json'))
if __name__=='__main__':report()
