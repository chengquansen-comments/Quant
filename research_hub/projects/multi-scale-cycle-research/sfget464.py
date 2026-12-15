from getspf426 import get,root
from pathlib import Path
host="https://www.frbsf.org"
page=host+"/research-and-insights/data-and-indicators/monetary-policy-surprises/"
link=host+"/wp-content/uploads/monetary-policy-surprises-data.xlsx?2026-12-14"
file=Path(".local/sf464.xlsx")
if __name__=="__main__":
    from urllib.request import urlopen
    chart=Path(".local/sf464.csv")
    if not chart.exists():
        raw=urlopen(host+"/wp-content/uploads/chart1-monetary-policy-surprises.csv?2026-12-14",timeout=25).read()
        assert b"Orthogonalized Surprise" in raw[:100]
        chart.write_bytes(raw)
    b=get(link,file)
    if b:
        from openpyxl import load_workbook
        w=load_workbook(file,read_only=True,data_only=True)
        for s in w.worksheets:
            rows=list(s.values)
            print(s.title,len(rows),rows[:3],rows[-1])
