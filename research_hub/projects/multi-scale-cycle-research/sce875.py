"""FRBNY SCE. Private cached workbook only. Published diagnostics are aggregate transformations."""
from get874 import root,book,name,book_url,html,hashlib,re,directory
from turn422 import pd,np,out,Path
from update import read,put
import openpyxl,datetime
span=pd.period_range("2013-06","2026-11",freq="M")
topics={"P":"Inflation expectations","U":"Unemployment Expectations","D":"Delinquency expectations","R":"Interest rate expectations"}
def raw():
    w=openpyxl.load_workbook(book,read_only=True,data_only=True)
    a=pd.DataFrame(index=span)
    for k,v in list(topics.items())+[("C","Credit availability")]:
        rows=list(w[v].values)
        assert [str(t[0]) for t in rows[4:]]==[t.strftime("%Y%m") for t in span]
        x=np.array([z[1:11] if k=="C" else [z[1]] for z in rows[4:]],float)
        if k=="C":
            assert rows[2][6]=="Year ahead" and rows[3][6]=="Much harder" and rows[3][10]=="Much easier"
            assert np.allclose(x[:,5:10].sum(axis=1),100,atol=.05)
            a[k]=x[:,5]+x[:,6]-x[:,8]-x[:,9]
        else:a[k]=x[:,0]
    assert a.notna().all().all()
    return a
def body(u):
    p=name(u)
    text=p.read_text(encoding="utf8")
    text=re.sub(r"(?is)<(script|style)\b.*?</\1>|<!--.*?-->","",text)
    return re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]*>"," ",text))).strip()
def issue(d,u,t):
    when=pd.Timestamp(datetime.datetime.strptime(d,"%b %d, %Y"))
    y=dict(released=when,url=u,file=name(u).name,status="unavailable")
    if not name(u).exists():return y,None
    y.update(status="excluded",sha256=hashlib.sha256(name(u).read_bytes()).hexdigest())
    s=body(u)
    a=s.lower().find("new york—")
    text=s[a:] if a!=-1 else s
    match=re.search(r"([A-Z][a-z]+) (20\d\d) Survey of Consumer Expectations",text)
    if not match:return y,None
    q=pd.Timestamp(match[1]+" 1, "+match[2]).to_period("M")
    snippet=text[match.start():match.end()+7900]
    if re.search(r"(?:Labor Market|Household Spending|Credit Access|Housing) (?:Survey|Report)",snippet[:150],re.I):return y,None
    if not (q in span and q.end_time<when and when<=q.end_time+pd.Timedelta(days=45)):
        return y,None
    if 'inflation' not in snippet[:2400].lower():return y,None
    y.update(status="candidate",month=q,known=when+pd.Timedelta(days=3))
    return y,snippet
def fields(txt):
    matches={}
    # Only the first percentage level following a matching indicator; do not use other horizons.
    patterns={
       "P":r"median (?:one.year.ahead |year.ahead |short.term |one.year |short.term \(one.year.ahead\) )?inflation expectations",
       "U":r"(?:unemployment rate (?:will be|to be|is going to be) higher|unemployment expectations|unemployment rate .*?will increase)",
       "D":r"(?:missing a minimum debt payment|miss a minimum debt payment|missing a debt payment|(?:miss|missing) a minimum payment)",
       "R":r"(?:interest rate on savings accounts|interest rate on savings account|savings account interest rates)"}
    for k,pat in patterns.items():
        for m in re.finditer(pat,txt,re.I):
            start=txt[m.start():m.end()]
            if len(start)>120:continue
            after=txt[m.end():m.end()+230]
            after=re.split(r"[.]\s+[A-Z]",after)[0]
            if k=="P":
                horizon=(start+after).lower()
                if not re.search(r"one.year|one- and|one and|short.term|year.ahead|short- and",horizon):continue
                if re.search(r"three.year|medium.term|five.year",horizon.split("%")[0]) and not re.search("one.year|one- and|one and|short.term|short- and",horizon.split("%")[0]):continue
                if "one-year and three-year" in after.lower():
                    after=re.sub(r"(\d+\.\d+) and (\d+\.\d+) percent",r"\1 percent and \2 percent",after)
            if re.search(r"series high|record high|record low",after.split("%")[0],re.I):continue
            after=re.sub(r"(?i)from (?:[^%]{0,50}?low of )?[0-9.]+\s*(?:%|percent)(?: reached)?(?: in [a-z]+)?,? to ","to ",after)
            after=re.sub(r"(?i)by [0-9.]+\s*%","",after)
            v=re.search(r"\b(\d{1,2}\.\d+|\d{1,2})\s*(?:%|percent(?!age))",after,re.I)
            if v:
                matches[k]=(float(v[1]),len(v[1].split(".")[1]) if "." in v[1] else 0)
                break
    return matches
def generate():
    a=raw()
    receipts=[];checked=[]
    for dt,u,title in directory():
        r,text=issue(dt,u,title)
        receipts.append(r)
        if text is None:continue
        for k,(v,digits) in fields(text).items():
            value=a.at[r["month"],k]
            checked.append(dict(q=r["month"],item=k,link=u,digits=digits,within=abs(v-value)<=.5*10**(-digits)+1.e-6,gap=abs(v-value)))
    reg=pd.DataFrame(receipts)
    tests=pd.DataFrame(checked)
    return reg,tests
if __name__=="__main__":
    reg,tests=generate()
    z=reg[reg.status=="candidate"]
    assert z.month.is_unique
    info=dict(directory=hashlib.sha256((root/"press.raw").read_bytes()).hexdigest(),
            file=book.name,url=book_url,sha256=hashlib.sha256(book.read_bytes()).hexdigest())
    dest=Path("r874/inputs.json")
    if dest.exists():
        assert read(dest)==info
        retained=pd.read_csv("r874/calendar.csv")
        assert reg.sha256.fillna("").tolist()==retained.sha256.fillna("").tolist()
    out(reg,"r874/calendar.csv")
    put(dest,info)
    out(tests.groupby(["item","digits"]).agg(n=("q","size"),match=("within","sum"),
        first=("q","min"),last=("q","max"),max_gap=("gap","max")).reset_index(),"r875/coverage.csv")
    out(tests[~tests.within][["q","item","link"]],"r875/exceptions.csv")
    print(reg.status.value_counts())
    print(span.difference(pd.PeriodIndex(z.month,freq="M")))
