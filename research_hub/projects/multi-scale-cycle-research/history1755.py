"""Obtain two composite rates from contemporaneous PDF tables and front-page highlights."""
from pdf1695 import compact,Path,PdfReader,pdfium,hashlib,csv,re,datetime,write
root=Path(".local/mir1748")
def extract(document,q):
    cover=compact(document[0])
    stamp=re.search(r"\d{1,2}(?:january|february|march|april|may|june|july|august|september|october|november|december)20\d{2}",cover[:460])
    month=datetime.strptime(q,"%Y-%m")
    assert compact(month.strftime("%B %Y")) in cover[:540]
    when=datetime.strptime(stamp[0],"%d%B%Y").date().isoformat()
    if q>="2014-11":
        s=cover[cover.index("euroareabankinterestrate"):][:670]
        assert s.index("corporations")<s.index("households")
        values=re.findall(r"(-?\d+\.\d{2})%",s)
        assert len(values)>=2
        return when,float(values[0]),float(values[1]),1,1
    tables=[]
    for j,k in enumerate(document):
        u=compact(k)
        m=re.search(r"cost-of-borrowingindicator((?:\d\.\d{2}){13})",u)
        if not m:continue
        typ="table1" if not tables else "table4"
        assert typ in u[:175]
        assert ("corporations" if typ=="table1" else "households") in u[:195]
        v=u[:550]
        assert v.count(month.strftime("%b").lower())>=2
        tables.append((float(m[1][-4:]),j+1))
    assert len(tables)==2
    return when,tables[0][0],tables[1][0],tables[0][1],tables[1][1]
def pull(item):
    q=item["period"]
    path=root/item["file"]
    x=PdfReader(path)
    y=pdfium.PdfDocument(path)
    a=[];b=[]
    for j in range(len(y) if q<"2014-11" else 1):
        a.append(x.pages[j].extract_text())
        page=y[j];t=page.get_textpage()
        b.append(t.get_text_bounded())
        t.close();page.close()
    y.close()
    left=extract(a,q);right=extract(b,q)
    assert left==right,(left,right)
    return dict(period=q,day=left[0],catalog=item["day"],firm=left[1],home=left[2],firm_page=left[3],home_page=left[4],
          sha256=hashlib.sha256(path.read_bytes()).hexdigest())
def run():
    rows=[];errors=[]
    for item in csv.DictReader(open("r1748/archive.csv",encoding="utf8")):
        if "2013-07"<=item["period"]<="2018-06":
            try:rows.append(pull(item))
            except Exception as e:errors.append((item["period"],repr(e)))
    print(len(rows),errors[:8])
    assert not errors and len(rows)==60
    p=Path("r1755");p.mkdir(exist_ok=True)
    f=p/"first.csv"
    if f.exists():assert [r["sha256"] for r in csv.DictReader(open(f,encoding="utf8"))]==[r["sha256"] for r in rows]
    write(f,rows)
if __name__=="__main__":run()
