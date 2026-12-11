# 知行合一 | 比特币的 YouTube 字幕库

2026-12-11 的频道目录包含 1,161 个独立视频。频道 ID 为
UC4F6N_C61Xx1x-K9Y4kknSA。YouTube 分别确认频道没有直播和 Shorts 标签。
[频道](https://www.youtube.com/@zxhy189/videos)

## 复现

在 Windows PowerShell 7 中运行。采集脚本使用独立目录和单进程锁。
Python 需要支持 SQLite FTS5 的 trigram 分词，例如 Python 3.11 和 SQLite 3.41.2。

~~~powershell
python -m pip install --target .deps -r requirements.txt
.\catalog.ps1 -Run full-2026-12-11
python -X utf8 collect.py full-2026-12-11 collect --retry-failed
~~~

播放器确认视频公开可播放且频道、视频 ID 匹配时，可以用播放器字幕清单确认字幕轨缺失。其余视频由 yt-dlp 提取并保存发布者字幕和 YouTube 原语自动字幕的 WebVTT。每个视频的状态单独落盘。HTTP 429 会结束当前尝试并保留进度。重新执行 collect 命令时会保留已完成条目。

## 检索和验证

~~~powershell
python -X utf8 collect.py full-2026-12-11 report
python -X utf8 collect.py full-2026-12-11 search "比特币"
~~~

| 本地文件 | 用途 |
|---|---|
| full-2026-12-11/videos.jsonl | YouTube 公开视频目录 |
| full-2026-12-11/results.csv | 逐视频状态、字幕语言和 SHA-256 |
| full-2026-12-11/subtitles/ | 原始 WebVTT |
| full-2026-12-11/knowledge.sqlite3 | 中文全文检索索引，结果链接跳转到原视频时间点 |
| full-2026-12-11/summary.json | 目录哈希、覆盖和状态统计 |
| full-2026-12-11/concurrency.jsonl | 并行期间 Cowen 新增状态的分段计数 |

与 Cowen 并行时，可以给 collect 命令传入 --cowen-state 指向它的 state 目录。采集器每分钟读取 Cowen 新增状态，发现 HTTP 429 或访问验证时暂停本频道。两个任务各自保存文件，共用到 YouTube 的网络出口。

本地知识库目录为 E:/YouTube-zxhy189-本地知识库。GitHub 索引提供采集程序和复现步骤。
