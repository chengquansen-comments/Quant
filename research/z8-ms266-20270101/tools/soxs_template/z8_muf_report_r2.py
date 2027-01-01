"""Four-round MS229–232 study. Frozen, user-prioritised raw net returns and drawdowns."""
from .z8_muf_audit_r2 import *
from .z8_muf_bridge_r1 import bridgeC

from .z8_muf_view import dashboard
from html import escape
def output(p,s):
    if p.exists():assert p.read_bytes()==s.encode()
    else:atomic_write(p,s.encode())
def run():
    roots=[coverageC,planC,parityC,retry,*stages,fitC,metricsC,pressC,integrated,testsC,familyC,auditC,attrC,bridgeC]
    assert all(sealed(q)for q in roots)
    doc=['# MS229–232 · 双核心风险分配与第三仓预留'];web=[]
    def note(s):doc.append(s);web.append('<p>'+escape(s)+'</p>')
    def head(s):doc.append('## '+s);web.append('<h2>'+escape(s)+'</h2>')
    def tbl(labels,rows):
        vals=[[str(q) for q in x]for x in rows]
        assert vals and all(len(x)==len(labels)for x in vals),labels
        doc.append('\n'.join('| '+' | '.join(x)+' |'for x in [labels,['---']*len(labels),*vals]))
        def line(row,tag):
            return '<tr>'+''.join('<'+tag+'>'+escape(q)+'</'+tag+'>'for q in row)+'</tr>'
        web.append('<section><table>'+line(labels,'th')+''.join(line(v,'td')for v in vals)+'</table></section>')
    def two(rows,f,fmt='.2%',**kw):
        def fmt0(c):
            v=one(rows,cost=c,**kw)[f]
            return format(float(v),fmt)if v else '不足'
        return '／'.join(fmt0(c)for c in costs)
    def pair(rr,cols,**kw):return [two(rr,n,f,**kw)for n,f in cols]
    def low(rr,f='calmar',**kw):
        sel=pick(rr,**kw);assert len(sel)==2,(kw,len(sel))
        return format(min(float(q[f])for q in sel),'.4f')


    ev=lambda key:table(metricsC,key)
    main=ev('metrics');hit=ev('hype');win=ev('windows');conc=ev('concentration')
    test=table(testsC,'checks');stats=table(fitC,'fit');audit0=read(auditC/'results.json')['results']
    name=lambda k:{D:'MS188D',J:'MS189R'}.get(k,'MS'+k)
    periods={'actual':'主窗 1,300','dual':'无 HYPE 982','post':'有 HYPE 318','late':'后 487','native94':'原生重叠 94','full':'含代理 1,409'}
    leaders=leadersC()
    note('保留正式 MS185EM。开发期锁定 MS231J 和精简版 MS232L。主窗原倍率年化最高的是母版 MS222T，五个新版中 MS230R 年化最高。MS231J 的原倍率日历回撤较浅，但三项联合没有超过只追加回收的 MS230R 年化。')
    note('仅调整加密倍率缩小了 MS226W 有 HYPE 段的落后幅度。五项新策略在该段原倍率两档终值仍然落后，也没有达到年化增 20 个百分点或回撤少 5 个百分点的实质要求。')
    note('固定 75,000 U 执行，净指数按日复合。2021-05-03 至 2026-12-10，前 109 个代理收益期按正式路径过渡，2021-10-06 交接共同收盘归一，从下一期计主窗 1,300 期。有 HYPE 段起点为 2025-09-05。各段重置评价高水位，库存、资金和在途连续。保留 BTC 轮换，不增加独立 BTC 名义。')
    note('左为主成本，右为压力成本。1.075 原倍率的净年化和含周末的日历最大回撤优先。Calmar 分母是共同收盘回撤，较低值取两档较小者。终值差是该区间的净值倍数之比减一，不是年化。日线确定交易意图，UTC 20 点与纽约共同收盘沿用原时钟，分钟只用于执行和压力。')
    head('一　原倍率收益、回撤和尾部损失')
    def row(k,mode,ph):
        q=pick(main,key=k,phase=ph,mode=mode,ref=B)
        return [name(k),*pair(q,[('cagr','.2%'),('dd','.3%'),('n20','.0f'),('d20','.0f'),('calmar','.3f')]),low(q),two(q,'relative','+.3%')]
    for ph in periods:
        tbl([periods[ph]+' · 原倍率','净年化','最大回撤','20% 次数','20% 天数','Calmar','较低值','对正式终值'],[row(k,'raw',ph)for k in subjects])
    for ph in ('actual','dual','post'):
        tbl(['对母版 · '+periods[ph],'母版','年化差（百分点）','回撤差（百分点）','终值差','Calmar 差'],[[name(k),name(g),*['／'.join(format(100*(float(v[col])-float(v[ref])),'+.3f') for v in q)for col,ref in [('cagr','refYear'),('dd','refDD')]],*pair(q,[('relative','+.3%'),('excessCM','+.3f')])]for k in variants for g in [T,G] for q in [pick(main,key=k,ref=g,phase=ph,mode='raw')]])
    tbl(['主窗原倍率','净值倍数','夏普','索提诺','10% 次数','15% 次数','最长回撤天数','最差日','尾部 5% 均损','上涨捕获','平均名义','年换手'],[[name(k),*pair(main,[('multiple',',.1f'),('sharpe','.3f'),('sortino','.3f'),('n10','.0f'),('n15','.0f'),('longest','.0f'),('worst','.2%'),('tailLoss','.2%'),('upcapture','.2%'),('gross','.2%'),('turn','.2f')],key=k,ref=B,phase='actual',mode='raw')]for k in subjects])
    tbl(['主窗原倍率','成交率','减仓成交率','费用 U','资金费 U','调拨费 U','第三仓预留','第三仓占用','旧仓未退日'],[[name(k),*pair(ev('execution'),[('fill','.2%'),('sell','.2%'),('costs',',.0f'),('fund','+,.0f'),('transfer',',.0f'),('meanReserve','.2%'),('hold','.2%'),('oldDays','.0f')],key=k,ref=B,mode='raw',phase='actual')]for k in subjects])
    head('二　三轮优化与一轮精简')
    note('MS226W 保持 MS195WF 的盈利扩张思路，用 MS188D 对弱势币的判断限制新增，以限额生效前的需求测算第三仓回收。MS222T 保持成分币总申请并向 MS188D 配比转移。新研究只改 MS226W 的增强和回收，原上游资格、资金份额参考、BTC 轮换、同类币对称处理和实际风险审批保留。')
    support0=table(coverageC,'support')
    tbl(['覆盖条件','满足期','不满足期','分段数','有 HYPE 满足期'],[[label,*[two(support0,'n','.0f',condition=tag,side=i)for i in [1,0]],two(support0,'clusters','.0f',condition=tag,side=1),two(support0,'post','.0f',condition=tag,side=1)] for tag,label in [('cryptoWeak','加密双周期弱'),('semiWeak','半导体双周期弱'),('semiStrong','半导体双周期正'),('extend','半导体双正且增强超过15点'),('positiveClaim','回收需求为正'),('preExcess','限制前需求更大'),('stale','旧仓高于目标'),('reserve','存在被动预留'),('cryptoAdd','成分币有缺口'),('semiActive','半导体目标非零')]])
    note('以上为运行前对 MS226W 的覆盖核对。任意相邻两次观察相隔超过 21 期才计新段。预留列没有先扣第一层缓冲，最终能释放的次数少得多。')
    note('第一轮 MS229D（土）。两个核心分别用已完成 21、63 期上游本仓净值的累计对数收益除以对数日收益平方和的平方根。两个分数都负时，按绝对值较小者截到 1，只收缩原增强，最多减 5 个百分点，基础资格不变。')
    note('第二轮 MS230R（水）。按各腿申请减去同向库存和在途得到正缺口。MS226W 已退回的部分不重复使用，只在剩余可用被动预留中另退，首期至多 2.5 个百分点，连续有效后最多 5 点。原先的申请、未退出旧仓和在途仍承压。')
    note('第三轮 MS231F（火）。半导体有同向持仓、整体浮盈、21 与 63 期趋势均正且原有增强时，取两个趋势分数较小者并截到 1，在原衰减前额度和风险上限内部分恢复，最多 2.5 点。MS231J 联合前三项，同日只审批一次。')
    note('第四轮 MS232L。把第三仓回收需求和最终审批前逐腿申请统一，去掉限额前 W 申请的独立回收测算。额外回收统一封顶 2.5 点，删除连续放大标记。在历史兼容执行器中保留用于核对的日志字段。')
    note('修订留痕。初版在第 296 号决策把首笔缓冲误作可回收金额，触发原账本的零预留一致性检查。02-return 保留失败证据。00b-buffer 预先登记 MS230R、MS231J、MS232L 的 0.1.1 版，只能从超过 2.5 个百分点的被动预留里再退。MS229D 与 MS231F仍为 0.1.0，未调宽验收线。')
    totals=table(attrC,'totals');cash=table(attrC,'cash');pairs=table(integrated,'pairs');eff=table(integrated,'effect');cross=table(integrated,'cross')
    tbl(['主窗原倍率','较基础增加期','较基础下降期','成分币平均申请','成分币平均持有','四币手续费 U','资金费 U'],[[name(k),*pair(totals,[('plus','.0f'),('minus','.0f'),('avgGross','.2%'),('actual','.2%'),('fees',',.0f'),('funding','+,.0f')],key=k,phase='actual')]for k in variants])
    tbl(['相对 MS226W','加密收缩期','半导体收缩期','盈利放行期','额外回收期','平均回收额占比','半导体目标变化期','净现金差 U'],[[name(k),*pair(eff,[('cryptoCut','.0f'),('semiCut','.0f'),('fire','.0f'),('refund','.0f'),('avgRelease','.3%'),('vTarget','.0f'),('net','+,.1f')],key=k,phase='actual')]for k in variants])
    for ph in ('actual','post'):
        tbl([periods[ph]+' · 对 MS226W','BTC 差 U','ETH 差 U','SOL 差 U','HYPE 差 U','半导体差 U','第三仓差 U','净差 U'],[[name(k),*pair(cash,[(v,'+,.0f')for v in ('btc','eth','sol','hype','semi','third','net')],ref=G,phase=ph,key=k)]for k in variants])
    note('四币按逐笔成交和逐分钟资金费、持有数量重建，每日与加密净额核对。BTC 申请未改变，最终净额可因组合资金审批而变化。金额按固定执行规模累计，不能直接相加到指数收益。')
    tbl(['原倍率对 MS226W','土','水','火','单项之和','联合版','交互增量','精简版'],[[periods[ph],*pair(cross,[(key,'+.3%')for key in ('earth','water','fire','sum0','joint','interaction','lean')],phase=ph)]for ph in ['actual','dual','post','late','native94']])
    note('上表为同窗对数终值差，联合差减三项单独差即交互增量。与直接终值差口径不同。单项的有效日、审批改变和成交改变可能因持仓、资金延续而不同。')


    note('MS230R 额外回收 38／39 期，相对 MS226W 主窗净现金多 467／496 U，主要来自双核心。仅盈利保护 MS231F 相差 −25／+39 U。MS232L 在第三仓少赚约 436／496 U。')
    tbl(['原倍率主窗','参照','年化差','回撤差','Calmar 差','年换手差','双成本保留判据'],[[name(v['key']),name(v['ref']),*pair(q,[('dYear','+.3%'),('dDD','+.3%'),('dCM','+.3f'),('turn','+.2f')]),'通过' if all(r['preserved']=='True'for r in q)else'未过']for v in pick(pairs,cost='main',phase='actual',mode='raw')for q in [pick(pairs,key=v['key'],ref=v['ref'],phase='actual',mode='raw')]])
    note('原倍率 MS232L 对 MS231J 年化少 1.10／1.18 个百分点，回撤略深，未达到精简保留要求。联合版相对 MS226W 的对数交互增量绝对值不足 0.001 个百分点，联合收益几乎完全可由三项单独效果解释。')
    note('精简保留要求两档年化降幅不超过 0.5 个百分点、回撤加深不超过 0.1 个百分点、Calmar 至少保留 99.5%。表中对所有配对统一展示，精简版同时对照联合版和训练锁定代表。')
    head('三　固定正式风险目标和有 HYPE 四项验收')
    tbl(['版本','原倍率训练波动','配平加密基础倍率','配平训练波动','相对正式误差','有 HYPE 波动'],[[name(k),*pair(stats,[('raw_vol','.3%'),('scale','.5f'),('risk_vol','.3%'),('gap','+.3%')],key=k),two(main,'vol','.2%',key=k,phase='post',mode='risk',ref=B)]for k in subjects])
    note('正式版倍率固定 1.075，原开发期 813 个共同收益的样本波动率按 252 年化。主压两档目标分别为 63.587% 与 63.854%。各候选及两母版只用开发期调整加密基础倍率，半导体锁在 1.075，区间 0.80 至 1.25，至多六次，绝对相对误差须在 0.5% 内。保持完整资金流与交易限制，不按后段反向调节。低波动对照允许向上配平。')
    for ph in ['actual','dual','post','late','native94']:
        tbl([periods[ph]+' · 固定等风险','净年化','最大回撤','20% 次数','20% 天数','Calmar','较低值','对正式终值'],[row(k,'risk',ph)for k in subjects])
    tbl(['有 HYPE 四格','倍率','相对终值','Calmar 差','回撤差','未达项'],[[name(k),tag,*pair(hit,[('relative','+.3%'),('cm_delta','+.3f'),('dd_delta','+.3%')],key=k,mode=mode),'／'.join(one(hit,cost=c,mode=mode,key=k)['reasons']or'通过'for c in costs)]for k in variants for mode,tag in [('raw','原'),('risk','配平')]])
    tbl(['去代理主窗 · 原倍率','同预留终值差','等名义终值差','名义残差'],[[name(k),*pair(ev('allocation'),[('sameReserve','+.3%'),('equalNom','+.3%'),('nomResidual','.2e')],key=k,ref=B,phase='actual',mode='raw')]for k in variants])
    note('同预留和等名义只作归因。使用候选可用核心金额重标正式核心净损益，等名义则按各仓平均持有量重标。均不替代正式波动匹配。')
    linked=table(integrated,'coupling')
    for ph in ('actual','dual','post','late'):
        tbl([periods[ph],'原双核倍率','只调加密倍率','双核同调对正式','只调加密对正式','两种配平终值之比减一','双核同调 Calmar','只调加密 Calmar','半导体净现金差 U'],[[name(k),*pair(linked,[('jointScale','.5f'),('scale','.5f'),('joint','+.2%'),('split','+.2%'),('relative','+.2%'),('jointCM','.3f'),('splitCM','.3f'),('semi','+,.0f')],key=k,phase=ph)]for k in [G,T]])
    note('MS226W 只调整加密倍率，入篮后终值差由 −9.29%／−8.03% 缩小到 −3.28%／−2.70%。主窗较低 Calmar 则从 17.88 降至 17.47。相同波动目标下，调节两仓的比例对收益和回撤都有影响。')
    head('有 HYPE 段的资金与回报差异')
    note('下表按各仓日收益差分摊当天相对对数增长。三仓对数差相加再取指数减一，得到终值差。分仓贡献包含后续重定目标与实际库存的反馈。')
    bridge=table(bridgeC,'attribution')
    for k in ['230R',*leaders]:
        for m0,label in [('raw','原倍率'),('risk','配平')]:
            v0=pick(bridge,key=k,ref=B,mode=m0,phase='post')
            tbl([name(k)+' '+label,'对正式终值','加密对数差','半导体对数差','第三仓对数差','第三仓平均占用差','净现金差 U'],[['全段' if q['block']=='period'else q['start']+' 至 '+q['end'],*pair(v0,[('relative','+.3%'),('crypto','+.3%'),('semi','+.3%'),('third','+.3%'),('thirdUse','+.3%'),('netU','+,.0f')],start=q['start'],end=q['end'])]for q in pick(v0,cost='main')])
    note('两种配平都用同一份正式开发波动。改变调节侧只属于实验对照，不改变原倍率的实际规则，也不能用入篮结果反推新倍率。')

    head('四　压力上限 200% 与成交顺序')
    pressure=table(pressC,'union');cases=table(pressC,'scenarios')
    note('开发期按压力上限与匹配误差、原倍率相对正式与双母版年化和回撤同时改善的格数、最差年化差、最差回撤改善和双成本较低 Calmar 锁定。全部八个版本均按八种环境复核，后段仅作检验。')
    for mode,tag in [('raw','原倍率'),('risk','配平')]:
        tbl([tag,'环境数','1.3 倍峰值','预警日','超限日','1.5 倍峰值','预警日','超限日'],[[name(k),8,*[two(pressure,c,fmt,type=t,mode=mode,phase='actual',key=k)for t in ['pressure','heavy']for c,fmt in [('peak','.3%'),('alerts','.0f'),('over','.0f')]]]for k in subjects])
    note('100% 及以上为资金占用预警，200% 为研究验收上限，超过才记超限。两者与冲击倍数不同。1.3 倍综合压力包括持仓、审批、在途、买入先成交等最严边界。1.5 倍采用固定执行本金。按相同日期取峰值后计数。压力只表示模型缺口，不代表真实强平概率。')
    sceneTitles=['常规','延迟一期','加密半量','第三仓半量','换仓阻塞','去布油','仅卖慢','仅买慢']
    for k in variants:
        tbl([name(k),'原倍率年化','原倍率回撤','原倍率对正式','配平对正式','配平 Calmar 差','原倍率1.3峰值'],[[title,*pair(cases,[('cagr','.2%'),('dd','.2%'),('relative','+.3%')],mode='raw',key=k,phase='actual',case=sc),*pair(cases,[('relative','+.3%'),('cmDelta','+.3f')],mode='risk',key=k,phase='actual',case=sc),two(cases,'peak','.3%',mode='raw',key=k,phase='actual',case=sc)]for sc,title in zip(scenes,sceneTitles)])
    head('五　窗口、贡献集中与反事实')
    def ratioWin(k,mode,width,tail):
        return '／'.join(r0['wins']+'/'+r0['n'] for c in costs for r0 in [one(win,key=k,cost=c,mode=mode,ref=B,phase='actual',width=width,tail=tail)])
    for mode,label in [('raw','原倍率'),('risk','配平')]:
        tbl([label,'126首端','126末端','252首端','252末端','正段','负段','有效正段','最大占比','前三占比'],[[name(k),*[ratioWin(k,mode,n,t)for n in (126,252)for t in (0,1)],*pair(conc,[('positive','.0f'),('negative','.0f'),('effective','.2f'),('top1','.2%'),('top3','.2%')],key=k,ref=B,phase='actual',mode=mode,group='events')]for k in variants])
    note('胜负按共同收盘 Calmar。每个成本与对齐分别至少胜 60%。相对净值对数正贡献最大的单段与前三段上限分别 30% 与 60%。不足五段记证据不足。固定63期分组、年度归因另见明细表。')
    def result(k,case):
        t=pick(test,key=k,case=case,phase='late'if case in ('expand','roll')else'actual')
        return two(t,'relative','+.2%')if len(t)==2 else '不足'
    tbl(['原倍率对正式','强度0.8','强度1.2','主选撤一','主选撤三','压选撤三','滚动重选','扩展重选'],[[name(k),*[result(k,t)for t in ('low','high','remove1-main','remove3-main','remove3-stress','roll','expand')]]for k in variants])
    note('邻档只扰动新增的限额幅度和额外回收步长。各成本独立选原倍率下最有利区段，切回正式申请并从头重走账户。缺少足够正贡献段时不强行撤销。滚动 504 期和扩展训练隔离 21 期，每 126 期与正式二选一，平局选正式，列出后 487 期累计终值差。')
    pb=table(familyC,'pbo')
    tbl(['累计家族','记录数','去重后','6块 PBO','8块 PBO'],[[title,w['records'],w['unique'],*[format(float(one(pb,phase=ph,n=n)['pbo']),'.2%')for n in [6,8]]]for ph,title in periods.items()if ph!='native94'for w in [one(pb,phase=ph,n=8)]])
    note('原 1,446 条历史路径加本轮 5 条新路径与 10 条扰动共 1,461 条，按两成本共同去重。八块 PBO 上限 20%。DSR 计算用 1,466 次，包含历史 3 次和本轮 2 次中断。08-checks 的 1.2 倍扰动可能使收缩量超过可撤回增强，触发仓位下界检查。08b-checks 的 0.1.2 高强度扰动将撤回额限制在原增强以内，其他参数不变。中断版本不计为通过。')
    tbl(['阶段内配平','区块长度','2.5%','中位','97.5%','两档均正','原倍率修正 DSR'],[[name(k),n,*pair(w,[('low','+.2%'),('mid','+.2%'),('high','+.2%')]),format(float(w[0]['both']),'.2%'),two(table(auditC,'dsr'),'adjusted','.2%',phase='actual',key=k)]for k in variants for n in (63,126)for w in [pick(ev('sample'),key=k,mode='risk',phase='actual',ref=B,width=n)]])
    note('同位置同步循环抽块 5,000 次。两档均正为既有主窗相对终值的重抽样比例，不是前瞻获利概率。')
    head('六　验收和版本')
    note('原倍率年化和日历回撤均胜正式版仅是优先观察条件。实质改善要求两档年化各增至少 20 个百分点或回撤各减至少 5 个百分点。配平后收益、风险、入篮表现、滚动重选、集中度和其余审查另行保留。')
    tbl(['版本','通过项','未过项','不足项','判定'],[[name(q['key']),q['passed'],q['failed'],q['miss'],q['verdict']]for q in table(auditC,'verdict')])
    note('额外干预归零时，MS229D 及原 MS231J 复现 MS226W 原倍率订单、日历与共同净值。MS222T 经同一执行器复现。资金修订另做首笔缓冲和强度归零检验。币种置换、缺历史、增删、空仓与残仓用合成输入核验，不计入历史收益。')
    note('固定波动标尺使旧版的配平收益与早期横向研究数字不同。独立前瞻不计分亦不作否决。所有结果均为历史模拟，未修改正式检阅、仓位、订单或真实资金。')
    tbl(['方案','版本'],[[k,v]for k,v in (ids|extra).items()])
    data={m:{c:{k:book(c,k,m)['nav'].tolist()for k in subjects}for c in costs}for m in modes}
    output(home/'report.md','\n\n'.join(doc)+'\n')
    output(cat/'MS232.html',dashboard(web,data,dates,phases))
    seals={p.name:verify(p)for p in roots}
    z.write_frozen(home/'state.json',dict(version='Z8.MS232-core@0.1.0',goal='三轮优化一轮精简，原倍率年化与回撤，配平只调加密',official=ids[B],ceiling=limit200,warning=alarm,versions=ids,leaders=leaders,targets={c:targetVol(c)for c in costs},review=audit0,orders=False,promoted=False,history='已见历史',failure=digest(initialStage/'failed_run.json'),interruption=digest(home/'08-checks/failed_run.json'),next='停止继续细调回收步长。优先拆分入篮后半导体与第三仓持有收益以及资金竞争，区分信号、额度和成交的影响。',seals=seals))
    z.write_frozen(cat/'MS232.binding.json',dict(report=digest(home/'report.md'),html=digest(cat/'MS232.html'),state=digest(home/'state.json'),file=Path(__file__).name,code=digest(Path(__file__)),display=digest(Path(__file__).with_name('z8_muf_view.py')),seals=seals))
    print('report sealed')
if __name__=='__main__':run()