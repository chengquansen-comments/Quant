# HKEX 官方 PDF 归档目录

`data/hkipo/hkex_documents/` 是港股 IPO 官方资料 PDF 的唯一正本归档目录。

## 目录职责

- 每只股票单独建目录：`data/hkipo/hkex_documents/<stock_code>/`
- 官方 PDF 必须按股票代码落到对应目录下，而不是只放在临时缓存目录。
- `data/hkipo/hkex_documents_manifest.json` 和 `data/hkipo/hkex_documents_manifest.tsv` 是 PDF 来源、类型、本地路径和下载状态的审计清单。

## 文件类型

当前官方归档支持三类文件：

| `doc_type` | 含义 | 用途 |
| --- | --- | --- |
| `new_listing_announcement` | 新上市公告 / 全球发售公告 | 发行结构、时间表、上市安排交叉校验 |
| `prospectus` | 招股章程 | 发行价、每手股数、申购档位、基石、财务和业务特征的第一来源 |
| `allotment_result` | 配发结果公告 | 超购倍数、一手中签率、分配档位、回拨结果、首日前真实标签 |

## 命名规范

文件名使用：

```text
<stock_code>_<listing_date>_<doc_type>_<hkex_doc_id>_c.pdf
```

示例：

```text
data/hkipo/hkex_documents/06675/06675_2026-06-17_prospectus_2026060900030_c.pdf
```

## 来源优先级

1. 官方 PDF 归档目录：`data/hkipo/hkex_documents/<stock_code>/`
2. 官方来源 URL：`https://www1.hkexnews.hk/.../*.pdf`
3. 其他页面或券商数据只允许做补充和交叉校验，不替代官方 PDF。

`data/hkipo/pdf_cache/` 只是解析脚本下载 PDF 时使用的临时缓存，不是正本目录。临时缓存里的 PDF 不能作为长期来源，也不能写进最终 source 口径。

## 申购档位规则

- `application_lot_tiers` 必须优先从官方招股章程 PDF 抽取。
- 官方来源标记为 `hkex_prospectus`。
- 官方档位必须原样保留，包括半千手档、非整千尾档和顶头槌档。
- 只有官方 PDF 暂缺或解析失败时，才允许使用 `duetopia` 或 `derived_public_offer_cap` 兜底。
- 使用兜底来源时，字段必须保留真实 `application_lot_tiers_source`，不能伪装成官方来源。

## 归档脚本

官方资料归档入口：

```powershell
python scripts/hkipo_archive_hkex_documents.py --input data/hkipo_recent_events.json --only-missing
```

如需定向下载少数股票，必须写到临时 manifest，核对后再合并：

```powershell
python scripts/hkipo_archive_hkex_documents.py --input data/hkipo_recent_events.json --codes 01392,06067,06132 --manifest-json data/hkipo/tmp_hkex_documents_manifest.json --manifest-tsv data/hkipo/tmp_hkex_documents_manifest.tsv
```

归档完成后必须检查：

- PDF 是否存在于 `data/hkipo/hkex_documents/<stock_code>/`
- manifest 中对应 `doc_type` 的 `status` 是否为 `downloaded`、`cached` 或其他可解释状态
- `source_url` 是否为 HKEXnews 官方 URL

注意：当前脚本会重写 manifest。不要在默认 manifest 路径上直接使用 `--codes` 做局部补丁；如果需要定向下载少数股票，必须输出到临时 manifest，人工核对后再合并回全量 manifest。

## 当前待补官方 PDF

以下最新待上市股票已有 HKEX 官方招股书 URL；若目录中还没有对应 PDF，应优先归档到本目录，再运行申购档位 enrichment：

| 代码 | 名称 | 官方招股书 |
| --- | --- | --- |
| `01392` | 海清智元 | `https://www1.hkexnews.hk/listedco/listconews/sehk/2026/0611/2026061100016_c.pdf` |
| `06067` | 星源材質 | `https://www1.hkexnews.hk/listedco/listconews/sehk/2026/0612/2026061200032_c.pdf` |
| `06132` | 華健未來-B | `https://www1.hkexnews.hk/listedco/listconews/sehk/2026/0612/2026061200084_c.pdf` |
