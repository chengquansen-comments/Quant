"""Verify embargo, separate from the line advertising the following release."""
from pdf1695 import compact,pages,months,Path,hashlib,re,csv,datetime
from collections import Counter
root=Path(".local/activity1817")
def parse(text,q):
    s=compact(text)
    when="(?:"+months+r")\d{1,2},\d{4}"
    days=[datetime.strptime(v,"%B%d,%Y").date() for v in re.findall(when,s)]
    valid=[v for v in days if v.strftime("%Y%m")==q]
    day=Counter(valid).most_common(1)[0][0]
    assert valid.count(day)>=2
    timing=re.findall(r"embargoedforrelease:?8:30a\.?m\.?easterntime7:30a\.?m\.?centraltime("+when+")",s)
    return str(day),len(timing)==1 and datetime.strptime(timing[0],"%B%d,%Y").date()==day
def run():
    dest=Path("r1830");dest.mkdir(exist_ok=True)
    path=dest/"checks.csv"
    content=(path if path.exists() else root/"bulletin/checks.csv").read_bytes()
    rows=[]
    for r in csv.DictReader(content.decode("utf8").splitlines()):
        f=root/r["file"]
        assert hashlib.sha256(f.read_bytes()).hexdigest()==r["sha256"]
        if f.suffix!=".pdf":continue
        x,y=[parse(s,f.stem) for s in pages(f)]
        assert x[0]==y[0]
        rows.append(dict(month=f.stem,publication=x[0],pypdf_clock=x[1],pdfium_clock=y[1],url=r["url"]))
    if not path.exists():path.write_bytes(content)
    with (dest/"embargo.csv").open("w",encoding="utf8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n");w.writeheader();w.writerows(rows)
    print([(s["publication"],s["pypdf_clock"],s["pdfium_clock"]) for s in rows])
if __name__=="__main__":run()
