"""Historical decision note and standalone cost/phase comparison."""
from .z8_ms_audit_r2 import *
from html import escape
def keep(file,text):
    payload=text.encode()
    if file.exists():assert file.read_bytes()==payload
    else:atomic_write(file,payload)
labels={'01':'MS01','02':'MS02','R':'正式 R','B':'JLR96','07':'MX07','10':'MX10'}
def label(k):return labels.get(k,'MS'+k)
def generate_report():
    CAT.mkdir(exist_ok=True,parents=True)
    seals={f.name:check(f)for f in [D,P,U,Q]}
    assert seals[Q.name]=='d1bd90ac11f54b2c5b1ef97cd8d566e486fd052bf29ce15ff7d68acee6bc086f'
    selected=chosen()
    assert selected==['03A','03B']
    ref=rec(Q/'metrics.csv')
    metrics={(t['key'],t['cost'],t['phase']):t for t in ref}
    def dual(k,col,ph='full',fmt='.2%'):
        return '／'.join(format(float(metrics[k,c,ph][col]),fmt)for c in COST)
    def low(k,ph):return format(min(float(metrics[k,c,ph]['calmar']) for c in COST),'.3f')
    def vs(records,k,col,fmt='+.3%',**filters):
        values=[next(x[col] for x in records if x['cost']==c and x['key']==k and all(x[tag]==v for tag,v in filters.items())) for c in COST]
        return '／'.join(format(float(v),fmt)for v in values)
    def basis(records,k,col,**filters):
        return '／'.join(f"{10000*float(next(x[col]for x in records if x['cost']==c and x['key']==k and all(x[n]==v for n,v in filters.items()))):+.2f}"for c in COST)
    note=['# 三仓精简与五行复核'];page=[]
    def head(s):note.append('## '+s);page.append('<h2>'+escape(s)+'</h2>')
    def p(s):note.append(s);page.append('<p>'+escape(s)+'</p>')
    def tbl(hd,body):
        note.append(h.prev.tablemd(hd,body));page.append(h.prev.tablehtml(hd,body))
    p('建议用 MS01、MS02 作为等价研究实现。MS03A 与 MS03B 再删一个跨日状态后，历史年化和回撤守住，独立增益未通过验证。保留正式 R 和 JLR96，不改变仓位检阅或交易权限。')
    p('主窗 2021-05-03 至 2026-12-10，1,409 个共同收益期。以 2025-09-05 为界，前 1,091 期、后 318 期。主成本／压力成本，固定 75,000 U 执行规模，收益指数复合，日历回撤含周末。Calmar 使用共同收盘，取两档较低值。')
    head('1　精简到哪里')
    p('MS01 逐值复现 Z8.MH47-MX07@0.1.0，MS02 逐值复现 Z8.MH50-MX10@0.1.0。三币核把趋势和防守改成逐币互斥状态，把热度与背离合为三态，把恢复确认与保护到期合并记录。多币期 MS01 移除未使用的倾斜，MS02 保留 10 期上行倾斜。V7 移除两版都未启用的仓龄恢复信用分支，压力和恢复上限仍在。第三仓保持原月选。')
    p('仅计多币决策核需要跨日携带的数值及布尔字段，不含类型标签、滚动价量、BTC 市场层、预热和账户账本。旧核的分支并存，每币 3 个底部字段、5 个趋势字段、上期分配和倾斜各 1 个，外加 8 个共享值，三币共 38 个。MH47 其中 3 个倾斜值未参与决策。精简后每币最多 4 个互斥状态字段和上期分配，另有 7 个共享值。MS01 最多 22 个，MS02 另保留 3 个倾斜值，共 25 个。字段数只说明实现复杂度，不折算为独立信号数或内存节省率。')
    p('MS03A、MS03B 将防守时的额外回补固定为最多一档。可用增量仍取原申请与最强两项合格需求之和之间正差额的一半，只允许当日最多补防守名义上限的 1/16。取消昨日剩余档位，后续保护、逐币上限与成交约束不变。两币时该差额为零。')
    p('原始日线、六种成分排列、迟到及缺历史成员、增删、单币、空篮和前缀均核对。两母版 × 双成本 × 7 情景共 28 组，包括延迟、减仓半量、第三仓半量、旧仓阻塞、去布油及原生重开，已存字段与母版逐值相同。常规及压力为 20 个数组，独立 94 期原生重开仅存 7 个数组，不能据此断言未存的逐笔队列一致。另核对合成输入 20,000 个日决策、9,000 个 V7 日点，均相同。')
    head('2　收益与风险')
    choices=['01','03A','02','03B','R','B','07','10']
    tbl(['版本','全窗年化','日历最大回撤','低 Calmar','≥20% 次数','≥20% 天数','年换手倍数'],[
        [label(k),dual(k,'cagr'),dual(k,'dd'),low(k,'full'),dual(k,'n20',fmt='.0f'),dual(k,'d20',fmt='.0f'),dual(k,'turn',fmt='.2f')]for k in choices])
    tbl(['版本','无 HYPE 低 Calmar','有 HYPE 年化','有 HYPE 回撤','有 HYPE 低 Calmar','后段水下最长天数'],[
        [label(k),low(k,'pre'),dual(k,'cagr','post'),dual(k,'dd','post'),low(k,'post'),dual(k,'longest','post','.0f')]for k in choices])
    p('实质删减要求两成本、三段同时保住年化、日历最大回撤与 Calmar。19 个方案只剩 MS03A 和 MS03B。MS03A 入篮后相对母版净值 +0.116%／+0.151%，MS03B 为 +0.132%／+0.147%。早段没有新增支持。删除 MS02 的倾斜虽有更高全窗收益，后段最大回撤加深，故 MS12B 未过门槛。')
    head('3　五行、周期与势能')
    p('沿用 WX35 至 WX37 的分项评价。下表为 HYPE 入篮后相对各自对照的差值，单位为基点。木和火统计双核外部周期处于修复和扩张时，随后一期的累计净对数收益差。土为日历回撤均方根差，金为最差 5% 共同期平均损失差，土金负值更好。水是同日同类减仓含清仓按较小申请名义配平后的次收盘及时成交率差，正值更好。水不代表同一币或同一委托。')
    cycle=rec(Q/'cycle.csv');five=rec(Q/'five.csv')
    couples=[('01','07'),('02','10'),('03A','01'),('03B','02'),('03A','R'),('03B','R')]
    tbl(['版本与参照','木 · 修复','火 · 扩张','土 · 水下压力','金 · 尾损','水 · 及时退出'],[
     [label(k)+' 对 '+label(b),*[basis(cycle,k,q,ref=b,phase='post',band='21')for q in ['wood','fire']],*[basis(five,k,q,ref=b,phase='post')for q in ['earthDiff','metalDiff','waterDiff']]]for k,b in couples])
    tbl(['精简与母版','均线周期','修复','扩张','转弱','收缩'],[
      [label(k)+' 对 '+label(short(k)),n,*[basis(cycle,k,q,ref=short(k),phase='post',band=n.split('/')[0])for q in ['wood','fire','fade','decline']]]for k in selected for n in ('5/21','21/63','42/126')])
    p('木生火的检验未显示持续传导。21/63 口径下，MS03 在修复期略占优，扩张时回吐。收缩期的少亏抵消了转弱期的落后，但在 5/21 周期，收缩期贡献转负。土金的改善都不到 1 个基点，不能重复当作两份独立证据。')
    p('水的检验更能指导选择。MS03A 的配平退出及时率提高约 1 个基点，第三仓旧仓超过可用额度的日数两档各少 1 天。MS03B 及时率在压力成本下略降。两版都没有减少零目标旧仓天数。21 期分段正利润留存率提高约 8 个基点，但不足以证明收益来源稳定。')
    head('4　抗过拟合反证')
    def outcome(k,name,**kw):return vs(cost_tables(name),k,'relative',ref=short(k),**kw)
    tbl(['相对直接母版','等敞口全窗','等敞口后段','后段延迟一期','后段旧仓积压','后段第三仓半量','原生94期'],[
      [label(k),outcome(k,'matched',phase='full'),outcome(k,'matched',phase='post'),*[outcome(k,'stress',case=s,phase='post')for s in ('single','stuck','half3')],outcome(k,'stress',case='native',phase='native')]for k in selected])
    tbl(['切回母版后剩余终值差','撤最佳月','撤前三正月','撤二季度','撤4至8月','扩展选模后段','滚动选模后段'],[
      [label(k),*[outcome(k,'remove',case=t,phase='post')for t in ('main1','main3','Q2','April-August')],*[outcome(k,'walk',method=u,phase='post')for u in ('expand','rolling')]]for k in selected])
    p('MS03A 和 MS03B 分别仅 17、25 个共同收盘改变原始申请，各 8 段。按月衡量，2026 年 7 月占正增量约 68% 至 83%。切回该月后双成本都落后。延迟转熊的 5 月 18 日另有撤回对照。合并连续行情后正事件仅 2 个，未达到 5 个。移走 4 至 8 月与只移走 7 月结果不同，因为 6 月本身拖累收益。')
    p('相对母版，非重叠 126 期首端、尾端均只赢 1/11，252 期为 0/5、1/5。大多数窗口平局。后段只有 2 个完整 126 期、1 个 252 期。相邻机制双成本改善 0/2。初始 504 期、隔离一期、每 126 期重选的两种选择器均落后，固定候选与动态选模分开看。')
    prob=rec(Q/'pbo.csv')
    tbl(['范围','窗口','去重路径','6 块 PBO','8 块 PBO'],[
        [('本轮'if s=='current'else '合并既往'),('全窗'if ph=='full'else'入篮后'),v[0]['n'],*[format(float(x['pbo']),'.2%')for x in v]]
        for s in ('current','prior')for ph in ('full','post')for v in [[x for x in prob if x['scope']==s and x['window']==ph and x['dedup']=='1']]])
    p('等价版本仅替代母版，不增加独立试验支持。合并历史包含同窗 MH、MX 与加密研究路径，未覆盖全历史搜索。PBO 按两成本较低 Calmar 诊断，不能代替删减规则的真实滚动选择。DSR 评价绝对收益。共同验收中的完整家族和前瞻标为证据不足，历史高 PBO、事件集中及关键删减失败保留。')
    head('5　口径和版本表')
    p('R 为 Z8.JLC60-R@0.1.0，JLR96 为 Z8.JLR96@0.1.0。前 109 期保留原历史代理，2021-10-06 衔接后重放 1,300 期，旧仓、在途、仓龄、调拨与资金费沿用原引擎。WX 周期只覆盖这 1,300 期。加密新核早启检验与同样早启母版配对，入篮前差异为零。独立原生合约窗口为模拟重开，未验证真实委托。')
    tbl(['研究版本','操作','全窗较低 Calmar','后段较低 Calmar','收益回撤保留'],[
       [names[k],description[k[:2]],low(k,'full'),low(k,'post'),'逐值等价'if k in aliases.values()else '通过'if rank(k)[0]==18 else '未通过'] for k in variants])
    p('A 对应 MS01，B 对应 MS02。两次汇总脚本错误留存于 04-audit 和 04-audit-r1，最终以 04-audit-r2 为准。修正指标字段名冲突和 CSV 数值读取，不改变交易或验收规则。')
    keep(X/'report.md','\n\n'.join(note)+'\n')
    render(page,cycle)
    writer.write_frozen(X/'state.json',dict(exact=['01','02'],observed=selected,approved=False,orders=False,forward=0,
        unresolved=['7月贡献集中','同一长周期独立事件不足','流动性提升小','实际撮合未核实'],next='保留两条等价实现作复核。对新增独立行情冻结单档版做前瞻比较，停止基于本段历史挑档。'))
    writer.write_frozen(CAT/'MS.binding.json',dict(report=digest(X/'report.md'),html=digest(CAT/'MS.html'),strategy=digest(X/'state.json'),
         seals=seals,failed=[digest(X/v/'failed_run.json')for v in ('04-audit','04-audit-r1')],code=digest(Path(__file__))))
    print(digest(CAT/'MS.binding.json'))

def render(page,cycle):
    chart=[dict(key=q['key'],ref=q['ref'],cost=q['cost'],band=q['band'],data=[float(q[t])*1e4 for t in ['wood','fire','fade','decline']])
           for q in cycle if q['phase']=='post']
    style='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>三仓精简与五行复核</title><style>
    body{font:16px/1.75 system-ui,sans-serif;background:#f1f5f5;color:#193047;max-width:1160px;margin:auto;padding:30px 5% 60px}h1{font-size:clamp(26px,4vw,39px);line-height:1.4}h2{font-size:22px;margin-top:32px}
    .card{overflow:auto;background:white;padding:14px 18px;border-radius:12px;margin:14px 0}table{min-width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}
    th,td{text-align:right;padding:8px 12px;border-bottom:1px solid #e3eaea;white-space:nowrap}th{color:#517074}td:first-child,th:first-child{text-align:left;background:white;color:#125c60;position:sticky;left:0}
    select{padding:6px 11px;font:inherit;margin:5px;color:#134853;border:1px solid #b6cecc;background:#f3fbfa;border-radius:6px}
    small{color:#46727a}#plot{min-width:500px;margin:18px 0}.row{display:grid;grid-template-columns:80px 1fr 100px;align-items:center;gap:12px;padding:5px;font-variant-numeric:tabular-nums}
    .track{background:linear-gradient(to right,#f3f7fa 49.8%,#9dacb0 49.8%,#9dacb0 50.2%,#f3f7fa 50.2%);height:22px}.bar{height:100%;border-radius:3px}.row b{text-align:right}
    </style><body><small>QUANT　／　MS 01–12　 ·　2026-12-10 截点</small><h1>三仓精简与五行复核</h1>
    <div class="card"><b>入篮后 · 分周期贡献</b><br><select id="pair" aria-label="策略对照"><option value="03A/01">MS03A 对 MS01</option><option value="03B/02">MS03B 对 MS02</option><option value="01/07">MS01 对 MX07</option><option value="02/10">MS02 对 MX10</option><option value="03A/R">MS03A 对 R</option><option value="03B/R">MS03B 对 R</option></select>
    <select id="cost" aria-label="成本"><option value="main">主成本</option><option value="stress">压力成本</option></select>
    <select id="band" aria-label="周期"><option value="5">5 / 21</option><option value="21" selected>21 / 63</option><option value="42">42 / 126</option></select>
    <div id="plot"></div><small>相对累计净对数收益，单位为基点。绿色表示增加，橙色表示减少。各视图按最大绝对值缩放，明细表保留双成本。</small></div>'''
    js="""const $=k=>document.getElementById(k);function draw(){
    const [k,b]=$('pair').value.split('/'),v=entries.find(t=>t.key===k&&t.ref===b&&t.cost===$('cost').value&&t.band===$('band').value).data,m=Math.max(...v.map(Math.abs),1);
    $('plot').innerHTML=v.map((a,i)=>{let w=49*Math.abs(a)/m;return '<div class="row"><span>'+['木 · 修复','火 · 扩张','转弱','收缩'][i]+'</span><div class="track"><div class="bar" style="width:'+w+'%;margin-left:'+(a<0?50-w:50)+'%;background:'+(a<0?'#c36a3a':'#147569')+'"></div></div><b>'+(a>0?'+':'')+a.toFixed(2)+'</b></div>'}).join('')}
    for(const i of ['pair','cost','band'])$(i).onchange=draw;draw();"""
    keep(CAT/'MS.html',style+''.join(page)+'<script>const entries='+json.dumps(chart)+';'+js+'</script></body></html>')
if __name__=='__main__':generate_report()
