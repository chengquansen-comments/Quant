"""Offline verification of the release counts and the guide links, independent of optional raw data."""
from pathlib import Path
import csv,re
def run():
    doc=Path("FOUR-CYCLES.md")
    text=doc.read_text(encoding="utf-8-sig")
    axes={"I":"工业","P":"通胀","C":"信贷标准","M":"政策"}
    data={}
    with open("r1076/support.csv",encoding="utf8") as f:
        for v in csv.DictReader(f):
            if v["credit"]=="2" and v["h"] in ["90","365"]:
                data[v["source"],v["target"],v["h"]]=v
    for (a,b,h),v in data.items():
        if h!="90":continue
        q=data[a,b,"365"]
        def cell(row):return " / ".join(row[n] for n in ["early","reports","n"])
        line="|".join(["",axes[a]+" → "+axes[b],cell(v),cell(q),q["distinct_early"],""])
        assert text.count(line)==1,line
    assert len(data)==24
    n=0
    for filename in ["FOUR-CYCLES.md","CYCLE-HORIZONS.md","POST-RELEASE.md","ASOF-20261216.md",
                     "AUDIT1266.md","README.md","REPLAY.md","mechanisms.md","INDEX.md"]:
        s=Path(filename).read_text(encoding="utf-8-sig")
        for p in re.findall(r"\]\(([^)]+)\)",s):
            if p.startswith(("http://","https://","#")):continue
            dest=Path(p.split("#",1)[0])
            assert (dest.is_file() or (p.endswith("/") and dest.is_dir())),(filename,p)
            n+=1
    print("verified",len(data),"horizons and",n,"local links")
if __name__=="__main__":run()
