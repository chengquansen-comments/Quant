"""Frozen run report and full variant register."""
from bridge import BRIDGE
from review import *
NAMES=dict(zip(MAIN,['Z3.73-20','等资金','倒波动','协方差风险平价','HRP','因子预算','逐腿预算','逐腿＋组合']))
def table(head,rows):
    return ['','|'+head+'|','|'+'|'.join(['---']+['---:']*head.count('|'))+'|',*['|'+'|'.join(map(str,row))+'|' for row in rows],'']
def render():
    t=unpack(STUDY,'comparisons');a=read_json(STUDY/'attribution.json');gates=read_json(STUDY/'gates.json')
    checks=unpack(STUDY,'replays');family=read_json(STUDY/'family.json')
    b=read_json(BRIDGE/'summary.json')
    def pair(k,key,fmt='.2%',tag='metrics'):
        return ' / '.join(format(r[k][tag][key],fmt) for r in t.values())
    def dual(fn,fmt='.2%'):return ' / '.join(format(fn(c),fmt) for c in COST)
    lines=['# Z4 统一资金池研究 · 2026-12-20','',
    '**停止本轮探索，保留 Z3.73-20@0.1.0 为正式只读策略。** 七种中心架构均未同时改善双成本 Calmar、风险与稳定性。建议保留按策略来源去重和同窗反事实方法。无策略晋升。','',
    '每对数字依次为 10 / 30 bp。初始 100,000 USDT，2021-10-06 至 2026-12-10 连续复利，1,300 个共同收盘收益、1,891 个自然日收益。Calmar 用共同收盘回撤，表中回撤和 ES 用自然日。历史已见，全部属于探索。历史对照 z2@1.3.0，Z4-A0@0.1.0 对应正式 Z3.73-20@0.1.0。','',
    '## 大类配置是否必要','',
    '保留现有大类层有实证依据，不能据此断定它不可替代。事后对照 Z4-B@0.1.0 保留原 252 日大类比例，再类内等额。和 A1 使用相同腿单位、总资金、放大、成本、仓位上限与成交规则。']
    lines+=table('分配方式|净年化|自然日回撤|共同 Calmar',[
        ['B 原大类比例',*[dual(lambda c:b[c]['metrics'][k],fmt) for k,fmt in [('cagr','.2%'),('calendar_dd','.2%'),('calmar','.3f')]]],
        *[[k+' '+NAMES[k],pair(k,'cagr'),pair(k,'calendar_dd'),pair(k,'calmar','.3f')] for k in ['A1','A0']]])
    lines+=['统一等额减少了回撤，也牺牲了年化。与 B 相比，压力 Calmar 仅改善约 7%。A1 在 HYPE 生效前每条腿占 1/7，此后占 1/8。它隐含加密资金占比 3/7、4/8，单独看等额不能代表配置空间的上限。B 在看到 A1 后追加，仅作机制核验。','',
      '## 收益风险前沿','',
      '在长窗的年化与自然日最大回撤两个维度，A0 同时优于全部中心。A7 将主成本 ES99 从 10.06% 降到 7.73%，代价是年化从 209.42% 降至 97.02%，最大回撤仍稍大。七个中心均未达到等波动年化相对提升 20%、等收益共同回撤下降 25% 或压力 Calmar 提升 25% 的参考幅度。']
    lines+=table('编号|年化|回撤|Calmar|ES99|年化波动',[[k+' '+NAMES[k],pair(k,'cagr'),pair(k,'calendar_dd'),pair(k,'calmar','.3f'),pair(k,'ES99'),pair(k,'annual_vol')] for k in MAIN])
    lines+=['把 A0 按候选实际平均名义、实现波动、下行均方根或年化进行事后缩放，逐期按总名义补调仓费。只用于归因，无法复制改变资金规模后的成交容量。等风险预算由相同初始权益、分配总额、1.05 乘数和分档压力限制控制，现金保留令实际风险使用不同。']
    lines+=table('策略|等波动 A0 年化|等下行 A0 年化|等名义 A0 Calmar|等收益 A0 共同回撤|本身共同回撤',[[k,*[dual(lambda c:t[c][k]['match'][u][v],fmt) for u,v,fmt in [('annual_vol','cagr','.2%'),('down','cagr','.2%'),('gross','calmar','.3f'),('cagr','drawdown','.2%')]],pair(k,'drawdown')] for k in CENTERS])
    lines+=['## 策略来源、风险与复制','',
    '八个信号分量共享两套底层逻辑。JM8 四币共享广度、保护、仓位和部分交易条件，独立 BTC 空头关闭。V7 依 SOXX、SMH 各有空头及多头通道，多头通道还可持 SPY 或做空 SOXS。保留全部底层信号，独立回放保护后币种目标。V7 共享调拨、储备、融资和上层杠杆，不能无假设拆成四个独立账户。','',
    '~~~mermaid','flowchart LR','  JM[JM8 共同保护] --> C[BTC / ETH / SOL / HYPE]','  C --> F[加密共同风险与币种残差]','  G[SOXX / SMH 两个信号] --> S[两条空头通道]','  G --> L[两条多头通道]','  S --> X[做空 SOXS]','  L --> X','  L --> Y[持有 SOXL]','  L --> Z[持有 SPY]','  X --> B[半导体正向风险]','  Y --> B','  Z --> M[美股市场风险]','  B --> P[统一资金与保证金]','  F --> P','  M --> P','~~~','',
    '每腿一个单位取 4 份原保护后分量，保留母策略内相对仓位。V7 共享残差按期初分量资本分摊，主成本单期绝对值最大 4.14 个百分点。A1–A5 从等额开始，第 63 个收益后按月更新，入篮日更新成员。A2–A5 使用 126 期净收益、20% 对角收缩及半中位波动下限。A3 迭代等风险贡献，A4 平均联接聚类二分，A5 在方差上增加与初步倒波动组合的绝对因子重合惩罚。因子是可见币种等权及 SOXX 收盘收益。SOXX 末 8 期缺失，拟合剔除缺口。','',
    '**复制控制最有效的是按来源合并。** A5–A7 的不变性来自显式同源标识。协方差与 HRP 均未通过。近似副本额外混入 3% long-SOXX 分量，不能证明对未知相似策略的识别能力。主成本下复制 short-SOXX 到 10 份的结果如下。']
    lines+=table('策略|来源份额 原→复制|SOXX β 原→复制|波动 原→复制|Calmar 原→复制|近似复制 Calmar',[[k,*[' → '.join(format(fn(a['main']['alloc'][j]),fmt) for j in (k,k+'-copy10')) for fn,fmt in [(lambda v:v['allocated_share'][4],'.1%'),(lambda v:v['semi_beta'],'.2f'),(lambda v:v['annual_vol'],'.1%'),(lambda v:v['calmar'],'.3f')]],format(a['main']['alloc'][k+'-near10']['calmar'],'.3f')] for k in CENTERS])
    lines+=['## SOXS 和 SOXL 是否同时保留','',
    '保留两类通道的研究价值。主成本下，空头与多头通道净收益相关 0.747，空头最差 5% 期间多头同亏 93.85%。同时持有 SOXS 空头和 SOXL 多头且有非零行情及 SOXX 数据的 499 期，方向调整后工具收益相关 0.9988，219 期一起亏。两者共享方向，交易时点和路径有差异。']
    lines+=table('A7 结构|年化|回撤|Calmar|ES99',[[k,pair(k,'cagr'),pair(k,'calendar_dd'),pair(k,'calmar','.3f'),pair(k,'ES99')] for k in ['A7','noShort','noLong']])
    lines+=['删除多头通道令主成本年化上升、回撤和 ES99 恶化。删除空头通道同时损失收益与防守。删除通道也会改变 SPY 和 SOXS 交易，不能把差额全归于 SOXL。','',
    '以 SOXX 为方向代理，在有持仓、标记收益非零且因子可见的共同区间估计工具 β。下表方向 = 均仓 × β × 因子收益之和，择时 = 偏离均仓部分的方向损益，跟踪 = 持仓加权的工具残差。三项为分量收益算术和。路径列为未加仓位权重的工具对数单位，比较逐日重置 β 和 β 倍基准对数收益，其中二阶项为 −β(β−1)Σf²/2。两组口径不可相加。']
    lines+=table('工具与信号|期数|工具 β|方向|择时|跟踪|路径差|其中二阶项|最差单期仓位损失',[[k,u['days'],*[f'{u[j]:.3f}' for j in ['beta','direction','timing','tracking','log_path','variance_term']],f"{u['shock']:.2%}"] for k,u in a['main']['tools'].items()])
    lines+=['longSOXS 表示多头通道调用 SOXS，仓位均值为负。路径差是 ETF 本身的复位效应，空头损益还取决于逐日头寸与补仓。主成本 V7 外层融资费用/净值逐期和约 0.90%，178 期非零，外层调拨费率之和 5.77%。底层成交费按订单、种子与份额估算，详见 attribution.json。原有费用已在净收益内。缺逐期可借量、真实借券利率、盘口排队与真实冲击，无法确认可实盘实现。','',
    '## HYPE 同窗反事实','',
    '2025-09-05 首次执行目标至 2026-12-10，共 318 期。下表均为累计收益或自然日回撤。连续账本保留各路径原有复利和库存，同额重开沿用历史预热并把入篮时账户重设为 10 万。']
    lines+=table('策略与 HYPE|连续累计|连续回撤|同额重开累计|重开回撤',[[k,pair(k,'total',tag='post'),pair(k,'calendar_dd',tag='post'),*[dual(lambda c:checks['reset'][c][k][j]) for j in ['total','calendar_dd']]] for k in ['A0','A0-no','A0-trade','A0-observe','A7','A7-no','A7-trade','A7-observe']])
    lines+=['无后缀为完整入篮，no 为三币延续，trade 为交易但从共同风险估计剔除，observe 为仅观察。A0 混合路径分离交易篮子和风险篮子，后者决定大类比例、预算、趋势，再按前者目标重算保证金；底层篮子内部保护仍然共享。A7 不设趋势，trade 给 HYPE 1/8 中性份额，observe 仅在风险估计中给 1/8 虚拟份额。全部重新执行。','',
    '在 A0 连续账本中，HYPE 降低回撤也降低累计收益。同额重开后收益符号逆转，说明持仓记忆和成交容量会影响判断。A7 两种资金条件下均牺牲收益换取较小回撤。原组合 HYPE 贡献以不含它的三币等权及 SOXX 回归，解释方差约 16.2%，剩余包含空仓、择时、未建模风险及噪声。未证实独立收益，也不能只解释为增加加密 Beta。','',
    '## 动态预算与尾部','',
    'A6 在 A5 上单腿降险，A7 再加组合约束。近 21 与最多 252 期下行均方根连续映射到目标，第一步 2.5 个百分点，BTC、HYPE 减半，第二天等待，第三天同向确认后双倍步长，恢复对称。主样本 HYPE 在比值 1 两侧仅各 3 组间隔超过 21 期的事件。保留现金为 A6 强对照。']
    labels=['静态因子','逐腿留现金','逐腿＋组合','因子降险','边际风险代理','单独放开上行','给未收缩腿','只给负协方差腿','普通波动','下行波动','左尾均损','最差损失联合下行','残差等分','不计残差']
    lines+=table('变体|机制|Calmar|ES99|同步下跌均损 主',[[k,name,pair(k,'calmar','.3f'),pair(k,'ES99'),format(-t['main'][k]['tails']['joint']['mean'],'.2%')] for k,name in zip(['A5','A6','A7','Dfactor','Dmrc','Dup','Dother','Dhedge','Tcov','Tdown','Tes','Tjoint','Rcapital','Rzero'],labels)])
    lines+=['逐腿和组合降险压低尾损，长期 Calmar 同时下降。再分配给未收缩腿略改善效率但加大尾损。因子和边际预算有所恢复，仍低于静态 A5。当前证据支持继续使用原 Z3 整体预算。Tjoint 以组合最差日和下行波动较大者约束，另用两市场共同冲击与半量减仓检验保证金。Tdown 与 A7 为相同公式，作为复核保留。','',
    '## 成交、抗过拟合和验收','',
    '纽约共同收盘决策，次轮应用配置，仅入篮日按当时已知信息切成员。北京 08:00 被动报价，分钟仅判成交和风险。加密主压量上限 1% / 0.5%。长窗 V7 按冻结净收益结算，Z4 另扣分量调整费，合约目标用于压力测算。Z3 保留原预测保护，Z4 按当日已知目标做压力封顶，执行沿用同一分档检查。延迟对 V7 仅延迟 Z4 配置，不延迟历史代理内的 Alpha。']
    lines+=table('策略|长窗成交覆盖|压力不足日|半量减仓不足日|原生累计|原生回撤',[[k,dual(lambda c:t[c][k]['execution']['all']['coverage']),dual(lambda c:t[c][k]['execution']['risk']['days'],'d'),dual(lambda c:t[c][k]['half']['execution']['risk']['days'],'d'),dual(lambda c:t[c][k]['native']['metrics']['total']),dual(lambda c:t[c][k]['native']['metrics']['calendar_dd'])] for k in MAIN])
    lines+=['压力不足日按分钟持仓施加不利冲击，加密 44%、杠杆工具 49.5%、SPY 16.5%，再计分档维持保证金及缓冲。属于压力模拟。长窗覆盖只统计加密，原生为 2026-07-29 至 12-10 七合约分钟模拟，仅 94 个共同收益。原生 A4 胜出，长窗 A4 垫底，不能外推。','',
    '32 条本轮配置含 21 条中心与邻域及 11 条消融。另计 105 条可追溯历史路径，双成本较低 Calmar 选择。6 / 8 块 PBO 为本轮 5% / 10%，累计 70% / 74.29%，追加 B 后八块仍为 74.29%。累计 DSR 的相关修正值在七个中心均高于 95%，不抵消 PBO 和持续性失败。更早搜索不全，历史族验收记证据不足，同时保留观测到的失败。删除、克隆及反事实均为诊断，不参与选择。','',
    '预热 126，首尾非重叠 126 各 9 窗、252 各 4 窗，表中为主成本胜数。事件依上游 13 段冻结边界，负贡献为对数财富差。不同成本的最佳事件交叉替换为 A0 目标后全程重放。扩展训练 504 期后隔一轮，每 126 期重选，跨折持续持仓。全族择优时序 Calmar 为 4.95 / 3.58，A0 为 8.18 / 6.67。']
    lines+=table('中心|126 首尾|252 首尾|最大 / 前三|有效正段|负贡献|延迟 Calmar|邻档通过|结论',[[k,*[' / '.join(str(t['main'][k]['windows'][str(w)+'-'+r]['wins']) for r in ['head','tail']) for w in [126,252]],' / '.join(format(t['main'][k]['concentration'][j],'.1%') for j in ['top1','top3']),format(t['main'][k]['concentration']['effective'],'.2f'),format(t['main'][k]['concentration']['negative_sum'],'.3f'),dual(lambda c:t[c][k]['delay']['metrics']['calmar'],'.2f'),format(gates[k]['neighbor_rate'],'.0%'),gates[k]['status']] for k in CENTERS])
    lines+=['低于 5 个正事件的成本档不具备集中度验收条件。逐项门槛、两档原始 DSR、窗口余数、分段、撤销和全路径见配套账本。每个版本均未取得独立前瞻，历史重放不补记为样本外。**没有进入下一验证阶段的 Z4 策略。** 下一步若有新增数据，优先检验同源识别、原生交易成本与不同资本规模对新增成员的影响。','',
        '## 完整版本账本','',
        '面板 Z4-P@0.1.0、B 隔离控制、所有 Z4 变体均为 @0.1.0。lo / hi 为 A1 单位 3.8 / 4.2，其余为 105 / 147 期。drop0 至 drop7 依次删除 BTC、ETH、SOL、HYPE、short-SOXX、short-SMH、long-SOXX、long-SMH。copy 和 near 的数字表示总份数。']
    lines+=table('策略版本|年化|自然日回撤|Calmar|Sharpe|Sortino|单日最差',[[f'Z4-{k}@0.1.0',pair(k,'cagr'),pair(k,'calendar_dd'),pair(k,'calmar','.3f'),pair(k,'sharpe','.2f'),pair(k,'sortino','.2f'),pair(k,'worst')] for k in ALL])
    lines+=['独立分量版本为 '+ '，'.join('Z4-P-'+j+'@0.1.0' for j in s.LEGS)+'。']
    finish(STUDY,dict(architecture={c:{k:r[k]['metrics'] for k in MAIN} for c,r in t.items()},gates=gates,pbo=family['cumulative']['pbo']['8']['pbo'],forward=False,promote=False),lines)
if __name__=='__main__':render()
