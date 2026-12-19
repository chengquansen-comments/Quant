from mechanism import *
from report import table
titles=dict(zip(ORDER,['Z3.73-20 正式基线','取消 35%～65% 目标边界','取消 25 个百分点偏离带','双月检查改为每天','252 期倒波动改为固定各半','按可用腿数分摊两类本金','统一每腿的资金单位','只改加密内部为倒波动','再改 V7 内部为倒波动','再让八腿共同决定两类总额']))
def run():
    ex=read_json(PATH/'explain.json');sup=read_json(SUP/'effects.json');gates=read_json(PATH/'gates.json')
    fam=read_json(PATH/'family.json');walk=unpack(PATH,'replays')['walk'];ds=unpack(PANEL,'clock')['dates']
    compare=unpack(PATH,'comparisons')
    base={c:ex[c]['accounts']|sup['rows'][c]['cases'] for c in COST}
    def dual(fn,fmt='.2%'):return ' / '.join(format(fn(c),fmt) for c in COST)
    def field(k,name,fmt='.2%',tag='metrics'):return dual(lambda c:base[c][k][tag][name],fmt)
    match={c:normalize(unpack(PATH,c+'-I1')['path'],unpack(PATH,c+'-E')['path'],ds,COST[c]) for c in COST}
    jm.write_frozen(PATH/'pair_match.json',clean(match))
    note=['# Z4-L 逐层放开配置约束','',
    '**主要损失来自加密内部配置和再平衡时点。** 等资金转成八腿倒波动，分别改变加密内部、V7 内部和两者总额，按全部六种顺序平均，加密内部解释对数财富损失的 70.4% / 70.4% 左右。直接去掉目标边界的影响较小且双成本方向相反。','',
    '从正式 Z3.73-20@0.1.0 出发，保留 JM8、V7 信号，1.05 倍、加密 30% 趋势、21/252 期下行动态预算、每日 5 点步进、上行 1.20 上限、预测与成交保证金保护。全程同一 10 万 USDT 初始权益。下文斜线前后分别为 10 / 30 bp，后者也将成交参与上限从 1% 降至 0.5%。共同收盘 Calmar 与自然日最大回撤分别计算。','',
    '## 每行只改变上一行中的一个条件','',
    '2021-10-06 至 2026-12-10，1,300 期。先去掉约束，再更换分配规则。固定各半和按腿数分摊是识别中间步骤，不能都理解为放宽上限。']
    note+=table('版本|与上一行的差别|净年化|年化变化（百分点）|最大回撤|Calmar',[
       [k,titles[k],field(k,'cagr'),dual(lambda c:100*(base[c][k]['metrics']['cagr']-base[c][ORDER[i-1]]['metrics']['cagr']),'+.2f') if i else '—',field(k,'calendar_dd'),field(k,'calmar','.2f')] for i,k in enumerate(ORDER)])
    note+=['F 到 H 仅在 HYPE 入篮前把两类系数从各 1/2 改成 3/7 与 4/7。H 到 E 将加密单位按四份原分量定义，入篮前每条币种系数从 3/7 改成 4/7，使其与四条 V7 分量一致。入篮后 F、H、E 系数相同，但之前复利、成交和库存的差异延续。I1、I3 沿用 E 的类间总额，I7 才完全放开。','',
    '## 为何倒波动少赚','',
    '倒波动使用保护后的单腿净收益。空仓时收益接近零，拉低估计波动，下一次分配就可能得到较高权重。BTC 在入篮前 982 期只有 25 期非零目标，ETH、SOL 分别为 613、654 期。无指令时，分到 BTC 的份额不会自动流回有指令的币。主成本入篮前的结果如下。']
    note+=table('配置|币内 BTC / ETH / SOL 预算|无目标腿的预算占比|实际 BTC / ETH / SOL 占组合权益',[
        [k,' / '.join(f'{v:.2%}' for v in u['crypto'][:3]),format(u['untriggered'],'.2%'),' / '.join(f'{v:.2%}' for v in u['actual'][:3])] for k in ['E','I1','I7'] for u in [base['main'][k]['budget_split']['pre']]])
    note+=['实际为每个收益区间末模拟库存的平均名义占比。预算是配置系数的相对比例，不能视作真实现金或保证金占用。BTC 全期只有 50 次非零目标。由 E 到 I1，SOL 在主成本全期的对数财富贡献少了约 0.788，ETH 少了 0.146。BTC 多贡献约 0.007，手续费与资金费合计反而节约约 0.044。','',
      '### 是风险缩小，还是组合效率下降','',
      '把 E 按 I1 的实际波动、总名义或下行风险事后缩放，逐日补收调仓费。缩放不是可执行的新策略，未重新模拟缩放后的成交容量。']
    note+=table('比较|主 / 压年化|主 / 压 Calmar',[[k,field(k,'cagr'),field(k,'calmar','.3f')] for k in ['E','I1']]+[[label,dual(lambda c:match[c][key]['cagr']),dual(lambda c:match[c][key]['calmar'],'.3f')] for key,label in [('annual_vol','E 等波动'),('gross','E 等名义'),('down','E 等下行')]])
    note+=['E 到 I1 的年化落差约四分之三可由降低组合实现波动解释。剩余落差与相对配置、时序和执行路径共同有关。I1 自然日回撤和尾损也降低，不能只看少赚的金额。','',
      '### BTC 挤占与其他币种相对比例','',
      '读取首轮主成本后追加双向对照，固定两类总额及 V7 内部比例。只改 BTC 时，剩余币种按等额相对比例分配；只改其余时，BTC 份额保持原值。两者联合结果与逐项之和可能不同。']
    note+=table('试验|改变的部分|年化|最大回撤|Calmar',[[k,label,field(k,'cagr'),field(k,'calendar_dd'),field(k,'calmar','.2f')] for k,label in [('E','等额'),('VB','倒波动只改 BTC'),('VR','倒波动只改其余币种'),('I1','倒波动两者都改'),('QB','HRP 只改 BTC'),('QR','HRP 只改其余币种'),('QC','HRP 两者都改'),('QS','HRP 只改 V7 内部'),('QCS','HRP 改两类内部'),('QALL','HRP 也改类间总额')]])
    note+=['按两种次序平均，BTC 份额变化解释币内倒波动损失的 '+dual(lambda c:sum(sup['rows'][c]['split']['V']['btc'])/sup['rows'][c]['split']['V']['total'],'.1%')+'，HRP 为 '+dual(lambda c:sum(sup['rows'][c]['split']['Q']['btc'])/sup['rows'][c]['split']['Q']['total'],'.1%')+'。其余主要是非 BTC 内部把 SOL 配得更少。两个效应作用于同一笔预算，不能再和 SOL 的损益账面贡献相加。','',
    '## 低频再平衡保留了哪些收益','',
    '正式策略只在每两个月首个共同收盘检查，偏离目标超过 25 个百分点才在下一轮调拨。主成本 31 次检查只调拨 5 次。35%～65% 限制目标，实际加密份额可漂移至 12.89%～80.19%。O1 开始的未截断初始加密份额约为 19.56%，与 O0 起始 35% 不同。','',
    '2026-04-08 至 07-09 这段，主成本 O0 的 V7 平均系数为 74.37%，O3 为 61.39%，O7 为 45.42%。频繁重置会提前削弱当时走强的 V7。O1 到 O3 全期主成本 V7 净贡献减少约 0.408，对应组合对数差 −0.395。加密成交换手从 O0 的 118.70 降到 O7 的 105.30 倍，手续费下降。长窗 V7 按原日代理计，另加调整费的敏感性见下表。','',
    'O1 主成本受益来自 V7 增量超过 ETH、SOL 损失。压力成本下这项优势消失。两档同时改变成交容量和费用，不能将差异全归于佣金。','',
    '## 交换放开顺序','',
    '两个三因素实验各覆盖全部 8 种组合和 6 种顺序。表中数值为对数终值变化，负数表示少赚，区间为主成本在不同顺序下的最小值到最大值。']
    note+=table('分解|操作|双成本平均影响|主成本范围',[[label,name,dual(lambda c:ex[c][group][i]['total'],'+.3f'),f"{v['min']:+.3f} 至 {v['max']:+.3f}"] for group,label,names in [('outer','O0 → O7',['去上下限','去偏离带','每日检查']),('inner','E → I7',['加密内倒波动','V7 内倒波动','两类总额放开'])] for i,name in enumerate(names) for v in [ex['main'][group][i]]])
    note+=['每日检查在两档成本的所有顺序下均拖累收益。目标边界和偏离带的作用受顺序影响更大。加密内部是第二组最稳定、最大的负项。合计差按逐期 log(1+r)/r 分配给各腿毛收益、资金费、手续费和 V7 代理净收益，可逐期对账。','',
    '## 哪些结论依赖个别行情','',
    '入篮前后以 2025-09-05 切分，只描述时期差异。剔除最差段是对原路径逐段扣除对数差。针对验收所需的最佳正贡献段另以 O0 替换该段目标，重放完整账本。']
    note+=table('变化|总对数差|入篮前|入篮后|去最差段|主成本最差段起点',[[k.replace('_',' → '),dual(lambda c:ex[c]['changes'][k]['total'],'+.3f'),*[dual(lambda c:sum(ex[c]['changes'][k][tag]),'+.3f') for tag in ['pre','post']],dual(lambda c:ex[c]['changes'][k]['omit_worst'],'+.3f'),ex['main']['changes'][k]['worst'][0]] for k in ['O0_O1','O1_O3','O3_O7','O0_E','E_I1','I1_I3','I3_I7','O0_I7']])
    note+=['加密内倒波动在 2023 年损失最大，去掉最差事件仍为负，但入篮后已转正。等额相对正式策略的落后则集中在入篮后。不能将这些差额直接归因于 HYPE。最后一次放开两类总额的损失在去掉最差事件后翻正，证据较弱。','',
     '## 和上一轮结果对账','',
     '用上一轮冻结的原始配置乘数，重算本轮保护，再与上轮已存结果比较。配置份额 = ln(保留保护终值 / Z3 终值) ÷ ln(上轮终值 / Z3 终值)。它是沿这条路径分解的差额比例。剩余项包括原趋势、预算、保护机制、V7 调仓成本口径和交互，不能分别解释为任何一项的独立效果。']
    note+=table('上轮|原始年化|本轮同配置|保留保护年化|总对数损失中配置占比',[[k,field(k,'cagr'),j,field(j,'cagr'),dual(lambda c:sup['rows'][c]['bridge'][k]['share'],'.1%')] for k,j in [('A1','E'),('A2','I7'),('A3','RP'),('A4','QALL'),('A5','FALL')]])
    note+=['上轮 A6、A7 另外使用独立动态预算，不满足保持原预算不变的对照条件。此次不把它们混入配置归因。首轮 HRP 与 FAC 代码因名称首字母匹配沿用了原趋势居中权重，追加 QALL、FALL 用新敞口重新居中。结论使用后两者，原值完整保留。','',
    '## 风险、成本和时序验证','',
    '分钟数据只模拟成交和压力。纽约共同收盘定点、北京 08 时被动报价。代理主路径沿用 Z3 的 V7 记账，额外成本列另扣 V7 系数变化费用。延迟只改变加密委托和 V7 外层系数。原生为 2026-07-29 至 12-10 七合约独立模拟，94 期，不能和长窗拼接。']
    note+=table('编号|ES99|补计费用年化|延迟 Calmar|原生累计|压力不足日|时序 Calmar',[[k,field(k,'ES99'),field(k,'cagr',tag='extra'),field(k,'calmar','.2f','late'),field(k,'total',tag='native'),dual(lambda c:base[c][k]['execution']['risk']['days'],'d'),dual(lambda c:walk[c][k]['calmar'],'.2f')] for k in ORDER])
    note+=['45 条主试验路径含 O0，另有 9 条追加诊断。首轮 44 个非基准试验八块 PBO '+format(fam['local']['pbo']['8']['pbo'],'.2%')+'，加入可追溯 138 个既往试验及追加诊断共 191 条，6 / 8 块为 65% / 70%。历史更早搜索不全。延用 13 个事件段、首尾 126/252 窗、90%/95% 相邻配置变化，126 期后扩展训练 504 期，隔一轮、每 126 期更新。全族时序重选 Calmar '+dual(lambda c:walk[c]['all']['calmar'],'.2f')+'，同窗 O0 为 '+dual(lambda c:walk[c]['O0']['calmar'],'.2f')+'。12 个中心均未通过。追加诊断不作为候选，未取得独立前瞻。','',
      '结论限于本次样本。下次可把策略是否触发与触发后承担多少风险分开估计，先检验空仓期对风险估计的影响。当前保留 Z3.73-20 正式只读，不更改实盘。','',
      '## 完整版本账本','',
      'O 数字按位叠加 1 去上下限、2 去偏离带、4 每日检查。I 的 1、2、4 分别为加密内部、V7 内部、两类总额。90 和 95 为走完该步配置差额的对应百分比。原始对照 Z3.73-20@0.1.0，上轮 Z4-A1 至 Z4-A5 均为 @0.1.0。']
    note+=table('版本|净年化|回撤|Calmar|Sharpe|Sortino',[[f'Z4-L-{k}{V}',*[dual(lambda c:compare[c][k]['metrics'][key],fmt) for key,fmt in [('cagr','.2%'),('calendar_dd','.2%'),('calmar','.3f'),('sharpe','.2f'),('sortino','.2f')]]] for k in KEYS])
    ext=table('版本|年化|回撤|Calmar|Sharpe|Sortino',[[f'Z4-M-{k}{V}',field(k,'cagr'),field(k,'calendar_dd'),field(k,'calmar','.3f'),field(k,'sharpe','.2f'),field(k,'sortino','.2f')] for k in MK])
    finish(SUP,dict(pbo=sup['pbo']['8']['pbo'],promote=False,results={c:{k:base[c][k]['metrics'] for k in MK} for c in COST}),['# Z4-M@0.1.0 · BTC 份额与其余比例','双成本仅作归因，比较基准 Z4-L-E@0.1.0。']+ext)
    finish(PATH,dict(gates=gates,pbo=fam['cumulative']['pbo']['8']['pbo'],promote=False,results={c:{k:base[c][k]['metrics'] for k in ORDER} for c in COST}),note+ext)
if __name__=='__main__':run()

