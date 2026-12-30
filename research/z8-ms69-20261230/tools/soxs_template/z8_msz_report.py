"""MS69–80. Read-only evidence, reproducible charts and decision register."""
from .z8_msz_audit import *
from .z8_msz_post import W
from .z8_msz_inputcheck_r1 import F
from html import escape
def write(path,text):
    raw=text.encode()
    if path.exists():assert path.read_bytes()==raw
    else:atomic_write(path,raw)
def nm(k):
    return {'D':'MS02','A':'MS01','41':'MS02','R':'正式 R','JLR96':'JLR96'}.get(k,'MS'+k)
def figure(tags):
    page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>MS69–80 三仓候选精简</title><style>body{font:16px/1.75 system-ui,sans-serif;margin:auto;max-width:1160px;padding:24px 5% 66px;background:#f3f6f6;color:#122f42}h1{font-size:clamp(22px,4vw,36px)}h2{font-size:22px;margin-top:32px}.card{background:white;padding:15px 18px;border-radius:10px;overflow:auto;border:1px solid #d8e6e6}table{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}td,th{padding:8px 10px;white-space:nowrap;text-align:right;border-bottom:1px solid #e2ebeb}td:first-child,th:first-child{position:sticky;left:0;background:white;text-align:left;color:#006b65}select{font-size:15px;border-radius:6px;border:1px solid #acbfbd;padding:7px;color:#214b51;margin:3px}small{color:#557282}#s{font-weight:650;color:#006f68;margin:13px 2px}svg{min-width:640px;width:100%}</style><body>
    <small>MS69–80　／　历史模拟　／　2026-12-10 截点</small><h1>三仓精简后，收益和回撤守住了吗？</h1><div class="card">
    <select id="k" aria-label="策略">"""
    keys=['70','69L','69J',*refs,*pool[1:]]
    choices=''.join('<option value="'+k+'">'+nm(k)+'</option>'for k in keys)
    page+=choices+"""</select><select id="ref" aria-label="参照"><option value="63L">对 MS63L</option><option value="63J">对 MS63J</option><option value="D">对 MS02</option><option value="70">对 MS70</option><option value="80">对 MS80</option><option value="R">对 R</option><option value="JLR96">对 JLR96</option></select><select id="cost" aria-label="成本"><option value="main">主成本</option><option value="stress">压力成本</option></select><select id="win" aria-label="区间"><option value="full">主窗</option><option value="pre">入篮前</option><option value="post">入篮后</option></select>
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
    seals={p.name:valid(p)for p in [D,I,P,E,U,K,A,F,W]}
    CAT.mkdir(exist_ok=True,parents=True)
    md=['# MS69–80　三仓结构、状态机与交易信号精简复核'];sheet=[]
    def say(x):md.append(x);sheet.append('<p>'+escape(x)+'</p>')
    def head(x):md.append('## '+x);sheet.append('<h2>'+escape(x)+'</h2>')
    def tbl(cols,lines):
        cells=[list(map(str,row))for row in lines]
        md.append(h.prev.tablemd(cols,cells));sheet.append(h.prev.tablehtml(cols,cells))
    def dual(table,column,fmt='.2%',**kwargs):
        v=[next((r.get(column,'')for r in table if r['cost']==c and all(r.get(k)==target for k,target in kwargs.items())),'')for c in COST]
        return '／'.join(format(float(x),fmt)if x!='' else '不足'for x in v)
    observed=rec(A/'metrics.csv')
    def show(k,n,ph='full',fmt='.2%'):return dual(observed,n,fmt,key=k,phase=ph)
    def relative(k,ph='full',b='63L'):return show(k,b,ph,'+.3%')
    def lower(k,ph='full'):return format(low(k,ph),'.4f')
    parentRows=[*refs,'69L','69J']
    assert leader()=='70'
    assert [k for k in pool if qualified(k)]==['70']
    say('建议把 MS69L 用作 MS63L 的无损研究实现，MS69J 保留 MS63J 的独立对照。实际删改交易规则的 11 项试验中，只有 MS70 同时保住三段、两档成本的年化、日历最大回撤和共同收盘 Calmar。其增量依赖一个正贡献区间，不能认定为独立的收益优势。')
    say('2021-05-03 至 2026-12-10，1,409 个共同收益期。固定执行规模 75,000 U，指数按期复合，主／压力成本按 10／30 基点情景列示。主排序取两档共同收盘 Calmar 中较低值。表中最大回撤取含周末的日历净值，因此不能直接用表中两列相除复算 Calmar。没有自动晋升、正式版本变更或委托。')
    head('一　整套三仓精简到哪里')
    tbl(['模块','原实现','新实现','经济含义'],[
      ['BTC 周期','牛市标记、牛市防守、熊市深坑延续分开','合为一个互斥阶段，保留等待与轮换许可','保留牛熊反转阈值及低价防守优先级'],
      ['加密成员','趋势与暂停字段并存','正常趋势和暂停互斥，每币最多 3 个请求字段','每币独立状态，不指定接替者'],
      ['加密共享','轮换、额外预算、空仓反弹等待分别保存','按当前行情模式共用一个值，切换模式清零','三币决策核从 25 到 20 个跨日字段'],
      ['V7 方向','昨日状态和防守天数','一个离散状态，区分首次防守与持续防守','保留顶部锁定、深跌进攻和恢复顺序'],
      ['V7 附加减速','通用试验开关','固定原减速公式及一项连续恢复量','短期波动门槛未触发时也保留原记忆'],
      ['第三仓','通用多标的分配','月初只用两个收盘端点选出一名赢家，再按实际缺口少加','未平旧仓照计，候选无正收益时留现'],
      ['双核心增强','通用保持和迁移试验分支','有效步进只读上次批准倍率与上次名义，各两项','63 与 252 两票及原名义、压力约束保留'],
      ['参照账本','混合段 1,300 期全跑','只计算前 982 期，后三币段不再读取','减少 318 期参照回放，主账本长度不变']])
    say('字段计数不含类型标签、原始行情、滚动输入、审计日志和真实账户义务。V7 把两个字段编码为一个，仍能区分原交易状态。第三仓的月度排名本来就只依赖 105 期首尾价格，改动简化了申请和存储，未增加择时信息。上述指标不能相加为整套策略的信号减少百分比。')
    say('精简后的 BTC 输入单独核验 3,053 个历史状态与 19,404 个合成状态。加密核检查 1,958 个日决策、六种成分排列、空篮、单币、迟到和缺历史成员、前缀以及真实入篮前隔离。只计算有用的 10 期上行波动输入，去掉未消费的 5／20 期上行波动和三项偏度。三币默认保留上行倾斜。')
    parity=[v for c in COST for v in rec(P/f'{c}.csv')]
    assert len(parity)==28 and sum(int(v['arrays'])for v in parity)==598
    tbl(['等价路径','成本与情景','决策期记录','原有数组','最大差异'],[[nm(k)+' 对 '+nm(k.replace('69','63')),len(q),sum(int(t['n'])for t in q),sum(int(t['arrays'])for t in q),'0']for k in ['69L','69J']for q in [[v for v in parity if v['key']==k]]])
    say('先核验日级输入，再逐值核验常规、延迟、换仓阻塞、加密减仓半量、第三仓半量、去布油和 94 期原生合约重开。四个全窗组合另行逐数组比对。只对原已存字段声明相等，等价路线不重复计入选模。')
    head('二　固定母版与主要候选')
    top=['63L','63J','69L','70','73','76','79','80','R','JLR96']
    tbl(['策略','净年化','日历最大回撤','主／压 Calmar','较低值','≥20% 次数','≥20% 天数','平均名义','年换手'],[
      [nm(k),show(k,'cagr'),show(k,'dd',fmt='.3%'),show(k,'calmar',fmt='.4f'),lower(k),show(k,'n20',fmt='.0f'),show(k,'d20',fmt='.0f'),show(k,'gross'),show(k,'turn',fmt='.2f')]for k in top])
    for ph,title in [('pre','无 HYPE · 1,091 期'),('post','有 HYPE · 318 期')]:
        tbl([title,'净年化','日历最大回撤','较低 Calmar','对 MS63L 终值','对 MS63J 终值'],[
           [nm(k),show(k,'cagr',ph),show(k,'dd',ph,'.3%'),lower(k,ph),relative(k,ph),relative(k,ph,'63J')]for k in top])
    say('在 2025-09-05 共同收盘重新归一和重设高水位，交易状态和库存连续。两段也包含不同市场环境，不能把差异单独归给 HYPE。MS63J 的全窗评分仍高于 MS70。按要求以 MS63L 作验收基线，MS63J 独立列示。')
    head('三　改变交易规则的 11 个删项')
    ex=rec(A/'execution.csv')+[v for v in fromboth(W,'execution')if v['ref']=='63L']
    def rel0(k,s):return dual(ex,'relative','+.3%',key=k,case=s)
    tbl(['版本','改变的规则','全窗终值差','入篮前','入篮后','较低 Calmar','延迟一期','三段保全'],[
       [nm(k),roles[k],relative(k),relative(k,'pre'),relative(k,'post'),lower(k),rel0(k,'single'),'是'if qualified(k)else'否']for k in pool])
    say('MS70 将底部额外恢复改为仅当期一档。先按原有合格申请算基础额度，上限为两份平均申请。只对最强两项合计超过基础的部分，允许使用一半，且不超过 1.5／16 的加密子仓目标。原先可携带上期未用额，现在不再累计。BTC 轮换、三倍跌压防守、清仓和风险上限保留。')
    say('MS70 与母版在无 HYPE 段一致。两个合格币的两份均值和最强两项合计相等，因此没有额外恢复空间。三币阶段只有 25 个共同决策日的加密上游申请改变。MS76 的全窗分数略高，但有 HYPE 段主、压回撤分别加深约 0.040 和 0.036 个百分点。')
    say('MS79、MS80 只用 252 期投票决定增强归属，未更改原基础调拨和预热。MS80 在这批经济删项中全窗较低 Calmar 最高，但压力成本最大回撤由 23.962% 加深到 23.977%，按未取整数值判定未保全。看过结果后追加核查，不能追认为预设首选。')
    head('四　等敞口和执行压力')
    equal=fromboth(K,'equal')+fromboth(W,'equal')
    legs=rec(A/'sleeves.csv')
    tbl(['全窗配对','平均名义差','终值差','左侧 Calmar','右侧 Calmar','左侧回撤','右侧回撤'],[
        [nm(k)+' 对 '+nm(b),*[dual(equal,key=k,ref=b,phase='full',column=q,fmt=fmt)for q,fmt in [('gap','.4%'),('relative','+.3%'),('cm','.4f'),('otherCM','.4f'),('dd','.3%'),('otherDD','.3%')]]]for k in ['70','80']for b in ['63L','63J']])
    say('以平均绝对名义为准，高侧缩小基础请求后重跑，最多四次，匹配容差为 0.1 个百分点。MS70 对 MS63L 的原始名义差已低于 0.008 个百分点，无需调仓即可满足。逐仓比例匹配仅作归因，其终值差为 '+dual(legs,'relative','+.3%',key='70',phase='full')+'，其中主成本 Calmar 略低于逐仓配平对照。不能把总敞口相近理解为风险完全一致。')
    tbl(['相对 MS63L 终值','延迟','阻塞','加密减半','第三仓半量','不选布油','原生 94 期'],[
      [nm(k),*[rel0(k,u)for u in ('single','stuck','half','half3','exOil','native')]]for k in ['63J','70','80','R','JLR96']])
    risk=rec(A/'risk.csv')+[v for v in fromboth(W,'risk')if v['ref']=='63L']
    def danger(k,s,n,fmt='.2%',field='peak',mult='1.3'):
        return dual(risk,field,fmt,key=k,case=s,stage=n,power=mult)
    tbl(['极端冲击','阻塞收盘峰值','阻塞申报峰值','加密半量决策峰值','第三仓半量结算权益峰值','1.5 倍阻塞收盘超限期'],[
       [nm(k),danger(k,'stuck','fixed'),danger(k,'stuck','submission'),danger(k,'half','decision'),danger(k,'half3','equity'),danger(k,'stuck','fixed','.0f','hits','1.5')]for k in ['63L','63J','70','80','R','JLR96']])
    say('压力按双核心同步不利冲击、冲击后分档维持保证金与第三仓未平义务计量。主检用 1.3 倍原冲击，另测 1.1 与 1.5 倍。100% 代表模型中的风险余量耗尽。MS70 仍保留原有的加密半量决策缺口，以及第三仓半量的压力成本结算权益缺口。相同危机在不同情景中的超限不重复当作独立证据。')
    head('五　抗过拟合和反证')
    windows=rec(A/'windows.csv');con=rec(A/'concentration.csv')
    def rate(k,n,tag):
        return '／'.join(v['wins']+'/'+v['count']for v in windows if v['key']==k and v['phase']=='full'and v['width']==str(n)and v['tail']==str(tag))
    tbl(['相对 MS63L','126 首端','126 尾端','252 首端','252 尾端','最大正段','前三正段'],[
       [nm(k),*[rate(k,w,t)for w in (126,252)for t in (0,1)],*[dual(con,n,'.1%',key=k,group='block')for n in ['top1','top3']]]for k in pool])
    wd=fromboth(K,'restore')+fromboth(W,'restore')
    def omit(k,n):
        return '／'.join(next((format(float(v['relative']),'+.3%') for v in wd if v['cost']==c and v['phase']=='full' and v['key']==k and v['case']==(c+n if n!='crisis'else n)),'不足') for c in COST)
    tbl(['切回母版后','撤最大段','撤前三段','撤 2024 年 11 月'],[[nm(k),*[omit(k,n)for n in ['1','3','crisis']]]for k in ['70','80']])
    say('按原 13 个阶段加前 109 期分别统计对数超额。MS70 唯一正贡献段为 2026-07-09 至 12-10，另有一段为负，撤前三段证据不足。两档首对齐 126 期均只胜 1/11，252 期均为 0/5。入篮前路径相同，打平不会计为获胜；入篮后本身只有两个 126 期和一个 252 期窗口。')
    say('撤段和选择器在同一账本上逐期切换已独立维护的日级申请和减速序列。实际库存、在途、第三仓旧仓、仓龄与调拨费用连续。由两期切回三期时未保存的更老需求设零，不补造历史。额外 85% 和 95% 压力邻档各自与同档母版核验，未用于调参。')
    walkdata=fromboth(K,'walk')
    tbl(['连续选择器','相对 MS63L 终值','选择器 Calmar','同期母版 Calmar'],[[lab,*[dual(walkdata,n,fmt,key='combined',ref='63L',method=tag)for n,fmt in [('relative','+.3%'),('calmar','.3f'),('otherCM','.3f')]]]for tag,lab in [('expand','扩展训练'),('roll','滚动训练')]])
    say('首 504 期后每 126 期按主压较低 Calmar 在母版与 11 项删改间选择。训练与下一执行段隔离最近一期。这是历史时序检验，独立前瞻仍为 0。')
    pb=rec(A/'pbo.csv')
    def prob(tag,phase,n=8):
        t=next(v for v in pb if v['scope']==tag and v['phase']==phase and v['blocks']==str(n))
        return t['unique']+' 条 · '+format(float(t['pbo']),'.2%')
    tbl(['去重路径与 PBO','全窗六块','全窗八块','无 HYPE 八块','有 HYPE 八块'],[
       [lab,prob(tag,'full',6),*[prob(tag,n)for n in ('full','pre','post')]]for tag,lab in [('local','两版参照与本轮删项'),('history','合并同窗历史'),('all','再含压力敏感性')]])
    say('验收要求累计 PBO ≤20%、DSR ≥95%、两种对齐的 126 和 252 期胜率分别至少 60%、至少五个正贡献独立事件、最大与前三正贡献不超过 30% 和 60%，并通过延迟、同敞口、撤最大段、邻域、滚动和独立前瞻。DSR 评价整套策略夏普率，不能单独说明新增机制有效。')
    table=rec(A/'review.csv')
    tbl(['冻结筛选','三段保全','双档 Calmar','总名义配平','延迟','邻域','撤最大','贡献分散','连续选择'],[[nm(v['key']),*[v[n]for n in ['threeWindows','strict','matched','delay','neighbor','withoutBest','concentration','walk']]]for v in table])
    say('不足表示证据不足或未纳入该项主检，审核表按原计划生成。MS80 的事后反证独立保存在 07-vote，不回写原入选记录。两版等价实现继承各自母版过去的失败，不是新验收通过。')
    head('六　结构与五行复核')
    cycles=rec(A/'cycle.csv');fx=rec(A/'five.csv')
    tbl(['有 HYPE 对母版','木 · 修复','火 · 扩张','土 · 水下均方根差','金 · 尾损差','水 · 及时减仓差'],[
       [nm(k),*[dual(cycles,n,'+.4%',key=k,phase='post',band='21')for n in ('wood','fire')],*[dual(fx,n,'+.4%',key=k,phase='post')for n in ('earthDiff','metalDiff','waterDiff')]]for k in ['70','71','72','73','75','79','80']])
    say('木火以已完成的 21／63 期外部状态归属下一期对数超额，另存 5／21 和 42／126。土金为损失差，负值较好。水按共同减仓任务中较小的名义量配平。仅作解释，不引入选模。')
    say('完整主窗最初 109 期使用历史代理。2021-10-06 按原库存差成本接管，执行敏感性单列后续 1,300 期。V7 内部使用冻结的实际模拟轨迹，按工具重算外层份额、费用与逐日损益，未对改量后的内层订单重新撮合。原生 94 期独立开账。')
    say('保留两次接线中断，第一次为第三仓单赢家返回字段数量不匹配。第二次在前段把可用上限误作已批准目标，逐值检查发现偏差。修正后恢复母版审批顺序，全部从头复核。未调整风险参数。')
    tbl(['冻结版本','用途','年化','最大回撤','较低 Calmar'],[[names[k],roles.get(k,'固定对照'),show(k,'cagr'),show(k,'dd',fmt='.3%'),lower(k)]for k in [*refs,*models]])
    write(H/'report.md','\n\n'.join(md)+'\n')
    write(CAT/'MSZ.html',figure(sheet))
    writer.write_frozen(H/'state.json',dict(parent=names['63L'],control=names['63J'],exact={names['69L']:names['63L'],names['69J']:names['63J']},lead=names[leader()],
       selection='建议复用MS69L。MS70仅为删项观察，MS80因回撤加深已淘汰。',problem='改动仅在后段生效，正贡献高度集中。未补齐独立验证。',next='等独立三币防守恢复和减仓受阻事件；不再以同批历史挑选恢复步长。',seals=seals,orders=False,promotion=False,forward=0))
    writer.write_frozen(CAT/'MSZ.binding.json',dict(seals=seals,failures={p.parent.name:digest(p)for p in H.glob('*/failed_run.json')},report=digest(H/'report.md'),state=digest(H/'state.json'),html=digest(CAT/'MSZ.html'),file=Path(__file__).name,code=digest(Path(__file__))))
    print(digest(CAT/'MSZ.binding.json'))
if __name__=='__main__':report()
