# HKIPO 特徵缺失與補數報告

- generated_at: `2026-06-10T06:37:22.451329+00:00`
- csv_rows: `163`

## 本次補數

- 從本地 HKEX 招股章程 PDF 補入 `14` 只 `application_lot_tiers`。
- 從官方獲配 TSV 的一手檔補入 `4` 只 `one_lot_success_rate`。
- 補入 `07666` 的可還原 HKEX `application_lot_tiers_source_url`。
- 已重跑 `return_model_training_dataset.csv` 與回報模型評估。

## CSV 仍為空的欄位

- `sponsors`：`2`
- `walk_forward_ridge_fallback_reason`：`142`
- `application_lot_tiers`：`1`
- `application_lot_tiers_source`：`1`
- `allocation_mechanism`：`163`

## Event JSON 仍缺失

- `application_lot_tiers`：`1`（`00638`）
- `application_lot_tiers_source`：`1`（`00638`）
- `application_lot_tiers_source_url`：`1`（`00638`）
- `one_lot_success_rate`：`4`（`02553`、`01081`、`01779`、`02290`）

## 未補原因

- `00638`：本地 manifest 的招股章程文件日期/來源與 `2025-10-22` 上市事件不一致，未用於補檔位。
- `02553`、`01081`、`01779`、`02290`：配發結果 PDF 文本抽取不到分配準則段，未猜填一手中籤率。
- `06658`、`06675`：招股章程文本抽取未穩定取得保薦人欄位，未猜填。
- `allocation_mechanism`：目前為模型保留/派生欄位，HKEX 原始文件沒有直接字段，未填。
