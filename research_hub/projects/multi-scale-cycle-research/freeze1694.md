# EA-MONEY-CREDIT 1.2 · 两条数量路径的核对

发现了家庭贷款信息对企业借款、M1 对家庭的局部增量。冻结两条关系全部 1、3、6、12 个完整经济月，保留全部失败和个位数分离支持。独立复核只读 r1688/sources.csv、r1682/inputs.csv 标明的 .local/monetary1681 原始 PDF、HTML 与 r1681/calendar.csv 的日期，不能读本次计算结果。PDF 以系统 Python pypdf 或 pypdfium2，HTML 可用标准库，系统 Python 有 numpy。review1694.py 以系统 Python 运行。

输入为 2016-06 至 2026-10，125 份月报。每月四项 M3、M1、HH（家庭贷款）、NFC（非金融企业贷款）的当月年增速与同版所述前月年增速，单位百分点。注意上月数字可能重述，unchanged 用当期同比，忽略 revised from 后的原数字。严格同版变化为当期减同版前月，保留小数五位。只读原文确认，哈希校验。r1694/independent_inputs.csv 列 period,day,axis,current,prior。发布日期直接按原件落款，日期与目录不同单报。无其他来源。

两类 source,target 分别为 HH,NFC 与 M1,HH。每份报告发布日期 day 所在自然月加 h=1、3、6、12 个月（不能用报告指向的经济月份加 h）确定未来经济月 month。取该目标月报告的 day 为 mature，该月报告目标变量 current 减当前报告目标变量 current 为 truth。仅保留目标报告已经实际存在的行。各组单独扩窗，训练同一组中 mature 严格早于当期 day 的原点全体，至少 24 个，重复目标保持相同权重。zero 为零，U 为历史训练 truth 均值，carry 为本次目标同版月变化。S 用目标当月同比与同版月变化，C 用除来源轴以外的三组变量各两列。Sx 在 S 上加入来源两列，Cx 取全部四项，均训练内总体标准差标准化，截距不罚，岭 4。r1694/independent.csv 列 source,target,h,day,month,mature,n_train,truth,zero,U,carry,S,C,Sx,Cx。month 为 YYYY-MM，日期 ISO。

按 mature 年份聚类的平方误差差额（对手减扩展）：Sx 对 S、Cx 对 C、Cx 对 zero、Cx 对 U、Cx 对 carry。每种组合、每个块长重置 numpy default_rng(20261216)，99999 行 ceil(年数/块长) 列起点在 [0,年数) 的整数，按块长 1、2 连续循环年扩张，逐行截到年数。重抽年度差额合计除以抽中原点总数。p=(1+重抽均值至少原差额均值两倍的次数)/100000。输出 r1694/independent_tests.csv，列 source,target,h,model,ref,block,n,p。48 个问题×五对×两块长共 480 倍校正。原支持、稳定性和基准条件不改变。
