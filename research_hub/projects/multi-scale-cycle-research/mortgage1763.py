"""Two PDF readers and explicit table types for initial mortgage rate fixation."""
from history1755 import PdfReader,pdfium,Path,hashlib,datetime,csv,re,root,write,compact
def parse(s,q):
    v=compact(s)
    if q<"2014-11":
        if not ("table1" in v[:120] or "table4" in v[:120]) or "interestratesonnew" not in v[:165]:return None
        h=re.search(r"housepurchase(?::|\d\))floatingrate",v)
        if not h:return None
        w=v[h.start():]
        length=min(13,(int(q[:4])-2003)*12+int(q[-2:]))
        blocks=re.findall(r"(?:\d\.\d{2}){"+str(length)+"}",w)
        if len(blocks)<4:return None
        months=datetime.strptime(q,"%Y-%m")
        end=months.strftime("%b").lower()+r"[a-z.]*"
        if "table1" in v[:90]:
            assert re.search(end+months.strftime("%y")+"deposits",v[:490]),q
        else:
            assert re.search(end+"loansto",v[:560]),q
        offset=w.index(blocks[3])
        assert re.search(r"over(10|ten)years",w[:offset])
        return float(blocks[0][-4:]),float(blocks[3][-4:])
    a=re.search(r"housepurchasewithafloatingrateandaninitialratefixationperiodofuptooneyear(\d\.\d{2})%",v)
    b=re.search(r"housepurchasewithaninitialratefixationperiodofovertenyears(\d\.\d{2})%",v)
    if a and b:return float(a[1]),float(b[1])
def get(r):
    q=r["period"]
    f=root/r["file"]
    a=PdfReader(f)
    b=pdfium.PdfDocument(f)
    hits=[]
    for i in range(len(a.pages)):
        first=a.pages[i].extract_text()
        if i==0:
            front=compact(first)
            date=compact(datetime.fromisoformat(r["day"]).strftime("%d %B %Y")).lstrip("0")
            date_ok=date in front[:530]
            month=compact(datetime.strptime(q,"%Y-%m").strftime("%B %Y"))
            month_ok=month in front[:530]
        if not i:continue
        u=parse(first,q)
        if not u:continue
        page=b[i];text=page.get_textpage()
        other=text.get_text_bounded()
        text.close();page.close()
        v=parse(other,q)
        hits.append((i+1,u,v))
        break
    b.close()
    result=dict(period=q,catalog=r["day"],printed=date_ok,period_ok=month_ok,sha256=hashlib.sha256(f.read_bytes()).hexdigest())
    if hits:
        idx,left,right=hits[0]
        return dict(**result,page=idx,short=left[0],long=left[1],second_ok=left==right)
    return dict(**result,page=None,short=None,long=None,second_ok=False)
def run(preview=False):
    data=[]
    for r in csv.DictReader(open("r1748/archive.csv",encoding="utf8")):
        if not r["file"].endswith(".pdf"):continue
        try:data.append(get(r))
        except Exception as e:print(r["period"],str(e)[:90])
    print(len(data),sum(r["second_ok"] for r in data))
    if preview:write(root/"pdfpreview.csv",data)
    else:
        assert len(data)==176 and all(r["second_ok"] and r["printed"] and r["period_ok"] for r in data)
        p=Path("r1763");p.mkdir(exist_ok=True)
        f=p/"reports.csv"
        if f.exists():assert [r["sha256"] for r in csv.DictReader(open(f,encoding="utf8"))]==[r["sha256"] for r in data]
        write(f,data)
if __name__=="__main__":run()
