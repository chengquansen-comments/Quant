"""Extract original MFI rate levels. Broad stability in the text is not coded as an exact zero."""
from bank1748 import pd,Path,root,re,hashlib,out
from mirhistory1749 import axes
from html1682 import clean
import numpy as np
def parse(r):
    f=root/r.file
    raw=f.read_text(encoding="utf8")
    a=raw[raw.index("<main"):raw.index("</main>")]
    text=clean(a)
    assert pd.Timestamp(r.period+"-01").strftime("%B %Y").lower() in text[:148].lower()
    stamp=pd.to_datetime(re.search(r"\d{1,2} [a-zA-Z]+ 20\d\d",text[:153])[0],format="%d %B %Y")
    assert stamp==pd.Timestamp(r.day)
    if r.period=="2019-03":
        assert "<del>22</del><ins>15</ins>" in a and "14 May 2019" in a
        a=re.sub(r"(?si)<ins>.*?</ins>","",a).replace("<del>","").replace("</del>","")
    else:assert "<del>" not in a
    items=[q for s in re.findall(r"(?si)<li\b[^>]*>(.*?)</li>",a) if "%" in (q:=clean(s))]
    early=r.period<"2020-01"
    if not early:assert len(items)==3,len(items)
    else:assert "L22.A.R.A.2240" in a and "L22.A.R.A.2250" in a
    lines=[]
    for i,item in enumerate(items):
        lower=item.lower()
        if not early:
            assert ["corporations","corporations","households"][i] in lower
            assert ["house purchase","overnight","overnight"][i] in lower
        marks=list(re.finditer(r"(-?\s*\d+(?:\.\d+)?)\s*%",item))
        if not early:assert len(marks)==2,item
        shared="respectively" in lower
        for j,hit in enumerate(marks):
            val=float(hit[1].replace(" ",""))
            phrase=lower[0 if j==0 or shared else marks[0].end():hit.start()]
            bps=re.findall(r"(increased|decreased|rose|fell|declined) by (\d+) basis point",phrase)
            delta=np.nan;mode="no_number"
            if shared and "both by 5 basis points" in phrase and "decreased" in phrase:
                assert r.period=="2019-08"
                delta=-5;mode="explicit"
            elif len(bps)==1 and not shared:
                delta=int(bps[0][1])*(1 if bps[0][0] in ("increased","rose") else -1)
                mode="explicit"
            elif re.search("broadly unchanged|broadly stable|almost unchanged",phrase):mode="broad"
            elif re.search("unchanged|constant|stable|no change",phrase):mode="stable"
            if early:
                axis=["firm","home","firm_term","house_term"][len(lines)]
                assert ("corporations" if axis.startswith("firm") else "households") in lower
                assert ("new loans" if axis in ("firm","home") else "deposits") in lower
            else:axis=axes[i*2+j]
            lines.append(dict(period=r.period,day=r.day,axis=axis,rate=val,reported=delta,mode=mode,
                 shared=shared,notice=bool(re.search("corrigendum|correction",text[:500],re.I))))
    if early:assert len(lines)==4
    if r.period.startswith("2019"):
        notes=[text[m.start():].split(". ")[0] for m in re.finditer("overnight deposits",text,re.I)]
        assert len(notes)==2
        for k,phrase in zip(["firm_night","house_night"],notes):
            values=re.findall(r"(-?\d+\.\d+)%",phrase)
            assert len(values)==1 or ("respectively" in phrase and len(values)==2)
            lines.append(dict(period=r.period,day=r.day,axis=k,rate=float(values[-1]),reported=np.nan,
                mode="body",shared=len(values)==2,notice=False))
    return lines
def scan():
    items=pd.read_csv("r1748/archive.csv").query("file.str.endswith('.html')",engine="python").copy()
    rows=[];issues=[]
    for r in items.itertuples():
        if not (root/r.file).exists():continue
        try:rows+=parse(r)
        except Exception as e:issues.append((r.period,repr(e)))
    return items,pd.DataFrame(rows),issues
def run():
    p=Path("r1750");p.mkdir(exist_ok=True)
    items,d,errors=scan()
    assert not errors,errors[:4]
    assert len(d)==588 and not d.duplicated(["axis","period"]).any()
    items["sha256"]=items.file.map(lambda n:hashlib.sha256((root/n).read_bytes()).hexdigest())
    f=p/"inputs.csv"
    if f.exists():assert pd.read_csv(f).sha256.tolist()==items.sha256.tolist()
    out(items[["period","day","file","href","sha256"]],f)
    out(d,"r1750/rates.csv")
    print(d.groupby("mode").size())
if __name__=="__main__":run()
