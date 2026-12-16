"""Parse dated historical publications twice and retain extraction gaps. No current-series substitutions."""
from pathlib import Path
from pypdf import PdfReader
import pypdfium2 as pdfium
from datetime import datetime
import csv,hashlib,re,json
root=Path(".local/monetary1681")
def compact(t):return re.sub(r"\s","",re.sub("[−‑‐–—﹣]","-",t)).lower()
def pages(f):
    x=PdfReader(f)
    a=" ".join(p.extract_text() for p in x.pages[:2])
    y=pdfium.PdfDocument(f)
    text=[]
    for j in range(min(2,len(y))):
        page=y[j];s=page.get_textpage()
        text.append(s.get_text_bounded())
        s.close();page.close()
    y.close()
    return a," ".join(text)
months="january|february|march|april|may|june|july|august|september|october|november|december"
def parse(t,q):
    s=compact(t)
    stamp=re.search(r"(\d{1,2})(?:"+months+r")\d{4}",s[:155])
    when=datetime.strptime(stamp[0],"%d%B%Y").strftime("%Y-%m-%d") if stamp else ""
    label=compact(datetime.strptime(q,"%Y-%m").strftime("%B %Y"))
    result=dict(printed=when,title=label in s[:180])
    for code in ["m3","m1"]:
        pattern=r"(?:annual(?:rateof(?:growth|change)|growthrate)of(?:the)?(?:(?:broad|narrower)?(?:monetary)?aggregate)?|(?:broad|narrower)(?:monetary)?aggregate)"+code
        found=re.search(pattern,s)
        item=prior=None
        if found:
            line=s[found.end():found.end()+230]
            hit=re.search(r"(-?\d+\.\d+)%",line)
            if hit and hit.start()<102:
                item=float(hit[1])
                tail=line[hit.end():]
                prefix=re.split(r"\.(?!\d)|\(revised|;|,averaging|•",tail)[0][:85]
                comp=re.search(r"(-?\d+\.\d+)%",prefix)
                if "unchanged" in prefix:prior=item
                elif comp:prior=float(comp[1])
        result[code]=item;result[code+"_prior"]=prior
    return result
def collect(row):
    q=row["period"]
    f=root/row["file"]
    if not f.exists():return None
    sha=hashlib.sha256(f.read_bytes()).hexdigest()
    try:
        a,b=[parse(t,q) for t in pages(f)]
        return dict(period=q,catalog=row["day"],file=f.name,sha256=sha,**a,**{"alt_"+k:v for k,v in b.items()})
    except Exception as e:
        print(q,repr(e),flush=True);return None
def write(f,rows):
    with open(f,"w",newline="",encoding="utf8") as out:
        w=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader();w.writerows(rows)
def run(preview=False):
    rows=[]
    for item in csv.DictReader(open("r1681/calendar.csv",encoding="utf8")):
        if not item["file"].endswith(".pdf"):continue
        row=collect(item)
        if row:rows.append(row)
    if preview:write(root/"preview.csv",rows)
    else:
        assert len(rows)==237
        p=Path("r1695");p.mkdir(exist_ok=True)
        dst=p/"extraction.csv"
        if dst.exists():assert [r["sha256"] for r in csv.DictReader(open(dst,encoding="utf8"))]==[r["sha256"] for r in rows]
        write(dst,rows)
    print("PDF count",len(rows))
if __name__=="__main__":run()
