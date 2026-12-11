from __future__ import annotations

import argparse
import csv
import hashlib
import html
import io
import json
import re
import sqlite3
import sys
import tempfile
import time
from collections import Counter
from contextlib import closing
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

CHANNEL = "https://www.youtube.com/@zxhy189"
TABS = ("videos", "streams", "shorts")
ROOT = Path(__file__).resolve().parent
VIDEO_ID = re.compile(r"[-\w]{11}", re.ASCII)
CLOCK = r"(?:\d{2,}:)?\d{2}:\d{2}\.\d{3}"
TIMING = re.compile(rf"^({CLOCK})[ \t]+-->[ \t]+({CLOCK})(?:[ \t].*)?$")


# Cowen archive's atomic file and WebVTT handling.

def write_atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        handle.write(data)
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, obj):
    data = json.dumps(obj, indent=2, ensure_ascii=False) + "\n"
    write_atomic(path, data.encode("utf-8"))


def video_url(video_id):
    return "https://www.youtube.com/watch?v=" + video_id


def seconds(value):
    parts = value.split(":")
    whole, millis = parts[-1].split(".")
    return (int(whole) + 60 * int(parts[-2]) + (3600 * int(parts[0]) if len(parts) == 3 else 0)) * 1000 + int(millis)


def parse_vtt(data):
    source = data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    if not source.splitlines() or not re.match(r"^WEBVTT(?:[ \t].*)?$", source.splitlines()[0]):
        raise ValueError("Missing WEBVTT header")
    cues = []
    for block in re.split(r"\n[ \t]*\n", source):
        lines = block.splitlines()
        if not lines or lines[0].startswith(("WEBVTT", "NOTE", "STYLE", "REGION")):
            continue
        for index, line in enumerate(lines[:2]):
            match = TIMING.fullmatch(line)
            if match:
                start, end = map(seconds, match.groups())
                payload = " ".join(lines[index + 1:])
                text = " ".join(html.unescape(re.sub(r"<[^>]*>", "", payload)).split())
                if text and end > start:
                    cues.append((start, end, text))
                break
    if not cues:
        raise ValueError("No timed, non-empty cues")
    return cues


def load_catalog(run):
    videos = {}
    channels = set()
    tab_counts = {}
    for tab in TABS:
        path = run / f"{tab}.jsonl"
        empty = run / f"{tab}.absent"
        if empty.is_file() and not path.is_file():
            tab_counts[tab] = 0
            continue
        catalog = json.loads(path.read_text(encoding="utf-8-sig"))
        channels.add(catalog.get("channel_id") or catalog.get("uploader_id"))
        ids = set()
        for entry in catalog["entries"]:
            video_id = entry.get("id") or ""
            if not VIDEO_ID.fullmatch(video_id):
                raise ValueError(f"{tab}: invalid video ID {video_id!r}")
            ids.add(video_id)
            entry_data = videos.setdefault(video_id, {
                "id": video_id, "title": entry.get("title") or video_id,
                "url": video_url(video_id), "catalog_date_approx": entry.get("upload_date") or "",
                "tabs": [],
            })
            if tab not in entry_data["tabs"]:
                entry_data["tabs"].append(tab)
        tab_counts[tab] = len(ids)
    if len(channels) != 1 or not all(value and value.startswith("UC") for value in channels) or not videos:
        raise ValueError(f"Inconsistent channel catalog: {channels}")
    return next(iter(channels)), tab_counts, list(videos.values())


def original_tracks(info):
    kinds = (("manual", "subtitles"), ("automatic", "automatic_captions"))
    for kind, field in kinds:
        for language, formats in sorted((info.get(field) or {}).items()):
            for track in formats:
                url = track.get("url")
                if track.get("ext") == "vtt" and url and "tlang" not in parse_qs(urlsplit(url).query):
                    yield kind, language, track
                    break


class ExtractionLog:
    def __init__(self):
        self.warnings = []

    def debug(self, _message):
        pass

    def warning(self, message):
        self.warnings.append(message)

    error = warning


def read_public_player(ydl, request, item):
    with ydl.urlopen(request(item["url"])) as response:
        webpage = response.read().decode("utf-8", errors="replace")
    player_start = re.search(r"\bytInitialPlayerResponse\s*=\s*(?=\{)", webpage)
    if not player_start:
        return {}
    return json.JSONDecoder().raw_decode(webpage, player_start.end())[0]


def check_cowen(cowen_state, run, since):
    if cowen_state is None:
        return False
    now = time.time()
    counts = Counter()
    for path in cowen_state.glob("*.json"):
        try:
            if path.stat().st_mtime >= since:
                counts[read_json(path)["status"]] += 1
        except FileNotFoundError:
            continue
    with (run / "concurrency.jsonl").open("a", encoding="utf-8") as log:
        log.write(json.dumps({"from": since, "to": now, "cowen": dict(counts)}) + "\n")
    print(f"Cowen during interval: {dict(counts)}", flush=True)
    return bool(counts["rate_limited"] or counts["access_challenged"])


def collect_video(run, item, channel_id, previous):
    from yt_dlp import YoutubeDL
    from yt_dlp.networking import Request

    log = ExtractionLog()
    row = {**item, "status": "request_failed", "tracks": list(previous.get("tracks", []))}
    with YoutubeDL({
        "quiet": True, "logger": log, "cachedir": False,
        "noplaylist": True, "skip_download": True, "ignore_no_formats_error": True,
        "socket_timeout": 20, "retries": 0, "extractor_retries": 0,
        "sleep_interval_requests": 1.25,
    }) as ydl:
        try:
            player = read_public_player(ydl, Request, item)
            details = player.get("videoDetails") or {}
            caption_list = (player.get("captions") or {}).get("playerCaptionsTracklistRenderer") or {}
            confirmed = (
                player.get("playabilityStatus", {}).get("status") == "OK"
                and details.get("videoId") == item["id"]
                and details.get("channelId") == channel_id
                and not details.get("isLive")
            )
            if confirmed and not caption_list.get("captionTracks"):
                microformat = (player.get("microformat") or {}).get("playerMicroformatRenderer") or {}
                date = (microformat.get("uploadDate") or "")[:10].replace("-", "")
                row.update(status="no_track", evidence="public_watch_player", upload_date=date)
                return row
            info = ydl.extract_info(item["url"], download=False)
            if not info or info.get("id") != item["id"] or info.get("channel_id") != channel_id:
                raise ValueError("Video ID or channel mismatch")
            row.update(title=info.get("title") or item["title"],
                       upload_date=info.get("upload_date") or "",
                       duration_seconds=info.get("duration"))
            if info.get("live_status") in ("is_live", "is_upcoming", "post_live"):
                row["status"] = "live_pending"
                return row
            tracks = list(original_tracks(info))
            row["evidence"] = "yt_dlp"
            if not tracks and (caption_list.get("captionTracks") or re.search(
                r"captions? .*missing|subtitles .*missing|subtitles.*PO Token", " ".join(log.warnings), re.I
            )):
                raise ValueError("The player advertises captions that the extractor could not retrieve")
            seen_urls = set()
            saved = {(track["kind"], track["language"]) for track in row["tracks"]}
            errors = []
            for kind, language, track in tracks:
                url = track["url"]
                if url in seen_urls or (kind, language) in saved:
                    continue
                seen_urls.add(url)
                try:
                    with ydl.urlopen(Request(url, headers=track.get("http_headers"))) as response:
                        payload = response.read()
                    cues = parse_vtt(payload)
                except (UnicodeError, ValueError) as error:
                    errors.append(f"{kind} {language}: {error}")
                    continue
                lang_file = re.sub(r"[^A-Za-z0-9._-]", "_", language)
                relative = Path("subtitles") / f"{item['id']}.{kind}.{lang_file}.vtt"
                write_atomic(run / relative, payload)
                row["tracks"].append({
                    "kind": kind, "language": language, "file": relative.as_posix(),
                    "cues": len(cues), "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest(),
                })
                saved.add((kind, language))
                time.sleep(1)
            if errors:
                row.update(status="partial" if saved else "invalid_vtt", note=" | ".join(errors))
            elif row["tracks"]:
                row["status"] = "saved"
            elif log.warnings and re.search(r"429|too many requests|captcha|sign in to confirm", " ".join(log.warnings), re.I):
                raise RuntimeError(" ".join(log.warnings))
            else:
                row["status"] = "no_track"
        except Exception as error:
            message = str(error)
            if getattr(error, "status", None) == 429 or re.search(r"\b429\b|too many requests", message, re.I):
                row["status"] = "rate_limited"
            elif re.search(r"captcha|sign in to confirm", message, re.I):
                row["status"] = "access_challenged"
            elif re.search(r"video unavailable|private video|members.only", message, re.I):
                row["status"] = "unavailable"
            elif row["tracks"]:
                row["status"] = "partial"
            row["note"] = re.sub(r"https?://\S+", "[URL]", message)[:400]
    return row


def row_state(run, item):
    path = run / "state" / f"{item['id']}.json"
    return read_json(path) if path.is_file() else {**item, "status": "pending", "tracks": []}


def build_outputs(run, channel, tab_counts, videos):
    rows = [row_state(run, item) for item in videos]
    statuses = Counter(row["status"] for row in rows)
    track_counts = Counter(track["kind"] for row in rows for track in row["tracks"])
    database = run / "knowledge.sqlite3"
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS captions USING fts5(
            video_id UNINDEXED, title UNINDEXED, upload_date UNINDEXED, language UNINDEXED,
            start_ms UNINDEXED, end_ms UNINDEXED, body, tokenize='trigram')""")
        connection.execute("DELETE FROM captions")
        for row in rows:
            for track in row["tracks"]:
                payload = (run / track["file"]).read_bytes()
                if hashlib.sha256(payload).hexdigest() != track["sha256"]:
                    raise ValueError(f"Subtitle checksum mismatch: {track['file']}")
                connection.executemany("INSERT INTO captions VALUES (?, ?, ?, ?, ?, ?, ?)", (
                    (row["id"], row["title"], row.get("upload_date", ""), track["language"], start, end, body)
                    for start, end, body in parse_vtt(payload)
                ))
        assert connection.execute("PRAGMA quick_check").fetchone() == ("ok",)
    fields = ("id", "title", "url", "upload_date", "catalog_date_approx", "tabs", "status", "evidence", "tracks", "note")
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({**row, "tabs": ",".join(row["tabs"]),
                         "tracks": json.dumps(row["tracks"], ensure_ascii=False)})
    write_atomic(run / "results.csv", output.getvalue().encode("utf-8-sig"))
    summary = {
        "channel_url": CHANNEL, "channel_id": channel, "scope": tab_counts, "videos": len(rows),
        "statuses": dict(sorted(statuses.items())), "tracks": dict(sorted(track_counts.items())),
        "videos_with_captions": sum(bool(row["tracks"]) for row in rows),
        "catalog_sha256": {tab: hashlib.sha256((run / f"{tab}.jsonl").read_bytes()).hexdigest()
                           for tab in TABS if (run / f"{tab}.jsonl").is_file()},
    }
    write_json(run / "summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False), flush=True)


def search(run, phrase):
    database = run / "knowledge.sqlite3"
    if not database.is_file():
        raise SystemExit("Search index has not been built yet")
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as connection:
        if len(phrase) >= 3:
            clause = "captions MATCH ? ORDER BY rank"
            parameter = '"' + phrase.replace('"', '""') + '"'
        else:
            clause = "instr(body, ?) > 0"
            parameter = phrase
        matches = connection.execute(
            f"SELECT video_id, title, upload_date, language, start_ms, body FROM captions WHERE {clause} LIMIT 15",
            (parameter,),
        )
        for video_id, title, date, lang, start_ms, body in matches:
            print(f"{date}  {title}  [{lang}]\n{video_url(video_id)}&t={int(start_ms) // 1000}s\n{body}\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    parser.add_argument("command", choices=("collect", "report", "search"))
    parser.add_argument("phrase", nargs="?")
    parser.add_argument("--retry-failed", action="store_true")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--cowen-state", type=Path)
    args = parser.parse_args()
    run = args.run.resolve()
    if args.command == "search":
        if not args.phrase or not args.phrase.strip():
            parser.error("search requires a non-empty phrase")
        search(run, args.phrase.strip())
        return

    channel, tab_counts, videos = load_catalog(run)
    if args.command == "collect":
        import msvcrt
        sys.path.insert(0, str(ROOT / ".deps"))
        for folder in ("state", "subtitles"):
            (run / folder).mkdir(exist_ok=True)
        with (run / "collector.lock").open("a+b") as lock:
            # The OS releases this lock when the process exits, including after a crash.
            lock.seek(0)
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                raise SystemExit("A collector is already running for this archive")
            print(f"{channel}: {len(videos)} unique videos, tabs={tab_counts}", flush=True)
            interrupted = False
            processed = 0
            last_check = time.time()
            for position, item in enumerate(videos, 1):
                previous = row_state(run, item)
                status = previous["status"]
                if status in {"saved", "no_track", "unavailable"} or (status != "pending" and not args.retry_failed):
                    continue
                row = collect_video(run, item, channel, previous)
                write_json(run / "state" / f"{item['id']}.json", row)
                print(f"{position}/{len(videos)} {item['id']} {row['status']} "
                      f"{len(row['tracks'])} track(s) {row.get('note', '')}", flush=True)
                processed += 1
                interrupted = row["status"] in {"rate_limited", "access_challenged"}
                if interrupted or processed == args.limit:
                    break
                if time.time() - last_check >= 60:
                    interrupted = check_cowen(args.cowen_state, run, last_check)
                    last_check = time.time()
                    if interrupted:
                        print("Cowen was rate limited. Pausing this collection.", flush=True)
                        break
                time.sleep(1.5)
            check_cowen(args.cowen_state, run, last_check)
            build_outputs(run, channel, tab_counts, videos)
            if interrupted:
                raise SystemExit(75)
    else:
        build_outputs(run, channel, tab_counts, videos)


if __name__ == "__main__":
    main()

