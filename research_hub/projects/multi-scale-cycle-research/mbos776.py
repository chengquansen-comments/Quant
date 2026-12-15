"""Parse MBOS releases offline. Require correct issue and hand-check arithmetic, no revised substitution."""
from get776 import root,jobs,hashlib,csv,Path,re
from pypdf import PdfReader
from datetime import datetime
from update import put,read
labels={"NO":"New Orders","SH":"Shipments","UO":"Unfilled Orders","DT":"Delivery Times",
        "IV":"Inventories","PP":"Prices Paid","PR":"Prices Received"}
def text(p,cache=False):
    f=p.with_suffix(".txt")
    if cache and f.exists():raw=f.read_text(encoding="utf8")
    else:
        raw="\n".join(page.extract_text() for page in PdfReader(p).pages)
        if cache:f.write_text(raw,encoding="utf8")
    s=" ".join(raw.split()).translate(str.maketrans("‐‑‒–—−","------"))
    return s
def parse(s,t):
    m=datetime.strptime(t,"%Y-%m")
    name=m.strftime("%B")
    date=re.search(r"Release(?:d| Date)?\s*:?\s*("+name+r"\s+[0-9]{1,2},\s*"+str(m.year)+")",s,re.I)
    row=dict(t=t,release=None,status="OK")
    if date:
        dt=datetime.strptime(date[1].replace(",",", ").replace("  "," "),"%B %d, %Y")
        row["release"]=dt.date().isoformat()
    elif t=="2019-10" and s.startswith("October 2019 ") and "Released: October 17, 8:30" in s:
        row["release"]="2019-10-17"
    elif t=="2010-01" and "BUSINESS OUTLOOK SURVEY January 2010" in s and "received through January 19, 2010" in s:
        row["release"]="2010-01"  # archive month only, no execution on the announced day
    else:row["status"]="date"
    if t=="2008-11":s=s.replace("Inventories -22.3 14 51.0","Inventories -22.3 14.0 51.0")
    if t=="2013-04":s=s.replace("Inventories 0.0 12 50.7","Inventories 0.0 12.0 50.7")
    failures=[]
    for key,pattern in labels.items():
        cases=re.findall(r"\b"+pattern+r"((?:\s+-?\s*\d{1,3}\.\d){10})(?!\d)",s,re.I)
        if len(cases)!=1:
            failures.append(key+"-rows"+str(len(cases)));continue
        val=[round(float(x)*10) for x in re.findall(r"-?\d+\.\d",re.sub(r"-\s+","-",cases[0]))]
        prev,up,flat,dn,now,pf,uf,nf,df,future=val
        if min(up,flat,dn,uf,nf,df)<0 or max(up,flat,dn,uf,nf,df)>1000 or max(map(abs,val))>1000:
            failures.append(key+"-range");continue
        if abs(up-dn-now)>1 or abs(uf-df-future)>1:
            failures.append(key+"-math");continue
        row[key+"C"]=now/10
        row[key+"F"]=future/10
        row[key+"old"]=prev/10
        row[key+"oldF"]=pf/10
    if failures:row["status"]+=" "+",".join(failures)
    return row
def export(p,rows):
    with open(p,"w",encoding="utf8",newline="") as stream:
        writer=csv.DictWriter(stream,list(dict.fromkeys(k for row in rows for k in row)),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
def run():
    Path("r776").mkdir(exist_ok=True)
    record=Path("r776/inputs.json")
    prior=read(record) if record.exists() else None
    initial={r["file"]:r["result"] for r in csv.DictReader((root/"results.csv").open())} if not prior else {}
    entries={};rows=[]
    for name,url in jobs():
        p=root/name
        sha=hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None
        old=prior[name]["initial"] if prior else initial[name]
        entries[name]=dict(url=url,sha256=sha,initial="ok" if len(old)==64 else old)
        if not name.endswith(".pdf"):continue
        row=parse(text(p),p.stem) if sha else dict(t=p.stem,status="absent")
        rows.append(row)
        if row["status"]!="OK":print(name,row["status"],flush=True)
    if prior:assert entries==prior
    else:put(record,entries)
    export("r776/first.csv",rows[::-1])
if __name__=="__main__":run()
