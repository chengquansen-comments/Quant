import runpy
from kb import chunks, db
from vtt import select_track

sample = b"""WEBVTT

00:00:00.000 --> 00:00:01.000
risk

00:00:01.000 --> 00:00:03.000
risk
level

00:00:03.000 --> 00:00:03.010
level

00:00:03.010 --> 00:00:04.000
level
rises

00:00:32.000 --> 00:00:35.000
end"""
assert list(chunks(sample)) == [("risk level rises", 0), ("end", 32)]
assert (
    select_track(
        {
            "automatic_captions": {
                "zh-Hans": [{"ext": "vtt", "url": "https://example.com/?tlang=zh"}]
            }
        },
        "zh",
    )
    is None
)
assert db.execute("pragma quick_check").fetchone() == ("ok",)
assert (
    db.execute("select sum(segments) from videos").fetchone()
    == db.execute("select count(*) from passages").fetchone()
)
print(
    db.execute(
        "select channel,count(*),sum(segments) from videos group by channel"
    ).fetchall()
)
find = runpy.run_path("search.pyw")["results"]
for c in db.execute("select distinct channel from videos").fetchall():
    name = c[0]
    phrase = (
        db.execute(
            "select body from passages join videos on id=video where channel=? limit 1",
            (name,),
        )
        .fetchone()[0]
        .split()[0]
    )
    assert next(find(phrase, name))[0] == name
print("Passed")
