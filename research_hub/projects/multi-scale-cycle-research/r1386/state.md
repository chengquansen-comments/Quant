# R1386 · 内部估计、公布日历和公开版本

[设计](../design1386.md) · [档案及指纹](sources.json) · [50 季核验](quarters.csv) · [公布与内部日历](schedule.csv) · [ALFRED 日期](calendar.csv)。[亚特兰大联储的说明](https://www.atlantafed.org/research-and-data/data/gdpnow)指出早期档案在模型正式公开前。本组仅使用 TrackingArchives 从 2014Q2 开始的记录作核对。该表与 ContribArchives 共 1,909 个同日同季估计，总值最大差约 0.000031 个百分点，消费、投资、政府和净出口贡献的和与贡献表总值相符。不能据此断定每一个模型日期都公开了数值。安排表内 12 月 15 日以后的条目均为待观察。

[初次取数诊断](retrieval_probe.csv)留存九组校验失败。ALFRED 起始日若在季度中，返回日期可能落在该季度首日，早于请求的自然日。现明确以五个季度前的季初取档，仍要求所有观察日期不超过当时截面日期。
