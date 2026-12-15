"""MBOS historical archive. Do not repair missing entries with today's series."""
from get776 import site
from mbos776 import root,labels,export,Path,re,hashlib,put,read,PdfReader
from urllib.request import urlopen
from zipfile import ZipFile
from calendar import month_name
import io
src=root/"MBOS-1968_2007.zip"
link=site+"/-/media/FRBP/Assets/Surveys-And-Data/MBOS/Archives/MBOS-1968_2007.zip"
sha="c2fde2f82a3c4663730142a737e72b72afb24c38c3123d604d48e5c5fbd9de90"
def fetch():
    if not src.exists():src.write_bytes(urlopen(link,timeout=60).read())
def parse(t,s):
    s=re.sub(r"(?<=\d)\s+\.(?=\d)",".",s)
    name=month_name[int(t[-2:])]
    assert (name+" "+t[:4]).lower() in s.lower()
    assert "received through" in s.lower()
    # Eight-column issues list decrease, unchanged, increase and index in each half.
    short=t<"2003-03"
    r=dict(t=t,width=8 if short else 10,release_month=t,deadline_in_month=bool(re.search("received through "+name,s,re.I)))
    for k,v in labels.items():
        fields=re.findall(r"\b"+v+r" ([-.0-9 ]+)",s)
        w=[round(float(i)*10) for i in fields[0].split()]
        if t=="2005-04":
            assert w[:5]==w[5:10] and w[11:14]==w[14:17] and len(w)==18
            w=w[:5]+w[10:14]+w[-1:]
        assert len(w)==r["width"],(t,k,w)
        if short:d,n,u,now,df,nf,uf,future=w
        else:
            previous,u,n,d,now,pf,uf,nf,df,future=w
            r[k+"old"]=previous/10
            r[k+"oldF"]=pf/10
        assert min(u,n,d,uf,nf,df)>=0 and max(u,n,d,uf,nf,df)<=1000
        assert abs(u-d-now)<=1,(t,k,w)
        r[k+"C"]=now/10
        if abs(uf-df-future)>1:
            assert (t,k,w)==("2002-05","DT",[157,780,53,-103,111,673,156,42])
            r[k+"F"]=None  # failed forward field, no part of any predictor
        else:r[k+"F"]=future/10
    return r
def run():
    assert hashlib.sha256(src.read_bytes()).hexdigest()==sha
    z=ZipFile(src)
    rows=[];ledger=[]
    for name in z.namelist():
        if not name.lower().endswith(".pdf"):continue
        stamp=re.fullmatch(r"(\d{4})/bos(\d{2})(\d{2})\.pdf",name,re.I)
        assert stamp and (stamp[1][-2:]==stamp[3] or name in ['1993/bos1283.pdf','1977/bos1097.pdf'])
        key=stamp[1]+"-"+stamp[2]
        obj=z.read(name)
        meta=dict(t=key,file=name,year_match=stamp[1][-2:]==stamp[3],sha256=hashlib.sha256(obj).hexdigest(),eligible=key>="2002-01")
        if meta["eligible"]:
            doc=PdfReader(io.BytesIO(obj))
            s=" ".join(" ".join(page.extract_text() for page in doc.pages).split())
            rows.append(parse(key,s))
        ledger.append(meta)
    assert len(rows)==72 and len(ledger)==476
    Path("r783").mkdir(exist_ok=True)
    put("r783/archive.json",dict(url=link,sha256=sha))
    export("r783/catalog.csv",sorted(ledger,key=lambda r:r["t"]))
    export("r783/early.csv",sorted(rows,key=lambda r:r["t"]))
if __name__=="__main__":run()
