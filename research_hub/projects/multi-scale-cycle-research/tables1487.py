"""Extract only numeric questionnaire rows and nearby date headings for inspection, offline."""
import re,csv,hashlib,logging
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import pdfplumber
root=Path(".local/eur1485")
logging.getLogger("pdfminer").setLevel(logging.ERROR)
def normalize(s):
    return " ".join(s.replace("−","-").replace("–","-").replace("‐","-").replace("‑","-").replace("\xad","-").split())
def extract(file):
    p=root/file
    digest=hashlib.sha256(p.read_bytes()).hexdigest()
    dest=root/"parsed"/(p.stem+".csv")
    if dest.exists():
        with dest.open(encoding="utf8") as f:records=list(csv.DictReader(f))
        if records and all(r["sha256"]==digest for r in records):return len(records)
    hits=[]
    with pdfplumber.open(p) as reader:
        previous=[]
        for i,page in enumerate(reader.pages):
            if "-annex" in file and i>=12:break
            text=page.extract_text() or ""
            for row in text.splitlines():
                s=normalize(row)
                if re.search(r"net\s*(?:percent(?:age)?s?|balance)",s,re.I) and len(re.findall(r"\d",s))>=4:
                    recent=previous[-26:]
                    headings=[h for h in recent if re.search(r"(Jan|Apr|Jul|Oct|Q[1-4]|[12][09]\d{2})",h,re.I) and len(re.findall(r"\d",h))>=4]
                    fields=[h for h in recent if re.search(r"(?:enterprises|Question [0-9]|[123456789]\. (?:Over|How|Please))",h,re.I)]
                    hits.append(dict(file=file,page=i+1,raw=s,dates=" ; ".join(headings[-2:]),context=" ; ".join(fields[-3:]),sha256=digest))
                previous.append(s)
            page.close()
    with dest.open("w",encoding="utf8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["file","page","raw","dates","context","sha256"])
        w.writeheader();w.writerows(hits)
    return len(hits)
def parse(files):
    (root/"parsed").mkdir(exist_ok=True)
    with ProcessPoolExecutor(max_workers=2) as workers:
        results=list(workers.map(extract,files))
    print(len(results),sum(results))
def run():
    files=[]
    for f in ["r1486/registry.csv","r1487/annexes.csv"]:
        with open(f,encoding="utf8") as source:
            for row in csv.DictReader(source):
                if row["status"]=="ok" and row["kind"]=="pdf":
                    assert hashlib.sha256((root/row["file"]).read_bytes()).hexdigest()==row["sha256"]
                    files.append(row["file"])
    parse(files)
if __name__=="__main__":run()
