"""HTML views of the original semiconductor backtest artifacts."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
from html import escape
import json
import os
from pathlib import Path
import re
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2] / "data/local/soxs_template/research"
SCHEMA_VERSION = 1
NOTE_FILES = {"report.md", "summary.md", "strategy_spec.md", "candidate_comparison.md"}
RESULT_FILES = {"results.json", "report.json", "summary.json", "diagnostics.json"}
EVIDENCE_FILES = {"protocol.json", "failed_run.json", "verification.json", "input_audit.json",
                  "external_checks.json", "checks.json", "comparison_analysis.json", "state.json"}
METHOD_KEYS = {
    "strategy_id", "baseline", "baseline_sha256", "code_sha256", "engine_sha256", "from_date",
    "through_date", "start", "end", "start_date", "end_date", "windows", "cost", "costs",
    "borrow_rate", "borrow_rates", "trade_cost", "parameters", "rules", "execution",
    "assumptions", "initial_equity", "initial_capital", "selection", "source_sha256",
    "evidence_class", "training_end", "holdout_start", "funding", "fee_bps", "slippage",
}
METRIC_KEYS = ("cagr", "max_drawdown", "drawdown", "intraday_bound_drawdown", "calmar",
               "sharpe", "sharpe_3pct", "total_return", "return_in_window", "final_equity", "final_nav")
ARCHIVE_NAME = "backtest.html"
RECORD_NAME = "backtest_record.json"
STAMP = re.compile(r"(\d{8})(?:T\d{6})?")
RUN_SUFFIX = re.compile(r"_?\d{8}T\d{6}(?:_\d+)?Z$")
SCENARIO_ORDER = {"main": 0, "full": 1, "stress": 2, "native": 3, "raw_main": 4, "zero_cash": 5}


def read_json(path):
    return json.loads(path.read_bytes())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def is_result(name):
    return name in RESULT_FILES or name.endswith("_results.json")


def is_source(name):
    return is_result(name) or name in EVIDENCE_FILES or name in NOTE_FILES


@contextmanager
def catalog_lock(root):
    # The OS releases this lock if a replay process exits unexpectedly.
    with (root / ".backtest_catalog.lock").open("a+b") as stream:
        if stream.tell() == 0:
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX)
        yield


def run_sources(folder):
    files = [p for p in folder.iterdir() if p.is_file() and is_source(p.name)]
    # Two-version runs publish evidence in separate v2/v3 directories.
    for subdir in sorted(folder.glob("v[0-9]*")):
        if subdir.is_dir():
            files.extend(p for p in subdir.iterdir() if p.is_file() and is_source(p.name))
    return sorted(files)


def champion_records(root):
    records = {}
    registry = root.parent / "research_champions"
    for path in sorted(registry.glob("*.json")):
        item = read_json(path)
        if not isinstance(item, dict) or not isinstance(item.get("parameters"), dict):
            continue
        evidence = item.get("evidence", {})
        if not isinstance(evidence, dict):
            continue
        for filename, sha in evidence.items():
            source = Path(filename).resolve()
            if source.is_relative_to(root) and is_result(source.name) and source.exists():
                if digest(source.read_bytes()) == sha:
                    records[source] = (path, item)
    return records


def collect_metrics(value, path=()):
    if isinstance(value, dict):
        row = {key: value[key] for key in METRIC_KEYS if type(value.get(key)) in (int, float)}
        if row:
            yield path, row
        for key in sorted(value, key=lambda key: (SCENARIO_ORDER.get(key, 10), key)):
            if isinstance(value[key], (dict, list)):
                yield from collect_metrics(value[key], (*path, key))
    elif isinstance(value, list):
        for index, item in enumerate(value, 1):
            label = item.get("id") or item.get("name") or item.get("label") if isinstance(item, dict) else None
            yield from collect_metrics(item, (*path, str(label) if isinstance(label, (str, int)) else f"#{index}"))


def link(path, label):
    return f'<a href="{quote(Path(path).as_posix(), safe="/")}">{escape(str(label))}</a>'


def pretty(value):
    return escape(json.dumps(value, ensure_ascii=False, indent=2))


def number(value):
    return format(value, ".8g") if type(value) in (int, float) else "—"


def table(headers, rows):
    head = "".join(f'<th scope="col">{escape(label)}</th>' for label in headers)
    body = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows)
    return f'<div class="table"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def page(title, body):
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<style>
:root{{color-scheme:light;--ink:#15283a;--muted:#496078;--border:#cddae6;--blue:#14568a}}
*{{box-sizing:border-box}}body{{margin:0;background:#f0f4f8;color:var(--ink);font:16px/1.55 system-ui,sans-serif}}
header{{background:#17334c;color:#fff}}header div,main{{max-width:1260px;margin:auto;padding:24px clamp(14px,4vw,42px)}}
header a{{color:#c0e4ff}}h1{{margin:.15em 0;font-size:clamp(1.5rem,4vw,2.2rem);overflow-wrap:anywhere}}
h2{{margin:0 0 12px;font-size:1.23rem}}section{{margin:0 0 18px;padding:20px;background:white;border:1px solid var(--border);border-radius:10px}}
p{{margin:.5em 0 1em}}a{{color:var(--blue)}}.table{{overflow:auto}}table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}}
th,td{{text-align:left;padding:8px 10px;border-bottom:1px solid var(--border);vertical-align:top}}
th{{background:#eaf1f7;white-space:nowrap}}tr:last-child td{{border:0}}td:first-child{{overflow-wrap:anywhere}}
small,.muted{{color:var(--muted)}}code{{font-size:.9em;overflow-wrap:anywhere}}
td:nth-child(3) code{{white-space:nowrap}}input{{width:15rem;font:inherit;padding:8px 12px;margin:0 0 12px .6em;border:1px solid var(--muted);border-radius:5px;max-width:100%}}
summary{{cursor:pointer;padding:5px 0}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#f0f4f8;padding:14px;max-height:35rem;overflow:auto}}
</style></head><body>{body}</body></html>
"""


def publish_run(folder, destination, champions, write):
    files = run_sources(folder)
    if not files:
        return
    origins, methods, results, notes, errors = {}, {}, {}, {}, []
    registered = []
    for path in files:
        name = path.relative_to(folder).as_posix()
        data = path.read_bytes()
        origins[name] = digest(data)
        if path.name in NOTE_FILES:
            notes[name] = data.decode("utf-8-sig", errors="replace")
            continue
        if path.name not in {"protocol.json", "failed_run.json"} and not is_result(path.name):
            continue
        try:
            value = json.loads(data)
        except (ValueError, UnicodeError):
            errors.append(name)
            continue
        if path.name == "protocol.json":
            methods[f"协议 · {name}"] = (value, origins[name])
        elif is_result(path.name):
            results[name] = value
            if path in champions:
                record_path, record = champions[path]
                key = f"冠军登记 · {name}"
                methods[key] = ({k: record[k] for k in ("id", "from_date", "through_date", "parameters", "scenarios")
                                 if k in record}, digest(record_path.read_bytes()))
                registered.append(record["id"])
            if isinstance(value, dict):
                embedded = value.get("protocol") or {k: value[k] for k in sorted(METHOD_KEYS & value.keys())}
                if embedded:
                    methods[f"结果内记录 · {name}"] = (
                        embedded, digest(json.dumps(embedded, ensure_ascii=False, sort_keys=True).encode()))
    status = ("报告原件无法解析" if errors else "原档记录失败" if any(p.name == "failed_run.json" for p in files)
              else "有结构化结果" if results else "仅有文字报告" if notes else "待补结果")
    hashes = {key: sha for key, (_, sha) in methods.items()}
    binding = (dict((key, sha) for key, sha in hashes.items() if key.startswith("协议 · "))
               or dict((key, sha) for key, sha in hashes.items() if key.startswith("冠军登记 · "))
               or hashes)
    methods_sha = digest(json.dumps(binding, sort_keys=True).encode()) if binding else None
    note_title = re.search(r"^# ([^\n]+)", notes.get("report.md", ""), re.M)
    title = note_title[1].strip() if note_title else RUN_SUFFIX.sub("", folder.name) or folder.name
    report_order = sorted(results, key=lambda name: (name.split("/")[-1] != "results.json", name))
    metrics = []
    for name in report_order:
        metrics.extend((name, path, row) for path, row in collect_metrics(results[name]))
    highlights = [row for row in metrics if "main" in row[1] and "full" in row[1]]
    main = highlights[0][2] if len(highlights) == 1 else None
    record = dict(schema_version=SCHEMA_VERSION, run_id=folder.name, title=title, status=status,
                  methodology_sha256=methods_sha, method_sources=hashes, fingerprint_sources=binding,
                  artifacts_sha256=origins, registered=registered, full_main=main, full_main_count=len(highlights))
    source_prefix = Path("../..") / folder.parent.name / folder.name
    body = (f'<header><div><a href="../index.html">半导体回测总览</a><h1>{escape(title)}</h1>'
            f'<div>{escape(folder.name)} · {status}</div></div></header><main>')
    method_rows = "".join(f"<details><summary>{escape(key)}</summary><p><code>{sha}</code></p>"
                          f"<pre>{pretty(value)}</pre></details>" for key, (value, sha) in methods.items())
    body += ("<section><h2>回测口径</h2>" + (f"<p>口径指纹 <code>{methods_sha}</code><br>依据 {escape('、'.join(binding))}</p>{method_rows}" if methods
             else "<p>原档未提供可提取的独立口径。可查看该轮的文字报告和原始产物。</p>") + "</section>")
    if metrics:
        keys = [key for key in METRIC_KEYS if any(key in item[2] for item in metrics)]
        # shortcut: show a bounded preview, use the linked JSON for complete search grids.
        rows = [[link(source_prefix / name, name), escape(" / ".join(path) or "顶层"), *(number(row.get(k)) for k in keys)]
                for name, path, row in metrics[:100]]
        body += ("<section><h2>结果指标</h2><p>数值保留原始单位。样本、窗口及成本情景见列中的结果路径。"
                 f"展示 {len(rows)} / {len(metrics)} 条指标记录，完整结果可从原件查阅。</p>"
                 + table(["原件", "结果路径", *keys], rows) + "</section>")
    if notes:
        body += "<section><h2>原报告摘要</h2>" + "".join(
            f"<details><summary>{escape(name)}</summary><pre>{escape(value[:16000])}</pre>"
            f"<p>{link(source_prefix / name, '打开完整原报告')}</p></details>" for name, value in notes.items()) + "</section>"
    body += "<section><h2>原始产物与校验</h2>" + table(["文件", "SHA-256"], [
        [link(source_prefix / name, name), f"<code>{sha}</code>"] for name, sha in origins.items()]) + "</section></main>"
    write(destination / ARCHIVE_NAME, page(title, body).encode())
    write(destination / RECORD_NAME, json.dumps(record, ensure_ascii=False, indent=2).encode())


def publish_index(root, write):
    records = [read_json(p) for p in root.glob(f"*/{RECORD_NAME}")]
    records.sort(key=lambda r: (((STAMP.search(r["run_id"]) or [""])[0]), r["run_id"]), reverse=True)
    rows = []
    for record in records:
        main = record["full_main"] or {}
        sha = record["methodology_sha256"]
        status = escape(record["status"])
        if record["registered"]:
            status += f'<br><small>冠军登记 {len(record["registered"])} 条</small>'
        if record.get("full_main_count", 0) > 1:
            status += f'<br><small>详情含 {record["full_main_count"]} 组主情景全期指标</small>'
        rows.append([
            link(f'{record["run_id"]}/{ARCHIVE_NAME}', record["title"])
            + (f'<br><small>{escape(record["run_id"])}</small>' if record["title"] != record["run_id"] else ""),
            status,
            f"<code>{sha[:12]}</code>" if sha else "原档未列",
            number(main.get("cagr")),
            number(main.get("max_drawdown", main.get("drawdown"))),
            number(main.get("calmar")),
        ])
    title = "半导体策略历史回测"
    body = (f'<header><div><h1>{title}</h1><p>SOXS · SOXL · SOXX · 晴雨 V2/V3</p></div></header><main>'
            '<section><h2>历史档案</h2><p>每轮使用自己封存的窗口、资金费或借券费、成交和净值口径。'
            '总览仅摘录原件中唯一明确标为 main / full 的原始指标值，多方案请打开详情。跨轮对比前请核对口径。'
            ' ETF 代理、实际合约段、回溯留出和实盘记录口径各有不同。</p>'
            f'<p aria-live="polite" id="count">共 {len(rows)} 轮</p>'
            '<label>筛选策略、记录状态或指纹<input id="filter" type="search" placeholder="例如 v3 或 待补结果"></label>'
            + table(["策略 / 运行", "归档状态", "口径指纹", "主情景 / 全期 CAGR", "回撤", "Calmar"], rows)
            + """</section></main><script>
const rows = [...document.querySelectorAll("tbody tr")];
const field = document.querySelector("#filter");
field.addEventListener("input", () => {
  const query = field.value.trim().toLowerCase();
  let visible = 0;
  for (const row of rows) {
    row.hidden = !row.textContent.toLowerCase().includes(query);
    if (!row.hidden) visible++;
  }
  document.querySelector("#count").textContent = "显示 " + visible + " / " + rows.length + " 轮";
});
</script>""")
    write(root / "index.html", page(title, body).encode())


def on_artifact_written(path):
    """Refresh only the research archive when a standard artifact is committed."""
    root = ROOT.resolve()
    path = path.resolve()
    if path.is_relative_to(root) and is_source(path.name):
        parts = path.relative_to(root).parts
        if len(parts) != 2 and not (len(parts) == 3 and re.fullmatch(r"v\d+", parts[1])):
            return
        folders = {root / parts[0]}
    elif path.parent == root.parent / "research_champions" and path.suffix == ".json":
        folders = {
            root / source.relative_to(root).parts[0]
            for source, (record, _) in champion_records(root).items() if record == path
        }
        if not folders:
            return
    else:
        return
    from tools.data_center.storage import atomic_write
    destination = root.with_name("backtest_catalog")
    destination.mkdir(exist_ok=True)
    with catalog_lock(destination):
        champions = champion_records(root)
        for folder in folders:
            publish_run(folder, destination / folder.name, champions, atomic_write)
        publish_index(destination, atomic_write)


def rebuild(root, write):
    root = root.resolve()
    destination = root.with_name("backtest_catalog")
    destination.mkdir(exist_ok=True)
    with catalog_lock(destination):
        champions = champion_records(root)
        for folder in sorted(p for p in root.iterdir() if p.is_dir()):
            publish_run(folder, destination / folder.name, champions, write)
        publish_index(destination, write)


if __name__ == "__main__":
    from tools.data_center.storage import atomic_write
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    rebuild(ROOT, atomic_write)
    print(ROOT.with_name("backtest_catalog") / "index.html")
