"""Build a separate local topic index. Never mutate the subtitle store."""
import sqlite3, json, hashlib, os
from pathlib import Path
from collections import Counter

root = Path(__file__).resolve().parent
topics = [
    (
        "趋势识别与市场状态",
        "define the trend|uptrend|downtrend|moving average|trading range",
        "趋势|均线|震荡",
    ),
    (
        "选股与资产轮动",
        "relative strength|sector rotation|stocks in play|bitcoin dominance|outperform",
        "强弱|轮动|选股|跑赢",
    ),
    ("入场与突破确认", "breakout|false break|breakdown|entry point|buildup", "突破|破位|入场|进场"),
    (
        "仓位管理与动态加仓",
        "position sizing|position size|size up|progressive exposure|adding to|scale in",
        "仓位|加仓|建仓",
    ),
    (
        "止损与风险收缩",
        "stop loss|hard stop|cut my size|size down|cut losses|daily loss",
        "止损|减仓|风控",
    ),
    (
        "盈利延续与退出",
        "trailing stop|trail my stop|take partials|take profit|profit target|scale out",
        "止盈|获利|落袋",
    ),
    (
        "回撤恢复与重新入场",
        "get back in|reentry|re entry|drawdown|second entry|re enter",
        "回撤|重仓回来|重新进|重新买|收回去",
    ),
    (
        "市场周期与极端风险",
        "market cycle|bear market|distribution days|capitulation|risk levels|market breadth",
        "周期|恐慌|流动性|熊市|危机",
    ),
]
names = {
    "benjaminjcowen": "Cowen",
    "TraderLion": "TraderLion",
    "TradingwithRayner": "Rayner Teo",
    "smbcapital": "SMB Capital",
    "HumbledTraderOfficial": "Humbled Trader",
    "rhinofinance": "视野环球财经",
}


def source():
    return sqlite3.connect(
        (root.parent / "traders.sqlite3").as_uri() + "?mode=ro", uri=True
    )


if __name__ == "__main__":
    d = source()
    d.execute("begin")
    out = sqlite3.connect(root / "building.tmp")
    out.executescript(
        "drop table if exists hits;create table hits(topic int,video text,sec int,passage int,primary key(topic,passage)) without rowid;"
    )
    summary = []
    for j, (topic, en, zh) in enumerate(topics, 1):
        seen = set()
        sql = "select video,sec,passages.rowid,channel from passages join videos on video=id where passages match ?"

        def stream():
            yield from d.execute(
                sql, (" OR ".join('"' + a + '"' for a in en.split("|")),)
            )
            for i, s, t, r in chinese:
                if any(term in t for term in zh.split("|")):
                    yield i, s, r, "rhinofinance"

        if j == 1:
            chinese = list(
                d.execute(
                    "select video,sec,body,passages.rowid from passages join videos on video=id where channel='rhinofinance'"
                )
            )
        for v, s, p, c in stream():
            out.execute("insert or ignore into hits values(?,?,?,?)", (j, v, s, p))
            seen.add((c, v))
        counts = Counter(c for c, v in seen)
        summary.append(
            [
                len(seen),
                out.execute("select count(*) from hits where topic=?", (j,)).fetchone()[
                    0
                ],
                *[counts[c] for c in names],
            ]
        )
    out.commit()
    out.close()
    os.replace(root / "building.tmp", root / "topics.sqlite3")
    fingerprint = hashlib.sha256()
    for row in d.execute("select id,channel,sha,segments from videos order by id"):
        fingerprint.update(json.dumps(row).encode())
    stats = dict(
        videos=d.execute("select count(*) from videos").fetchone()[0],
        segments=d.execute("select count(*) from passages").fetchone()[0],
        digest=fingerprint.hexdigest(),
        counts=summary,
    )
    (root / "stats.json").write_text(json.dumps(stats, indent=2))
    print(stats)
