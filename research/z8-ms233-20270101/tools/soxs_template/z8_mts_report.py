"""Research-only historical comparisons, no registration."""
import sys
sys.setrecursionlimit(4500)
from .z8_mts_audit import *
from .z8_mts_attrib import extra
from .z8_mts_light import light
from .z8_mts_display import dashboard
from tools.data_center.storage import atomic_write
from html import escape
def lock(path,s):
    b=s.encode('utf-8')
    if path.exists():assert path.read_bytes()==b
    else:atomic_write(path,b)
def report():
    stages0=[*parentsN,auditN,extra,light]
    assert all(check(d)for d in stages0)
    chosen=subject();cs=[*controls,*models]
    versions=refs4|idsN|{j+'-risk':diag(j+'-risk')for j in anchors+[P]}
    for block in ['parentIds','sameIds']:versions.update({block+j:q for j,q in read(checksN/'protocol.json')['parameters']['detail'][block].items()})
    result=read(auditN/'results.json')['results']
    front=table(rounds[-1],'frontier')
    ev=lambda n:table(evidence,n)
    get=lambda n:table(auditN,n)
    official=lambda li:[v for v in li if v['ref']!=P]
    meta=official(ev('metrics'))
    compare=table(extra,'pairs')
    md=['# MS184–187 · 三仓条件增强复核'];web=[]
    def say(s):md.append(s);web.append('<p>'+escape(s)+'</p>')
    def head(s):md.append('## '+s);web.append('<h2>'+escape(s)+'</h2>')
    def tbl(names,rows):
        assert rows and all(len(v)==len(names)for v in rows),names
        data=[names]+[list(map(str,v))for v in rows]
        md.append('\n'.join('| '+' | '.join(r)+' |'for r in [names,['---']*len(names),*data[1:]]))
        def line(r,t):
            attr=' class="chosen"' if str(r[0])=='MS'+chosen else ''
            return '<tr'+attr+'>'+''.join('<'+t+'>'+escape(a)+'</'+t+'>'for a in r)+'</tr>'
        web.append('<section><table>'+line(names,'th')+''.join(line(v,'td')for v in data[1:])+'</table></section>')
    def dual(rr,col,fmt='.2%',**args):
        def single(c):
            v=only(rr,cost=c,**args)[col]
            return format(float(v),fmt) if v else '不足'
        return '／'.join(single(c)for c in costs)
    def vals(rr,items,**kw):return [dual(rr,n,f,**kw)for n,f in items]
    def low(rr,**kw):
        a=pick(rr,**kw);assert len(a)==2,(kw,len(a))
        return format(min(float(t['calmar'])for t in a),'.4f')
    mat={};mark={}
    def row(j,u='risk',ph='full'):
        rr=pick(meta,key=j,series='raw' if j==B else u,phase=ph)
        return ['MS'+j,*vals(rr,[('cagr','.2%'),('dd','.3%'),('calmar','.4f')]),low(rr),*vals(rr,[('sortino','.3f'),('relative','+.2%')])]
    for j in cs:
        mat[j]={};mark[j]={}
        for u in ('raw','risk'):
            mat[j][u]={}
            mark[j][u]=bool(j in trials and int(only(front,key=j)[u+'AllHits']))
            for ph in ('full','pre','post','late','design'):
                rr=pick(meta,key=j,series='raw' if j==B else u,phase=ph)
                mat[j][u][ph]={q:[num(only(rr,cost=c),q)for c in costs]for q in ['cagr','dd','calmar','sortino']}
    for j in ctrl:
        for u in ('raw','risk'):
            mark[j][u]=any(int(v['hits'])>0 for v in pick(both(pressureN,'scenes'),key=j,series=u,case='normal',phase='full'))
    vote=read(rounds[-1]/'results.json')['results']
    focus=pick(meta,key=chosen,series='risk',phase='full')
    pairs=pick(compare,key=chosen,ref=anchors[0],series='risk')
    say('按开发期规则锁定 MS'+chosen+'。等风险较低 Calmar 为 '+low(focus)+'，相对正式 MS157T 的终值变化为 '+dual(focus,'relative','+.2%')+'。对 MS177C 的终值变化为 '+dual(pairs,'relative','+.2%',phase='full')+'，其中有 HYPE 段为 '+dual(pairs,'relative','+.2%',phase='post')+'。综合验收'+result['verdict']+'。正式策略、检阅和实际账户均保持不变。')
    say('2021-05-03 至 2026-12-10 共 1,409 个共同收益期。前 109 期共享原代理，2021-10-06 起 1,300 期按 75,000 U 固定执行规模模拟。指数按净收益复合，不能按复利资产规模外推成交容量。成本依次为主／压，10／30 基点并保留原调拨、资金费、借贷和冲击。纽约共同收盘和 UTC 20 点切日均已完成后决策，分钟数据只作执行和压力核算。')
    say('开发前 922 期至 2024-12-31，以各成本共同日净收益样本标准差对正式版配平，只向下调高波动侧，最多四次，相对误差上限 0.5%。后 487 期固定倍率，保留原倍率并行。Calmar 使用共同收盘，日历回撤包含周末。主压分别验收，排名取双档较小值。历史均已见，独立前瞻按用户要求移出门槛。')
    head('一　四轮怎样改')
    say('核心方向、三仓选标、日线时钟、持仓资格、仓龄、原有审批、第三仓归还和执行保持 MS177C。仅在 63 与 252 共同期倒波动投票同向、母版允许完整 25% 增强时改申请。两票分歧仍共用原 15%。提升每期最多 5 个百分点，普通回收每期 10 点。旧仓和在途占用优先。增强百分比作用于核心申请，和账户总名义分开记录。')
    say('土衡量承载力。先对原申请记账，同向目标与已持有、未平结转和半导体净义务取严，反向先开后平并计，方向不明的在途另计一次，第三仓按实际义务。以 1.3 倍冲击的估算压力 P 计算空余额度比例 h=max(0,1−P/0.85)。MS184E 额外申请最多 20 点乘 h，超过 25% 的存量授权也受此限制。MS184B 同时调整原 15% 至 25% 的部分。实际执行的分钟先买冲击仍会高于审批时的静态估计。')
    say('木与火用原上游两条调拨前参考净值区分相对低波动和上涨。各核心近 21、63、252 期对数收益和除以同期对数收益平方和开根，记为短、中、长势。首期沿原预热时点。火的系数取中长较弱者的正部除以一加自身。金的系数为 1 加短势减中势正部，截断到 0 至 1。水体现为未成交库存的持续占用和已确认的资金回收。')
    rules=['25% 加 20 点乘 h','15% 加 30 点乘 h','15% 加 10 点乘金','15% 加（10 点加 20 点乘 h）乘金','25% 加 20 点乘火','25% 加 20 点乘 h 和火','15% 加（10 点加 20 点乘 h 和火）乘金','从 EF 去掉长势，只保留中势正部饱和比','从 EF 去掉独立趋势输入，改用原两票离中线的较小距离乘二','从 A 去掉短势，金改成 1 加中长较弱值再截断']
    tbl(['方案','申请与精简','开发低 Calmar 原／配平','实际最大增强','常规原／配平压力峰值','原／配平超限成本日'],[['MS'+j,dsc,format(num(q,'raw'),'.4f')+'／'+format(num(q,'risk'),'.4f'),format(num(q,'rawGrant'),'.2%'),format(num(q,'rawPeak'),'.3%')+'／'+format(num(q,'riskPeak'),'.3%'),q['rawAllHits']+'／'+q['riskAllHits']]for j,dsc in zip(models,rules)for q in [only(front,key=j)]])
    say('各轮组内训练代表为 '+ '、'.join('MS'+read(p/'results.json')['results']['roundBest']for p in rounds)+'。先最小化原、配平训练期 1.3 倍缺口，再按匹配、两档较低配平 Calmar、原倍率 Calmar、配平索提诺排序。精简须同时保留两种倍率与两成本各自 99.5% 的训练 Calmar，年化至多损失 0.5 点，回撤至多增加 0.1 点。对照、机制和参数在试算前确定，后段不重新选型。')
    ss=table(light,'equal')
    say('MS187L 的额外趋势输入归零后，四条常规路径的 '+ss[0]['fields']+' 个账本字段与 '+ss[0]['minuteFields']+' 个分钟字段逐数组一致。原两票仍依赖原始倒波动资料。延迟与加密半量属于看过常规表现后追加的反证。')
    head('二　完整组合与双成本分段')
    cols=['净年化','日历最大回撤','共同 Calmar','较低值','索提诺','相对正式终值']
    for u in ['risk','raw']:
        tbl(['等风险'if u=='risk'else'原倍率',*cols],[row(j,u)for j in cs])
    tbl(['配平方案','基础倍率','训练误差','后487期年化波动','正式同期波动','实际超25%期','其中加密／半导体（主）','超25%分段数'],[['MS'+j,'／'.join(format(float(fit(c,j)['scale']),'.6f')for c in costs),'／'.join(format(float(fit(c,j)['gap']),'.3%')for c in costs),*vals(meta,[('vol','.2%'),('baseVol','.2%')],key=j,phase='late',series='risk'),dual(v,'over','.0f'),item['overCoin']+'／'+item['overSemi'],dual(v,'episodes','.0f')]for j in models for v in [pick(ev('activity'),series='risk',key=j,phase='full')]for item in [only(v,cost='main')]])
    say('2025-09-05 共同收盘切分。无 HYPE 段 1,091 期，有 HYPE 段 318 期。分段重置评价高水位，资金、仓龄与在途状态连续。两段市场环境不同，无法独立识别成分的因果作用。实批合并两核心按日计数，相隔超过 21 期分段。')
    for ph,title in [('pre','无 HYPE'),('post','有 HYPE'),('late','开发后 487 期')]:
        tbl([title+' · 等风险',*cols],[row(j,'risk',ph) for j in cs])
    head('三　增量与资金竞争')
    short=['177C','180C-30',chosen,'187L']
    focuskeys=list(dict.fromkeys([B,P,*short,'184E','185M','186A']))
    tbl(['等风险对 MS177C','全窗终值差','无 HYPE','有 HYPE','后 487 期','全窗 Calmar 差','全窗回撤差'],[['MS'+j,*[dual(ev('same'),'relative','+.3%',key=j,phase=ph,series='risk')for ph in ('full','pre','post','late')],dual(sub,'excessCM','+.4f'),'／'.join(format(float(q['dd'])-float(q['refDD']),'+.3%')for q in sub)]for j in trials[1:]for sub in [pick(ev('same'),key=j,phase='full',series='risk')]])
    tbl(['原倍率','净值倍数','15%回撤次数','20%次数','20%天数','最长回撤天数','最差日','尾部5%均损','上涨捕获','夏普','年换手'],[['MS'+j,*vals(meta,[('multiple',',.2f'),('n15','.0f'),('n20','.0f'),('d20','.0f'),('longest','.0f'),('worst','.2%'),('tailLoss','.2%'),('upcapture','.2%'),('sharpe','.3f'),('turn','.2f')],key=j,phase='full',series='raw')]for j in focuskeys])
    usage=pick(ev('usage'),phase='full')
    tbl(['原倍率','双核平均名义','双核峰值名义','第三仓占用','成交率','减仓成交率','费用 U','调拨费 U','资金费 U'],[['MS'+j,*vals(usage,[('meanHeld','.2%'),('maxHeld','.2%')],key=j),dual(meta,'reserve',key=j,phase='full',series='raw'),*vals(usage,[('fill','.2%'),('reduce','.2%'),('fees',',.0f'),('transfer',',.0f'),('funding',',.0f')],key=j)]for j in focuskeys])
    cash=pick(ev('reserve_pair'),phase='full',series='risk',ref=P)
    nominal=pick(ev('money'),phase='full',series='risk',ref=P)
    tbl(['配平对 MS168C','加密差 U','半导体差 U','第三仓差 U','等名义终值差','等预留终值差','预留残差'],[['MS'+j,*vals(nominal,[('coin','+,.0f'),('semiDelta','+,.0f'),('thirdDelta','+,.0f'),('relative','+.3%')],key=j),*vals(cash,[('fixedReserve','+.3%'),('residual','.1e')],key=j)]for j in trials])
    say('双核心名义按七腿绝对值加总。各仓现金按固定规模逐期求和。等名义用平均持仓比例缩放对照各仓贡献。等预留用候选可用份额乘母版每单位核心净收益并保留原第三仓贡献。只用于事后归因。')
    effects=table(extra,'interactions')
    tbl(['事后四路径分解','倍率','单项一','单项二','联合','交互剩余'],[[tag,lab,*vals(effects,[(f,'+.5f')for f in ['first','second','both','interaction']],phase='full',series=u,term=tag)]for tag in ['EM','EF']for u,lab in [('raw','原'),('risk','配平')]])
    say('四条路径的对数终值差。以 MS177C 为起点，比较 E、M 或 F、两者开启。交互剩余为联合增量减去两单项之和。配平行同时包含各自基础倍率变化。')
    head('四　旧仓、延迟与压力')
    scen=both(pressureN,'scenes')
    titles=['常规','整体晚一期','加密半量','第三仓双向半量','换仓阻塞','去油','第三仓仅卖慢','第三仓仅买慢']
    for mode,title in [('risk','等风险'),('raw','原倍率')]:
        v=pick(scen,key=chosen,series=mode,phase='full')
        tbl(['MS'+chosen+' · '+title,'净年化','回撤','较低 Calmar','对正式终值','对 MS168C 终值','1.3 倍峰值','越线天数'],[[lab,*vals(v,[('cagr','.2%'),('dd','.3%')],case=sc),low(v,case=sc),*vals(v,[('relative','+.2%'),('vs168','+.2%'),('pressure','.4%'),('hits','.0f')],case=sc)]for lab,sc in zip(titles,priority)])
    un=pick(get('union'),phase='full')
    tbl(['情景并集','策略','倍率','1.3倍峰值','1.3倍超限日','1.5倍固定本金超限日'],[[title,'MS'+j,lab,*vals(un,[('peak','.3%'),('hits','.0f'),('heavy','.0f')],scope=cap,key=j,series=typ)]for cap,title in [('standard','标准六项'),('all','合计八项')]for j in [B,P,chosen]for typ,lab in [('raw','原'),('risk','配平')]])
    say('1.3 倍冲击使用分档保证金与原场景。加密 52%、行业杠杆工具 58.5%、SPY 19.5%、第三仓下跌 45% 且维持要求 15%。对持仓、在途、同分钟买入先行和全部买入先行取严，100% 是模拟资金线。1.5 倍仅作固定本金比较。日期合并去重。常规压力通过不保证实盘免于强平。')
    bars=table(extra,'stress')
    tbl(['同场景比较','参照','倍率','终值差','Calmar 差','回撤差','参照压力','入选压力'],[[lab,'MS'+j,tit,*vals(bars,[('relative','+.3%'),('excessCM','+.4f'),('dDD','+.3%'),('refPressure','.3%'),('pressure','.3%')],case=m,ref=j,series=u)]for m,lab in [('single','延迟一期'),('slow','卖出半量')]for j in anchors[:2]for u,tit in [('raw','原'),('risk','配平')]])
    li=pick(table(light,'probe'),phase='full')
    tbl(['MS187L 精简复核','倍率','低 Calmar','相对正式终值','相对30%终值','压力峰值','缺口日'],[[lab,tit,low(li,case=m,series=u),*vals(li,[('relative','+.2%'),('delta30','+.2%'),('peak13','.3%'),('hits','.0f')],case=m,series=u)]for m,lab in [('normal','常规'),('single','晚一期'),('half','加密半量')]for u,tit in [('raw','原'),('risk','配平')]])
    head('五　跨周期、撤回与抗过拟合')
    signal=both(checksN,'test')
    desc={'187N1':'降 2.5 点','187N2':'升 2.5 点','187May':'2026年5月两日','expand':'扩展重选','roll':'滚动重选','main1':'撤对正式最佳','main3':'撤对正式前三','stress1':'撤对正式最佳（压）','stress3':'撤对正式前三（压）','parent-main1':'对168C撤最佳','parent-main3':'对168C撤前三','same-main1':'对25%撤最佳','same-main3':'对25%撤前三','same-stress1':'对25%撤最佳（压）','same-stress3':'对25%撤前三（压）'}
    summary=[]
    for j,desc0 in desc.items():
        ph='walk' if j in ('expand','roll')else 'full'
        rr=pick(signal,case=j,phase=ph)
        if rr:summary.append([desc0,*vals(rr,[('steps','.0f'),('cagr','.2%'),('dd','.3%'),('relative','+.3%'),('excessCM','+.4f')])])
    tbl(['原倍率反证','改变决策期','年化','日历回撤','对相应参照终值','Calmar 差'],summary)
    say('按 14 个原分段交叉撤销贡献，逐日回到参照申请并保留后续库存反馈。两日检查在 2026-05-12 和 05-15 切回正式增强。另按训练后移 21 期隔离，使用扩展或 504 期窗口每 126 期在五个对照和十个新版本中按较低原倍率 Calmar 重选，拼接后 884 期。属于历史时序重演。')
    con=official(ev('concentration'));win=official(ev('windows'))
    tbl(['等风险相对正式','正段数','负段数','有效正段','最大占比','前三占比','负对数贡献','静态去最佳','静态去前三'],[['MS'+j,*vals(con,[('positive','.0f'),('negative','.0f'),('effective','.2f'),('top1','.2%'),('top3','.2%'),('negative_sum','.4f'),('remove1','+.2%'),('remove3','+.2%')],key=j,basis='events',series='risk')]for j in trials])
    def wins(h,ph,w,tail):
        return '／'.join(t['wins']+'胜'+t['count']+'窗' for t in [only(win,series=h,cost=c,key=chosen,phase=ph,width=str(w),tail=str(tail))for c in costs])
    tbl(['入选方案','区段','长度','首对齐','尾对齐'],[[tag,lab,w,wins(h,ph,w,0),wins(h,ph,w,1)]for h,tag in [('raw','原倍率'),('risk','配平')]for ph,lab in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]for w in [126,252]])
    say('各成本和对齐方式分别至少四窗，要求胜率均达 60%。有 HYPE 段不足以单独验证 126 期和 252 期稳定性。静态撤去增量与上方逐日重演分列。')
    pbo=get('pbo')
    tbl(['家族','观察期','累计','去重','六块 PBO','八块 PBO'],[[name,lab,f['total'],f['unique'],format(float(only(pbo,phase=ph,scope=sc,blocks='6')['pbo']),'.2%'),format(float(f['pbo']),'.2%')]for name,sc in [('累计','union'),('本轮','local')]for ph,lab in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE'),('late','后487期')]for f in pick(pbo,scope=sc,phase=ph,blocks='8')])
    say('历史 736 条加 10 个新版本和 2 邻档。按双成本收益联合去重，六八分块组合交叉验证以原倍率较低 Calmar 为准。未在每折重建全部配平和条件筛选过程。前序两项中断没有可用净值，DSR 按 750 项校正。入选项全窗自相关修正 DSR 为 '+dual(get('dsr'),'adjusted','.4%',key=chosen,scope='union',phase='full')+'。家族统计仅为诊断。')
    boot=pick(official(ev('sampling')),series='risk',key=chosen)
    tbl(['等风险同步抽块','长度','终值差 2.5% 分位','中位','97.5% 分位','双正比例'],[[name,w,*vals(boot,[('low','+.2%'),('mid','+.2%'),('high','+.2%')],phase=ph,width=str(w)),format(float(only(boot,cost='main',phase=ph,width=str(w))['joint']),'.2%')]for ph,name in [('full','全窗'),('pre','无 HYPE'),('post','有 HYPE')]for w in [63,126]])
    say('按共同收盘同步循环抽取主压两档相对正式的对数收益，5,000 次。保留原选择，不重跑选型。平均名义只作归因。')
    head('六　验收与版本')
    gates=get('gates')
    tbl(['判据','结论','要求'],[[v['item'],v['status'],v['rule']]for v in gates])
    say('完整研究路径与失败证据保留。未更改正式版、账户风险限制、仓位检阅或委托。下一步优先检查延迟压力接近资金线时的退出次序及增量集中度。')
    tbl(['方案','冻结版本'],[[j,v]for j,v in versions.items()])
    lock(home/'report.md','\n\n'.join(md)+'\n')
    lock(cat/'MS187.html',dashboard(web,mat,mark,chosen))
    seals={p.name:z.verify(p)for p in stages0}
    z.write_frozen(home/'state.json',dict(version='MS184-187@0.1.0',goal='限制存量义务下的增强放大，分离趋势和承载力，删减重复信号',registry=versions,selected=chosen,rounds=elected(),baseline=appointed.ID,history='已见',stop=vote,gates=gates,asof=dates[-1],evaluation=result,orders=False,promoted=False,seals=seals,next='检查延迟压力余量和分期收益集中度'))
    z.write_frozen(cat/'MS187.binding.json',dict(seals=seals,report=digest(home/'report.md'),state=digest(home/'state.json'),html=digest(cat/'MS187.html'),code=digest(Path(__file__)),file=Path(__file__).name,display=digest(Path(__file__).with_name('z8_mts_display.py'))))
    print('report',digest(home/'report.md'))
if __name__=='__main__':report()
