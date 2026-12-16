# ECB-REFERENCE-TURN 1.1 · 年期增长和减速识别独立复核

R1543 中一年、两年实际 GDP 同比预期对增速放慢、转向判断有较高正确率，冻结两个期限。只核验已见调查历史，不把未来参考值冒充官方首报。独立仅用 r1522/sources.json 与 .local/spf1522/SPF_microdata_by_variable.zip 的原始相对文件 0_Round_dates.csv、3_RGDP.csv，验证 sha256；不读主代码与 R1541–46 计算表。禁止解压归档中的绝对路径或发布个体预测。仅用 table_name=Point，forecaster_id=ECB 的 Q_REFERENCE 为当时提供的参考值，AGG 的 Q_YEAR_1_AHEAD、Q_YEAR_2_AHEAD 为预期。只用有 publication_date 的调查，按同一个 target_period 严格匹配其后 ECB 参考行。目标成熟日在该参考行所属调查公布日。参考日不以调查开始替代。

模型为本次 AGG 预期。以调查公布日起有时序的参考值均值、参考值中位数、当时最近同比速度 hold、固定 2% 增长的简单均值回归对手、所有数值 ID 在该轮对同一预测期的专业中位数作为强对照。历史均值与中位数只取当前公布日严格以前且 publication_date 非空的参考调查，至少 8 个。另用训练已成熟的相同期限的目标值估计基线 S 和 C。S 以当前可见的参考增长 hold、相对前一经济季度的同比变化；C 再加此前 4 个相邻季度的参考增长均值（含本次）、本次已知同比增长减四个季度前的同比增长。只用真实相邻参考季度及更早调查，必须公布日不晚于当前日。本次 AGG 的同期限数值加入 S、C 形成 Sx、Cx。所有模型按相同输入与对照完整原点评分。最少 24 个具备上述输入且有历史 8 个参考值的同期限训练，训练 mature 严格早于 origin。训练内总体标准差小于 1e−12 改一、岭 4 截距不罚。

输出 r1546/independent.csv，列 period,h,origin,target,mature,last,n_train,hold,previous,y,forecast,vote,mean,median,fixed,S,C,Sx,Cx。period 是调查季 YYYYQn，target 是目标季度，h 为年数 1、2。origin 和 mature 分别为预测和目标参考值的调查发布日期；last 为训练最后成熟日期，三个日期 YYYY-MM-DD。previous 是 hold 前一个季度的参考同比。vote 表示当期数字 ID 参与者预测中位数，fixed=2.0。

对每期限直接 forecast 分别比较 hold,mean,median,fixed,vote,S,C，另比较 Sx 对 S、Cx 对 C，共 9 对。只对相同数据按年份聚类平方误差差值（对手减预测）。按目标的 4 位年度分组，按年顺序对每组误差差值的和、个数做 1 和 2 年长度的循环块，分别重置 numpy default_rng(20261216)，99999 行，起点为 ceil(组数/块长) 个 [0,组数) 整数，拼接截尾到组数，抽样均值用本次全部抽中误差差额的和除以实际抽中目标点数。p=(1+重抽均值至少原均值两倍次数)/100000。r1546/independent_tests.csv，列 h,model,ref,block,n,p。model 为 forecast、Sx 或 Cx；n 为评分原点数。两目标轴×两期限×9对×2块长=72，校正 p 均须≤0.05。方向诊断由主程序另核，以严格低于 hold 为放慢，(y−hold)×(hold−previous)<0 为终点反向，分别比较 forecast、vote、mean、median 和 fixed。不能把终点反向当作提前锁定第一次转向日期。每期限至少 60 个评估、12 个目标年、20 个公布至成熟完全分离窗口，主组和模型都须通过并胜额外对照。既有 R1543 历史描述不变。
