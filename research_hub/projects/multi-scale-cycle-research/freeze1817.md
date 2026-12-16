# US-BEIGE-GROWTH 1.1 · 同一截止月、不同增长起点

同一份资料对截至次月的三月工业变化有较大的探索改善，与完全未来单月预报可能不同。固定 ending（三期）和 future（一期）全、全国两文本口径，保留语义不足与稀疏判决。独立仅使用 r1807/sources.csv、r1807/sentences.csv.gz 的逐主题方向标记，r1073/states.csv 原始四轴信息与 r485/inputs.json 及其 ipt 对应的费城联储原始月度档（.local/spf426 或从 yoy490.py 定位）。不看 R1808–1816 表或主程序。无需重新解析语句。独立 review1817.py 用项目 Python，输出 r1817/independent.csv、r1817/independent_tests.csv。目录名 r1817 独立核对与 get1817.py（后续 CFNAI 工具）无关。

每份报告 code 与实际 day 取自 sources 表。非展望 expect=0 主题 activity 的已匹配 sign 取均值为 signal，mode=all 全用，mode=national 只取 section=national，零纳入分母，未匹配排除，不存在则该原点排除。按 r1073 的 credit=2，I 和 P 选报告实际发布日期所在月份月初严格以前最后一行（防止月底的档案被过早使用），M、C 用报告日及以前最新行；每轴必须 valid 且 initialized，缺失不可往前跨。I_wait 为报告日距最新 I 的自然日差；C_wait 同理。

设 t 为褐皮书公开日 origin 所在月。两目标终点都是 u=t+1 个经济月。要求 t 和 u 在 r1073 的 I 均为 valid，取 ipt 实时档中 t+2 发布月份的列，mature 记 t+3 月第一日。期名为 yyyy-mm，列 IPT 两位年 M 不补零月份。truth 为 100 倍自然对数比，分子 u，分母 ending 用 u−3，future 用 u−1。carry 为最新 I 值分别乘 1、1/3，U 为训练目标均值，zero 固定零。

按 kind、mode 分开扩窗，最低 36 个 mature<origin 的严格成熟标签。S 为 I 的 value、phase、I_wait；C_model 增添 P 的 value，M 的 value、phase，C 的 value、C_wait。Sx、Cx 各加 signal。总体标准差标准化（小于 1e−12 置一）岭 4，截距不罚。r1817/independent.csv 表头 kind,mode,origin,mature,n_train,signal,truth,carry,zero,U,S,C_model,Sx,Cx。按 origin 年聚类，对 Sx→S、Cx→C_model、Cx→U、Cx→carry、Cx→zero、Cx→Sx 的损失差（右减左平方误差）检验。每组每对每块长重置 numpy default_rng(20261216)，99,999 行 ceil(年数/块长) 列整数起点范围 [0,年数)，连续循环 1、2 年块逐行截到原年数，重抽年度差额合计除以抽中总条数。p=(1+重抽均值至少原均值两倍次数)/100000。r1817/independent_tests.csv 列 kind,mode,model,ref,block,n,p。固定 6 个时距问题×2 种文本×6 对×2 块长=144 倍校正，原支持、语义与窗口限制保持。不得因混合期改善而提升完全未来模型。
