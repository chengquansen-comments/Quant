"""Aggregate Beige Book national directional mentions; no report prose in published files."""
from registry1805 import pd,Path,root,hashlib,out
from words1806 import html,re,slices,classify,axes
from collections import Counter
import numpy as np
from reprice1293 import store
def text(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>"," ",s)).split())
def details(r):
    f=root/r.file
    src=f.read_bytes()
    s=src.decode("utf-8-sig")
    raw=s[s.index("<main"):s.index("</main>")]
    title=text(re.search(r"(?si)<h1\b.*?>(.*?)</h1>",raw)[1])
    assert "national summary" in title.lower(),(r.code,title[:65])
    region=raw.split('class="i9-c-rich-text-area">')[-1]
    assert region!=raw
    body=text(region)
    date_re=r"([A-Za-z]+\s+\d{1,2}(?:st|nd|rd|th)?\s*,?\s+(?:19|20)\d\d)"
    printed=re.search(date_re,body[:138])
    assert printed,(r.code,body[:70])
    day=pd.to_datetime(printed[1])
    stamp=re.search(r"(?:collected on or before|collected through|collected as of|collected by|collected before)\s+"+date_re,body[:620],re.I)
    cutoff=pd.to_datetime(stamp[1]) if stamp else pd.NaT
    raw_bound=cutoff
    quality="not_given" if not stamp else "before" if "collected before" in stamp[0].lower() else "through"
    if r.code=="2020-05":cutoff=pd.Timestamp("2020-05-18");quality="board_note"
    if r.code=="2021-03":cutoff=pd.NaT;quality="missing_year"
    if r.code=="2021-10":cutoff=pd.NaT;quality="inconsistent_year"
    if r.code=="2022-07":cutoff=pd.Timestamp("2022-07-06");quality="board_differs"
    marker=re.search("Highlights by Federal Reserve District",body,re.I)
    if not marker and day.year>=2017:raise ValueError((r.code,"section"))
    truncated=body[:marker.start()] if marker else body
    parts=re.split(r"(?i)</p>|</h[2-6]>",region)
    summary=dict(code=r.code,day=day,cutoff=cutoff,archive_bound=raw_bound,bound_type=quality,lag=(day-cutoff).days,listed=r.listed,
        sha256=hashlib.sha256(src).hexdigest(),file=r.file,url=r.url,
        full_words=len(body.split()),national_words=len(truncated.split()),districts=bool(marker))
    return summary,parts
def sentences(parts):
    national=True
    for chunk in parts:
        paragraph=text(chunk)
        if re.search("Highlights by Federal Reserve District",paragraph,re.I):national=False
        for phrase in slices(paragraph):
            yield national,phrase
def readings(r,parts):
    log=[]
    for j,(national,phrase) in enumerate(sentences(parts)):
        for k,f,s,label in classify(phrase):
            digest=hashlib.sha256(phrase.encode()).hexdigest()
            log.append(dict(code=r["code"],section="national" if national else "districts",
                i=j,axis=k,expect=f,sign=s,status=label,digest=digest))
    return log
def summarize(meta,log):
    index=meta.set_index("code")
    rows=[]
    for mode,d in [("national",log[log.section=="national"]),("all",log)]:
        for future,g in d.groupby("expect"):
            for k in axes:
                grp=g[g.axis==k]
                counts=pd.crosstab(grp.code,grp.sign).reindex(index=index.index,columns=[-1.,0.,1.],fill_value=0)
                total=grp.groupby("code").size().reindex(index.index,fill_value=0)
                for code,(down,flat,up) in zip(index.index,counts.to_numpy()):
                    n=up+down+flat
                    rows.append(dict(code=code,day=index.loc[code,"day"],mode=mode,expect=future,axis=k,
                        up=up,down=down,flat=flat,n=n,unmatched=total.loc[code]-n,
                        balance=(up-down)/n if n else np.nan))
    return pd.DataFrame(rows)
def run():
    a=pd.read_csv("r1805/catalog.csv")
    records=[];terms=[]
    for r in a.itertuples():
        meta,parts=details(r)
        records.append(meta);terms+=readings(meta,parts)
    d=pd.DataFrame(records)
    assert len(d)==240 and d.day.is_unique and d.day.is_monotonic_increasing
    assert d.cutoff.isna().eq(d.lag.isna()).all() and d.lag.dropna().between(0,45).all()
    path=Path("r1807");path.mkdir(exist_ok=True)
    f=path/"sources.csv"
    if f.exists():assert pd.read_csv(f).sha256.tolist()==d.sha256.tolist()
    out(d,f)
    marks=pd.DataFrame(terms)
    store(marks,path/"sentences.csv.gz")
    signals=summarize(d,marks)
    out(signals,path/"signals.csv")
    head=signals[signals.expect==0].copy()
    head["era"]=np.where(head.day.dt.year<2017,"earlier","later")
    out(head.groupby(["era","mode","axis"]).agg(n=("day","size"),usable=("balance","count"),
        median=("n","median"),up=("balance",lambda v:v.gt(0).sum()),down=("balance",lambda v:v.lt(0).sum())).reset_index(),path/"support.csv")
    print(len(marks),len(signals))
if __name__=="__main__":run()
