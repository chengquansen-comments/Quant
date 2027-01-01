"""Five-function decision memo and offline dashboard."""
from .z8_mun_audit import *
from .z8_mun_view import make
from .z8_mun_transition import at
from html import escape
def emit(path,s):
    if path.is_file():assert path.read_bytes()==s.encode('utf8')
    else:atomic_write(path,s.encode('utf8'))
def run():
    roots=[coverageC,planC,parityC,rawC,matchC,analysisC,checkC,at]
    assert all(sealed(t)for t in roots)
    tab=table(analysisC,'frontier');fixed0=table(analysisC,'constant');persistence=table(checkC,'persistence')
    sta=table(analysisC,'stability');sens=table(analysisC,'hindsight')
    cap=table(coverageC,'support');overlap=table(analysisC,'overlap')
    fit=table(matchC,'summary')
    display=['水','木','火','土','金'];name={k:title[k]+' · '+labels[k] for k in elements}
    docs=['# 五行优化空间估计与研究优先级'];html=[]
    def note(s):docs.append(s);html.append('<p>'+escape(s)+'</p>')
    def head(s):docs.append('## '+s);html.append('<h2>'+escape(s)+'</h2>')
    def grid(fields,data):
        rows=[[str(z)for z in row]for row in data]
        assert all(len(row)==len(fields)for row in rows),fields
        docs.append('\n'.join('| '+' | '.join(row)+' |'for row in [fields,['---']*len(fields),*rows]))
        def line(r,t):return '<tr>'+''.join('<'+t+'>'+escape(s)+'</'+t+'>'for s in r)+'</tr>'
        html.append('<section><table>'+line(fields,'th')+''.join(line(r,'td')for r in rows)+'</table></section>')
    def pair(data,field,fmt='.2f',mult=100,**flt):
        def render(c):
            v=one(data,cost=c,**flt)[field]
            if not v:return '—'
            u=float(v)*mult
            if abs(u)<1.e-7:u=0.
            return format(u,fmt)
        return '／'.join(map(render,costs))
    def unit(k,row):
        tag={'261W':('退出率','exitRoom',2),'262M':('修复贡献','repairLog',2),'263F':('扩张贡献','expansionLog',2),'264E':('回撤均方根','rmsRoom',3),'265K':('最差5%均损','tailRoom',3)}
        l,v,n=tag[k]
        u=max(0.,float(row[v]))*100
        return l+' '+format(u,'.'+str(n)+'f')+(' 对数点'if k in ['262M','263F']else' 点')
    summary='首选研究木生火的衔接，重点是修复后的第二步是否该继续增持。正式 MS185EM 的原倍率主窗，允许每 63 期事后选一次且最大回撤不增加时，木的年化改善上限为 5.40／4.51 点，等风险为 4.57／4.50 点。研究版 MS254C 则以火为首。排序随底座变化。'
    direction='下一轮先检验第一步小额尝试后，市场能否持续修复，再决定是否释放第二步额度。同步检验失败时暂停追加、原有仓位不动及延后再入的代价。保留火为独立对照，土和金作生存约束，水只检验有退出阻塞时的边际价值。现有五个动作均未证明有能力稳定取得双档年化增加 20 点或回撤减 5 点的实质改善。'
    note(summary)
    note(direction)
    note('这是研究预算的上限估计。有限档位和既有成交模型以外的潜力仍未知。正式 MS185EM 为主，研究版 MS254C 独立复核。每个方向单独干预，基准、信号时钟、可用数据和成本保持一致。主成本在前，压力成本在后。原倍率 1.075，固定 75,000 U 执行，净指数按期复合。没有修改正式策略、仓位或委托。')
    head('一　如果事后知道哪一季该动，能改善多少')
    note('每个方向都独立跑关闭、轻档、边界档三本连续账。以下假设每 63 个共同收益期可以事后挑选一段最合适的净回报，共 20 个完整区间和最后 40 期。跨段保留新的组合净值和高水位，但允许直接使用另一账本的库存与资金状态，不另扣换挡成本。它是对这三条观察路径的乐观估计，无法直接交易。')
    note('年化、日历回撤改善单位均为百分点。第一列取全程仅用同一档位的最好年化，包含关闭。中间两列分别是分段事后挑选的年化上限、再限制日历最大回撤不增加的年化上限。最后一列要求终值不低于相应基准，再最大化回撤降幅。各列分别求解，不能相加或同时承诺。')
    for mode in modes:
        for b in anchors:
            sel=pick(tab,ref=b,phase='actual',mode=mode)
            level=pick(sel,element=elements[0])
            grid(['MS'+b+(' 原倍率'if mode=='raw'else' 等风险'),'固定档年化改善','分段年化改善','不加深回撤的年化改善','不降年化的回撤改善'],[[name[k],*[pair(sel,f,'.3f',element=k)for f in ('staticBestAnn','bestAnn','protectedAnn','floorDD')]]for k in elements])
            note('对应基准年化 '+pair(level,'baseline')+'%，日历最大回撤 '+pair(level,'baseDD','.3f')+'%。')
    head('二　五个职责不能用同一把尺子')
    note('职责上限均单独优化，不要求同时增收。木、火按对应阶段同日超额对数收益全期合计乘 100 报告，非年化。水看卖出兑现率提升，土看日历回撤均方根下降，金看各自最差 5% 共同收益期平均损失下降。后三项用百分点。木火的单期贡献使用上一收盘的市场状态，无法外推为未取得资格的整段行情利润。')
    metric=['exitRoom','repairLog','expansionLog','rmsRoom','tailRoom']
    role=['减仓兑现率提高','修复期超额对数点','扩张期超额对数点','回撤均方根下降','尾部平均损失下降']
    grid(['职责','目标','MS185EM 原倍率','MS254C 原倍率','MS185EM 等风险','MS254C 等风险'],[[title[k],role[i],*[pair(tab,metric[i],'.4f',ref=b,mode=mode,element=k,phase='actual')for mode in modes for b in anchors]]for i,k in enumerate(elements)])
    note('正式版把全部加密减仓报价推到被动边界，兑现率从 92.23%／92.03% 提高到 99.59%／99.63%，净年化却少 12.22／12.04 点。土在研究版保收益前提下最多减少 0.15／0.23 点日历回撤。金的研究版边界档将常规综合压力峰值从 112.11%／111.86% 降到 108.88%／108.79%，双档仍各有两个预警日期。')
    note('木与火沿用 WX02 双核等权市场指数。价格高于 21 期均线且快线不高于 63 期慢线为修复，快线更高则为扩张。木、火仅在既有非零方向中增加双核可选额度，以相同的动作隔离周期效应。加密倍率上限 1.25，半导体上限 1.25 加 0.20 乘当日余量，新增先过 85% 压力检查。保留原硬审批与 BTC 独立轮换，不给单币特权。')
    note('土在基准共同收盘回撤达到 5% 后收回增强。金在当时基准目标及第三仓义务的模型压力达到 85% 时收回增强。二者不减基础倍率 1 以下。木火土金轻档首期最多调整账户名义 1.25 点，连续期 2.5 点。边界档分别为 2.5 点和 5 点。相对当日原申请调整，不逐日累加。水则把各阶段加密减仓报价向阶段开盘价上方一跳靠近整跳距离的 25% 或 100%。只作原被动卖价范围内的模拟。')
    grid(['基准','水有余量期','木修复期','火扩张期','土回撤期','金预警期','土实际调整期','金实际调整期','土金共同期'],[['MS'+b,*[pair(cap,'n','.0f',1,key=b,tag=q,side=1)for q in ['residual','wood','fire','dd0.05','stress0.85']],*[pair(overlap,f,'.0f',1,ref=b,mode='raw')for f in ['earth','metal','both']]]for b in anchors])
    head('三　当时能做的动作，完整执行后还剩多少')
    note('以下按各自基准的完整账本正向回放，全年使用同一规则。正的年化差和 Calmar 差较好，正的回撤差较差。卖出成交率分母按本次实际模拟减仓请求，包含清仓，后续库存反馈可改变请求量。数值不代表真实队列成交。')
    for b in anchors:
        for mode in modes:
            sel=pick(fixed0,ref=b,phase='actual',mode=mode)
            grid(['MS'+b+(' 原倍率'if mode=='raw'else' 等风险'),'动作期数','年化差','回撤差','共同 Calmar 差','减仓成交率差','20% 水下天数差','压力峰值'],[[title[k]+('轻档'if dose=='1'else'边界'),*[pair(sel,f,fmt,m,key=k+dose)for f,fmt,m in [('actions','.0f',1),('d_cagr','+.2f',100),('d_dd','+.3f',100),('d_calmar','+.3f',1),('d_exit','+.2f',100),('d_d20','+.0f',1),('pressure','.1%',1)]]]for k in elements for dose in ('1','2')])
    head('四　换一段行情，空间还在吗')
    note('入篮前 982 期和入篮后 318 期均用同一条完整账本，独立归一评价。分段的上限重新起算 63 期区间。轻档实测是终值差，其他列为不加深回撤的年化改善上限，均以百分点或百分数展示。')
    for b in anchors:
        grid(['原倍率 MS'+b,'无 HYPE 上限','有 HYPE 上限','无 HYPE 轻档终值差','有 HYPE 轻档终值差','等风险无 HYPE 轻档终值差','等风险有 HYPE 轻档终值差'],[[title[k],*[pair(tab,'protectedAnn','.2f',ref=b,element=k,mode='raw',phase=ph)for ph in ('dual','post')],*[pair(fixed0,'relative','+.2%',1,ref=b,key=k+'1',mode=mode,phase=ph)for mode in modes for ph in ('dual','post')]]for k in elements])
    head('五　为什么首选木生火的衔接')
    note('正式版的木边界档将主窗年化提高 3.33／2.15 点，同时使日历最大回撤加深 0.70／0.71 点，较低共同收盘 Calmar 从 16.470 降到 16.078。等风险后净年化变化为 −0.02／−0.23 点。入篮后四格合格仍不足以让固定加仓过关。')
    note('下表只看修复期内部，按随后是否直接进入扩张事后分组。各组在修复期合计仅 103 和 97 期。达到三期的子样本有 7 和 10 段。第一期、前三期按每段平均，整段和静态剔除前三按合计，均为相对正式版的净对数点。')
    transition=table(at,'summary')
    grid(['MS185EM 木边界档','随后状态','段数','无 HYPE 段数','平均首期','可看前三期段数','平均前三期','累计贡献','去前三段'],[[label,meaning,one(transition,cost='main',**q)['n'],one(transition,cost='main',**q)['pre'],pair(transition,'meanFirst','+.3f',**q),one(transition,cost='main',**q)['threeN'],*[pair(transition,f,'+.3f',**q)for f in ('meanThree','netLog','noThree')]]for md,label in [('raw','原倍率'),('risk','等风险')]for typ,meaning in [('expand','转为扩张'),('other','未直接扩张'),('all','全部修复')]for q in [dict(mode=md,key='262M2',ref=B,result=typ,band=21)]])
    note('9 段接上扩张的修复期贡献为正，另 19 段合计拖累。扣除最有利的三段修复后，木边界档的修复期增量转负。所以下一步应以失败成本和重复性为核心。上述分类、后续持续期和最有利段都是事后信息，不得作为当天信号。')
    head('六　先知选择与实际可辨认性的差距')
    note('用相同的 63 期块，每块先取同一动作在两种成本下较低的对数增益，再从三档选择，包含关闭。表中事后共同空间是这些较低值的累计终值差，不是年化。撤前三为静态剔除获益最大的三块。滞后一块仅把上块较优的动作标签用于本块已有账本，不重建交接库存；只用于检验持续性。')
    for mode in modes:
        q=pick(persistence,phase='actual',mode=mode)
        grid(['原倍率' if mode=='raw'else'等风险','职责','有空间块数','事后共同空间','撤三后','上块动作命中','沿用上块的最低终值差'],[['两基准'if v['ref']=='both'else'MS'+v['ref'],title[v['element']],v['agree']+'/'+v['n'],format(float(v['oracle']),'.2%'),format(float(v['oracleNo3']),'.2%'),v['wins']+'/'+v['attempts'],format(float(v['pastFloor']),'+.2%')]for b in [*anchors,'both']for v in pick(q,ref=b)])
    note('胜负按块内两档均优于相应母版。两基准一行取两个版本和两种成本共四个净增益中最低者。上块关闭就不计尝试。以下分段长度敏感性仅取全期终值最优，不附加最大回撤约束。逐期先知尤其容易高估。')
    for b in anchors:
        grid(['MS'+b+' 原倍率','原13段','126 期','63 期','21 期','逐期先知'],[[title[k],*[pair(sens,'annRoom','.2f',ref=b,phase='actual',mode='raw',element=k,width=n)for n in [0,126,63,21,1]]]for k in elements])
    head('七　边界与复核')
    note('固定 2021-05-03 到 2026-12-10 共 1,409 个共同收益期。前 109 期代理单列；主窗 2021-10-06 归一，次期计收益。2025-09-05 为 HYPE 入篮时点。开发段 813 期将加密倍率调到正式版同成本波动，固定半导体倍率 1.075。匹配容差 0.5%，有效 '+str(sum(int(v['match'])for v in fit))+'/'+str(len(fit))+'。还保留后 487 期、原生合约重叠 94 期、短慢周期、正式有币门槛和固定路径事件撤回。')
    note('纽约共同收盘与 UTC 20 点沿用原时钟。每本常规账按 2,723,100 个加密分钟核验价格、成交和压力，半导体与第三仓按日计损益、盘中计义务。仅使用常规执行环境，不含真实队列。每一项只覆盖已定义动作，例如水未穷尽第三仓调拨，木火不允许新增策略方向，土金未改基础持仓。')
    note('回撤约束使用日历路径。区间交接保留高水位与净值之比及累计对数收益，动态规划剔除支配状态，二分求保收益的最小回撤。回撤均方根独立跟踪累计平方，尾部风险使用最差 5% 均值的阈值表达式，兑现率按总成交名义除以总申请名义求解。648 条小样本穷举交叉核对。')
    note('首轮报价回调在跨方向复用缓存时中断，01-probes 保留故障记录。修订后重新核对四个关闭路径与原订单、净值和压力，确认非水动作不改报价。仅使用 01b-probes 后的完整成绩。所有数据均为已见历史，未执行晋升考核。本研究不具有独立前瞻预测意义。')
    grid(['母体','方向','轻档版本','边界版本'],[['MS'+b,title[k],ids[b+'-'+k+'1'],ids[b+'-'+k+'2']]for b in anchors for k in elements])
    cards=[]
    for q in tab:
        fields={u:q[u]for u in ['ref','cost','mode','phase']}
        k=q['element'];ys=pick(fixed0,**fields)
        cards.append(dict(**fields,label=title[k],title=labels[k],base=float(q['baseline']),dd=float(q['baseDD']),bound=max(0.,float(q['protectedAnn'])),drop=max(0.,float(q['floorDD'])),light=float(one(ys,key=k+'1')['d_cagr']),heavy=float(one(ys,key=k+'2')['d_cagr']),native=unit(k,q)))
    emit(home/'report.md','\n\n'.join(docs).replace('；','。')+'\n')
    emit(cat/'MS265.html',make(html,cards).replace('；','。'))
    seals={p.name:verify(p)for p in roots}
    z.write_frozen(home/'state.json',dict(version='Z8.MS261-265-headroom@0.1.0',official=ids[B],study=ids[G],versions=ids,goal='估计五行各自可变部分的边界并确定下一步研究方向',scope='已见历史、有限动作与分段事后对照',conclusion=summary,next=direction,failed=['01-probes'],promoted=False,orders=False,seals=seals))
    z.write_frozen(cat/'MS265.binding.json',dict(report=digest(home/'report.md'),html=digest(cat/'MS265.html'),state=digest(home/'state.json'),file=Path(__file__).name,code=digest(Path(__file__)),display=digest(Path(__file__).with_name('z8_mun_view.py')),seals=seals))
    print('report sealed')
if __name__=='__main__':run()
