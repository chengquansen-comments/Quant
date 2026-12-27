from pathlib import Path
import json, time, sys

root = Path(__file__).resolve().parent
channels = [
    "benjaminjcowen",
    "TraderLion",
    "TradingwithRayner",
    "smbcapital",
    "HumbledTraderOfficial",
    "rhinofinance",
]


def save(file, obj):
    tmp = file.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf8")
    tmp.replace(file)


if __name__ == "__main__":
    from yt_dlp import YoutubeDL

    (root / "catalog.done").unlink(missing_ok=True)
    for tab, limit in [
        ("videos", 12),
        ("videos", None),
        ("streams", None),
        ("shorts", None),
    ]:
        for name in channels:
            path = root / (name + "." + ("recent" if limit else tab) + ".json")
            if "--resume" in sys.argv and path.exists():
                continue
            try:
                with YoutubeDL(
                    dict(
                        quiet=True,
                        extract_flat=True,
                        playlistend=limit,
                        socket_timeout=20,
                        sleep_interval_requests=1,
                        retries=2,
                        extractor_retries=2,
                    )
                ) as y:
                    d = y.extract_info(
                        "https://www.youtube.com/@" + name + "/" + tab, download=False
                    )
                    cid = d.get("channel_id") or d["entries"][0]["channel_id"]
                    assert cid and cid.startswith("UC")
                    rows = [
                        dict(
                            id=x["id"],
                            title=x.get("title"),
                            channel=name,
                            cid=cid,
                            tab=tab,
                        )
                        for x in d["entries"]
                        if x
                    ]
                    assert rows
                    save(path, rows)
                    print(path, cid, len(rows), flush=True)
            except Exception as e:
                print(name, tab, str(e)[:300], flush=True)
                if "429" in str(e):
                    sys.exit(1)
            time.sleep(2)

    (root / "catalog.done").touch()
