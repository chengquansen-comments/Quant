from __future__ import annotations

import argparse
import csv
import hashlib
import html
import io
import json
import random
import re
import sqlite3
import sys
import tempfile
import time
from collections import Counter
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

SEED = 20261211
VIDEO_ID = re.compile(r"[-\w]{11}", re.ASCII)
CLOCK = r"(?:\d{2,}:)?\d{2}:\d{2}\.\d{3}"
TIMING = re.compile(rf"^({CLOCK})[ \t]+-->[ \t]+({CLOCK})(?:[ \t].*)?$")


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
    return (
        int(whole)
        + 60 * int(parts[-2])
        + (3600 * int(parts[0]) if len(parts) == 3 else 0)
    ) * 1000 + int(millis)


def parse_vtt(data):
    source = data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    if not source.splitlines() or not re.match(
        r"^WEBVTT(?:[ \t].*)?$", source.splitlines()[0]
    ):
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
                payload = " ".join(lines[index + 1 :])
                text = " ".join(html.unescape(re.sub(r"<[^>]*>", "", payload)).split())
                if text and end > start:
                    cues.append((start, end, text))
                break
    if not cues:
        raise ValueError("No timed, non-empty cues")
    return cues


def select_track(info, prefix):
    for kind, field in [("manual", "subtitles"), ("automatic", "automatic_captions")]:
        tracks = info.get(field) or {}
        languages = dict.fromkeys(["en-orig", "en", "en-US", "en-GB", *sorted(tracks)])
        for lang in languages:
            if not re.fullmatch(prefix + r"(?:-[A-Za-z0-9]+)*", lang):
                continue
            for track in tracks.get(lang, []):
                if (
                    track.get("ext") == "vtt"
                    and track.get("url")
                    and "tlang=" not in track["url"]
                ):
                    return kind, lang, track
    return None


class ExtractionLog:
    def debug(self, _message):
        pass

    def warning(self, _message):
        pass

    def error(self, _message):
        pass


def collect_video(run, item, downloader, request, *, options=None):
    video_id = item["id"]
    row = {
        **item,
        "url": video_url(video_id),
        "upload_date": "",
        "status": "request_failed",
    }
    with downloader(
        {
            "quiet": True,
            "no_warnings": True,
            "logger": ExtractionLog(),
            "cachedir": False,
            "noplaylist": True,
            "skip_download": True,
            "ignore_no_formats_error": True,
            "socket_timeout": 15,
            "retries": 0,
            "extractor_retries": 0,
            "sleep_interval_requests": 0.75,
            **(options or {}),
        }
    ) as ydl:
        try:
            info = ydl.extract_info(row["url"], download=False)
            if (
                not info
                or info.get("id") != video_id
                or info.get("channel_id") != item["cid"]
            ):
                raise ValueError("Video ID or channel did not match the sample")
            row.update(
                title=info.get("title") or item["title"],
                upload_date=info.get("upload_date") or "",
                duration_seconds=info.get("duration"),
            )
            chosen = select_track(
                info, "zh" if item["channel"] == "rhinofinance" else "en"
            )
            if chosen is None:
                row["status"] = "no_native_track"
                return row
            kind, lang, track = chosen
            row.update(track_kind=kind, language=lang)
            source = parse_qs(urlsplit(track["url"]).query)
            if source.get("tlang"):
                row["note"] = (
                    "YouTube translation from " + source.get("lang", ["unknown"])[0]
                )
            with ydl.urlopen(
                request(track["url"], headers=track.get("http_headers"))
            ) as response:
                payload = response.read()
        except Exception as error:
            message = str(error)
            if getattr(error, "status", None) == 429 or re.search(
                r"\b429\b|too many requests", message, re.I
            ):
                row["status"] = "rate_limited"
                headers = getattr(getattr(error, "response", None), "headers", None)
                retry = headers.get("Retry-After") if headers else None
                if retry:
                    try:
                        row["retry_at"] = (
                            time.time() + int(retry)
                            if retry.isdigit()
                            else parsedate_to_datetime(retry).timestamp()
                        )
                    except (ValueError, TypeError, OverflowError, OSError):
                        pass
            elif re.search(
                r"video unavailable|private video|members.only|sign in to confirm",
                message,
                re.I,
            ):
                row["status"] = "unavailable"
            row["note"] = re.sub(r"https?://\S+", "[URL]", message)[:450]
            return row

    try:
        cues = parse_vtt(payload)
    except (UnicodeError, ValueError) as error:
        row.update(status="invalid_vtt", note=str(error))
        return row
    relative = Path("subtitles") / f"{video_id}.{lang}.vtt"
    write_atomic(run / relative, payload)
    row.update(
        status="saved",
        file=relative.as_posix(),
        cues=len(cues),
        bytes=len(payload),
        sha256=hashlib.sha256(payload).hexdigest(),
        last_end_ms=max(cue[1] for cue in cues),
    )
    return row
