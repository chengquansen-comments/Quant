"""Retrieve CFNAI real-time releases from its public machine-readable publication manifest."""
from get1817 import *
def collect():
    u=re.search('endpoint="([^"]+)"',(root/'current-data.html').read_text(encoding='utf8'))[1]
    r=fetch(("data.json",u));print(r["status"])
    d=json.loads((root/"data.json").read_bytes())["data"]
    wanted={f"panel{k}.xlsx":d[f"cfnaiRealtime{k}XlsxXlsx"] for k in (1,2,3)}
    wanted.update({"note.html":d["cfnaiRealtimeRevisionsHtml"],"series.csv":d["cfnaiDataSeriesCsvCsv"],
         "story.html":d["cfnaiHeadlineBlurbHtml"],"definitions.pdf":d["cfnaiIndicatorsListPdfPdf"],
         "method.pdf":d["cfnaiTechnicalReportPdfPdf"]})
    with ThreadPoolExecutor(2) as pool:
        rows=list(pool.map(fetch,wanted.items()))
    out(pd.DataFrame([dict(file=k,url=v,sha256=hashlib.sha256((root/k).read_bytes()).hexdigest(),status="ok") for k,v in urls.items()]+[r]+rows),root/"manifest.csv")
    print([(v["file"],v["status"]) for v in rows])
if __name__=="__main__":collect()
