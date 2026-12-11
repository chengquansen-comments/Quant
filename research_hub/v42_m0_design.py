"""Seal the v4.2 M0 protocol design and trace it to frozen Research Hub evidence."""
import argparse
import csv
import io
import json
import subprocess
from pathlib import Path

from .contracts import document, validate
from .evidence import bundle
from .v4_m0 import Inputs, sha

TASK_COMMIT = "6aaf97f64942606ca8352107d656c37ca7f2247b"
TASK_PATH = "research_hub/inbox/crypto-v4-2-m0-objective-and-validation-design.v1.json"
OBJECTIVE_COMMIT = "fc70598d8d571b6e0059aa5aa3ec60382487c74d"
OBJECTIVE_PATH = "research_hub/projects/crypto-cycle-surface/objectives/v4.2.json"
RUN = "crypto-v4-2-m0-design-01"
GITHUB = "https://github.com/chengquansen-comments/Quant/blob/"
LOCAL_SOURCES = {
    "docs/策略数学引擎.md": "原生时钟、复利、费用、组合控制及 Z2 v1.3.0 规则",
    "docs/进化计算引擎.md": "训练隔离、等风险配平、负面结果及独立前瞻原则",
    "docs/系统总体拓扑结构.md": "只读归档、隔离 Lab 及发布边界",
    "internal/saas/researchauto/assets/z2.json": "Z2 冻结研究基线版本及归档限制的本地登记",
}

HYPOTHESES = [
    {
        "id":"H1","name":"宏观环境影响 BTC 周期长度、幅度和风险",
        "mechanism":"风险预算、真实利率和美元融资条件共同影响跨期风险承受。调节周期的速度和风险水平。固定八年长度和状态同步均待证。",
        "frequency":"月度或季度信息，跨多年事件，状态在发布和可见之后才更新",
        "observables":"按历史版本核验 GDP、CPI、DGS10、美元指数、WALCL 的可用性与滞后。NBER 事后划分用于描述核对，不作为决策时点特征。",
        "controls":"BTC 已知回撤、短期和长周期波动、距减半及历史反弹时间。跨资产佐证须以共同宏观冲击簇计数，不能把资产数当周期数。",
        "falsifier":"用当时能得到的同窗信息控制价格与时间后，位相或风险变化无稳定方向，或移除单一事件/宏观周期即消失。当前样本不足应登记无法识别。",
        "design":"先做长历史跨资产机制或反例情景对照，再看 BTC 的共同窗。预先定义可见成熟、状态转换和非同步，不用事后分期反推宏观边界。",
        "state":"未证，M1 仅接受时点核验和机制设计","evidence":["M1","S1"],
    },
    {
        "id":"H2","name":"BTC 内生估值风险提供价格回撤之外的增量",
        "mechanism":"同一回撤下，存量币成本基底变化可能反映不同程度的估值偏离和持有者压力。",
        "frequency":"跨减半区间的慢状态，日线为观测频率，完整区间作外层比较",
        "observables":"MVRV 或同源直接 Realized Cap 只能占一个链上候选名额。以同源供应、市值、价格版本和截止可见记录支持。",
        "controls":"同钟回撤、历史高点、距减半、SMA/波动、现金或现货简单基线。残差处理仅在训练窗拟合，固定规则后用于测试。",
        "falsifier":"相同回撤与时间环境下增量消失，方向跨区间不一致，或者对孤立大跌事件或阈值过度敏感。",
        "design":"先检查同钟覆盖和回撤重叠区，再选有支持的留一周期对照或反例。保留旧365日结案路径不重开。",
        "state":"归档可描述，真实联合 PIT 时点证据尚缺","evidence":["M2","S2AB","E1","R1"],
    },
    {
        "id":"H3","name":"市场出清与修复区分等回撤下的后续下行风险",
        "mechanism":"成交与资金成本承压后，供求恢复速度可能影响尾部风险和错误回补。",
        "frequency":"已完成 UTC 日线，用于日到季度的交易执行环境；原 M3 30 日风险标签独立保留",
        "observables":"成交额、可证的资金费和已见事件；C1/C2 是既有预注册设计。区分结算、公开、接收、提交与实际可用。",
        "controls":"等回撤、距前高、趋势、纯价格波动，对齐事件确认、流动性与标签成熟。保留原 M3 强基线并精确复用其比较族。",
        "falsifier":"同窗风险指标相对价格/波动强基线无增量，延迟后优势消失，或剔最大事件及最大折后无支持。",
        "design":"只用现有档案可描述记录覆盖、阈值双侧与最大事件贡献。后续获授权且时点和原折门槛均满足后，才做有净化的滚动样本外。",
        "state":"原趋势负增量，C1/C2 尚无效果验收","evidence":["M3","S1","S2AB"],
    },
    {
        "id":"H4","name":"多时间尺度交互提供超越单机制的决策信息",
        "mechanism":"宏观约束长期风险预算，慢估值影响风险偏好，短期出清决定行动节奏。同一状态可在不同相位给出不同约束。",
        "frequency":"以每条机制各自原生时点输入，在共同可证决策原点对齐；不同相位允许冲突和未知",
        "observables":"先登记同窗覆盖与完整单/双/三轴支持。交互项或条件规则仅允许事前登记，未知状态保持显式。",
        "controls":"最强单机制、同资源加性模型、移除单家族、同风险和换手配平。所有比较使用相同配对窗口，控制自由度及比较次数。",
        "falsifier":"相对单机制及加性强对照无增量、方向只在一格/一折成立、等风险后消失，或最大事件剔除后证据消失。",
        "design":"先描述状态覆盖、做只用当时信息定义的压力情景；通过 L3 且双轴同源独立样本足够后，才能申请以预注册集合嵌套比较 L4。",
        "state":"S1 三轴严格联合0；缺样本时明确无法识别","evidence":["S1","M1","M3"],
    },
    {
        "id":"H5","name":"经验证的周期信息改善双账本经济价值",
        "mechanism":"根据风险预算分配新增现金，依约束调节存量，现金等待是可报告的选择。期末财富、尾部风险和成本共同评价。",
        "frequency":"各基线保留原生决策钟，在共同可达标记点计量；外层走步和独立前瞻另行授权",
        "observables":"费用后分段净值、现金、敞口、资金跨期收益、尾损、回撤及换手。",
        "controls":"六类强基线分别在固定资本与持续投入场景应用。等初始资金或等时间表和累计现金流，同市场可达、同实物风险预算，风险配平仅使用训练段。",
        "falsifier":"费用后同风险财富无增量或同收益不能减少风险，硬约束被破坏，或结果依赖单次危机/估计汇率。",
        "design":"只在 L1、L3 和所选机制必要证据都可用之后申请评估。冻结单一主终点、同风险与同收益比较、费用压力、跨折稳健性及独立前瞻前，不执行效果验证。",
        "state":"待从数据与设计阶段独立授权进入验证","evidence":["R1","E1","S1"],
    },
]

LEVELS = [
    ["L1","数据、执行时钟及计算可信","许可、来源版本、时间戳、输入哈希、账本守恒、资源和独立复算；按可见范围计覆盖。","缺字段、历史截止证据、许可证或完整复算时保留缺口；停止正式对应路径。","可复核且拟开展层级所需证据就绪，方可申请L2；描述性可按C级明确限制。"],
    ["L2","周期状态可识别和描述","可重复的事件字典、样本单元、阈值双侧、未知状态、断档、独立事件/周期及反例。","只有事后标签、总量虚增或无合理支持即保留未知；不得对单一失败样本后改门槛。","定义可复核且有可检验反证与同窗控制，方可申请L3。"],
    ["L3","单机制超越强控制","锁定主标签、经济方向与同窗基线，比较新增量；原M1/M3适用门槛、隔离、尾部剔除并行。","证据不足记无法识别；有充分支持而增量失败记反证；修订需新Task。","只允许通过的机制进入交互候选池。"],
    ["L4","联合状态有额外决策价值","相对最好单机制及加性组合的配对同窗增量，控制预算、自由度、换手与比较次数。","同步假设错误、缺同源时点、缺交互簇或增量被最大折/事件驱动时退回最好单机制。","通过后才允许申请联合配置设计的正式实验。"],
    ["L5","经济价值可复核","双账本独立判定，同风险更高净收益或同收益更低风险；跨折/成本/事件稳健，有独立前瞻后方可请求晋级。","净增量未达用户正式批准阈值、尾损/约束失败或证据只来自归档时，不晋级。","独立审阅及另行生产授权；一个账本的结果不能为另一账本补票。"],
]

VALIDATION = [
    ["描述","事件/状态/覆盖计数及反例","C 级归档可在获得后续授权时使用。把事后标签和实时可读变量分开，不作因果或效果结论。"],
    ["探索","匹配机制、留一周期诊断、敏感性、成簇压力","归档或可核历史。比较族和事件定义在运行前登记，所有结果仍为开发证据。"],
    ["正式样本外","原生时钟、walk-forward、purge 哈希及固定比较族","每步先隔离标签成熟区，训练拟合、风险配平、阈值只看过去，应用到锁定的独立验证折。旧见历史不转为未见样本。"],
    ["独立前瞻","冻结后实际接收、决策与成熟记录","事前登记真实获取、时间戳、来源与成本。前瞻窗口从可验证授权及冻结后开始，历史回填保持原等级。"],
]

LEDGERS = {
    "shared":{
        "units":"固定基准货币、同一可成交资产集、可达标记、时间戳和成本表。候选、对照必须在相同配对节点评分。",
        "flow_order":"每个外部入金时点记录 V(t−) 与 V(t+)=V(t−)+F_t，F_t 正为入金负为出金。随后才允许按原生执行时钟下单。同步估值使用共同可得价格；费用、滑点和融资计入内部 P&L。",
        "balance":"普通现货子账 F_t 加到储备；Q_t=Q_{t−1}+交易净数量；B_t=B_{t−1}+F_t+已到账且可证的利息−成交支出−费用−融资；净卖出为负支出。NAV=B+Q×标记价，衍生品按净值/抵押和已入账 P&L 记录，不能重复算名义头寸；跨币种按冻结 FX 汇率。",
        "execution_cost":"分开 fee、滑点、资金费/融资、冲击情景和税费假设（适用时），用同费用表/压力场景。滑点可在成交价或费用项，不能双记。现金收益只给已可用余额，锁定保证金与未投入现金待遇预先固定。",
        "risk_budget":"对总/净名义、最大仓位、杠杆、换手、现金及保证金和尾部风险设置同硬约束。风险匹配中的暴露系数/缩放上限仅用训练段拟合并冻结到验证段。报告测试窗实现的风险偏差；无预先可达的公共预算或者无可用估计时，配对记NA。",
        "unsettled_settings":["确切初始资本与时间表","持仓/杠杆/保证金上限","成本和现金收益假设","风险匹配容忍","同收益比较的训练估计与接受区间","费用后主端点及最低经济增量，需要正式另批"],
    },
    "fixed_capital":{
        "capital":"同一正的初始资金 V0、起止和估值节点，初始款先入共同现金储备，后续净外部流 F_t=0。固定DCA只分期部署同一已入金现金。",
        "decision":"存量目标名义与现金比例可调整，决策始终记录现金、掉期抵押和持仓。所有对照承担相同备用现金收益条件。",
        "primary_candidates":"费用后复利终值与年化收益、最大回撤和预注册风险尺度。候选主量与门槛尚待授权。",
    },
    "staged_contribution":{
        "capital":"各策略逐笔同额同时间 F_t，初始资金相同。未买入资金留现金储备；任何方案不使用未来入金。若分期配置、现金释放与再投入发生，由共同入金计划区分内部调拨。",
        "decision":"新增资金安排与仓位再平衡分别登记；持仓变化来源于现金进入及内部交易，不能把新增本金算投资收益。",
        "primary_candidates":"同出资计划的费用后终值和终值差，以及消除外流效应的时间加权收益。现金流收益率作为独立视角与辅助诊断。",
    },
    "metrics":{
        "TWR":"各外部资金流之前用标记 V−，流后用 V+ 断开子段；累乘每段末 V− 除以该段初 V+。资产费用留在子段收益。分母不为正报告NA。",
        "CAGR":"用各账本自己的正净值时间加权指数。start/end 同口径，按 365.25 日年化，终值低于零或时段不足按事前规则NA，不混入出资毛值。",
        "Sharpe":"在预定共同日历上取净值指数的单期收益减同口径无风险收益，样本均值除以样本标准差，乘根号每年固定观测数。零方差或频率不足NA，保留现金收益和风险率来源。",
        "MDD_and_Calmar":"TWR指数历史峰谷最大回撤取 1−当前值/此前峰值的最大值。Calmar等于同窗的净年化收益除以正MDD。MDD为0或年化不可定义时NA。",
        "tail":"用同频资金流调整后收益的负值作损失。ES 指预先登记分位以上尾部损失的平均值，记录分位、插值、样本数及不足NA，包含成本压力。",
        "turnover":"总绝对成交名义额除以同窗平均前交易净值。披露分子是否含双边以及成本压力。外部流量和标记上涨不算成交。",
        "money_weighted":"XIRR 用真实入资日期的投资者负现金流及出金/期末价值的正现金流求年化方程。多根或无唯一可解释根报告NA。",
        "cash_and_exposure":"披露现金率、净/总名义、峰值敞口、资金费、实际匹配风险及可用样本。终值、尾损、MDD、换手和收益调整分别报差值。",
        "economic_decision":"等风险比较净收益或相同收益比较风险均需同起点、成本及公共支持区。主路径、容忍、最低经济增量及统计比较族待批准。严守已冻的旧5%获益门槛仅在适用的M3正式机制检验生效。",
    },
    "discussion_thresholds":{"status":"PENDING_APPROVAL","items":["Calmar +15%","Sharpe +10%"],"effect":"讨论值，未生效；不转用到旧检验。"},
}

BASELINES = [
    ["Buy & Hold","首个可成交点以允许风险预算一次部署，持有同一BTC或冻结对应资产；闲置现金照章。","每笔外部流量到达后按事前固定比例立刻投资；原有仓位持有，起始与持续流分别登记。","与候选采用同费率、共同市场和敞口上限。"],
    ["固定金额 DCA","在预定期限/日历分批分配现有资金，同初始资金额和现金权益，其余留在储备。","统一到账日与固定投入计划。遇非交易日顺延规则固定，绝不透支。","两账本都记录可用款不足时按固定规则缩减或等待。"],
    ["回撤动态 DCA","只按已知历史高点的回撤分档调节每期部署；未花款留现金。","按同回撤函数调节新现金和允许的储备部署，不改外部日期或总投入。","档位训练和冻结须在测试前，禁止使用未来峰值。"],
    ["时间周期 DCA","只用已发生的日历或经当时已知的减半锚点，按冻结相位分配既有资金。","以同一日历相位决定投入节奏，累计外部出资等同其他方法。","time-only 对照不导入第三类价格、宏观或修复指标。"],
    ["波动率动态仓位","用已完成同频市场收益估计波动，按训练固定目标缩放，接入同持仓/换手/现金硬约束。","在各同额外部现金流节点后沿用同波动目标和风险预算。","估计窗、最小样本、波动为零/缺失规则、放大上限全部在训练固定。"],
    ["Z2 v1.3.0","指定只读研究基准 z2@1.3.0。使用其原生 UTC 20:00 加密日线及下一根合规日线，原有外层共同结算与袖套保持独立。","暂无已验证原生新资金适配。仅事前授权的独立注资适配器经复核后做公平配对；否则记NA，不挪用固定资金曲线。","记录原始变体、代码、账本版本与成本路径。混合资产的组合Z2为配对共同账本参考；不能当成BTC单资产同暴露模型。独立报告可复核加密袖套，资产集或共同钟不兼容时降为背景比较。"],
]

ROADMAP = [
    ["H1","冻结的历史宏观发布档、BTC配对收盘","只验历史可见性与描述/情景","共同完整宏观周期0，M1正式至少2；宽资产多图不能增加独立宏观周期","先定义已知发布时间、对照、反例并做纸面设计。仅对可解除关键歧义的日历来源另行立项。"],
    ["H2","现有归档价格、回撤与同源 MVRV","C 级归档可描述；严格A/B共同0","同源直接成本未获合格历史；四差异2022-09-09至12；单一链上预算；R1真实入场BLOCKED","优先现有最少变量的覆盖与冗余描述。S2-E2继续暂缓。采购或UTXO原型不是流程先决，只有击中证据缺口且获批才开启。"],
    ["H3","现有报价、合约资金费、事件登记","历史 C 级探索依据原钟和强基线","Binance联合归档2324/76/1，父样本2342/77/1；60%深跌350/14，删最大事件5，删最大折0；趋势负增量不抹除","优先完成分层和反例预注册。只有同版可见性与独立样本过门槛才申请正式比较。"],
    ["H4","已见状态与事件对照","仅描述交叉支持与假设冲突","按 S1 三轴严格共同0，探索独立验证尚无；配对资产不能代替独立事件","先在 L3 核对一条机制。仅穴位缺证对决策价值重要且能落实时增补。"],
    ["H5","现有账本代码、价格和只读 Z2 基线","只设计改进和适用判断","双账本未运行，训练风险配平尚未冻结，独立前瞻0","先批准阶段、主端点、风险、成本与预算配对。再评估是否具备正式样本外和单独的前瞻条件。"],
]
INHERITED = {
    "legacy_365d":"CLOSED",
    "M1_formal_min_complete_macro_cycles":2,
    "M3_original_formal":{"minimum_separated":32,"minimum_complete_folds":2,"minimum_economic_increment":0.05,
                         "multiple_comparisons":"original Holm family","block_bootstrap_replicates":499,
                         "minimum_block_days":30,"min_share_positive_folds":0.60,
                         "must_pass_max_event_removal":True,"must_pass_max_fold_removal":True},
    "actual":{"AB_joint_origins":0,"independent_forward":0,"macro_joint_complete_cycles":0},
    "conditional_ceiling":{"BTC-REF":[3544,116,2],"Binance":[2173,71,1]},
    "conditional_units":["可评分原点","分离标签","合格完整折"],
    "archived_binance":{"joint":[2324,76,1],"parent":[2342,77,1],"deep_side":[350,14],
                        "after_max_event":5,"after_max_fold":0},
    "R1_real_utxo":"BLOCKED","E2":"DEFERRED",
    "scope":"旧门槛只适用于原正式研究。更换目标不自动解冻。C级已见历史仅在另行授权后用于描述/探索。",
}
NEXT = {
    "proposal":"待批 v4.2-M1 描述性状态覆盖和反例登记，优先一个机制及一个明确资料窗，保持 UTC 信号和样本单元。",
    "value_order":"先写同窗、共同可见与事件计数设计，随后描述冻结资料的等回撤反例。若现有价格归档已足以证伪，避免额外采购。数据补齐以能解除可识别性约束为条件。",
    "entry":["Planning 与用户先批准一个机制、基线、归档适用范围、资产、时间窗、状态阈值及终止标准。",
             "冻结交易时钟和版本控制，注明旧见历史及共同经济冲击簇。未取得相应时点资格前不得转正式效果。",
             "数据、前瞻、正式资金配置试验分别另行授权。仅现阶段 Task 已运行。"],
    "stop":["无同窗支持、阈值两侧无多事件、极端事件剔除后不足或授权不明确时停止对应研究。",
            "正式目标与正式阈值的批准缺失保持待定；不改变365日结案、M1/M3门槛和现有生产策略。"],
    "next_task":None,
}

REFERENCES = {
    "M1":"crypto-v4-m1-macro-clock-and-mechanism.review.v1.json",
    "M2":"crypto-v4-m2-btc-reset-description.review.v1.json",
    "M3":"crypto-v4-m3-recovery-clock-preregistration.review.v1.json",
    "S1":"crypto-v4-1-s1-historical-scenario-review.review.v1.json",
    "S2AB":"crypto-v4-1-s2-ab-evidence-rebuild.review.v1.json",
    "E1":"crypto-v4-1-s2-e1-pit-source-feasibility.review.v1.json",
    "R1":"crypto-v4-1-s2-r1-local-input-feasibility.review.v1.json",
}


def read_design_inputs(inputs):
    task=json.loads(inputs.fixed(TASK_COMMIT,TASK_PATH,"Planning 正式 M0 Task"))
    obj=json.loads(inputs.fixed(OBJECTIVE_COMMIT,OBJECTIVE_PATH,"Planning 正式 Objective v4.2"))
    validate("task",task)
    validate("objective",obj)
    if (obj["objective_version"]!=task["objective_version"] or obj["project_id"]!=task["project_id"]
            or obj["author"]!="chatgpt-planning" or task["author"]!="chatgpt-planning"):
        raise ValueError("objective and task identity differs")
    by_file={}
    for link in task["source_refs"]:
        commit,path=link.split("/blob/",1)[1].split("/",1)
        content=inputs.fixed(commit,path,"Planning 冻结依赖")
        by_file[Path(path).name]=(link,json.loads(content))
    refs={}
    for key,filename in REFERENCES.items():
        link,review=by_file[filename]
        validate("review",review)
        if review["verdict"]!="ACCEPTED":
            raise ValueError(f"Source has unexpected disposition {key}")
        refs[key]={"ref":link,"review_id":review["review_id"],"verdict":review["verdict"]}
    return task,obj,refs


def capture_local(root,out):
    inv={}
    for path,purpose in LOCAL_SOURCES.items():
        p=root/path
        try:
            raw=p.read_bytes()
        except OSError as error:
            raise ValueError(f"required local read-only source unavailable: {path}") from error
        inv[path]={"sha256":sha(raw),"bytes":len(raw),"purpose":purpose}
        if path=="internal/saas/researchauto/assets/z2.json":
            z=json.loads(raw)
            native={k:z[k] for k in ("id","baseline","data_mode","data_version","evidence_grade")}
    if native["baseline"]!="z2@1.3.0":
        raise ValueError("recorded Z2 research baseline changed; verify native scope")
    with out.open("xb") as destination:
        destination.write(document({"records":inv,"z2_archive":native}))


def build(local_capture,out,code):
    inputs=Inputs(Path("."))
    task,obj,refs=read_design_inputs(inputs)
    if ([h["id"] for h in HYPOTHESES]!=["H1","H2","H3","H4","H5"]
            or [r[0] for r in LEVELS]!=["L1","L2","L3","L4","L5"]
            or len(VALIDATION)!=4 or len(BASELINES)!=6
            or not all(set(h["evidence"])<=set(refs) for h in HYPOTHESES)):
        raise ValueError("design coverage differs from Task")
    for h in HYPOTHESES:
        if not all(h.get(k) for k in ("controls","falsifier","design","observables")):
            raise ValueError("every hypothesis requires observables, controls and falsification")
    raw=local_capture.read_bytes()
    inventory=json.loads(raw)
    sources=list(inputs.pinned.values())+[{
        "ref":f"{GITHUB}{code}/{local_capture.as_posix()}",
        "sha256":sha(raw.replace(b"\r\n",b"\n")),
        "scope":"冻结的本地文件哈希与 Z2 研究基准元数据，Git LF 字节",
    }]
    source_index={k:v["ref"] for k,v in refs.items()}
    objectives={
        "formal_objective":obj,
        "decisions":[["新增资金","在日期和总量相同的外部投入下，决定立即部署、暂留现金或依预算分期。"],
                     ["存量配置","在同一资金和执行约束下，决定已持风险资产的目标敞口、减仓与再部署。"],
                     ["储备与风险预算","用明确现金及保证金分账约束两类决策；边际调拨共用风险约束。"]],
        "mechanism_roles":[["宏观（多年）","调节慢风险预算及结构假设"],
                           ["BTC 内生（数年）","形成可验证的慢估值风险状态"],
                           ["市场修复（日/月/季度）","决定是否等待、确认及执行节奏"]],
        "hypotheses":HYPOTHESES,"source_index":source_index,
    }
    tiers={"levels":LEVELS,"validation":VALIDATION,"inherited":INHERITED,
           "leakage_controls":["所有源版本必须不晚于决策截止；原生Z2 UTC20与研究日次日00:15不合并。",
                               "标签结束并实际成熟之后才用于训练；外层划分按最大持有/标签时距净化并隔离。",
                               "以前参与任何探索或参数选择的历史仍为开发样本，前瞻从正式冻结后真实接收开始。",
                               "按不重叠事件、完整市场或宏观周期计数；相关资产和重叠日期不创造独立观测。"]}
    ledgers={**LEDGERS,"baselines":BASELINES,"baseline_fields":["强参考","固定资本用法","持续投入用法","共同约束与不适用"],
             "native_z2_archive":inventory["z2_archive"],"local_sources":inventory["records"]}
    gaps={"hypothesis_data_matrix":ROADMAP,"fields":["假设","最小来源","现有等级与用途","独立支持及风险","成本和研究价值顺序"],
          "closure":INHERITED,"references":source_index,"next":NEXT}
    design={"objective-and-falsification":objectives,"success-and-evidence-tiers":tiers,
            "dual-ledger-and-baselines":ledgers,"data-gaps-and-roadmap":gaps}
    if set(design)!={e["experiment_id"] for e in task["experiments"]}:
        raise ValueError("Design experiment list differs from Planning's Task")
    manifest={"sources":sources,"data_window":"M0设计引用固定评审和少量本地代码/规则元数据，没有读取新增行情。",
              "assets":["BTC and existing Z2 baseline context"],"visibility":"设计交付。资料等级与批准边界保留。"}
    command=f"python -B -m research_hub.v42_m0_design pack <empty-output-dir> --code {code}"
    caveats=["设计不包含收益或风险实验。讨论阈值及风险预算取值待后续授权冻结。","本地架构和 Z2 用哈希绑定；独立审阅需同一批准视图复核原字节。本次核实的是归档研究基准元数据。",
             "现有绝对样本、资产维度和旧见历史不能补出独立整周期。A/B、共同时点及前瞻缺口保持。"]
    record={**{k:task[k] for k in ("protocol_version","project_id","task_id","task_version")},
            "run_id":RUN,"code_commit":code,"data_manifest":manifest,
            "experiment_results":[{"experiment_id":e["experiment_id"],"outcome":"完成设计与冻结证据核对",
                                   "metrics":design[e["experiment_id"]]} for e in task["experiments"]],
            "baseline_results":["登记六类强基线与两个资金账本，不报告收益表现。原M1和M3门槛及负面证据保留。"],
            "failed_experiments":["历史A/B共同、完整宏观共同周期及独立前瞻均为0。真实UTXO原型仍BLOCKED，S2-E2暂缓。"],
            "robustness_results":["计划同窗、等资金、训练期风险配平以及原生钟；事前登记缺失与最大事件/折敏感性。"],
            "limitations":caveats,"evidence_refs":[s["ref"] for s in sources],"reproduction_command":command}
    buf=io.StringIO(newline="")
    w=csv.writer(buf,lineterminator="\n")
    w.writerow(("item_type","item_id","status","detail","linked_evidence"))
    for h in HYPOTHESES:
        w.writerow(("hypothesis",h["id"],h["state"],json.dumps(h,ensure_ascii=False)," ".join(source_index[x] for x in h["evidence"])))
    for level,title,support,failure,advance in LEVELS:
        w.writerow(("level",level,title,json.dumps([support,failure,advance],ensure_ascii=False),""))
    for title,method,policy in VALIDATION:
        w.writerow(("validation",title,"DESIGN",json.dumps([method,policy],ensure_ascii=False),""))
    for title,a,b,control in BASELINES:
        w.writerow(("baseline",title,"REFERENCE",json.dumps([a,b,control],ensure_ascii=False),""))
    for row in ROADMAP:
        w.writerow(("data_gate",row[0],"NO_EXPANSION_AUTHORIZED",json.dumps(row[1:],ensure_ascii=False),""))
    readme="""# BTC v4.2-M0 目标与机制验证设计

正式目标是可验证的动态资金配置经济价值。新增投入、存量敞口及现金风险预算进入同一决策约束，经济比较使用两本独立资金账。本轮交付五个可反驳机制、五级晋级标准、四种验证阶段与六类同窗基准。

固定资本与持续投入分别计算，同金额、同时点和同资源公平对照。Z2 v1.3.0 保留原生时钟，持续投入适配缺证时标 NA。

当前历史 A/B 共同原点、合格宏观共同周期与独立前瞻均为 0。原365日结案、M1/M3门槛及负面证据继续生效。

[设计矩阵与公式](results.json) · [逐项证据](evidence.csv) · [正式任务](protocol.json) · [清单](data_manifest.json) · [复算](reproduction.md) · [限制](limitations.md) · [账本](research_ledger.md)
"""
    repro=f"""# 复核

签出 {code}。使用冻结的本地引用哈希与 Git 文件生成证据包。

    {command}

如需在资产所在本机只读核对 Z2 研究登记与三个设计文档，可另行生成同结构元数据。对比源文件哈希和研究版本。

    python -B -m research_hub.v42_m0_design capture H:/Quant <new-capture.json>

复核包验证任务与目标版本、五条假设、覆盖级别、六类基线和证据链接。执行器只生成验证方案和八文件，不运行市场模拟。
"""
    ledger="""# 研究账本

M0交付设计。H1–H5尚未完成v4.2正式验证。旧负面结果保留，S2-R1真实原型入场BLOCKED，S2-E2继续暂缓。

下一步建议仅申请一个明确机制的描述性覆盖与反例登记。证据成熟、阈值与资金风险预算审批等均先于后续正式任务。Calmar +15%和Sharpe +10%为讨论项，未生效。策略、数据获取与前瞻各需正式任务。
"""
    files={"README.md":readme.encode(),"results.json":document(record),"protocol.json":document(task),
           "evidence.csv":buf.getvalue().encode(),"data_manifest.json":document(manifest),
           "reproduction.md":repro.encode(),"limitations.md":("# 限制\n\n"+"\n".join(f"- {v}" for v in caveats)+"\n").encode(),
           "research_ledger.md":ledger.encode()}
    sealed,_=bundle(task,files,seal=True)
    out.mkdir(parents=True,exist_ok=False)
    for filename,value in sealed.items():
        (out/filename).write_bytes(value)
    print(json.dumps({"hypotheses":len(HYPOTHESES),"levels":len(LEVELS),"validation":len(VALIDATION),
                      "baselines":len(BASELINES),"ledgers":2,"frozen_sources":len(sources),"status":"DESIGN_ONLY"}))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    commands=p.add_subparsers(dest="mode",required=True)
    live=commands.add_parser("capture")
    live.add_argument("workspace",type=Path)
    live.add_argument("out",type=Path)
    pack=commands.add_parser("pack")
    pack.add_argument("out",type=Path)
    pack.add_argument("--code",required=True)
    a=p.parse_args()
    if a.mode=="capture":
        capture_local(a.workspace,a.out)
    else:
        if subprocess.check_output(["git","rev-parse","HEAD"]).decode().strip()!=a.code:
            raise ValueError("use pinned code")
        build(Path("research_hub/v42_m0_local_evidence.json"),a.out,a.code)
