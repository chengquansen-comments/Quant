"""MS63–68. Read-only evidence, reproducible charts and decision register."""
from .z8_msw_audit_r1 import *
from .z8_msw_structure import V,cases
from html import escape
def write(path,text):
    raw=text.encode()
    if path.exists():assert path.read_bytes()==raw
    else:atomic_write(path,raw)
def nm(k):
    return {'D':'MS02','A':'MS01','41':'MS02','R':'正式 R','JLR96':'JLR96'}.get(k,'MS'+k)
def figure(tags):
    page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>MS63–68 三仓候选精简</title><style>body{font:16px/1.75 system-ui,sans-serif;margin:auto;max-width:1160px;padding:24px 5% 66px;background:#f3f6f6;color:#122f42}h1{font-size:clamp(22px,4vw,36px)}h2{font-size:22px;margin-top:32px}.card{background:white;padding:15px 18px;border-radius:10px;overflow:auto;border:1px solid #d8e6e6}table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}td,th{padding:8px 10px;white-space:nowrap;text-align:right;border-bottom:1px solid #e2ebeb}td:first-child,th:first-child{position:sticky;left:0;background:white;text-align:left;color:#006b65}select{font-size:15px;border-radius:6px;border:1px solid #acbfbd;padding:7px;color:#214b51;margin:3px}small{color:#557282}#s{font-weight:650;color:#006f68;margin:13px 2px}svg{min-width:640px;width:100%}</style><body>
    <small>MS63–68　／　历史模拟　／　2026-12-10 截点</small><h1>哪项精简可以保留原结果？</h1><div class="card">
    <select id="k" aria-label="策略">"""
    keys=['63L','63J',*ablate,*refs]
    choices=''.join('<option value="'+k+'">'+nm(k)+'</option>'for k in keys)
    page+=choices+"""</select><select id="ref" aria-label="参照"><option value="61">对 MS61</option><option value="62b">对 MS62b</option><option value="D">对 MS02</option><option value="29">对 MS29</option><option value="67L">对 MS67L</option><option value="51">对 MS51</option><option value="R">对 R</option><option value="JLR96">对 JLR96</option></select><select id="cost" aria-label="成本"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="win" aria-label="区间"><option value="full">主窗</option><option value="pre">入篮前</option><option value="post">入篮后</option></select>
    <select id="mode" aria-label="曲线"><option value="rel">相对收益</option><option value="dd">共同收盘回撤</option></select><div id="s"></div><div id="plot"></div><small>绿色为所选策略。相对收益在零线上方代表领先。切换回撤后，橙线表示对照。图按共同收盘重新计算，表内最大回撤另含周末。</small></div>"""
    curves={c:{k:np.round(np.log(get(c,k)['nav']),9).tolist()for k in keys}for c in COST}
    js="""const $=id=>document.getElementById(id);
    function draw(){
      const c=raw[$('cost').value],v=c[$('k').value],w=c[$('ref').value],[l,h]=spans[$('win').value];
      let base=$('mode').value=='rel';function underwater(a){let peak=a[l];return a.slice(l,h+1).map(z=>{peak=Math.max(peak,z);return 100*Math.expm1(z-peak)})}
      let ref=base?[]:underwater(w);
      const r=base?v.slice(l,h+1).map((t,i)=>100*Math.expm1(t-w[i+l]-v[l]+w[l])):underwater(v);
      const lo=Math.min(-1,...r,...ref),hi=Math.max(1,...r),X=i=>64+865*i/(h-l),Y=t=>20+208*(hi-t)/(hi-lo);
      $('s').textContent=dates[l]+' 至 '+dates[h]+(base?'　相对终值 '+(r.at(-1)>0?'+':'')+r.at(-1).toFixed(2)+'%':'　收盘最大回撤 '+(-Math.min(...r)).toFixed(2)+'% 与 '+(-Math.min(...ref)).toFixed(2)+'%');
      let g='<svg viewBox="0 0 990 276" role="img" aria-label="相对财富曲线">';
      for(const t of [lo,0,hi])g+='<path stroke="'+(t===0?'#8ba4ae':'#e4eeee')+'" d="M64 '+Y(t)+'H929"/><text x="2" y="'+(Y(t)+4)+'" font-size="12">'+t.toFixed(1)+'%</text>';
      for(let i=0;i<=4;i++){let d=Math.round(i*(h-l)/4);g+='<text x="'+X(d)+'" y="258" text-anchor="middle" font-size="13">'+dates[l+d]+'</text>'}
      if(!base)g+='<polyline fill="none" stroke="#c57431" stroke-width="1.8" points="'+ref.map((t,i)=>X(i).toFixed(1)+','+Y(t).toFixed(1)).join(' ')+'"/>';
      $('plot').innerHTML=g+'<polyline fill="none" stroke="#007b73" stroke-width="2" points="'+r.map((t,i)=>X(i).toFixed(1)+','+Y(t).toFixed(1)).join(' ')+'"/></svg>'}
    for(const k of ['k','ref','cost','win','mode'])$(k).onchange=draw;draw()"""
    return page+''.join(tags)+'<script>const raw='+json.dumps(curves)+',dates='+json.dumps(dates)+',spans='+json.dumps(spans)+';'+js+'</script></body></html>'

def report():
    seals={q.name:valid(q) for q in [D,P,E,U,A,V]}
    CAT.mkdir(exist_ok=True,parents=True)
    md=['# MS63–68　三仓候选精简复核'];sheet=[]
    def say(x):md.append(x);sheet.append('<p>'+escape(x)+'</p>')
    def head(x):md.append('## '+x);sheet.append('<h2>'+escape(x)+'</h2>')
    def tbl(cols,lines):
        cells=[list(map(str,line))for line in lines]
        md.append(h.prev.tablemd(cols,cells));sheet.append(h.prev.tablehtml(cols,cells))
    def dual(items,column,fmt='.2%',**conditions):
        x=[next((v[column]for v in items if v['cost']==c and all(v.get(n)==w for n,w in conditions.items())),'')for c in COST]
        return '／'.join(format(float(r),fmt)if r else '—'for r in x)
    metrics0=rec(A/'metrics.csv')
    def show(k,n,ph='full',fmt='.2%'):return dual(metrics0,n,fmt,key=k,phase=ph)
    def low0(k,ph='full'):return format(low(k,ph),'.3f')
    def both(f,label):
        return [q for c in COST if (f/f'{label}-{c}.csv').exists()for q in rec(f/f'{label}-{c}.csv')]
    parity=both(P,'parity');rejected=rec(P/'synthetic.csv')
    assert len(parity)==28 and sum(int(v['fields'])for v in parity)==598
    assert not any(keep(k)for k in ablate)
    say('建议把 MS63L 作为 MS61 的精简研究实现。MS63J 对应上轮事后观察的 MS62b，两者使用同一套精简规则。两版都保留原有信号和执行逻辑，不能重复计作新策略或新增证据。')
    say('2021-05-03 至 2026-12-10，共 1,409 个共同收益期。75,000 U 固定执行，收益指数复合。双数按主成本／压力成本列示，成本参数 10／30 基点。排名取共同收盘 Calmar 的较低值；最大回撤按日历净值，含周末。')
    head('一　保留下来的规则')
    tbl(['环节','精简后处理'],[
      ['方向与资金','保留 MS02 的加密信号、V7、第三仓月选及双核原增强分配。'],
      ['新增需求','逐腿取同向目标上调与库存不足中的较小值，扣除在途。初次无上期计划时不登记新增。'],
      ['三期回收依据','未满足需求按本期、上期、再前一期权重 1、2/3、1/3 取大。方向改变或库存补足即清零。'],
      ['第三仓','少做尚未承诺的新增，申请退还可用预留，保留至多 2.5 点缓冲。原有持仓按原规则处理。'],
      ['MS63L','完成原审批后，只对 V7 新增做 90% 许可。加密原库存和在途仍占额度，加密提交另有原 80% 约束。'],
      ['MS63J','同一轮同时计入加密与 V7 的新增要求，95% 许可。原加密与 V7 的独立约束不放宽。'],
      ['冲突处理','同向旧义务取高，反向旧新相加，第三仓未平不得抵扣。只缩新增，原审批的减仓与恢复仍保留。']])
    say('统一按账户权益分数计算。若全额新申请加重压力并越线，对需限制的新增量做一次二分，求最大可行比例。即使全拒仍无法消除的旧义务冲突保留原拒绝检查。')
    head('二　删了多少，如何确认无损')
    tbl(['两项附加模块','原研究实现','MS63 实现'],[
       ['回收模块跨日向量','上期目标＋最多五期需求','上期目标＋两期有效需求'],
       ['七条腿的跨日数值','42','21'],
       ['附加审批的恢复记忆槽','2 个恒零槽','精简函数无此输入'],
       ['规则代码非空、非注释行','161','61'],
       ['条件语句和条件表达式','30','7']])
    say('按原两个多方案研究模块 z8_msr_logic.py、z8_msv_policy.py 与精简文件 z8_msw_core_r1.py 比较。代码行含其他试验分支，状态量只计算跨日需要读回的决策量，不含行情、库存、历史日志或兼容接口。不能解读为整套三仓信号减少一半。')
    tbl(['原版本 → 精简版','净年化','日历最大回撤','主／压 Calmar','较低值','≥20% 次数','≥20% 天数'],[
        [nm(parent(k))+' → '+nm(k),show(k,'cagr'),show(k,'dd'),show(k,'calmar',fmt='.3f'),low0(k),show(k,'n20',fmt='.0f'),show(k,'d20',fmt='.0f')]for k in ['63L','63J']])
    tbl(['历史检验','成本×情景数','审批期数','已对比数组','最大净值误差'],[[nm(k),len(part),sum(int(v['n'])for v in part),sum(int(v['fields'])for v in part),'0']for k in ['63L','63J']for part in [[v for v in parity if v['key']==k]]])
    say('覆盖正常、延迟一期、加密减仓半量、换仓阻塞、第三仓半量、去布油和独立原生合约 94 期。共 31,576 条情景期记录。另核对四套主窗组合的全部五个数组。598 个情景数组逐值一致，仅对母版已存字段作此结论。')
    say('补测 5,000 次连续需求与回收、768 次标签置换以及 1,024 个合成风险输入。合成中 MS63L 与 MS63J 分别重现 142 和 135 次母版保护性拒绝，逐项比较拒绝时压力、原占用与上限。未以删除检查绕过冲突。')
    head('三　进一步删除经济规则')
    tbl(['版本','母版','改动','全窗较低 Calmar','全窗终值差','无 HYPE 终值差','有 HYPE 终值差','有 HYPE 回撤'],[
       [nm(k),nm(parent(k)),roles[k[:2]],low0(k),*[show(k,'relative',ph,'+.2%')for ph in ('full','pre','post')],show(k,'dd','post')]for k in ['63L',*[n for n in ablate if n[-1]=='L'],'63J',*[n for n in ablate if n[-1]=='J']]])
    say('按 2025-09-05 的实际入篮时间分段，前 1,091 期，后 318 期。区间重新归一和重设评价高水位，库存及审批连续。L 和 J 分别与自己的母版比较。两条路径均没有删项方案同时守住全窗及两段的双成本年化、回撤和 Calmar。')
    say('MS64 只看本次新增。MS65 直接用当前未覆盖目标，持续缺口会反复影响资金流转。MS66 在双币期采用自身审批，移除独立参照路径。MS67 移除多币 10 期上行倾斜，三币决策状态从 25 个数值和布尔字段降到 22 个，沿用原 MS02 计数范围。MS68 联合 64、66、67。')
    say('取消上行倾斜后两档终值均提高，但有 HYPE 段的最大回撤加深。MS67L 为 21.70%／22.09%，MS63L 为 21.42%／21.77%；MS67J 为 21.78%／22.15%，MS63J 为 21.49%／21.83%。全窗最大回撤发生在前段，只看全窗会漏掉这笔代价。')
    head('四　执行压力与独立性')
    engine=rec(A/'execution.csv')+both(V,'stress')
    risk0=rec(A/'risk.csv')+both(V,'risk')
    def diff(k,s):return dual(engine,'relative','+.2%',key=k,case=s)
    tbl(['相对各自母版的终值差','延迟一期','旧仓阻塞','加密减仓半量','第三仓半量','去布油','原生 94 期'],[
       [nm(k),*[diff(k,s)for s in ('single','stuck','half','half3','exOil','native')]]for k in ['63L','63J',*cases]])
    say('执行层采用 2021-10-06 以后 1,300 期，原生从 2026-07-29 独立重开。MS66 的较低全窗 Calmar 略好，主压两档年化都略低，且延迟情景两版都落后。MS67 在原生窗口保留终值优势，却加深了主／压回撤约 0.33／0.17 个百分点。')
    def risk(k,n,stage,fmt='.2%',case='stuck',power='1.3'):
        return dual(risk0,n,fmt,key=k,stage=stage,case=case,power=power)
    tbl(['换仓阻塞','决策峰值','申报峰值','固定规模收盘','1.3 倍收盘超限期','1.5 倍收盘超限期','加密半量申报峰值'],[
        [nm(k),risk(k,'peak','decision'),risk(k,'peak','submission'),risk(k,'peak','fixed'),risk(k,'hits','fixed','.0f'),risk(k,'hits','fixed','.0f',power='1.5'),risk(k,'peak','submission',case='half')]for k in ['63L','63J',*cases]])
    say('压力沿用分档维持保证金和原严重冲击的 1.3 倍，另测 1.1、1.5 倍。达到 100% 指假设冲击下该时点风险余量耗尽。旧仓未退与新仓先成交时分别观察实际模拟收盘、决策义务及申报，不据此推断真实强平概率。精简版继承原有缺口。')
    equal=both(U,'equal')+both(V,'equal')
    tbl(['匹配平均总名义','名义差','匹配后终值差','精简版 Calmar','母版 Calmar','逐仓配平终值差'],[
        [nm(k),*[dual(equal,t,f,key=k)for t,f in [('gap','.3%'),('relative','+.2%'),('cm','.3f'),('otherCM','.3f')]],dual(rec(A/'sleeves.csv'),'relative','+.2%',key=k,phase='full')]for k in cases])
    say('调低名义较高侧的基础申请后重跑，最大四轮，平均名义差目标在 0.1 个百分点内，原已满足则不再缩放。逐仓配平按实际净贡献重标，仅作归因。')
    w=rec(A/'windows.csv');con=rec(A/'concentration.csv')
    def rate(k,n,t):
        return '／'.join(v['wins']+'/'+v['count']for v in w if v['key']==k and v['phase']=='full' and v['width']==str(n)and v['tail']==str(t))
    tbl(['对母版胜窗','126 首端','126 尾端','252 首端','252 尾端','最大正段占比','前三段占比'],[
       [nm(k),*[rate(k,n,t)for n in (126,252)for t in (0,1)],*[dual(con,t,'.1%',key=k,group='block')for t in ('top1','top3')]] for k in ablate])
    wd=both(V,'withdraw')
    def omit(k,label):return '／'.join(next((format(float(t['relative']),'+.2%')for t in wd if t['key']==k and t['cost']==c and t['selector']==c and t['mask']==label),'不足')for c in COST)
    tbl(['MS67 改回有倾斜的申请','撤最大贡献段','撤前三段','撤 2026 年 4 月 8 日至 7 月 9 日'],[[nm(k),omit(k,'1'),omit(k,'3'),omit(k,'spring')]for k in ['67L','67J']])
    say('两版的多币删项都只有三个正贡献段，最大段占正贡献的 65% 至 69% 左右。撤最大段后双成本终值全部落后。按前 109 期和原 13 个区间归属对数增量。撤回时切换到母版同期冻结的加密申请，重演后续库存、审批和成交。未达到三个正贡献段时显示不足。入篮后只有 318 期，无法得到四个不重叠的 126 或 252 期窗口。')
    pbo=rec(A/'pbo.csv')
    def family(scope,phase):
        q=next(x for x in pbo if x['scope']==scope and x['phase']==phase and x['blocks']=='8')
        return q['unique']+' 条 · '+format(float(q['pbo']),'.2%')
    tbl(['八块 PBO','全窗','无 HYPE','有 HYPE'],[[lab,*[family(sc,ph)for ph in ('full','pre','post')]]for sc,lab in [('local','两母版及十项删减'),('history','同窗累计历史')]])
    say('无损实现不重复计入搜索。主压联合去重前 374 项，另存六块敏感性、修正 DSR、相邻区间和年度检验。经济删项已经在分段保全关失败，不用反复测试追求过关；未重跑新筛选器的滚动选模或获取独立前瞻，均为证据不足。')
    head('五　研究结论和复现')
    say('后续研究优先使用 MS63L，MS63J 作为另一经济路径的精简对照。MS67 是取消一个实际信号的备选，但不满足分段最大回撤不增加的要求。原筛选表仅记录预设深验，MS66 额外复核见 05-structure。无参数迁移、无正式版本修改、无交易。')
    say('历史账本沿用 V7 内层冻结成交及外层逐工具订阅，内部换手仍为估计。原生短窗也属于模拟。合成反向冲突和早段预算字段不兼容两次中断，以及汇总列名重叠的中断均保留，修正后原协议和对照不变。')
    tbl(['版本','全窗净年化','最大回撤','较低 Calmar','相对 MS02 终值','相对 R 终值','相对 JLR96 终值'],[[names[k],show(k,'cagr'),show(k,'dd'),low0(k),*[show(k,col,fmt='+.2%')for col in ('D','R','JLR96')]]for k in [*refs,*spec]])
    write(H/'report.md','\n\n'.join(md)+'\n')
    write(CAT/'MSW.html',figure(sheet))
    writer.write_frozen(H/'state.json',dict(focus=names['63L'],comparison=names['63J'],aliases={names[k]:names[parent(k)]for k in ['63L','63J']},
        observations=[names['67L'],names['67J']],frozen=seals,orders=False,promotion=False,forward=0,
        conclusion='只精简实现。一致性通过，所有经济删项未完全保住年化、回撤和双成本Calmar。',next='保留三期回收、双币参照和多币上行倾斜，观察独立高压样本。'))
    writer.write_frozen(CAT/'MSW.binding.json',dict(seals=seals,html=digest(CAT/'MSW.html'),report=digest(H/'report.md'),state=digest(H/'state.json'),file=Path(__file__).name,
        code=digest(Path(__file__)),failures={p.parent.name:digest(p)for p in H.glob('*/failed_run.json')}))
    print(digest(CAT/'MSW.binding.json'))
if __name__=='__main__':report()
