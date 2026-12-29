"""Standalone Chinese report, fixed historical evidence only."""
from .z8_mx_stable import *
from .z8_mx_audit import allids,pressure,stat,dd,data,L,parts
from .z8_jy_recombine_audit_r1 import pressure28
from html import escape
from collections import defaultdict
CAT=ROOT.parent/'backtest_catalog'/HOME.name
def publish(f,s):
    if f.is_file():assert f.read_bytes()==s.encode()
    else:atomic_write(f,s.encode())
def pct(v):return f'{float(v):.2%}'
def change(v):return f'{float(v):+.2%}'
def num(v):return f'{float(v):.2f}'
def point(v):return f'{float(v):+.3f}'
def tablemd(header,rows):
    return '\n'.join('| '+' | '.join(q)+' |'for q in [header,['---']+['---:']*(len(header)-1),*rows])
def tablehtml(header,rows):
    head='<thead><tr>'+''.join('<th>'+escape(t)+'</th>'for t in header)+'</tr></thead>'
    body=''.join('<tr>'+''.join('<td>'+escape(t)+'</td>'for t in row)+'</tr>'for row in rows)
    return '<div class="card"><table>'+head+'<tbody>'+body+'</tbody></table></div>'
def generate():
    CAT.mkdir(parents=True,exist_ok=True)
    seals={f.name:checkcodes(f)for f in [D,U,P,pressure.Z,Y,L,Q,BANDS,W]}
    assert seals[Q.name]=='27df68d5651dc9967d1ce9c5412b7f30679cbc493c63e3b3536e716d70a28c0f'
    ms={(v['key'],v['phase'],v['ref'],v['cost']):v for v in rec(Q/'metrics.csv')}
    defs={'R':'正式 R','B':'JLR96','01':'MX01 仅加密','02':'MX02 仅半导体','03':'MX03 仅第三仓','04':'MX04 加密与半导体','05':'MX05 加密与第三仓','06':'MX06 半导体与第三仓','07':'MX07 主组合','08':'MX08 换 JMS94','09':'MX09 换 shared','10':'MX10 换 105 期','11':'MX11 双币起统一','12':'MX12 自身仓龄','20':'MX20 两项增收'}
    def value(k,c,ph='full',b='R'):return ms[k,ph,b,c]
    def pair(k,n,ph='full',fmt=pct,b='R'):
        return '／'.join(fmt(value(k,c,ph,b)[n]) for c in COST)
    def lower(k,p='full'):
        return min(float(value(k,c,p)['calmar']) for c in COST)
    order=sorted(contest,key=lambda k:-lower(k))
    assert order[0]=='10'
    cuts=['10','07','06','05','11','R','B']
    notes=[];rendered=[]
    def heading(s):notes.append('## '+s);rendered.append('<h2>'+s+'</h2>')
    def para(s):notes.append(s);rendered.append('<p>'+escape(s)+'</p>')
    def table(keys,rows):
        notes.append(tablemd(keys,rows));rendered.append(tablehtml(keys,rows))
    title='三仓整合回测｜全窗收益与入篮后的差异'
    notes.append('# '+title)
    para('2021-05-03 至 2026-12-10，共 1,409 个共同收益期。斜线左为主成本，右为压力成本。结论仅用于研究。')
    heading('01　全窗排名')
    para('MX10 在事前列入比较的组合中取得最高的双成本较低 Calmar 14.165，主组合 MX07 为 13.960，R 为 13.454，JLR96 为 13.292。保留 R 和 JLR96，均不升级。MX10 的超额收益集中在 HYPE 入篮前，压力成本回撤比 R 深 0.38 个百分点。')
    para('MX07 组合为 JMS103-relClip、SV44-live、RT03-14。MX10 只把第三仓改成 RT02-105。MX06 保留 R 的原加密。SV47-lean 与原 R 半导体等价，RT01 与 R 第三仓等价，均不重复计票。')
    table(['组合','年化','日历最大回撤','共同收盘 Calmar','取低值','≥20% 次数','≥20% 天数'],[
        [defs[k],pair(k,'cagr'),pair(k,'dd'),pair(k,'calmar',fmt=num),f'{lower(k):.3f}',pair(k,'n20',fmt=str),pair(k,'d20',fmt=str)]for k in order])
    heading('02　按 HYPE 入篮日分开')
    para('无 HYPE 段为 2021-05-03 至 2025-09-05，共 1,091 期。有 HYPE 段从 2025-09-05 决策后计 318 期。两段按各自首日重置评价高水位，组合状态延续。分段是前后两个时期的比较，不能把市场环境变化归因于 HYPE。')
    for ph,txt in [('pre','无 HYPE'),('post','有 HYPE')]:
        table([txt,'净年化','最大回撤','较低 Calmar','终值相对 R','终值相对 JLR96'],[
           [defs[k],pair(k,'cagr',ph),pair(k,'dd',ph),f'{lower(k,ph):.3f}',pair(k,'relative',ph,change),pair(k,'relative',ph,change,'B')] for k in cuts])
    para('MX10 无 HYPE 段相对 R 终值 +33.71%／+36.57%，入篮后为 −2.37%／−2.15%。MX06 两段都超过 R，但实算全窗等平均名义后对 R 终值 −4.61%／−3.23%，主成本撤掉最佳段后也落后。')
    heading('03　等敞口验证')
    matched=rec(Q/'matched.csv')+[dict(t,key='06')for c in COST for t in rec(W/f'{c}-matched.csv')]
    phase=[r for c in COST for r in rec(BANDS/f'{c}.csv')]
    def readpair(rows,k,b,n,f,ph='full'):
        return '／'.join(f(next(r[n] for r in rows if r['key']==k and r['ref']==b and r['cost']==c and r.get('phase','full')==ph))for c in COST)
    table(['方案与参照','原始终值差','匹配后终值差','匹配后 Calmar 差','平均名义差绝对值'],[
        [k+' 对 '+defs[b],pair(k,'relative',fmt=change,b=b),readpair(matched,k,b,'relative',change),
         '／'.join(point(float(t['cm'])-float(t['refcm']))for t in matched if t['ref']==b and t['key']==k),readpair(matched,k,b,'error',lambda v:f'{float(v)*100:.3f}点')]for k in ['10','07','06']for b in ('R','B')])
    para('全窗只下调平均总名义较高一侧的双核基础倍率，最多 4 次重新成交，容差为账户权益 0.1 个百分点。与 JLR96 比较时需将其 1.075 倍调低至约 0.995 倍，所以匹配后相对收益对规模极敏感，不能当成实盘可得增量。')
    table(['分段重放','匹配后相对 R','Calmar 差','匹配后相对 JLR96','Calmar 差'],[
        [k+' '+label,*[readpair(phase,k,b,n,f,ph)for b in ('R','B') for n,f in [('relative',change),('diffCM',point)]]]for k in mains for ph,label in [('pre','入篮前'),('post','入篮后')]])
    assert all(float(r['gap'])<=.001 for r in phase)
    para('分段重放各自独立缩减并从早期连续记账，不能拼成交易路径。入篮后 MX10 原平均名义约 75.9%，R 约 77.3%。对齐总名义后 MX10 领先，若进一步按三仓分别线性配平已实现贡献，其终值差仅 +0.24%／+0.33%，Calmar 差 −0.38／−0.29。后者仅为事后归因，详见 equal.csv。')
    heading('04　增量来自哪里')
    para('按 8 种开关组合、6 种加入顺序平均分摊对数终值增量，MX07 的加密、半导体和第三仓贡献分别为 +0.1844／+0.1904、−0.0016／+0.0160、+0.0252／+0.0273。三项合并比各自独立增量之和多 0.0044／0.0038，对应协同有限。')
    para('JMS103 的历史路径在前段保留双币 10 日上行波动倾斜。使用同一半导体、月选和审批的独立参考账本生成当期倾斜，实际组合库存另行记账。MX12 使用本组合的当前审批状态，较低 Calmar 13.982。MX11 把同一对称核提前到双币阶段，较低 Calmar 降为 7.783。历史收益不能推广为三币核在两币市场也有效。')
    para('事后拆分 MX21 和 MX23 保留双币期倾斜，入篮后恢复原 R 加密。重新开启 JMS103 三币核令 MX07 终值变化 −1.73%／−1.48%，MX10 变化 −1.67%／−1.34%。只换回 2026-05-18 至 05-27 的旧转熊开关，完整组合对 R 仍为正。单独把 RT03-14 换成 RT02-105，MX10 全窗比 MX07 多 6.02%／5.78%，但入篮后少 1.84%／1.90%。')
    table(['相对 R 固定规模净现金差','加密 U','半导体 U','第三仓 U','组合总名义','年换手倍数','最差5%均损'],[
      [defs[k],*['／'.join(f"{float(value(k,c)[n])-float(value('R',c)[n]):+,.0f}"for c in COST)for n in ('cashC','cashV','cashT')],pair(k,'gross'),pair(k,'turn',fmt=num),pair(k,'tailLoss')]for k in cuts])
    para('原交易量、资金费、估计未成交、第三仓调拨费、同预留留现和上涨捕获详见 execution.csv 与 metrics.csv。留现对照固定核心审批和原预留，移除第三仓净贡献，不把额度再次投给双核。')
    heading('05　执行与风险')
    xx=rec(Q/'execution.csv')+[dict(t,key='06')for c in COST for t in rec(W/f'{c}-stress.csv')]
    def sc(k,s,n,f):
        return '／'.join(f(next(r[n]for r in xx if r['cost']==c and r['scenario']==s and r['ref']=='R'and r['key']==k))for c in COST)
    table(['组合','延迟一期 Calmar','延迟回撤','减仓半量 Calmar','换仓阻塞 Calmar','原生终值对 R'],[
        [defs[k],sc(k,'single','cm',num),sc(k,'single','dd',pct),sc(k,'half','cm',num),sc(k,'stuck','cm',num),sc(k,'native','relative',change)]for k in cuts])
    para('执行冲击只在 2021-10-06 后的 1,300 期比较，原生合约重叠 94 期为 2026-07-29 至 12-10，仍是模拟撮合。延迟时 MX10 的两档 Calmar 低于 JLR96。MX07 仍高于两基准。原生期两方案均落后。')
    events=[]
    for k in ['R','B','05','06','07','10','11','12']:
        for c in COST:
            for case in ['normal','half','half3','stuck','single','exOil']:
                path=latefile(c,k) if case=='normal'else (W/f'{case}-{c}.npz' if k=='06' else pressure.Z/f'{case}-{c}-{k}.npz')
                z=anchored(c,k,case)if k in anchor else load(path)
                loss,over=pressure28(z,1.3,.45,.15)
                for i in np.flatnonzero(loss>=1):
                    events.append(dict(key=k,cost=c,scenario=case,decision=dates[CUT+i],end=dates[CUT+i+1],stress=loss[i],overlap=over[i]))
    tab(HOME/'risk.csv',events)
    para('1,300 期常规收盘极端冲击两基准和 MX07、MX10 均未触及 100%。旧仓阻塞时 MX07、MX10 两成本各多 1 次，MX10 峰值 100.50%／100.95%。加密减仓半量主成本与第三仓半量压力成本也出现缺口。该比例是既有分档压力测试，不能解释成真实爆仓概率。具体日期见 risk.csv。')
    heading('06　抗过拟合')
    windows=rec(Q/'windows.csv');con=rec(Q/'concentration.csv')
    def hit(k,b,c,width):
        return '、'.join(r['wins']+'/'+r['count']for r in windows if r['phase']=='full'and r['key']==k and r['ref']==b and r['cost']==c and r['width']==str(width))
    table(['对照','126期首、尾','252期首、尾','最大正段','前三正段','有效正段数'],[
      [k+' 对 '+defs[b],*['／'.join(hit(k,b,c,w)for c in COST)for w in (126,252)],*[readpair(con,k,b,n,f) for n,f in [('top1',pct),('top3',pct),('effective',num)]]]for k in ['10','07','06'] for b in ['R','B']])
    para('预设 14 个事件区间。先用 109 期代理段，再承接 13 个既有历史区间。最大贡献跨成本取并集，切回同一对照的原申请、投票和月选规则，组合库存和订单延续。信号层保留各自预热，无法证明所有区间相互独立。')
    tests=rec(Q/'withdraw.csv')
    def worst(k,b,count,cmp):
        a=[v for v in tests if v['key']==k and v['ref']==b and int(v['n'])==count]
        return '／'.join((point if cmp else change)(min((float(v['calmar'])-float(v['refcm'])if cmp else float(v['relative'])) for v in a if v['cost']==c))for c in COST)
    table(['最不利切回结果','撤最佳终值差','撤前三终值差','撤前三 Calmar 差'],[
        [k+' 对 '+defs[b],worst(k,b,1,False),worst(k,b,3,False),worst(k,b,3,True)]for k in mains for b in ['R','B']])
    para('MX10 因前三正贡献占比超 60% 失败，MX07 对 R 的最大正段超 30%。两者对 R 的原窗 126、252 期门槛和邻域通过，撤前三后压力成本 Calmar 均落后。MX06 的主成本 126 期首对齐只赢 6/11。HYPE 后仅 2 个完整 126 期和 1 个 252 期，均不足 4 窗。')
    para('本批含基准 22 条路径八块 PBO 为 50%。合并 119 条同窗历史，141 条去重后为 129 条，八块 PBO 35.71%，六块为 65%。另在原 1,300 期合并旧族，1,041 条去重后 965 条，八块 PBO 42.86%。均超过 20%。校正自相关的 DSR 通过 95% 门槛，但该项衡量绝对收益，不能证明比 R 更好。历史家族有覆盖差异且未汇齐所有既往试验。')
    para('从 504 个收益期后开始，每 126 期选择，隔离 1 期。扩展和 504 期滚动选模后的连续账本，相对 R 终值分别 +12.88%／+15.25% 与 +13.66%／+15.71%。既有机制取自已见数据，时间顺序重演不构成独立前瞻。')
    heading('07　版本和适用边界')
    para('所有 MX 方案以 R 审批为基础。R 为 Z8.JLC60-R@0.1.0，JLR96 为 Z8.JLR96@0.1.0。固定 75,000 U 执行，逐期净收益复合为指数，主压单边 10／30 基点。前 109 期沿用 R10 现货及 ETF 代理，未复刻完整限价和资金费。2021-10-06 按初始名义差扣费，仓龄和库存按冻结状态切换。后 1,300 期保留原上游资金份额、交易时钟和保护乘数，重算三仓资金、保证金、345 报价与成交。无实单。')
    para('加密候选为 Z8.JMS103-relClip@1.0.0，配对 Z8.JMS94-sma-91@1.0.1。半导体采用 Z8.SV44-live@0.1.0、Z8.SV44-shared@0.1.0，对照 Z8.SV47-lean@0.1.0。第三仓采用 Z8.RT03-14@0.1.0 或 Z8.RT02-105@0.1.0，对照 Z8.RT01@0.1.0。月选用四标的正分最高者，后两种方法分别使用 126 期九段方向效率及 105 期首尾涨幅。')
    para('JMS103 两种启动时点均经过六排列、迟入、增删、空篮、单币、短样本和前缀核验。原历史名单仅复现实验，首次可观察与就绪时间见 02-inputs/eligibility.json。HYPE 原始目标和模拟持仓首次非零的决策期为 2025-09-05，尚未独立核实交易所准入、深度及首笔真实成交。历史非对称版本仅供原样对照及归因。')
    def descr(k):
        if k in anchor:return defs[k]
        if k in parts:return '事后反证 '+str(parts[k])
        return ' · '.join(explain[x]for x in spec[k])
    table(['版本','构成或诊断','全窗较低 Calmar','定位'],[[allids[k],descr(k),num(lower(k)),('基准'if k in anchor else '事前比较'if k in contest else '反证或邻域')]for k in allids])
    para('首次并行回放在读入参考账本时缺少工作进程初始化，保留 failed_run.json。修订只补初始化，重新回放全部主压路径，三个单项的八组主要字段均与原来源吻合。没有修改正式登记、检阅或交易。')
    publish(HOME/'report.md','\n\n'.join(notes)+'\n')
    chart(title,rendered,defs,ms)
    writer.write_frozen(HOME/'state.json',dict(objective='三仓最新候选在2021年5月主窗的统一复核',primary='07',leader='10',postWatch='06',baseline='JLR96',control='R',comparison=contest,
        status='历史研究，保留两套正式版',negative=['入篮后相对回报','压力回撤','极端执行缺口','集中度','PBO','原生期不足'],next='优先在独立三币窗口复核双币倾斜与统一信号的分歧，记录真实未成交和压力，不根据这318期改参。',orders=False,promotion=False,forward=0))
    writer.write_frozen(CAT/'MX.binding.json',dict(seals=seals,html=digest(CAT/'MX.html'),report=digest(HOME/'report.md'),
        script=digest(Path(__file__)),state=digest(HOME/'state.json'),risk=digest(HOME/'risk.csv'),failed=digest(failed/'failed_run.json')))
    print('verified',digest(CAT/'MX.binding.json'))

def chart(title,rendered,defs,ms):
    curves={c:{k:np.round(np.log(joint(c,k)['nav']),8).tolist() for k in ['R','B','07','10','06','11','05']}for c in COST}
    template="""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>三仓整合 · MX</title>
<style>
body{margin:auto;max-width:1150px;padding:28px 5% 70px;font:16px/1.75 system-ui,sans-serif;color:#132f43;background:#f2f5f5}
h1{font-size:clamp(23px,4vw,36px);line-height:1.4}small{color:#506f7c}h2{font-size:22px;margin:36px 0 12px}.card{border:1px solid #dce6e9;background:white;overflow:auto;border-radius:12px;padding:14px 18px;margin:14px 0}
table{min-width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}td,th{font-size:14px;padding:9px 10px;border-bottom:1px solid #e1ecee;text-align:right;white-space:nowrap}td:first-child,th:first-child{text-align:left;position:sticky;left:0;background:white;color:#175969}th{color:#567485}
select{font:inherit;font-size:15px;background:#eef7f7;border:1px solid #c6d9db;color:#164956;padding:7px;border-radius:7px;margin:4px}
svg{min-width:640px;width:100%;display:block}#number{color:#067268;font-size:18px;font-weight:650;margin:8px 0}
</style></head><body><small>QUANT　／　MX 01–32　 ·　截至 2026-12-10　 ·　历史模拟</small><h1>"""+title+"""</h1>
<div class="card"><select id="k" aria-label="候选"><option>10</option><option>07</option><option>06</option><option>05</option><option>11</option></select>
<select id="b" aria-label="比较基准"><option value="R">正式 R</option><option value="B">JLR96</option></select>
<select id="cost" aria-label="成本"><option value="main">主成本</option><option value="stress">压力成本</option></select>
<select id="phase" aria-label="窗口"><option value="full">全窗</option><option value="pre">HYPE 入篮前</option><option value="post">HYPE 入篮后</option><option value="original">原 1300 期</option></select>
<div id="number"></div><div id="graph"></div><small>按共同收盘净值比计算。零线上方表示候选领先。图形随窗口重新归一，表中最大回撤另含周末。</small></div>"""
    js="""const el=n=>document.getElementById(n);
for(const o of el('k').options){o.value=o.text;o.text=labels[o.value]}
function draw(){
const k=el('k').value,b=el('b').value,c=el('cost').value,[l,h]=spans[el('phase').value];
const v=raw[c][k].map((x,i)=>x-raw[c][b][i]).slice(l,h+1);
const r=v.map(x=>100*Math.expm1(x-v[0])),lo=Math.min(-1,...r),hi=Math.max(1,...r);
const y=x=>30+218*(hi-x)/(hi-lo),xx=i=>62+888*i/(h-l);
const sign=x=>(x>=0?'+':'')+x.toFixed(2)+'%';
el('number').textContent=labels[k]+' 相对 '+labels[b]+' 终值变化 '+sign(r.at(-1));
let svg='<svg viewBox="0 0 990 295" role="img" aria-label="共同收盘相对财富">';
for(const a of [hi,0,lo])svg+='<path stroke="'+(a===0?'#7994a6':'#e4eeef')+'" d="M62 '+y(a)+'H950"/><text font-size="13" fill="#496677" x="3" y="'+(y(a)+4)+'">'+a.toFixed(1)+'%</text>';
if(l<1091&&h>1091)svg+='<path d="M'+xx(1091-l)+' 25V249" stroke="#c78430" stroke-dasharray="4 3"/><text x="'+(xx(1091-l)-20)+'" y="18" font-size="13" fill="#945b14">HYPE 入篮</text>';
svg+='<polyline fill="none" stroke="#087c75" stroke-width="1.9" points="'+r.map((a,i)=>xx(i).toFixed(1)+','+y(a).toFixed(1)).join(' ')+'"/>';
for(let i=0;i<=4;i++){let z=Math.round((h-l)*i/4);svg+='<text x="'+xx(z)+'" y="279" text-anchor="middle" font-size="13" fill="#4b6676">'+dates[l+z]+'</text>'}
el('graph').innerHTML=svg+'</svg>'}
for(const n of ['k','b','cost','phase'])el(n).onchange=draw;draw();"""
    publish(CAT/'MX.html',template+''.join(rendered)+'<script>const raw='+json.dumps(curves)+',labels='+json.dumps(defs,ensure_ascii=False)+',dates='+json.dumps(dates)+',spans='+json.dumps(spans)+';'+js+'</script></body></html>')
if __name__=='__main__':generate()
