"""Compact the front-page typography and compare four published pairs using two PDF readers."""
import re,csv,json,hashlib
from pathlib import Path
from datetime import datetime
from pypdf import PdfReader
import pdfplumber
root=Path(".local/monetary1681")
def clean(s):
    return re.sub(r"\s","",re.sub("[−‑‐–—﹣]","-",s)).lower()
def parse(s,period,day):
    v=clean(s)
    assert clean(datetime.strptime(period,"%Y-%m").strftime("%B %Y")) in v[:110]
    assert clean(datetime.fromisoformat(day).strftime("%d %B %Y")).lstrip("0") in v[:80]
    anchors=["aggregatem3","aggregatem1","loanstohouseholds","loanstonon-financialcorporations"]
    pos=[]
    for token in anchors:pos.append(v.index(token))
    assert pos==sorted(pos)
    rows=[]
    for axis,left,right in zip(["M3","M1","HH","NFC"],pos,pos[1:]+[pos[-1]+130]):
        text=v[left:right].split("monetaryaggregatesand")[0]
        percentages=[float(i) for i in re.findall(r"(-?\d+\.\d+)%",text)]
        if "unchanged" in text:current=prior=percentages[0]
        else:current,prior=percentages[:2]
        rows.append(dict(axis=axis,current=current,prior=prior))
    return rows
def run():
    p=Path("r1688");p.mkdir(exist_ok=True)
    v=[];inputs=[]
    for item in csv.DictReader(open("r1681/calendar.csv",encoding="utf8")):
        q=item["period"]
        if not "2016-06"<=q<="2018-07":continue
        f=root/item["file"]
        raw=PdfReader(f)
        text=raw.pages[0].extract_text()
        if q=="2016-06":
            assert "notionalcashpooling" in clean(text)
        with pdfplumber.open(f) as doc:other=doc.pages[0].extract_text()
        try:
            a,b=[parse(u,q,item["day"]) for u in [text,other]]
            assert a==b
        except Exception as e:raise ValueError(q,repr(e)) from e
        inputs.append(dict(period=q,file=f.name,sha256=hashlib.sha256(f.read_bytes()).hexdigest()))
        v.extend(dict(period=q,day=item["day"],**x) for x in a)
    assert len(v)==104
    for k,d in [("values",v),("sources",inputs)]:
        path=p/(k+".csv")
        if path.exists() and k=="sources":assert list(csv.DictReader(open(path,encoding="utf8")))==d
        with open(path,"w",newline="",encoding="utf8") as o:
            w=csv.DictWriter(o,fieldnames=list(d[0]),lineterminator="\n")
            w.writeheader();w.writerows(d)
if __name__=="__main__":run()
