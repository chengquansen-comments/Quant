"""Retrieve public original releases in the Philadelphia Fed MBOS archive once."""
from pathlib import Path
import re,json,time,hashlib,csv
from urllib.request import urlopen
from concurrent.futures import ThreadPoolExecutor
root=Path(".local/mbos776")
site="https://www.philadelphiafed.org"
index=site+"/surveys-and-data/regional-economic-analysis/manufacturing-business-outlook-survey"
def jobs():
    s=(root/"index.html").read_text(encoding="utf8")
    archive=json.loads(next(l.strip()[6:].rstrip(",") for l in s.splitlines() if l.strip().startswith('data: {"note":"<p>Note: These reports')))["results"][0]["results"]
    results=[]
    for x in archive:
        link=next(f["url"] for f in x["attributes"]["files"] if f["icon"]["text"]=="pdf")
        stamp=re.search(r"/(20\d{2})/bos(\d{2})(\d{2})\.pdf",link,re.I)
        assert stamp and stamp[1][-2:]==stamp[3],link
        q=stamp[1]+"-"+stamp[2]
        if q<="2026-11":results.append((q+".pdf",site+link))
    assert len(results)==len(set(k for k,u in results))==227
    for key in ["bos_history.csv","bos_dif.csv"]:
        link=next(u for u in re.findall('href="([^"]+)"',s) if key in u)
        results.insert(0,(key,site+link))
    return results
def fetch(job):
    name,link=job
    p=root/name
    if not p.exists():
        try:
            with urlopen(link,timeout=30) as u:b=u.read()
            time.sleep(.45)
            if (name.endswith(".pdf") and not b.startswith(b"%PDF")) or len(b)<1000:return "format"
            p.write_bytes(b)
        except Exception as exc:return str(getattr(exc,"code",type(exc).__name__))
    return hashlib.sha256(p.read_bytes()).hexdigest()
def acquire():
    root.mkdir(exist_ok=True)
    if not (root/"index.html").exists():(root/"index.html").write_bytes(urlopen(index,timeout=30).read())
    seq=jobs()
    with ThreadPoolExecutor(2) as pool,(root/"results.csv").open("w",newline="") as fp:
        writer=csv.writer(fp)
        writer.writerow(["file","url","result"])
        for j,((k,u),res) in enumerate(zip(seq,pool.map(fetch,seq))):
            writer.writerow([k,u,res])
            fp.flush()
            if j%25==0:print(j,k,res[:12],flush=True)
if __name__=="__main__":acquire()
