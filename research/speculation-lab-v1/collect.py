"""Collect native caption tracks and metadata for the public Speculation Lab catalog."""
import json
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
sys.path[:0] = [str(ROOT / "packages/http"), str(ROOT / "packages")]
from yt_dlp import YoutubeDL
from yt_dlp.networking import Request

CHANNEL = "UCjQfmtuNPsHXVMhK74hFpog"
TABS = {"videos":"常规视频","shorts":"Shorts","streams":"直播回放"}
SETTINGS = dict(quiet=True, no_warnings=True, cachedir=False, ignore_no_formats_error=True,
                noplaylist=True, skip_download=True, socket_timeout=14, extractor_retries=1,
                retries=0, js_runtimes={"node":{}},
                extractor_args={"youtube":{"skip":["hls","dash","translated_subs"]}})


def write(path, content):
    tmp = path.with_suffix(path.suffix+".part")
    tmp.write_bytes(content if isinstance(content,bytes) else json.dumps(content,ensure_ascii=False,indent=1).encode())
    tmp.replace(path)


def catalog():
    items={}
    for tab,kind in TABS.items():
        for item in json.loads(Path(tab+".json").read_text(encoding="utf-8")):
            vid=item["id"]
            assert re.fullmatch(r"[\w-]{11}",vid,re.ASCII)
            items.setdefault(vid,dict(id=vid,title=item["title"],kind=kind,access=item["availability"],
                                      duration=item["duration"],date="",url="https://www.youtube.com/watch?v="+vid))
    return items


def track(info):
    for group in ("subtitles","automatic_captions"):
        options=info.get(group) or {}
        for lang in dict.fromkeys(["zh-Hans","zh-Hans-orig","zh-CN","zh","zh-orig","zh-Hant",*options]):
            if not (lang.startswith("zh") or lang.startswith("cmn")):
                continue
            for t in options.get(lang,[]):
                if t.get("ext")=="vtt" and "tlang" not in parse_qs(urlsplit(t["url"]).query):
                    return group,lang,t
    return None


def collect(row, ydl):
    try:
        info=ydl.extract_info(row["url"],download=False)
        if info.get("id")!=row["id"] or info.get("channel_id")!=CHANNEL:
            return dict(row,status="metadata_error",note="unverified channel or video")
        row.update(date=info.get("upload_date") or "",duration=info.get("duration") or row["duration"],
                   description=(info.get("description") or "")[:2500])
        chosen=track(info)
        if not chosen:
            return dict(row,status="no_zh",languages=list(info.get("subtitles",{}))[:10])
        group,lang,t=chosen
        for n in range(2):
            try:
                with ydl.urlopen(Request(t["url"],headers=t.get("http_headers"))) as response:
                    data=response.read()
                break
            except Exception as exc:
                if n or getattr(exc,"status",None)==429 or "429" in str(exc):
                    raise
                time.sleep(2)
        if not data.startswith(b"WEBVTT") or b"-->" not in data:
            return dict(row,status="empty_vtt")
        write(Path("vtt")/(row["id"]+".vtt"),data)
        return dict(row,status="saved",lang=lang,source=group)
    except Exception as exc:
        msg=re.sub(r'https?://\S+',"[url]",str(exc))[:250]
        status="network_error"
        if "429" in msg or getattr(exc,"status",None)==429:
            status="rate_limited"
        elif re.search("members.only|members of this channel|Join this channel",msg,re.I):
            status="members"
        elif re.search("private video|video unavailable",msg,re.I):
            status="unavailable"
        return dict(row,status=status,note=msg)


def main():
    for folder in ("state","vtt"):
        Path(folder).mkdir(exist_ok=True)
    items=catalog()
    top="T1CawPmNG-0 ZGjR6tzCJa8 8xEw0IlH5O8 EucLjn0Wdnw BnwF-ggV-aY 73GyzKU4M2s lRWeCXedxEM XGprSA41GNA jisAP61oZsE 8cOkijqSyE4 14sTCZs-q70 dOoDBhX9sx8 80Opy64nU8E 0HmddXBIZU0 vRRU8vR27Wo PdK0L0h8Dek eXvgLNTB8V0 SFxjP896f50 3Fxp9ZWWD3A 1WT2BJgjU54".split()
    queue=[]
    cooldown=0
    for vid in dict.fromkeys(top+list(items)):
        if vid not in items:
            continue
        row=items[vid]
        path=Path("state")/(vid+".json")
        if row["access"]=="subscriber_only":
            if not path.exists():
                write(path,dict(row,status="members",attempts=0))
            continue
        old=json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        if old.get("status")=="rate_limited":
            cooldown=max(cooldown,path.stat().st_mtime+3600)
        if old.get("status") in ("saved","members","unavailable") or old.get("attempts",0)>=2:
            continue
        queue.append((old.get("attempts",0),row,path))
    queue.sort(key=lambda entry:entry[0])
    print("pending",len(queue),"cooldown",max(0,int(cooldown-time.time())),flush=True)
    if cooldown>time.time() or "--status" in sys.argv:
        return
    limit=int(sys.argv[1]) if len(sys.argv)>1 else len(queue)
    with YoutubeDL(SETTINGS) as ydl:
        for i,(attempts,row,path) in enumerate(queue[:limit],1):
            result=collect(row,ydl)
            result["attempts"]=attempts+1
            write(path,result)
            print(time.strftime("%H:%M:%S"),i,row["id"],result["status"],result.get("lang",""),result.get("note","")[:70],flush=True)
            if result["status"]=="rate_limited":
                break
            time.sleep(1)


if __name__=="__main__":
    import msvcrt
    with open("collector.lock","a+b") as lock:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        main()
