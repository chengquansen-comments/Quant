from catalog import root, channels, save
from pathlib import Path
import csv, json, time, itertools, os, re
import vtt

legacy = Path(os.getenv("COWEN_DIR", "E:/Benjamin-Cowen-本地知识库/full-2026-12-11"))
state = root / "state"


def old():
    if (legacy / "results.csv").exists():
        with (legacy / "results.csv").open(encoding="utf-8-sig") as f:
            for x in csv.DictReader(f):
                yield dict(x, channel=channels[0], tab=x["category"])


def rows(name):
    for tab in ["recent", "videos", "streams", "shorts"]:
        p = root / f"{name}.{tab}.json"
        if p.exists():
            yield from vtt.read_json(p)


def work():
    from yt_dlp import YoutubeDL
    from yt_dlp.networking import Request

    for d in [state, root / "subtitles"]:
        d.mkdir(exist_ok=True)
    done = {x["id"] for x in old() if x["status"] == "saved"}
    retry = {}
    for p in state.glob("*.json"):
        r = vtt.read_json(p)
        if r["status"] in ("saved", "no_native_track") or r["attempts"] >= 3:
            done.add(p.stem)
        else:
            retry[p.stem] = r
    while True:
        count = 0
        seen = set()
        for group in itertools.zip_longest(*(rows(n) for n in channels)):
            for x in group:
                if not x:
                    continue
                i = x["id"]
                if i in done or i in seen or not vtt.VIDEO_ID.fullmatch(i):
                    continue
                seen.add(i)
                last = retry.get(i, {})
                if time.time() < last.get("next", 0):
                    continue
                r = vtt.collect_video(root, x, YoutubeDL, Request)
                status = r["status"]
                r.update(attempts=last.get("attempts", 0) + 1, next=time.time() + 86400)
                save(state / (i + ".json"), r)
                print(
                    time.ctime(),
                    x["channel"],
                    i,
                    status,
                    r.get("note", "")[:120],
                    flush=True,
                )
                if status in ("saved", "no_native_track") or r["attempts"] >= 3:
                    done.add(i)
                    retry.pop(i, None)
                else:
                    retry[i] = r
                count += 1
                pause = (
                    3600
                    if status == "rate_limited"
                    or "sign in to confirm" in r.get("note", "").lower()
                    else 15
                )
                time.sleep(max(pause, r.get("retry_at", 0) - time.time()))
            if count >= 24:
                break
        if not count:
            if retry.keys() & seen:
                time.sleep(1800)
            elif (root / "catalog.done").exists():
                return
            else:
                time.sleep(120)


if __name__ == "__main__":
    import msvcrt

    with (root / "worker.lock").open("ab") as lock:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        work()
