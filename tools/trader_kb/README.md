# 六频道交易字幕库

本地检索英文与中文原始字幕。来源为 Benjamin Cowen、TraderLion、Rayner Teo、SMB Capital、Humbled Trader 和视野环球财经。仅处理公开视频、直播回放和 Shorts 的可用字幕，不下载影音。频道观点和自动识别文字都需要独立核验。

## 使用

双击 [search.pyw](search.pyw) 打开搜索窗口。选“全部频道”或指定频道，输入短语后按回车。蓝色标题会跳到对应片段。下拉框里的 15 个中文主题同时检索预设英文短语，如仓位管理对应 position sizing。自由输入的中文按字面匹配，不会自动翻译。跨片段短语可能漏检。

在 Windows Python 3.11 环境中把本目录放到独立的数据目录，安装 yt-dlp 2026.12.12。可用 COWEN_DIR 指定旧库中含 results.csv 和 subtitles 的目录。无旧库时从零开始。完整字幕、数据库与日志仅留在本地。

```powershell
python -m pip install yt-dlp==2026.12.12
python -X utf8 run.py
```

[启动与同步](run.py) 会刷新目录，轮询采集并约每 90 秒更新索引。中断后使用 python -X utf8 run.py --resume 跳过已落盘的目录。运行期间不要重复启动。完成后再执行普通启动可刷新新视频。关闭电脑或注销会中断进程。

- [目录](catalog.py) 按频道和标签页存储快照，先取各频道最近 12 期。检查 catalog.log 是否出现分页错误或缺失标签。目录发现数量不等于可用字幕数。
- [采集](collect.py) 按视频 ID 去重，频道轮流处理。单次间隔至少 15 秒，限流时暂停至少一小时。临时失败隔天再试，最多三次。无匹配原文轨会记录 no_native_track，不做语音识别。
- [字幕处理](vtt.py) 复用旧 Cowen 采集器的解析和校验逻辑。按频道校验来源，优先人工字幕，排除翻译轨。保留 SHA-256、语言、轨道类型与原始 VTT。
- [索引](kb.py) 只读旧库，首次入库核验文件摘要，合并滚动重复文本，约每 30 秒切段。traders.sqlite3 使用 videos 和 passages 两张表，按 videos.id = passages.video 关联。片段起点 sec 为秒数。coverage.json 记录已发现范围与入库进度，collect.log 记录采集结果。
- [自检](check.py) 在数据目录执行 python -X utf8 check.py，检查去重、翻译轨过滤、数据库和各已入库频道的查询。命令行可执行 python -X utf8 kb.py search "risk level" benjaminjcowen。

## 首轮实测

2026-12-27 21:46 北京时间，旧库 3,135 期通过摘要校验，增量收录 Cowen 2 期、TraderLion 2 期、Rayner Teo 2 期、SMB Capital 1 期、Humbled Trader 1 期。共 3,143 期，129,146 个片段。视野环球财经首期未返回字幕。目录与字幕仍在采集，本记录只反映首轮检查。
