# LOAN-SURVEY-QUANTITY 1.1 · 银行标准对后半年数量的支持复核

冻结 R1309 的工商业贷款余额、12 个月累计、同一起点未来第 7–12 个月两个目标，单独检验标准，基线含当期需求。八年、60 次、20 个完整不重叠期间及发布档从头训练门槛维持，支持不足仍是 BLOCKED。无新样本。独立复核价值在于排查时序和增加一整个季度信贷周期的删项。无需计算资产或优化。不得读取 R1304–09 输出或主程序（quantities1305、quantities1309），只读 design1304.md 和以下早期材料。

从 R1003/calendar.csv 有 known 的公告与 R1004/vintages.csv 的 usable 行按 quarter 对齐，当前及前一季度必须均有 known 和可用数值。t 为公布年月，不能用同季末，上一报告必须严格连续。上游 r1190/inputs.csv 以 origin=t 提供 I、P、M、C、spread、slope、history 六个控制及档案分组，六列缺一不用。银行类列须从 month437 的 archives、monthly、Extension 和 urls 配 r437/months.csv 摘要重建，参照 R437 月版定义，排除名称含 rev 的修正档和 2026-10 之后版本。BUSLOANS、M2SL 以 100 乘自然对数，两端之差四舍五入到小数点后 10 位，须整段无缺月。t−1 版中最后使用 e=t−2，最近、此前三个完整月变化是 e 减 e−3、e−3 减 e−6。标签为 t+13 单版 t+12 减 t+offset（offset 为 0 或 6），另等至 t+14 月末确认为成熟。延续对照为 e 减 e−(12−offset) 同一版历史变化。用 2026-11 月末及以前成熟标签。

只用严格早于当前 origin 成熟的原点训练，最少 24 个。sample 为 all、published 两组，后者先筛 history=published 再从头训练。S 的输入依次为贷款余额前三月变化、再往前三月变化、上一期标准、上一期需求、当期需求。C 在当期需求之前增加 M2 最近三个月变化、I、P、M、C、spread、slope。Sx、Cx 对应在当期需求之前再加当期标准。标准化取训练均值总体标准差，小于 1e-12 改为一，截距不罚，岭 4。U 为训练均值。比较独立输出 r1310/independent.csv 的 offset,sample,origin,start,end,mature,last,n_train,supply,demand,y,hold,U,S,C,Sx,Cx 列，日期用 YYYY-MM，start=t+offset+1，end=t+12，last=训练最后成熟月。

在可评分路径上按发布日期顺序形成连续同符号标准段，季度不连续、符号变化、零都要断开，零值各自独立。对同一路径的固定预测，只剔除一个完整同号段的全部原点，其余日期不重训。另逐一删除原点起连续 4 个季度的评分，按季度编号而非行号，窗口截于最后一个原点。每一次删除后对 S、C 分别计算 1−加项 MSE/基线 MSE。输出 r1310/independent_drop.csv 的 offset,sample,rule,from_month,through_month,removed,S_gain,C_gain。rule 为 run 或 year4，from_month 和 through_month 为实际被删除原点的首末月，截尾窗口仍保留。独立仅检验历史支持和敏感性，未通过原门槛不得升级。若意外通过所有基础门槛必须继续冻结新增推断。
