"""ECB-BANK-EXPECT 1.0. Use printed original integer net percentages. Cross-check later quotations."""
from report1486 import pd,root,out,Path,hashlib,re,catalog,urls,urljoin
import numpy as np
fields=["supplyB3","demandB3","supplyF3","demandF3"]
def get_rows(file):
    path=root/"parsed"/(Path(file).stem+".csv")
    x=pd.read_csv(path,keep_default_na=False)
    assert x.sha256.nunique()==1 and x.sha256.iloc[0]==hashlib.sha256((root/file).read_bytes()).hexdigest()
    hits=[]
    for r in x.itertuples():
        m=re.search(r"^net\s*(?:percentage|percentages|balance)\s*:?\s*(.*?)$",r.raw,re.I)
        if not m:continue
        nums=re.findall(r"[-+]?\d+(?:[.]\d+)?",m[1])
        if len(nums)==10:hits.append((r.page,[float(n) for n in nums]))
    if len(hits)!=4:raise ValueError((file,len(hits)))
    return hits
def schedule(d):
    html=(root/"history.html").read_text(encoding="utf8")
    found=re.findall(r'<dt isoDate="([^"]+)".*?<dd>.*?<div class="title"><a href="([^"]+)"[^>]*>(.*?)</a>',html,re.S)
    press={}
    for dt,url,title in found:
        if not url.startswith("/press/"):continue
        key=pd.Timestamp(dt).to_period("Q")
        assert key not in press
        press[key]=(pd.Timestamp(dt),urljoin(urls["history.html"],url))
    rows=[]
    for r in d.itertuples():
        t=r.period
        q=pd.Timestamp(r.listed)
        date,url=press.get(t,(pd.NaT,None))
        if pd.notna(date):known=max(date,q);status="press"
        elif r.wrong_quarter or r.day_one:known=pd.NaT;status="quarter_only"
        else:known=q;status="index"
        assert pd.isna(known) or known.to_period("Q")==t
        rows.append(dict(period=t,economic=r.economic,listed=q,press=date,notice=url,grade=status,known=known,
                 difference=(date-q).days,conservative=t.end_time.normalize()))
    a=pd.DataFrame(rows)
    out(a,"r1486/calendar.csv")
    return a
def original(d,f):
    raw=pd.read_csv("r1486/registry.csv")
    files=pd.concat([raw[raw.kind=="pdf"],pd.read_csv("r1487/annexes.csv")],ignore_index=True)
    assert files.period.is_unique and len(files)==len(d) and files.status.eq("ok").all()
    rows=[]
    for item in files.sort_values("period").itertuples():
        t=pd.Period(item.period,freq="Q")
        assert hashlib.sha256((root/item.file).read_bytes()).hexdigest()==item.sha256
        hits=get_rows(item.file)
        current=0 if item.economic in ("2003Q1","2003Q2") else 1
        suspicious=item.economic=="2022Q4"
        if suspicious:
            # The linked PDF belongs to the next survey. Read the contemporaneous dated report directly.
            notice=raw[raw.economic=="2022Q4"].iloc[0]
            article=root/notice.file
            assert hashlib.sha256(article.read_bytes()).hexdigest()==notice.sha256
            duplicate=files[files.economic=="2023Q1"].iloc[0]
            assert item.sha256==duplicate.sha256
            import html
            source=article.read_text(encoding="utf8")
            text=[" ".join(html.unescape(re.sub("<[^>]+>"," ",v)).split()) for v in re.findall(r"<p\b[^>]*>(.*?)</p>",source,re.S)]
            assert "January 2023" in text[5] and "fourth quarter of 2022" in text[5]
            replace=[(10,26,19),(15,-11,13),(47,24,np.nan),(80,-15,np.nan)]
            for i,value,past in replace:
                nums=re.findall(r"([-+]?\d+)%",text[i])
                assert float(nums[0])==value
                if np.isfinite(past):assert float(nums[1])==past
            hits=[(i,[past,val]) for i,val,past in replace]
        for k,(page,values) in zip(fields,hits):
            v=values[current];prev=values[1-current]
            rows.append(dict(period=t,economic=item.economic,file=notice.file if suspicious else item.file,page_or_index=page,field=k,current_position=0 if suspicious else current+1,
                actual=v,quoted=prev,gap=v-f.at[t,k],round_ok=abs(v-f.at[t,k])<=.500001,
                opposite=v*f.at[t,k]<0,category=int(np.sign(v))!=int(np.sign(round(f.at[t,k])))))
    a=pd.DataFrame(rows)
    a["original_prior"]=a.groupby("field").actual.shift()
    a["requoted"]=a.quoted-a.original_prior
    out(a,"r1487/values.csv")
    out(a.groupby("field").agg(n=("actual","size"),rounded=("round_ok","sum"),opposite=("opposite","sum"),
                category=("category","sum"),largest=("gap",lambda v:v.abs().max()),repeated=("requoted","count"),
                repeat_diff=("requoted",lambda x:x.dropna().ne(0).sum())).reset_index(),"r1488/comparison.csv")
    return a.pivot(index="period",columns="field",values="actual")
def run():
    d,f=catalog()
    c=schedule(d)
    t=original(d,f)
    assert len(t)==95
    a=c.merge(t,left_on="period",right_index=True,validate="one_to_one")
    out(a,"r1489/panel.csv")
    rows=[]
    for k in fields:
        g=a[k]
        for side in [-1,0,1]:
            flag=np.sign(g)==side
            rows.append(dict(field=k,side=side,n=flag.sum(),years=a.period[flag].dt.year.nunique(),
                     episodes=(flag&~flag.shift(fill_value=False)).sum(),dated=(flag&a.known.notna()).sum()))
    out(pd.DataFrame(rows),"r1490/support.csv")
    print(c.grade.value_counts(),len(a))
if __name__=="__main__":run()
