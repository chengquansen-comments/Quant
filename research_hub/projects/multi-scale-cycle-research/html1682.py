"""Read reported values and the preceding month as restated on the same ECB release page."""
from monetary1681 import pd,root,Path,hashlib,out,re
import numpy as np,html
def clean(s):
    s=html.unescape(re.sub(r"<[^>]*>"," ",s))
    s=re.sub(r"[−‑‐–—﹣]","-",s)
    return " ".join(s.split())
tokens={"M3":"aggregate M3","M1":"aggregate M1","HH":"loans to households","NFC":"loans to non-financial corporations"}
def pair(text):
    values=[float(a) for a in re.findall(r"(-?\d+(?:\.\d+)?)\s*%",text)]
    if not values:return np.nan,np.nan
    if re.search("unchanged|same as",text[:text.index("%")+100],re.I):return values[0],values[0]
    return values[0],values[1] if len(values)>1 else np.nan
def parse(f,period,day):
    s=f.read_text(encoding="utf8")
    main=s[s.index("<main"):s.index("</main>")]
    title=clean(main)[:145]
    stamp=re.search(r"\d{1,2} [A-Za-z]+ \d{4}",title)[0]
    printed=pd.to_datetime(stamp,format="%d %B %Y")
    month=pd.Timestamp(period+"-01").strftime("%B %Y")
    assert month in title and printed==pd.Timestamp(day),(period,day,title[:110])
    items=[clean(x) for x in re.findall(r"(?si)<li\b[^>]*>(.*?)</li>",main)]
    body=" ".join(clean(x) for x in re.findall(r"(?si)<p\b[^>]*>(.*?)</p>",main))
    data=[]
    for code,label in tokens.items():
        lines=[v for v in items if label in v and "growth rate" in v.lower()]
        assert len(lines)==1,(period,code,lines)
        line=lines[0]
        if code in ("HH","NFC"):assert "adjusted loans" in line
        first,previous=pair(line)
        check=re.search(r"revised from\s+(-?[.\d]+)\s*%",line,re.I)
        matches=[]
        for hit in re.finditer(label,body):
            prefix=body[max(0,hit.start()-70):hit.start()]
            if "growth rate" not in prefix:continue
            sent=re.split(r"(?<!\d)\. |, averaging|, while the annual",body[hit.start():hit.start()+265])[0]
            if code=="HH" and "both unchanged" in body[hit.start():hit.start()+210]:
                v=pair(sent)[0]
                matches.append((v,v))
            else:matches.append(pair(sent))
        valid=(first,previous) in matches
        data.append(dict(period=period,day=day,axis=code,current=first,prior=previous,previous_in_note=float(check[1]) if check else np.nan,
             body_match=valid,candidates=len(matches)))
    return data
def run():
    p=Path("r1682");p.mkdir(exist_ok=True)
    index=pd.read_csv("r1681/calendar.csv")
    a=index[index.file.str.endswith(".html")].copy()
    a["sha256"]=[hashlib.sha256((root/f).read_bytes()).hexdigest() for f in a.file]
    path=p/"inputs.csv"
    if path.exists():assert pd.read_csv(path).sha256.tolist()==a.sha256.tolist()
    else:out(a[["period","day","file","href","sha256"]],path)
    d=pd.DataFrame([item for r in a.itertuples() for item in parse(root/r.file,r.period,r.day)])
    assert len(d)==396 and d[["current","prior"]].notna().all().all()
    assert d.body_match.all()
    out(d,p/"values.csv")
    print(d.groupby("axis").body_match.sum())
if __name__=="__main__":run()
