"""Immutable Parquet observations, queried through DuckDB without a second ledger."""
from __future__ import annotations

import contextlib
import datetime as dt
import hashlib
import gzip
import gc
import json
import math
import os
import time
import uuid
from functools import lru_cache
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

UTC = dt.timezone.utc
VERSION = "1.0"
BAR_SCHEMA = pa.schema([
    ("source", pa.string()), ("market", pa.string()), ("instrument_id", pa.string()),
    ("symbol", pa.string()), ("interval", pa.string()), ("adjustment", pa.string()),
    ("session", pa.string()), ("open_time", pa.int64()), ("close_time", pa.int64()),
    ("open", pa.float64()), ("high", pa.float64()), ("low", pa.float64()),
    ("close", pa.float64()), ("volume", pa.float64()), ("quote_volume", pa.float64()),
    ("available_at", pa.int64()), ("collected_at", pa.int64()),
    ("visibility", pa.string()), ("quality", pa.string()), ("version", pa.string()),
    ("revision", pa.string()), ("raw_ref", pa.string()),
])
OBS_SCHEMA = pa.schema([
    ("source", pa.string()), ("series", pa.string()), ("instrument_id", pa.string()),
    ("observation_time", pa.int64()), ("value", pa.float64()), ("unit", pa.string()),
    ("vintage_start", pa.string()), ("vintage_end", pa.string()),
    ("published_at", pa.int64()), ("available_at", pa.int64()),
    ("collected_at", pa.int64()), ("visibility", pa.string()),
    ("quality", pa.string()), ("version", pa.string()),
    ("revision", pa.string()), ("raw_ref", pa.string()),
])
ASSET_SCHEMA = pa.schema([
    ("source", pa.string()), ("market", pa.string()), ("instrument_id", pa.string()),
    ("symbol", pa.string()), ("status", pa.string()), ("metadata", pa.string()),
    ("available_at", pa.int64()), ("collected_at", pa.int64()),
    ("version", pa.string()), ("revision", pa.string()), ("raw_ref", pa.string()),
])
SCHEMAS = {"bars": BAR_SCHEMA, "observations": OBS_SCHEMA, "assets": ASSET_SCHEMA}
KEYS = {
    "bars": ["source", "market", "instrument_id", "interval", "adjustment", "open_time"],
    "observations": ["source", "series", "instrument_id", "observation_time", "vintage_start"],
    "assets": ["source", "market", "instrument_id"],
}


def now_ms():
    return int(dt.datetime.now(UTC).timestamp() * 1000)


def day_ms(day):
    return int(dt.datetime.combine(dt.date.fromisoformat(str(day)), dt.time(), UTC).timestamp() * 1000)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def atomic_write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    # Windows readers can briefly hold a destination without FILE_SHARE_DELETE.
    for attempt in range(20):
        try:
            os.replace(tmp, path)
            break
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(.05)


    if path.suffix in {".json", ".md"} and "soxs_template" in path.parts and (
            "research" in path.parts or "research_champions" in path.parts):
        from tools.soxs_template.backtest_catalog import on_artifact_written
        on_artifact_written(path)


class DataGateError(ValueError):
    pass


def failure_reason(exc):
    if is_resource_error(exc):
        return "RESOURCE_MEMORY_LIMIT"
    code = getattr(exc, "code", None)
    if isinstance(code, int):
        return type(exc).__name__ + ":HTTP_" + str(code)
    message = str(exc)
    if message.startswith(("ALPACA_HTTP_", "ALPACA_ASSET_PERMISSION", "REQUEST_BUDGET_")):
        return message[:240]
    if isinstance(exc, OSError) and getattr(exc, "winerror", None) is not None:
        return "LOCAL_FILE_ACCESS_WIN_" + str(exc.winerror)
    if isinstance(exc, ValueError) and not any(x in message.lower() for x in ("api_key", "secret", "token", "password", "http")):
        return type(exc).__name__ + ":" + message[:240]
    return type(exc).__name__


def is_resource_error(exc):
    return (isinstance(exc, MemoryError) or type(exc).__name__ == 'OutOfMemoryException'
            or (isinstance(exc, OSError) and (str(exc).startswith('Out of Memory Error:')
                                             or getattr(exc, 'winerror', None) in (8, 14, 1455))))


class Store:
    def __init__(self, root, *, read_only=False):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.run_log = None
        self.read_only = read_only
        self.manifest_path = self.root / 'normalized' / 'manifest.json'
        self.manifest = json.loads(self.manifest_path.read_text(encoding='utf-8')) if self.manifest_path.exists() else None
        if self.manifest is not None and (self.manifest.get('version') != 1 or
                set(self.manifest.get('files', {})) != set(SCHEMAS)):
            raise DataGateError('invalid normalized file manifest')
        if self.manifest is not None:
            for kind, names in self.manifest['files'].items():
                if not isinstance(names, list) or any(not isinstance(name, str) for name in names) or len(names) != len(set(names)):
                    raise DataGateError('invalid normalized file list')
            if any(k not in SCHEMAS or type(v) is not int or v < 0 for k, v in self.manifest.get('counts', {}).items()):
                raise DataGateError('invalid normalized counts')
        self.files = {}
        self.changed = False
        # Data remain in Parquet; the file contains query views only.
        self.db = duckdb.connect(":memory:" if read_only else str(self.root / "catalog.duckdb"),
                                 config={"threads": 2, "memory_limit": "384MB", "max_temp_directory_size": "2GB",
                                         "preserve_insertion_order": False})
        pa.set_cpu_count(2)
        pa.set_io_thread_count(1)
        for kind in SCHEMAS:
            self.refresh(kind)
        if self.manifest is None and not read_only:
            self.manifest = {'version':1, 'files':{k:[str(p.relative_to(self.root)) for p in self.files[k]] for k in SCHEMAS},
                             'counts':{k:0 for k in SCHEMAS if not self.files[k]}}
            atomic_write(self.manifest_path, canonical(self.manifest))

    def close(self):
        self.db.close()

    def refresh(self, kind):
        if self.manifest is None:
            files = sorted((self.root / 'normalized' / kind).glob('**/*.parquet'))
            if any(p.name.startswith('compact_') for p in files):
                raise DataGateError('active normalized manifest is missing')
        else:
            files = []
            base = (self.root / 'normalized' / kind).resolve()
            for name in self.manifest['files'][kind]:
                path = (self.root / name).resolve()
                if not base.is_relative_to(self.root) or not path.is_relative_to(base) or path.suffix != '.parquet' or not path.is_file():
                    raise DataGateError('invalid or missing normalized file')
                files.append(path)
        self.files[kind] = files
        if files:
            # All writes use SCHEMAS; rebinding thousands of identical schemas consumed the process budget.
            expression = "read_parquet(" + repr([str(p) for p in files]) + ")"
        else:
            self.db.register("_empty", pa.Table.from_pylist([], schema=SCHEMAS[kind]))
            # Materialize the empty schema so unregistering does not invalidate the view.
            self.db.execute(f"CREATE OR REPLACE TABLE _empty_{kind} AS SELECT * FROM _empty")
            self.db.unregister("_empty")
            expression = f"_empty_{kind}"
        self.db.execute(f"CREATE OR REPLACE VIEW {kind}_versions AS SELECT * FROM {expression}")
        keys = ",".join(KEYS[kind])
        self.db.execute(f"CREATE OR REPLACE VIEW {kind} AS SELECT * EXCLUDE (_rank) FROM "
                        f"(SELECT *,row_number() OVER (PARTITION BY {keys} ORDER BY collected_at DESC,revision DESC) _rank "
                        f"FROM {kind}_versions) WHERE _rank=1")

    @contextlib.contextmanager
    def writer_lock(self):
        path = self.root / "writer.lock"
        # OS lock is released after a crash, unlike a permanent lock-file marker.
        with path.open("a+b") as stream:
            if stream.tell() == 0:
                stream.write(b"0")
                stream.flush()
            stream.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            try:
                yield
            finally:
                stream.seek(0)
                if os.name == "nt":
                    msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(stream, fcntl.LOCK_UN)

    def raw(self, source, request, payload, collected=None):
        if self.read_only:
            raise PermissionError('read-only data store')
        # Callers supply sanitized request parameters, never authenticated URLs/headers.
        for key in request:
            if any(word in key.lower() for word in ("key", "secret", "token", "password")):
                raise ValueError("credentials must not enter raw storage")
        data = canonical({"source": source, "request": request, "payload": payload})
        digest = hashlib.sha256(data).hexdigest()
        path = self.root / "raw" / source / (digest + ".json")
        if path.exists():
            return str(path.relative_to(self.root))
        path = path.with_suffix('.json.gz')
        if not path.exists():
            atomic_write(path, gzip.compress(data, compresslevel=3, mtime=0))
        return str(path.relative_to(self.root))

    def write(self, kind, rows):
        if self.read_only:
            raise PermissionError('read-only data store')
        if not rows:
            return 0
        keys = KEYS[kind]
        seen = {}
        for row in rows:
            row.setdefault("version", VERSION)
            if any(row.get(k) is None for k in keys):
                raise ValueError("missing natural key")
            if kind == "bars":
                validate_bar(row)
            elif kind == "observations" and row.get("value") is not None and not math.isfinite(row["value"]):
                raise ValueError("non-finite observation")
            content = {k: v for k, v in row.items() if k not in (
                "revision", "collected_at", "available_at", "raw_ref")}
            row["revision"] = hashlib.sha256(canonical(content)).hexdigest()
            ident = tuple(row[k] for k in keys)
            if ident in seen and seen[ident]["revision"] != row["revision"]:
                raise ValueError("conflicting duplicates in response")
            seen[ident] = row
        table = pa.Table.from_pylist(list(seen.values()), schema=SCHEMAS[kind])
        self.db.register("_incoming", table)
        join = " AND ".join(f"i.{k}=e.{k}" for k in keys)
        filters, params = [], []
        for key in keys:
            values = sorted({row[key] for row in seen.values()})
            if len(values) <= 128:
                filters.append(key + ' IN (' + ','.join('?' for _ in values) + ')')
                params.extend(values)
            elif key in ('open_time', 'observation_time'):
                filters.append(key + ' BETWEEN ? AND ?')
                params.extend((values[0], values[-1]))
        scope = ' AND '.join(filters) or 'true'
        existing = (f"SELECT {','.join(keys)},revision FROM {kind}_versions WHERE {scope} "
                    f"QUALIFY row_number() OVER (PARTITION BY {','.join(keys)} "
                    "ORDER BY collected_at DESC,revision DESC)=1")
        try:
            changed = self.db.execute(f"SELECT i.*,e.revision IS NULL AS _new_key FROM _incoming i LEFT JOIN ({existing}) e ON {join} "
                                      "WHERE e.revision IS NULL OR i.revision<>e.revision", params).to_arrow_table()
        finally:
            self.db.unregister("_incoming")
        if not len(changed):
            return 0
        new_keys = sum(changed.column('_new_key').to_pylist())
        changed = changed.drop(['_new_key'])
        # One immutable batch. Readers use a unique latest row, retaining every old revision.
        digest = hashlib.sha256()
        for batch in changed.to_batches(max_chunksize=4096):
            for row in batch.to_pylist():
                digest.update(canonical(row))
        digest = digest.hexdigest()
        path = self.root / "normalized" / kind / (digest + ".parquet")
        tmp = path.with_suffix(".tmp")
        path.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(changed, tmp, compression="zstd")
        os.replace(tmp, path)
        if self.manifest is not None:
            name = str(path.relative_to(self.root))
            if name not in self.manifest['files'][kind]:
                updated = {**self.manifest,
                    'files':{**self.manifest['files'],kind:[*self.manifest['files'][kind],name]},
                    'counts':dict(self.manifest.get('counts', {}))}
                if kind in updated['counts']:
                    updated['counts'][kind] += new_keys
                atomic_write(self.manifest_path, canonical(updated))
                self.manifest = updated
        self.changed = True
        self.refresh(kind)
        return len(changed)

    def iter_rows(self, kind, where="true", params=(), as_of=None, *, columns=None, order_by=None, batch_size=2048):
        keys = ",".join(KEYS[kind])
        columns = columns or SCHEMAS[kind].names
        if not set(columns).issubset(SCHEMAS[kind].names):
            raise ValueError('unknown projected column')
        selected = ','.join(columns)
        # Filter visibility BEFORE selecting a version: never replace past observations with revised values.
        query = f"SELECT {selected} FROM (SELECT *,row_number() OVER (PARTITION BY {keys} "
        query += f"ORDER BY collected_at DESC,revision DESC) _rank FROM {kind}_versions WHERE {where}"
        if as_of is not None:
            query += " AND available_at<=?"
            params = (*params, as_of)
        query += ") WHERE _rank=1"
        if order_by:
            if not set(order_by).issubset(SCHEMAS[kind].names):
                raise ValueError('unknown ordering column')
            query += ' ORDER BY ' + ','.join(order_by)
        cursor = self.db.cursor()
        try:
            cursor.execute(query, params)
            while batch := cursor.fetchmany(batch_size):
                yield from (dict(zip(columns, values)) for values in batch)
        finally:
            cursor.close()

    def rows(self, kind, where="true", params=(), as_of=None, *, columns=None):
        return list(self.iter_rows(kind, where, params, as_of, columns=columns))

    def counts(self):
        result = dict((self.manifest or {}).get('counts', {}))
        for kind, keys in KEYS.items():
            if kind in result:
                continue
            columns = ','.join(keys)
            cursor = self.db.execute(f'SELECT {columns} FROM {kind}_versions ORDER BY {columns}')
            previous, count = None, 0
            while batch := cursor.fetchmany(4096):
                for key in batch:
                    if key != previous:
                        count += 1
                        previous = key
            result[kind] = count
        return result

    def compact(self, *, rows_per_file=262144, kinds=None, incremental=False):
        """Publish a verified file snapshot; old immutable files remain available for rollback/readers."""
        kinds = tuple(kinds or SCHEMAS)
        if self.read_only or rows_per_file < 1 or not set(kinds).issubset(SCHEMAS):
            raise ValueError('compaction requires a writer and a positive file size')
        if self.manifest is None:
            self.manifest = {'version': 1, 'files': {k: [str(p.relative_to(self.root)) for p in self.files[k]] for k in SCHEMAS}}
            atomic_write(self.manifest_path, canonical(self.manifest))
        generation = uuid.uuid4().hex
        backup_written = False
        counts = {}
        for kind in kinds:
            schema = SCHEMAS[kind]
            selected = self.files[kind]
            if incremental:
                selected, size = [], 0
                candidates = sorted(((path.stat().st_size, path) for path in self.files[kind]), key=lambda item:item[0])
                for length, path in candidates:
                    if length > 8 * 1024 * 1024 or size + length > 32 * 1024 * 1024:
                        continue
                    selected.append(path)
                    size += length
                    if len(selected) == 256:
                        break
                if len(selected) < 64:
                    continue
            elif (self.files[kind] and all(p.name.startswith('compact_') for p in self.files[kind])
                    and kind in self.manifest.get('counts', {}) and self.manifest.get('layouts', {}).get(kind) == 2):
                counts[kind] = {'before_files':len(self.files[kind]), 'after_files':len(self.files[kind]), 'unchanged':True}
                continue
            if not backup_written:
                atomic_write(self.root / 'checkpoints' / ('manifest_before_' + generation + '.json'), canonical(self.manifest))
                backup_written = True
            new_files = []
            before_hash, before_count = hashlib.sha256(), 0
            latest_count = 0
            second = 'series' if kind == 'observations' else 'market'
            period = "''" if incremental else "strftime(epoch_ms(open_time),'%Y-%m')" if kind == 'bars' else (
                     "strftime(epoch_ms(observation_time),'%Y')" if kind == 'observations' else "''")
            expression = 'read_parquet(' + repr([str(p) for p in selected]) + ')' if selected else f'{kind}_versions'
            groups = self.db.execute(f'SELECT DISTINCT source,{second},{period} FROM {expression}').fetchall()
            for group in groups:
                sort = ','.join(KEYS[kind] + ['collected_at', 'revision'])
                query = f'SELECT * FROM {expression} WHERE source=? AND {second}=? AND {period}=? ORDER BY {sort}'
                reader = self.db.cursor()
                reader.execute(query, group)
                writer, written = None, 0
                previous_key = None
                try:
                    while values := reader.fetchmany(2048):
                        rows = [dict(zip(schema.names, row)) for row in values]
                        for row in rows:
                            before_hash.update(canonical(row))
                            key = tuple(row[k] for k in KEYS[kind])
                            if key != previous_key:
                                latest_count += 1
                                previous_key = key
                        before_count += len(rows)
                        batch = pa.RecordBatch.from_pylist(rows, schema=schema)
                        if writer is None or written >= rows_per_file:
                            if writer is not None:
                                writer.close()
                            path = self.root / 'normalized' / kind / ('compact_' + generation + '_' + str(len(new_files)) + '.parquet')
                            path.parent.mkdir(parents=True, exist_ok=True)
                            writer = pq.ParquetWriter(path, schema, compression='zstd')
                            new_files.append(str(path.relative_to(self.root)))
                            written = 0
                        writer.write_batch(batch)
                        written += batch.num_rows
                finally:
                    if writer is not None:
                        writer.close()
                    reader.close()
                self.db.execute('SELECT 1').fetchone()
                gc.collect()
                pa.default_memory_pool().release_unused()
            after_hash, after_count = hashlib.sha256(), 0
            for name in new_files:
                with pq.ParquetFile(self.root / name) as parquet:
                    for batch in parquet.iter_batches(batch_size=16384, use_threads=False):
                        after_count += batch.num_rows
                        for row in batch.to_pylist():
                            after_hash.update(canonical(row))
            # Hash every complete row, including its original visibility and revision, with bounded buffers.
            if after_count != before_count or before_hash.digest() != after_hash.digest():
                raise DataGateError('compaction row verification failed')
            retained = [str(p.relative_to(self.root)) for p in self.files[kind] if p not in selected]
            counts[kind] = {'versions': before_count, 'before_files': len(selected), 'after_files': len(new_files),
                            'rows_sha256': after_hash.hexdigest()}
            latest_counts = dict(self.manifest.get('counts', {}))
            if not incremental:
                latest_counts[kind] = latest_count
            next_manifest = {'version':1, 'generation':generation,
                             'files':{**self.manifest['files'], kind:retained + new_files},
                             'counts':latest_counts,
                             'layouts':{**self.manifest.get('layouts', {}),kind:1 if incremental else 2}}
            atomic_write(self.manifest_path, canonical(next_manifest))
            self.manifest = next_manifest
            self.refresh(kind)
            self.save_report('compaction_progress', {'generation': generation, 'completed': counts})
            gc.collect()
            pa.default_memory_pool().release_unused()
        return {'status': 'PASS', 'generation': generation, 'kinds': counts, 'old_files_preserved': True}

    def save_report(self, name, report, layer="reports"):
        if layer == 'reports' and name in ('alpaca_collection', 'binance_collection', 'binance_repair_collection', 'macro_collection'):
            report.setdefault('coverage_scope', 'TARGET_WINDOW')
        if layer == "reports" and name in ("alpaca_collection", "binance_collection", "binance_repair_collection", "macro_collection") and self.run_log is not None:
            self.run_log.report(report)
        atomic_write(self.root / layer / (name + ".json"), json.dumps(
            report, ensure_ascii=False, indent=2, allow_nan=False).encode())
        if layer == "reports" and name in ("alpaca_collection", "binance_collection", "macro_collection"):
            rows = report.get("results", [])
            priority = {"SOXS", "SOXL", "SOXX", "SMH", "QQQ", "SQQQ", "TQQQ", "SPY", "IWM", "DIA", "BTCUSDT", "ETHUSDT"}
            passed = sum((row.get("spot") or row).get("status", "").startswith("PASS") for row in rows)
            samples, sampled = [], set()
            for row in [*report.get('priority_results', []), *rows]:
                identity = row.get('series') or row.get('symbol')
                if identity in sampled:
                    continue
                target = row.get("spot") or row
                derivative_issue = row.get("derivatives", {}).get("status") not in (None, "PASS", "UNAVAILABLE")
                if row.get("series") or row.get("symbol") in priority or (len(samples) < 30 and (not target.get("status", "").startswith("PASS") or derivative_issue)):
                    sample = {key: row[key] for key in ("symbol", "series", "status", "daily_status", "update_status", "latest_session", "reason", "present", "expected", "invalid", "source_capability", "capability_evidence", "source_history_years", "source_unavailable_history_gap_count") if key in row}
                    for kind in ("spot", "mark", "funding", "derivatives"):
                        if isinstance(row.get(kind), dict):
                            sample[kind] = {key: row[kind][key] for key in ("status", "daily_status", "latest_session", "reason", "present", "expected", "invalid") if key in row[kind]}
                    samples.append(sample)
                    sampled.add(identity)
            compact = {key: report[key] for key in ("status", "reason", "asset_count", "assets", "target_start", "target_end",
                "daily_status", "update_status", "spot_daily_status", "derivatives_daily_status", "processed_assets", "completed_assets",
                "complete_spot_assets", "spot_processed_assets", "derivatives_processed_assets", "spot_daily_completed_assets",
                "derivatives_daily_completed_assets", "spot_sweep_complete", "derivatives_sweep_complete", "derivative_issue_count",
                "daily_completed_assets", "daily_asset_count", "batch_processed_assets", "results_scope", "coverage_scope",
                "sweep_complete", "repair_sweep_complete", "repair_scanned_assets", "pending_budget", "last_attempt_status",
                "last_attempt_at", "last_attempt_reason", "run_id", "attempt_complete") if key in report}
            issues = sum(not (row.get("spot") or row).get("status", "").startswith("PASS")
                         or row.get("derivatives", {}).get("status") not in (None, "PASS", "UNAVAILABLE") for row in rows)
            observed = report.get('processed_assets', len(rows))
            passed = report.get('completed_assets', report.get('complete_spot_assets', passed))
            compact.update(observed_assets=observed, passed_assets=passed,
                           issue_count=max(0, observed-passed) if 'processed_assets' in report else issues,
                           batch_issue_count=issues, results=samples)
            atomic_write(self.root / layer / (name + "_status.json"), canonical(compact))


def validate_bar(row):
    if row.get("interval") != "1d":
        raise ValueError("only completed daily bars are in scope")
    o, h, l, c, v = (row[k] for k in ("open", "high", "low", "close", "volume"))
    if not all(isinstance(x, (int, float)) and math.isfinite(x) for x in (o, h, l, c, v)):
        raise ValueError("non-finite OHLCV")
    if not (0 < l <= min(o, c) <= max(o, c) <= h and v >= 0):
        raise ValueError("impossible OHLCV")
    qv = row.get("quote_volume")
    if qv is not None and (not math.isfinite(qv) or qv < 0):
        raise ValueError("invalid quote volume")
    if row["close_time"] <= row["open_time"] or row["close_time"] >= row["collected_at"]:
        raise ValueError("uncompleted or invalid bar interval")
    if row["available_at"] < row["close_time"]:
        raise ValueError("bar visible before its close")


@lru_cache(maxsize=1)
def xnys_calendar():
    import exchange_calendars as xc
    return xc.get_calendar("XNYS", start="1990-01-01", end="2100-12-31")


def expected_sessions(market, start, end):
    if end < start:
        return []
    if market in ("spot", "mark"):
        first, last = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
        return [(first + dt.timedelta(days=i)).isoformat() for i in range((last - first).days + 1)]
    cal = xnys_calendar()
    return [x.date().isoformat() for x in cal.sessions_in_range(start, end)]


def coverage(rows, market, start, end, minimum=1, require_quote=False):
    expected = set(expected_sessions(market, start, end))
    actual = {r["session"] for r in rows if start <= r["session"] <= end}
    gaps = sorted(expected - actual)
    bad = [r["session"] for r in rows if r["quality"] != "PASS" or
           (require_quote and r["quote_volume"] is None)]
    extra = sorted(actual - expected)
    return {"status": "PASS" if not gaps and not bad and not extra and len(actual) >= minimum else "BLOCKED",
            "expected": len(expected), "present": len(actual & expected),
            "coverage": len(actual & expected) / len(expected) if expected else 0,
            "gaps": gaps, "invalid": sorted(set(bad)), "unexpected_sessions": extra,
            "minimum": minimum, "insufficient_history": len(actual) < minimum,
            "start": start, "end": end}


def load_bars(store, source, market, symbol, start, end, *, adjustment="raw",
              minimum=1, require_quote=False, as_of=None):
    rows = store.rows("bars", "source=? AND market=? AND symbol=? AND adjustment=? AND session>=? AND session<=?",
                      (source, market, symbol, adjustment, start, end), as_of=as_of)
    if len({r["instrument_id"] for r in rows}) > 1:
        raise DataGateError("symbol maps to multiple asset IDs; select a verified identity")
    audit = coverage(rows, market, start, end, minimum, require_quote)
    if audit["status"] != "PASS":
        raise DataGateError(json.dumps(audit, ensure_ascii=False))
    return sorted(rows, key=lambda r: r["open_time"])
