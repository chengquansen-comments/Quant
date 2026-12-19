"""Build the CRL reading library offline from the local Cowen archive."""
import argparse
import hashlib
import html
import json
import re
import sqlite3
import statistics
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOPICS = {
    "K1": ("市场周期", "market cycle|market cycles|four year cycle|4 year cycle|cycle top|cycle bottom|cycle peak|lengthening cycles|diminishing returns|halving|capitulation|cycle low|post halving|pre halving|bear market|bull market cycle|accumulation phase|crypto winter"),
    "K2": ("长期估值", "logarithmic|log regression|fair value|regression band|regression bands|equilibrium band|bubble phase|bubble territory|overvalued|undervalued|valuation band|return on investment|roi|time weighted|rainbow chart|realized price|beauty of mathematics|price prediction|power law"),
    "K3": ("趋势与技术分析", "bull market support|bear market resistance|moving average|moving averages|sma|ema|rsi|macd|death cross|golden cross|higher low|lower high|support level|resistance level|trend line|trendline|weekly close|weekly candle|double top|breakout|breakdown|fibonacci|bollinger|technical analysis"),
    "K4": ("宏观经济", "inflation|cpi|pce|fed funds|federal reserve|interest rate|interest rates|rate hike|rate hikes|rate cuts|rate cut|recession|unemployment|jobs report|labor market|labour market|nonfarm payrolls|yield curve|treasury yields|sahm rule|business cycle|monetary policy|fomc|gdp|stagflation|powell|economic data"),
    "K5": ("流动性与美元", "liquidity|quantitative tightening|quantitative easing|balance sheet|reverse repo|treasury general account|tga|stablecoin|stablecoins|money supply|global m2|m2|dollar index|dxy|usdt dominance|tether dominance|money printer|qt|qe"),
    "K6": ("相对强弱与轮动", "bitcoin dominance|btc dominance|dominance|eth btc|ethereum bitcoin ratio|bitcoin pair|bitcoin pairs|alt btc|alt bitcoin|against bitcoin|against btc|relative to bitcoin|relative to btc|outperform bitcoin|outperforming bitcoin|altcoin season|alt season|altseason|altcoin reckoning|satoshi|satoshis|market share|rotation|total 3|total3|eth valuation|bitcoin valuation of|bitcoin denominated"),
    "K7": ("风险指标", "risk metric|risk metrics|risk level|risk levels|risk bands|risk band|social risk|on chain|fear and greed|fear greed|mvrv|nupl|sopr|puell|realized cap|realized value|risk indicator|risk score|risk analysis|risk model|social interest|social statistics|social metrics|social media metrics|risk chart|risk dashboard|risk adjusted|sharpe ratio|volatility"),
    "K8": ("投资决策与仓位", "dca|dcing|dollar cost|dollar costing|risk management|position size|portfolio|asset allocation|cash position|cash reserves|taking profits|take profits|take profit|de risk|derisk|risk tolerance|buying strategy|selling strategy|my strategy|my plan|investment strategy|rebalancing|rebalance|buy more|accumulate more|lump sum|my allocation|my holdings|my approach|how i invest"),
}
GUEST = re.compile(r"\b(interview|discussion|guest|podcast|panel|nfa live|no shill|fireside|conference|featuring|ft\.|with (?:ben|gareth|jordan|raoul|george|rob|david|james))\b",re.I)
PROMO = re.compile(r"subscribe to (?:the|my|our|this) channel|give (?:the|this) video a thumbs up|check out (?:the |our )?(?:sale|premium)|promo code|discount code|link in the description|join the premium|cryptoverse premium",re.I)
TOKEN = re.compile("[a-z0-9]+")
TAG = re.compile(r"<[^>]+>")
TIME = re.compile(r"^(\d+):(\d\d):(\d\d)\.(\d\d\d) --> (\d+):(\d\d):(\d\d)\.(\d\d\d)")
CODES = list(TOPICS)
# One iteration per word, with all phrases indexed by their last token.
ENDINGS = {}
for key, (_, terms) in TOPICS.items():
    for term in terms.split("|"):
        words = term.split()
        ENDINGS.setdefault(words[-1], []).append((words, key))


def matches(text):
    words = TOKEN.findall(text.lower())
    counts = Counter()
    for i, word in enumerate(words, 1):
        for phrase, key in ENDINGS.get(word, ()):
            if words[i-len(phrase):i] == phrase:
                counts[key] += 1
    return counts


def millis(h, m, s, ms):
    return ((h * 60 + m) * 60 + s) * 1000 + ms


def clean(data, rolling):
    """Drop only duplicated display rows in adjacent YouTube rolling captions."""
    recent = []
    previous_end = -1
    for block in re.split(r"\n[ \t]*\n", data.replace("\r\n", "\n").replace("\r", "\n")):
        lines = block.splitlines()
        if not lines or lines[0].startswith(("WEBVTT", "NOTE", "STYLE", "REGION")):
            continue
        for i, line in enumerate(lines[:2]):
            timing = TIME.match(line)
            if not timing:
                continue
            values = list(map(int, timing.groups()))
            start, end = millis(*values[:4]), millis(*values[4:])
            body = [" ".join(html.unescape(TAG.sub("", s)).split()) for s in lines[i+1:]]
            visible = [s for s in body if s]
            if not visible or end <= start:
                break
            keep = visible
            if rolling and start - previous_end <= 120 and (len(body)>1 or end-start <= 20):
                for n in range(min(len(recent), len(visible)),0,-1):
                    if recent[-n:] == visible[:n]:
                        keep = visible[n:]
                        break
            recent, previous_end = visible, end
            if keep:
                yield start, end, " ".join(keep)
            break


def paragraphs(cues):
    parts = []
    length = 0
    for start, end, text in cues:
        if parts and (start - last > 4500 or length >= 115 or
                      (length >= 55 and re.search(r'[.!?]["”]?$',parts[-1]))):
            yield first, last, " ".join(parts)
            parts, length = [], 0
        if not parts:
            first = start
        parts.append(text)
        length += len(text.split())
        last = end
    if parts:
        yield first, last, " ".join(parts)


def make_entry(row, kind, path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError("Source mismatch " + row["id"])
    segments = list(paragraphs(clean(raw.decode("utf-8-sig"),row["track_kind"]=="automatic")))
    if not segments or any(a<0 or b<=a for a,b,_ in segments):
        raise ValueError("Invalid transcript " + row["id"])
    title = matches(row["title"])
    counts = Counter()
    hits = []
    for start, end, text in segments:
        found = matches(text)
        counts.update(found)
        hits.append(found)
    threshold = max(2, round(len(segments)**0.5 * .75))
    scores = {key: min(title[key],2)*5 + counts[key]**.65 for key in CODES
              if title[key] or counts[key] >= threshold or (len(segments)<=3 and counts[key])}
    keys = sorted(scores, key=scores.get, reverse=True)
    labels = [k for k in keys if title[k] or scores[k]>=scores[keys[0]]*.32][:3]
    flags = []
    if kind=="直播回放" or GUEST.search(row["title"]):
        flags.append("发言人待核")
    if row.get("note","").startswith("YouTube translation"):
        flags.append("转译轨")
    elif row["language"]=="en" and row["track_kind"]=="automatic":
        flags.append("原语种待核")
    if row["duration_seconds"] and row["last_end_ms"]<800*row["duration_seconds"]:
        flags.append("尾段待核")
    promo = [bool(PROMO.search(t)) for _,_,t in segments]
    order = sorted(range(len(segments)), key=lambda i: (
        not promo[i], sum(min(3,hits[i][k])*(3 if j==0 else 1) for j,k in enumerate(labels)),
        min(len(segments[i][2]),280), -i), reverse=True)
    best = order[0]
    entry = dict(id=row["id"], date=row["upload_date"], title=row["title"], kind=kind,
                 topics=labels, flags=flags, words=sum(len(t.split()) for _,_,t in segments),
                 paragraphs=len(segments), highlight=best, duration=row["duration_seconds"],
                 track=row["track_kind"], source_lang=row.get("note",""))
    return entry, [(a,b,t,p) for (a,b,t),p in zip(segments,promo)]


def build(source, out):
    import csv
    with (source/"results.csv").open(encoding="utf-8-sig",newline="") as f:
        catalog = list(csv.DictReader(f))
    kinds = {row["id"]:row["category"] for row in catalog if row["status"]=="saved"}
    if len(kinds) != sum(row["status"]=="saved" for row in catalog):
        raise ValueError("Duplicate video ID")
    text_dir = out / "text"
    data_dir = out / "data"
    for folder in (text_dir,data_dir):
        folder.mkdir(parents=True,exist_ok=True)
    tmp = out / "library.building.sqlite3"
    if tmp.exists():
        raise FileExistsError(tmp)
    db = sqlite3.connect(tmp)
    db.execute("CREATE TABLE videos(id TEXT PRIMARY KEY, date TEXT, title TEXT, kind TEXT, topics TEXT, flags TEXT, words INTEGER, duration REAL, track TEXT, source_lang TEXT)")
    db.execute("CREATE VIRTUAL TABLE passages USING fts5(video_id UNINDEXED, seq UNINDEXED, start_ms UNINDEXED, end_ms UNINDEXED, promo UNINDEXED, body)")
    db.execute("CREATE TABLE spans(video_id TEXT PRIMARY KEY, first_row INTEGER, last_row INTEGER)")
    entries, group = [], {}
    n = 0
    for i, vid in enumerate(sorted(kinds),1):
        row = json.loads((source/"state"/(vid+".json")).read_text(encoding="utf-8"))
        if not re.fullmatch(r"[-_a-zA-Z0-9]{11}",vid) or row["id"]!=vid or row["status"]!="saved":
            raise ValueError(vid)
        meta, spans = make_entry(row,kinds[vid],source/row["file"])
        db.execute("INSERT INTO videos VALUES (?,?,?,?,?,?,?,?,?,?)",(
            vid,meta["date"],meta["title"],meta["kind"]," ".join(meta["topics"]),
            " ".join(meta["flags"]),meta["words"],meta["duration"],meta["track"],meta["source_lang"]))
        db.executemany("INSERT INTO passages(rowid,video_id,seq,start_ms,end_ms,promo,body) VALUES (?,?,?,?,?,?,?)",
                       ((n+j+1,vid,j,a,b,p,t) for j,(a,b,t,p) in enumerate(spans)))
        db.execute("INSERT INTO spans VALUES (?,?,?)",(vid,n+1,n+len(spans)))
        n += len(spans)
        body = "\n\n".join(t for _,_,t,_ in spans)
        (text_dir/(vid+".txt")).write_text(body+"\n",encoding="utf-8")
        meta["group"] = (i-1)//50
        group[vid]=spans
        entries.append(meta)
        if i%50==0 or i==len(kinds):
            (data_dir/f'{meta["group"]}.js').write_text(
                "CRL_DATA["+str(meta["group"])+"]="+json.dumps(group,ensure_ascii=False)+";\n",encoding="utf-8")
            group={}
            db.commit()
        if i%500==0:
            print(i,n,flush=True)
    assert db.execute("SELECT count(*) FROM passages").fetchone()[0]==n
    db.execute("INSERT INTO passages(passages) VALUES ('integrity-check')")
    db.commit()
    db.close()
    entries.sort(key=lambda x:x["date"],reverse=True)
    (out/"catalog.json").write_text(json.dumps(entries,ensure_ascii=False,indent=1),encoding="utf-8")
    tmp.replace(out/"library.sqlite3")
    print(len(entries),n,sum(r["words"] for r in entries),Counter(r["topics"][0] if r["topics"] else "待复核" for r in entries))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    build(args.source.resolve(),args.output.resolve())
