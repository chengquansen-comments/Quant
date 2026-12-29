"""MS13–16 decision note. No change to product, active accounts or controls."""
from .z8_msf_design import *
from .z8_msf_forward import V, validate
from html import escape

def write(p,t):
    value=t.encode('utf-8')
    if p.is_file():assert p.read_bytes()==value
    else:atomic_write(p,value)

def chart(content,rows):
    intro="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>MS02 与 MS01 · 集中度复核</title><style>body{max-width:1130px;margin:auto;background:#f2f6f6;color:#163043;font:16px/1.75 system-ui,sans-serif;padding:30px 5% 80px}h1{font-size:clamp(24px,4vw,38px)}h2{margin-top:32px;font-size:22px}.card{background:white;border:1px solid #d4e3e7;overflow:auto;padding:14px 18px;border-radius:12px}table{width:100%;border-collapse:collapse;font:14px/1.5 system-ui,sans-serif;font-variant-numeric:tabular-nums}td,th{white-space:nowrap;text-align:right;padding:9px;border-bottom:1px solid #e6ecec}td:first-child,th:first-child{text-align:left;color:#12635f;background:white;position:sticky;left:0}select{font:inherit;background:#f3fbfa;border:1px solid #a6cae0;border-radius:6px;padding:5px;margin:5px}small{color:#536f77}svg{min-width:700px;width:100%}#label{padding:7px 0 16px;color:#176c60;font-weight:650}</style>
    <body><small>QUANT · MS13–16　／　历史研究，固定 75,000 U</small>
    <h1>一段行情能否改变 MS02 的领先？</h1><div class="card">
    <select id="c" aria-label="成本"><option value="main">主成本</option><option value="stress">压力成本</option></select>
    <select id="e" aria-label="撤回的事件">"""
    opts=''.join('<option value="'+t['tag']+'"'+(' selected'if t['tag']=='E03'else '')+'>'+escape(t['months'])+'</option>'for t in rows)
    data={}
    for c in COST:
        nav=get(c,'A')['nav']
        lines={q['tag']:eng.load(P/(c+'-'+q['tag']+'.npz'))['nav']for q in rows}
        lines['orig']=get(c,'D')['nav']
        data[c]={k:np.round(100*(v/nav-1),7).tolist()for k,v in lines.items()}
    js="""const $=k=>document.getElementById(k);
    function draw(){
      const lines=values[$('c').value], raw=lines.orig, alt=lines[$('e').value], lo=Math.min(-1,...raw,...alt), hi=Math.max(1,...raw,...alt);
      const x=i=>68+870*i/(raw.length-1),y=v=>15+215*(hi-v)/(hi-lo);
      const format=v=>(v>0?'+':'')+v.toFixed(2)+'%';
      $('label').textContent='原终值差 '+format(raw.at(-1))+'　　切回后 '+format(alt.at(-1));
      let s='<svg viewBox="0 0 994 274" aria-label="原方案与单组切回的相对净值">';
      for(let n of [lo,0,hi]) s+='<path d="M68 '+y(n)+'H940" stroke="#bdcdd5"/><text x="3" y="'+(y(n)+5)+'" font-size="13">'+n.toFixed(1)+'%</text>';
      for(let [v,color] of [[raw,'#167569'],[alt,'#cc6a35']])s+='<polyline fill="none" stroke="'+color+'" stroke-width="2" points="'+v.map((u,i)=>x(i).toFixed(1)+','+y(u).toFixed(1)).join(' ')+'"/>';
      for(let i=0;i<=5;i++){let k=Math.round((raw.length-1)*i/5);s+='<text x="'+x(k)+'" y="257" text-anchor="middle" font-size="13">'+dates[k]+'</text>'}
      $('plot').innerHTML=s+'</svg>'}
    $('e').onchange=$('c').onchange=draw;draw();"""
    end='</select><div id="label"></div><div id="plot"></div><small>绿色为 MS02 相对 MS01 的终值变化，橙色为仅对所选月份使用 MS01 第三仓排名后的变化。两条线均以同期 MS01 为分母。</small></div>'
    return intro+opts+end+''.join(content)+'<script>const values='+json.dumps(data)+',dates='+json.dumps(dates)+';'+js+'</script></body></html>'

def main():
    seals={p.name:check(p)for p in [D,P,Q,V]}
    assert seals[Q.name]=='e456b9eb4b1cc21fcf6fe6436f3c92cae615eb3a239972328f4d252d2fe781aa'
    v=validate()
    CAT.mkdir(exist_ok=True,parents=True)
    md=['# MS02 研究母版与 MS01 入篮后对照'];html=[]
    def say(s):md.append(s);html.append('<p>'+escape(s)+'</p>')
    def head(s):md.append('## '+s);html.append('<h2>'+escape(s)+'</h2>')
    def tbl(cols,rows):md.append(h.prev.tablemd(cols,rows));html.append(h.prev.tablehtml(cols,rows))
    def pair(rows,field,fmt='+.2%',**filters):
        return '／'.join(format(float(next(q[field] for q in rows if q['cost']==c and all(q[k]==v for k,v in filters.items()))),fmt)for c in COST)
    values=rec(Q/'metrics.csv');switches=[t for c in COST for t in rec(P/(c+'-events.csv'))]
    mainrows=[t for t in switches if t['cost']=='main']
    say('MS02 固定为全窗精简研究母版，MS01 为 HYPE 入篮后重点对照。MS03A 和 MS03B 只做纸面观察。正式 R、JLR96、默认检阅和委托权限保持原状。没有新增行情或重新选参。')
    say('最有影响的差异发生在 2022 年 1 月。MS02 月初选择布油 BNO，MS01 选择礼来 LLY。仅切回该月的第三仓选标并保留交易反馈，MS02 相对 MS01 终值从 +6.56%／+5.76% 变为 −1.43%／−2.13%。两成本 Calmar 也随之落后。')
    head('一　同窗复核')
    say('2021-05-03 至 2026-12-10，1,409 个共同收益期。主成本／压力成本，固定 75,000 U 规模，净收益复合为指数。年化按日历时间，最大回撤含周末，Calmar 用共同收盘并取两档较低值。')
    labels={'D':'MS02','A':'MS01','R':'正式 R','JLR96':'JLR96','B':'14期采样加倾斜','C':'105期无倾斜','03A':'观察 MS03A','03B':'观察 MS03B'}
    def cm(k,phase):return '%.3f'%min(float(x['calmar'])for x in values if x['key']==k and x['phase']==phase)
    tbl(['组合','年化','日历最大回撤','低 Calmar','无 HYPE','有 HYPE','20% 回撤次数／天数（主、压）'],[
        [labels[k],pair(values,'cagr','.2%',**{'key':k,'phase':'full'}),
         pair(values,'dd','.2%',**{'key':k,'phase':'full'}),cm(k,'full'),cm(k,'pre'),cm(k,'post'),
         '、'.join(t['n20']+'次 '+t['d20']+'天'for t in values if t['key']==k and t['phase']=='full')]for k in labels])
    say('无 HYPE 段为前 1,091 期，有 HYPE 段从 2025-09-05 后计 318 期。两段只切评价起点，持仓和义务延续。前 109 期为历史代理，原始挂单和永续资金费不齐，2021-10-06 按初始名义差扣费后接原冻结 1,300 期。分期差异不单独归因给某个币种。')
    head('二　拆开选标和三币倾斜')
    say('四条历史路径均已冻结。共同保留 SV44-live、三仓审批、分步回补与原交易时钟。MS01 用 126 期内每 14 期采样的方向效率，MS02 用 105 期首尾涨幅。MS02 另做入篮后的 10 期上行波动倾斜。另两格分别只改变一项，按两种加入顺序平均贡献。')
    decomp=rec(Q/'decomposition.csv')
    def value(k,ph):
        return '／'.join(f"{math.expm1(float(t[k])):+.2%}"for t in decomp if t['phase']==ph and t['measure']=='log')
    tbl(['MS02 对 MS01','第三仓排名','加密倾斜','总变化','交互差'],[[name,*[value(n,ph)for n in ['rank','tilt','total','interaction']]]for ph,name in [('full','全窗'),('pre','入篮前'),('post','入篮后')]])
    say('用对数贡献相加，表中还原为相对终值，交互差已包含于两项平均贡献，不能再加一次。倾斜降低了终值，但后段最大回撤约少 0.36 个百分点。原申请的 BTC 和加密总量约束不代表最终实仓一致，库存、仓龄和审批会反过来改变资金需求。')
    head('三　保持库存的月选切回')
    say('共 20 个选标分歧月，相邻月份合并成 11 段。仅在当时的月初决策改用 MS01 排名，实账与参考账本同步重算，保留 MS02 的三币倾斜。事件结束后继续记账至期末。原代理段与交接日分别处理。')
    tbl(['切回月份','切回后相对 MS01 终值','切回后 Calmar','原选择多得净现金 U'],[
        [r['months'],pair(switches,'relative',tag=r['tag']),pair(switches,'cm','.3f',tag=r['tag']),pair(switches,'net','+,.0f',tag=r['tag'])]for r in mainrows])
    say('2022-01-03 这次选标带来第三仓 +5,876／+5,847 U，半导体 −64／−71 U，加密差额为零。约四分之一的净对数影响在 1 月之后实现。两档各 6 个正贡献段、4 个负贡献段、1 个零变化段。最大段占正贡献约 81%，有效正段数约 1.49。单段效果受库存和审批反馈影响，不能直接加总。')
    merged=[t for c in COST for t in rec(P/(c+'-confirm.csv'))]
    tbl(['联合切回','事件组','相对 MS01 终值','切回后 Calmar'],[[label,r['groups'],pair(merged,'relative',tag=r['tag']),pair(merged,'cm','.3f',tag=r['tag'])]for r,label in zip(merged[:4],['涉及布油的整组','主成本前三','压力成本前三','最大段'])])
    head('四　五行与周期')
    say('WX02 外部状态取决策日已经完成的双核指数，随后一期评价。木为修复，火为扩张。入篮后下表是 MS02 相对 MS01 的累计净对数变化，单位为基点。前 109 期缺相同状态，单列且不补造。')
    cycles=rec(Q/'cycle.csv')
    def cycle(period,state):
        v=[t for t in cycles if t['period']==period and t['state']==state and t['phase']=='post']
        return '／'.join(f"{float(t['netBP']):+.1f}"for t in v)+'（'+v[0]['n']+'期）'
    tbl(['周期','木 · 修复','火 · 扩张','转弱','收缩'],[[p0,*[cycle(k,n)for n in ('wood','fire','weaken','contract')]]for k,p0 in [('5/21','5 / 21'),('21/63','21 / 63'),('42/126','42 / 126'),('2/3','至少两组一致'),('3/3','三组一致')]])
    say('不同周期的木火贡献会反转，三组同时确认修复仅 2 期。多数或全体一致的行未计混合状态，不与单周期行相加。首 504 期后每 126 期用训练样本的状态均值预测相对收益，隔离一期。21/63 在滚动训练中减小了误差，在扩展训练中反而加大。42/126 在两种方式下都加大误差。状态暂时只用于解释。')
    say('入篮后，土的承载指标显示 MS02 日历回撤均方根高 11.10／12.58 基点，21 期利润留存率低 16.74／11.08 基点。金的尾损指标显示最差 5% 共同期平均损失少 0.56／0.69 基点。衡量水的流动性时，同日按同类减仓请求中较小名义配平，次收盘前成交率低 0.2394／1.0473 个百分点，清仓配平差为零。第三仓旧仓超过当前可用空间的天数少 1 天。最大回撤变浅不能单独代表整体承载改善。')
    head('五　反证和前瞻')
    say('全窗平均名义差仅 0.037／0.026 个百分点，在 0.1 点容差内。入篮后下调 MS01 的双核基础倍率并重新成交，MS02 相对终值仍为 −0.95%／−1.89%。同期 126 期非重叠窗口只有两组，252 期仅一组。全窗 126 期首尾胜数分别 7/11、7/11 与 8/11、6/11；252 期分别 2/5、3/5 与 3/5、3/5。')
    say('原执行段延迟一期时 MS02 相对 MS01 终值 +3.80%／+2.89%，共同收盘 Calmar 差 −0.139／−0.115。独立原生重开 94 期相对终值 −0.41%／−0.84%。固定 63 期循环配对区块抽样 5,000 次，全窗相对终值的 2.5% 至 97.5% 分位约 −6.1% 至 +27.7%、−7.1% 至 +26.9%。该区间是已见历史的稳定性诊断，不是未来收益区间。')
    say('保持前轮累计去重八块 PBO 全窗 47.14%、入篮后 91.43% 及验收失败状态。四格都已有，未重复计票。MS16 仅冻结独立纸面观察协议，实际收益期为零。不得用旧时钟、J01、实仓或事后行情补成独立前瞻。')
    head('版本与复核')
    tbl(['标识','原冻结版本'],[[labels[k],v]for k,v in id0.items()])
    say('MS13 固定研究角色，MS14 为历史切回归因，MS15 为多周期检验，MS16 为纸面协议，均为 1.0.0。MS14-E01 至 E11 及 MS14-Union 仅作撤回试验。基线账户不变，历史比较不授权委托。')
    write(X/'report.md','\n\n'.join(md)+'\n')
    write(CAT/'MSF.html',chart(html,mainrows))
    writer.write_frozen(X/'state.json',dict(**bindings,historical=['2021-05-03','2026-12-10'],forward=v['paper_returns'],readiness=v['readiness'],
       evidence='MS02对MS01的历史领先依赖2022-01-03，三币期木火不稳定，禁用周期择优。',next='优先观察新增的独立月选分歧、回收延迟和三币倾斜。输入齐备后同步现金开账，首期不记收益。'))
    writer.write_frozen(CAT/'MSF.binding.json',dict(seals=seals,report=digest(X/'report.md'),html=digest(CAT/'MSF.html'),
            script=digest(Path(__file__)),state=digest(X/'state.json'),plan=v['plan']))
    print(digest(CAT/'MSF.binding.json'))
if __name__=='__main__':main()
