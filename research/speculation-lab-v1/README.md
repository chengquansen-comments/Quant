# 投机实验室 · 交易方法研究手册 v1.0

[阅读 40 张中文知识卡](digest/handbook.md) · [按主题浏览 124 期常规视频](digest/episodes.md) · [下载交互研读版](digest/Speculation-Lab.html) · [结构化证据与统计](digest/research.json)

研究对象是中文主频道 [投机实验室 / Speculation Lab](https://www.youtube.com/@speculation)。点击 GitHub 上 HTML 文件右上角的 Download raw file，保存后用浏览器打开。研读版可按主题、人物、术语搜索，选任意两张卡并排阅读，或沿上传时间回看原片。

## 一条贯穿各期的阅读顺序

频道用同一套语言讲述许多交易员的经验。不同交易员对行情、时间、资金约束的假设差异很大。整理时沿用频道早期的交易系统清单，把后续案例拆成七个问题。下表是整理者的研究框架。

| 问题 | 对读时要核对的证据 | 原片 |
|---|---|---|
| 在什么市场里观察？ | 趋势、区间、事件冲击和极端波动各有什么前提 | [交易系统清单 · 00:11](https://www.youtube.com/watch?v=dOoDBhX9sx8&t=11s) |
| 什么标的能够参与？ | 当时的强弱排名、日均成交额和下一次财报时间 | [Qullamaggie · 01:56](https://www.youtube.com/watch?v=8xEw0IlH5O8&t=116s) |
| 价格到了哪里？ | 观察区间从何时开始，支撑和成交量分布如何形成 | [成交量分布 · 01:22](https://www.youtube.com/watch?v=wImxox0QYm8&t=82s) |
| 什么时候算确认？ | 提示出现、条件确认、允许成交分别在哪根 K 线 | [半神 MACD · 06:32](https://www.youtube.com/watch?v=BnwF-ggV-aY&t=392s) |
| 什么情况下放弃？ | 价格重新回到区间、结构失守、事件窗口过期 | [财报漂移 · 06:04](https://www.youtube.com/watch?v=lRWeCXedxEM&t=364s) |
| 损失按多少本金计算？ | 交易子账户、全部净值、实际杠杆、可动用现金 | [分仓案例 · 06:07](https://www.youtube.com/watch?v=0HmddXBIZU0&t=367s) |
| 是什么贡献了结果？ | 比较替换入场、保留退出、加入成本和匹配持仓时间的结果 | [外包线重测 · 04:44](https://www.youtube.com/watch?v=3Fxp9ZWWD3A&t=284s) |

## 最值得交叉检查的四处差异

**收益来自信号还是退出？** 外包线节目把首次盈利退出与较宽止损配对。2025 年就提到这种不对称，2026 年又给出替换入场的对照，并承认旧版入场当天漏挂止损。旧成绩复现、修正错误后的结果、判定入场有无增益，应分别记录。 [早期解释](https://www.youtube.com/watch?v=dupK4CXT7tU&t=418s) · [实现缺口](https://www.youtube.com/watch?v=3Fxp9ZWWD3A&t=243s) · [对照组](https://www.youtube.com/watch?v=3Fxp9ZWWD3A&t=284s)

**“突破”二字没有规定方向。** 价格越过价值区，回踩后再次向外推进，是趋势延续情景。越界后回到区间并向内推进，是均值回归情景。两者都可能观察低成交量节点，区别在之前的价格路径与适用时段。 [趋势案例](https://www.youtube.com/watch?v=EucLjn0Wdnw&t=163s) · [回归案例](https://www.youtube.com/watch?v=EucLjn0Wdnw&t=332s)

**同名指标可能在数不同的东西。** 半神 MACD 的“三”指同一指标连续三个峰谷，David 案例的“三”指 MACD、RSI 和成交量三类背离证据。它们的确认方式、仓位逻辑和价格目标也不同。 [柱谷计数](https://www.youtube.com/watch?v=BnwF-ggV-aY&t=128s) · [多项证据](https://www.youtube.com/watch?v=80Opy64nU8E&t=82s)

**重测结论要保留日期。** 早期枢轴点节目在 BTC 十五分钟图上举例。2026 年回顾称自 2025 年起重测约九十笔，合计亏损，明确建议停用那一条回踩用法。两期口述没有完整展示同一份代码，结论限于节目所述条件。 [原先规则](https://www.youtube.com/watch?v=FseZ57hxtPI&t=307s) · [后续修正](https://www.youtube.com/watch?v=XGprSA41GNA&t=573s)

## 证据和复现

知识卡从 45 期重点节目中选取 130 处时间点，人物观点按频道的转述标记。节目宣称的业绩、人物身份和测试结果没有做独立审计。每张卡的复核方法是整理者提出的检验问题。样本单位为视频，合集与剪辑可能重复相同案例。当前版本没有实施交易策略或运行投资回测。

- [采集与进度逻辑](collect.py) 处理主频道目录，按视频 ID 断点保存。优先选择中文轨。会员条目保留目录状态，遇到 HTTP 429 暂停。
- [研究卡源文件](notes.py) 和 [逐期导读](guide.json) 定义主题、文稿主分类、案例解读和原片时间点。
- [离线构建脚本](build_lab.py) 与 [阅读器模板](reader.html) 生成中文段落、全文索引、清单、研读版和本地完整版。 [目录快照](digest/catalog.json) 列出本次目录的 ID、类型及可用性。 [校验脚本](verify.py) 核对本地全套产物。

完整字幕、逐期原文及检索数据库仅保存在本地。复现需要本地原始字幕快照。使用 Python 3.11 及以上并启用 SQLite FTS5 的 trigram 分词。在脚本目录放置本次的 state、vtt 目录和 videos.json、shorts.json、streams.json。然后运行以下命令。

~~~powershell
python -B -X utf8 build_lab.py
python -B -X utf8 verify.py
~~~

本地入口为 SL-v1.0/index.html，随附 text 文件夹提供无时间戳正文。搜索忽略字母大小写与空格，按段落匹配。选择“全部目录”可以查看更多条目和节目简介。非会员条目未取得字幕时，仅把原有简介用作导航。短片与长片的关联要求简介开头归一化后 48 个汉字、英文字母或数字完全相同，且只对应一部有文稿的长片。关联不代表内容完全一致。

数据库 library.sqlite3 中，videos 提供目录和资料状态，passages 保存起止毫秒、正文和推广提示，cards 与 evidence 保存知识卡和时间点。短于三个汉字的词可使用 SQLite 的 instr 查询。
