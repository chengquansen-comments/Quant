"""Check official opening dates in the anomalous early ECB monthly PDF reports."""
from pypdf import PdfReader
import csv,re,hashlib
from pathlib import Path
from datetime import datetime
root=Path(".local/monetary1681")
def run():
    rows=[]
    with open("r1681/exceptions.csv",encoding="utf8") as f:
        for item in csv.DictReader(f):
            file=root/item["file"]
            assert hashlib.sha256(file.read_bytes()).hexdigest()==item["sha256"]
            text=" ".join(PdfReader(file).pages[0].extract_text().split())
            stamp=re.match(r"\d+ [A-Za-z]+ \d{4}",text)
            when=datetime.strptime(stamp[0],"%d %B %Y").date()
            label=datetime.strptime(item["period"],"%Y-%m").strftime("%B %Y")
            assert label.upper() in text[:140].upper() and when.isoformat()>item["day"]
            rows.append(dict(period=item["period"],catalog=item["day"],printed=when,days=(when-datetime.fromisoformat(item["day"]).date()).days))
    with open("r1681/printed.csv","w",newline="",encoding="utf8") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader();w.writerows(rows)
if __name__=="__main__":run()
