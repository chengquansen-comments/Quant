---
name: hkipo-document-intake
description: Use when adding missing or unlisted HK IPO candidates to QuantSaaS, refreshing HKIPO event JSON, seeding the local HKIPO frontend, or downloading/enriching HKEX prospectus, new listing announcement, and allotment result PDFs for HKIPO research inputs.
---

# HKIPO Document Intake

## Choose The Smallest Lane

Start from the user's actual need and avoid the full PDF pipeline unless it is needed.

- **Fast live intake**: the frontend/API is missing unlisted IPOs. Refresh event JSON, enrich only the target codes if needed, then seed the local SaaS database.
- **Official prospectus repair**: a candidate exists but fields, sponsors, market cap, or application tiers need official-source cleanup. Archive PDFs and run prospectus feature backfill.
- **Allocation backfill**: allocation results are now public and historical ladder data must be added. Import allotment PDFs only after allocation is released.

Keep all network, PDF parsing, database writes, and file I/O in `scripts/hkipo_*`, `tools/hkipo/*`, and `data/hkipo/*`. Do not move this work into strategy packages.

## Guardrails

- Run commands from the repository root.
- Normalize stock codes to 5 digits.
- Store official PDF provenance in `data/hkipo/hkex_documents_manifest.json` and `.tsv`.
- Keep PDFs under `data/hkipo/hkex_documents/<stock_code>/`.
- Use `allotment_result` only after allocation is public; never leak it into pre-allocation live decisions.
- Leave weakly parsed prospectus fields blank or add a verified row to `data/hkipo/prospectus_feature_manual_overrides.tsv`.
- Apply prospectus backfill in fill-only mode by default. Use `--overwrite` only after manual verification.
- Do not run `hkipo_archive_hkex_documents.py --codes ...` against the real manifest. That mode filters the event set and can rewrite the manifest to only those codes. For a throwaway smoke test, write both manifest outputs to `.codex/tmp/...`.
- After changing `data/hkipo_recent_events.json`, run `scripts/seed-local-hkipo.ps1` when the user expects to see changes in the frontend.

## Fast Live Intake

Use this lane for "new IPO missing from frontend" or "add these unlisted IPOs" requests.

1. Refresh the recent/unlisted event universe:

```powershell
$asOf = Get-Date -Format yyyy-MM-dd
python scripts\hkipo_import_recent.py --days 365 --as-of $asOf --future-days 45 --skip-prices --output data\hkipo_recent_events.json
```

2. Confirm the target codes are present in `data/hkipo_recent_events.json`. If a target is still missing, add only the minimal candidate fields from official HKEX prospectus/new-listing data: code, names, decision/listing dates, offer price, board lot, offer size, market cap, public offer percentage, sponsors, and application tiers when available.

3. Enrich only the target application tiers:

```powershell
python scripts\hkipo_enrich_application_tiers.py --codes <code1,code2> --skip-duetopia --sleep 0.05
```

4. Seed the local SaaS database so the frontend sees the data:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\seed-local-hkipo.ps1
```

5. Verify the local app:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\quantsaas-service.ps1 -Action status
```

If the API has the target codes but the page does not, the browser session is usually stale or logged out. Reload/login and check `/research/hkipo/live`.

## Official Prospectus Repair

Use this lane when official PDFs or prospectus-derived fields need to be archived or repaired.

1. Archive missing HKEX documents without filtering to target codes:

```powershell
python scripts\hkipo_archive_hkex_documents.py --only-missing --window-days 15 --sleep 0.05 --timeout 45
```

2. Extract feature rows and review the report:

```powershell
python scripts\hkipo_extract_prospectus_features.py
```

3. Add verified manual corrections to `data/hkipo/prospectus_feature_manual_overrides.tsv`, then rerun extraction and apply fill-only updates:

```powershell
python scripts\hkipo_extract_prospectus_features.py
python scripts\hkipo_apply_prospectus_feature_backfill.py
```

4. Re-enrich target application tiers when official ladders were added:

```powershell
python scripts\hkipo_enrich_application_tiers.py --codes <code1,code2> --skip-duetopia --sleep 0.05
```

## Allocation Backfill

Use this lane only after allotment results are public.

```powershell
python scripts\hkipo_import_allocation_ladders.py --manifest-json data\hkipo\hkex_documents_manifest.json --only-missing-codes --since YYYY-MM-DD --limit 50
go run .\tools\hkipo\validate_allocation_ladder_data.go
```

Preserve A/B pool, valid application count, allocated shares, allocation percentage, and original basis text.

## Validation

For data-only intake:

```powershell
python -m json.tool data\hkipo_recent_events.json > $null
python -m json.tool data\hkipo\hkex_documents_manifest.json > $null
```

For script changes:

```powershell
python -m py_compile scripts\hkipo_import_recent.py scripts\hkipo_enrich_application_tiers.py scripts\hkipo_archive_hkex_documents.py scripts\hkipo_extract_prospectus_features.py scripts\hkipo_apply_prospectus_feature_backfill.py scripts\hkipo_import_allocation_ladders.py
go list ./...
go test ./...
```

For this skill file only:

```powershell
python C:\Users\Qsen\.codex\skills\.system\skill-creator\scripts\quick_validate.py .codex\skills\hkipo-document-intake
```

## Done Criteria

- Target codes exist in `data/hkipo_recent_events.json`.
- Local seed reports updated HKIPO events.
- `/api/v1/research/hkipo/live-comparison` or `/research/hkipo/live` shows the targets when the request is frontend-facing.
- Official document provenance is present when PDFs were involved.
- No strategy package, `Step()` behavior, historical default, or runtime state changed.
