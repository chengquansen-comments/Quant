# Cowen Research Library · v1.0

[阅读中文手册](digest/handbook.md) · [下载离线研读版 HTML](digest/Cowen-CRL.html) · [结构化知识卡与年度统计](digest/research.json)

**收录范围**　2026 年 12 月 11 日的频道快照，覆盖 2019 年 9 月 20 日至 2026 年 12 月 10 日上传的 3,135 期节目。本地整理了 112,024 个有时间映射的段落、3,135 份无时间戳正文。中文手册从 27 期节目选取 44 个证据点，整理成 17 张卡。离线研读版可通过 GitHub 的 Download raw file 保存到电脑后打开。

## 三条阅读路线

1. **周期理论如何被修正**　读 K1，查看从周期底部计时和从减半日计时的区别，再对照 K2 的价格偏离。计时和收益幅度是两个可分别检验的问题。
2. **如何理解风险指标**　读 K7 的早期价格风险、链上与社交风险，再读 K8 的观望区和现金约束。比较历史阈值之前，先辨认节目中的图表版本。
3. **市场环境如何影响相对强弱**　从 K4 就业数据、K5 净流动性和美元关系，读到 K6 比特币市占率的分母，再用 K3 趋势带观察不同情景。

## 文件与用法

- [build.py](build.py) 读取本地采集清单及 WebVTT，核对 SHA-256，清除相邻滚动行，分段、标注主题和推广提示，生成 SQLite FTS5、TXT 和本地阅读器数据。
- [cards.py](cards.py) 保存中文研读卡、证据起点与研究限制。每个时间点链接原视频。
- [publish.py](publish.py) 校验卡片引用，计算基于英文关键词 TF-IDF 的节目相似度，生成研究手册和两种阅读器。
- [reader.html](reader.html) 是阅读器模板。知识卡与时间线支持中英文关键词。含本地语料的版本另有逐期文稿、截至日期、发言人过滤、相似节目和原文定位。

### 本地构建

使用具备 SQLite FTS5 的 Python 3.10 或更高版本，在脚本目录执行。把 source 替换为已有字幕库目录，输出到一个新的本地文件夹。

~~~powershell
python -B -X utf8 build.py source output
python -B -X utf8 publish.py output
~~~

源目录中，results.csv 按 UTF-8 编码，至少包含 id、category、status 三列，成功项标为 saved。每个成功项对应 state/视频ID.json，包含 id、status、title、upload_date（YYYYMMDD）、duration_seconds、last_end_ms、track_kind、language、file 和 sha256。file 为相对路径，指向 subtitles 目录中的英文 VTT。原始字幕、清洗正文和逐段全文索引由本机保存。复现全库统计需要同一份源快照。

打开 output/index.html 阅读本地完整版，保持 data 和 text 两个目录与入口文件相邻。library.sqlite3 中的 videos 存放日期和标签，passages 存放每段正文、视频 ID、段号、起止毫秒与推广标记。text/视频ID.txt 为纯正文。catalog.json 的 highlight 是从零开始的自动选段编号。

### 证据边界

主题标签采用标题加权和段落关键词计数，每期最多三个。逐期选段按主题命中数排序，并优先选择未命中推广提示的段落。这些选段和相近节目用于定位资料。访谈和直播的发言人标记属于初筛。已有 11 期因语种、语音密度或尾段覆盖疑点默认从逐期检索隐藏，勾选“包含质量待核节目”可以查看。日期筛选只限制文稿范围，不能消除后期整理带来的事后视角。
