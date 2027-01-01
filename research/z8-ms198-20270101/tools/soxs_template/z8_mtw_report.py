"""MS198. Structural evidence on the same three-sleeve ledger."""
from .z8_mtw_review import *
from .z8_mtw_overlap import diag
from .z8_mtw_view import dashboard
from html import escape
def output(path,body):
    v=body.encode('utf-8')
    if path.exists():assert path.read_bytes()==v
    else:atomic_write(path,v)

def report():
    roots=[design,books,results,diag]
    assert all(sealed(v)for v in roots)
    doc=['# MS198 · 加密仓里的共同风险与独立贡献'];web=[]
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
    def combined(tag):return sum([table(results,c+'-'+tag)for c in costs],[])
    stats=combined('metrics');usage=combined('usage');attrib=combined('attribution')
    state=combined('state');corr0=table(results,'main-corr')
    overlap=table(diag,'overlap')
    custom={key(15):'正式 MS185EM',key(0):'撤全部加密申请',key(1):'只留 BTC 申请','even':'三币等额','btcCash':'撤 BTC 并存申请','onlyRotation':'撤 BTC 单独申请'}
    for i,n in enumerate(instruments):
        custom[key(15^(1<<i))]='撤 '+n+'，不转配'
        if i>0:custom['ex'+n]='撤 '+n+'，其余承接'
    labels={k:custom.get(k,'保留 '+desc) for k,desc in cases.items()}
    title=lambda k:labels[k]
    note('优先研究把 ETH、SOL、HYPE 的共同方向与各自独立风险分开管理。BTC 保留周期判断与轮换职能。先守住组合风险预算，再研究同预算下的分配。未把样本内优势写成币种特权或固定份额。')
    note('正式版为 Z8.MS185EM@0.1.0。冻结历史从 2021-05-03 开始，包含 109 期原代理。入篮前交接后的 982 期用于结构比较。实验从 2025-09-05 共同收盘起，至 2026-12-10 共 318 个收益期。只在入篮后改变申请，逐条核对共同前缀。按纽约收盘及冻结加密日切决策，分钟只作成交与压力模拟。')
    note('这是历史归因，所有路径都已见。对照均保留原倍率 1.075、原上游资本与投票，主／压单边 10／30 基点并计原资金费、冲击、借贷及调拨。固定 75,000 U 模拟成交，净收益率按日复合。终值差是整段累计，不能外推到账户容量。')
    head('一　仓位数与独立风险')
    counts=table(design,'coverage')
    tbl(['阶段','三币中有申请数量','共同日数','其中 BTC 有申请','相隔超过21期分段'],[[pname,n,*pair(counts,[('days','.0f'),('btc','.0f'),('episodes','.0f')],phase=ph,count=n)]for ph,pname in [('dual','入篮前'),('post','入篮后')] for n in range(4)])
    tbl(['币种','申请期','批准期','期末仍持有期','无申请残仓期','平均组合名义','加密名义占比'],[[n,*pair(usage,[(q,'.0f')for q in ['requestDays','goalDays','heldDays','residualDays']]+[('meanHeld','.2%'),('weight','.2%')],phase='post',asset=n)]for n in instruments])
    tbl(['按申请分类','期数','连续段数','加密净额 U','半导体净额 U','第三仓净额 U'],[[text,*pair(state,[('n','.0f'),('starts','.0f'),('coin','+,.0f'),('semi','+,.0f'),('third','+,.0f')],label=k,phase='post')]for k,text in [('cash','无加密申请'),('btc','仅 BTC'),('alts','仅三币有申请'),('both','BTC 与三币并存')]])
    note('申请按当时授权计算。库存、在途和成交独立，旧仓未平不归还风险。按申请归组可能含上一时段的持仓影响，不能当作逐币成交收益。')
    head('二　重复风险在什么地方')
    pairs=['ETH-SOL','ETH-HYPE','SOL-HYPE']
    def rho(k,ph='post',mode='all',v='rho'):
        a0=pick(corr0,pair=k,phase=ph,mode=mode)
        return format(float(a0[0][v]),'.3f') if a0 and a0[0][v] else '—'
    tbl(['币对','入篮前','入篮后','BTC 跌时','BTC 涨或持平','线性剔除 BTC 后'],[[k,rho(k,'dual'),rho(k),rho(k,mode='down'),rho(k,mode='up'),rho(k,v='residual')]for k in ['BTC-ETH','BTC-SOL','BTC-HYPE',*pairs]])
    tbl(['连续63期','起点','终点',*pairs],[[n,r['first'],r['end'],*[rho(k,'block'+str(n))for k in pairs]]for n in range(1,6)for r in pick(corr0,pair=pairs[0],mode='all',phase='block'+str(n))])
    tbl(['模拟期初持仓','名义占比','波动贡献代理','共同下跌贡献代理','静置价差 U'],[[n,*pair(overlap,[('weightShare','.2%'),('allShare','.2%'),('lossShare','.2%'),('markOnly','+,.0f')],key=n,phase='post')]for n in instruments])
    note('使用每个决策收盘已知的模拟合约标记价。318 个价格点形成 317 个共同收盘对数收益，五个 63 期窗另余两期。相关性为描述统计，BTC 残差用同段回归，不作前瞻信号。静置价差按期初持仓乘次期价格变化，未计期内换仓和费用。风险贡献用每腿静置收益与合计收益乘积之和除以合计收益平方和，共同下跌列仅保留各腿负值再计算。不可当作实收或强平概率。')
    head('三　拿掉申请和固定总额是两个问题')
    order=[key(15),key(0),key(1),key(14),'btcCash','onlyRotation',key(13),key(11),key(7),'exETH','exSOL','exHYPE','even']
    def metricrows(items,phase):
        return [[title(k),*pair(v,[('relative','+.3%'),('dd','.3%')]),low(v),*pair(v,[('p13','.2%'),('turn','.2f')])]for k in items for v in [pick(stats,key=k,phase=phase)]]
    tbl(['入篮后 318 期','相对终值','日历最大回撤','低 Calmar','1.3倍压力峰值','年换手'],metricrows(order,'post'))
    note('直接撤腿时不把缺额强行给其他币，原组合仍可改变第三仓占用及双核心风险预算。承接对照在合格腿中按原名义比例分配，等额对照按合格数量均分，三币申请总额及 BTC 申请不变。最终成交和风险未被强制配平。不得按移除结果指定未来成分，也不代表该币未上市的世界。')
    tbl(['分段稳定性','前159期','后159期','原生94期','63期两档同时胜出次数'],[[title(k),*[two(stats,'relative','+.2%',key=k,phase=p0)for p0 in ('first','second','native')],str(sum(min(float(v['relative'])for v in pick(stats,key=k,phase='block'+str(i)))>1.e-10 for i in range(1,6)))+'/5']for k in order[1:]])
    note('分段均对比同一时点正式版，净值和高水位在该段重新归一，不重置持仓。94 期是原有合约重叠短窗。每个三币对照只改上游授权后的名义，不能创造此前不合格的仓位。')
    head('四　把跨仓影响分开')
    def difference(k,col):
        return '／'.join(format(float(one(stats,phase='post',key=k,cost=c)[col])-float(one(stats,phase='post',key=key(15),cost=c)[col]),'+,.0f')for c in costs)
    tbl(['相对正式版','加密差 U','半导体差 U','第三仓差 U'],[[title(k),*[difference(k,col)for col in ('legC','legS','legT')]]for k in order[1:]])
    tbl(['按所有进入顺序归因','组合净对数增量','加密差 U','半导体差 U','第三仓差 U','净现金合计 U','边际正向组合数'],[[n,*pair(attrib,[('logPart','+.4f'),('coin','+,.0f'),('semi','+,.0f'),('third','+,.0f'),('total','+,.0f'),('positive','.0f')],asset=n,phase='post')]for n in instruments])
    note('Shapley 归因平均四条腿的 24 种进入顺序。每币有 8 种其他腿的组合。净对数增量相加等于正式与撤全部加密申请两条路径的对数终值差。现金数是按 75,000 U 固定执行规模直接相加的分仓净贡献，包含资金和执行反馈，不等于单币独立交易的利润。')
    tbl(['币种','前半净对数增量','后半净对数增量','原生重叠增量','63期两档正向段数'],[[n,*[two(attrib,'logPart','+.4f',asset=n,phase=v)for v in ['first','second','native']],str(sum(min(float(r['logPart'])for r in pick(attrib,asset=n,phase='block'+str(i)))>0 for i in range(1,6)))+'/5']for n in instruments])
    head('五　下一轮的结构假设')
    note('先由 BTC 周期、市场压力和截面广度决定三币总预算及恢复许可。原生 BTC 轮换维持独立，单独考察与三币并存时的重复风险。保留相同的持有资格、单币上限、旧仓和在途硬约束。')
    note('在总预算之内用每币与其他合格币的共同下行风险衡量重复敞口。先比较原配比、等额和连续的小幅分散。保持币名可置换，在两币时对称的相关惩罚自然相同，只有一个合格币时不强迫接收全部余额。')
    note('盈利扩张只动用其他腿已经确认释放的额度，首步小于常规补仓，未完成退出继续占用。单独核算择时和币间转配的收益、费用和审批外溢。只有在去代理开发段锁定后再做两种倍率、两成本、全压力和抗过拟合验收。HYPE 段只做否决。')
    note('本次不设置交易阈值、不按币名给固定倾斜。22 个结构对照只用于已见样本归因，未做独立等风险、延迟及晋升检验。')
    head('六　原始版本和对照明细')
    tbl(['版本','保留的加密申请'],[[ids[k],cases[k]]for k in cases])
    tbl(['全部直接去留','相对终值','日历最大回撤','低 Calmar','压力峰值','年换手'],metricrows([key(m) for m in range(16)],'post'))
    nav=combined('nav')
    data={c:{k:[float(t['nav'])for t in pick(nav,cost=c,key=k)]for k in cases} for c in costs}
    output(home/'report.md','\n\n'.join(doc)+'\n')
    output(cat/'MS198.html',dashboard(web,data,dates[start:],labels))
    seals={p.name:verify(p)for p in roots}
    z.write_frozen(home/'state.json',dict(version='Z8.MS198-study@0.1.0',goal='识别有HYPE段加密内部重复风险、币种增量与跨仓贡献',official=ids[key(15)],studyOnly=True,selected=None,history='已见历史',ids=ids,seals=seals,orders=False,promoted=False,next='不增加总风险的成分去重及已成交额度接替'))
    z.write_frozen(cat/'MS198.binding.json',dict(report=digest(home/'report.md'),html=digest(cat/'MS198.html'),state=digest(home/'state.json'),file=Path(__file__).name,code=digest(Path(__file__)),display=digest(Path(__file__).with_name('z8_mtw_view.py')),seals=seals))
    print('sealed report',digest(home/'report.md'))
if __name__=='__main__':report()