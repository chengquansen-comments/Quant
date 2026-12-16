"""Separate day-stamped issuer commentaries and ALFRED archival dates. Retain derived facts only."""
import re,html
from atl_archive import pd,out,root,hashlib,put,read,Path
def facts():
    lock=Path("r1389/commentary.json")
    path=root/"commentary.html"
    if lock.exists() and not path.exists():
        info=read(lock)
        public=Path("r1389/posted.csv")
        assert hashlib.sha256(public.read_bytes().replace(b"\r\n",b"\n")).hexdigest()==info["derived"]
        return pd.read_csv(public,parse_dates=["day"])
    b=path.read_bytes()
    sections=re.split(r"<h2>([A-Za-z]+ [0-9]{1,2}, 20[0-9]{2})</h2>",b.decode("utf8"))[1:]
    rows=[]
    for headline,text in zip(sections[::2],sections[1::2]):
        v=" ".join(html.unescape(re.sub(r"<[^>]*>"," ",text)).split())
        match=re.search(r"(first|second|third|fourth) quarter of (20\d\d) is ([-−.\d]+) percent",v)
        quarter,year,value=match.groups()
        day=pd.Timestamp(headline)
        assert "on "+day.strftime("%B ")+str(day.day) in v[:210]
        q=["first","second","third","fourth"].index(quarter)+1
        rows.append(dict(day=day,quarter=f"{year}Q{q}",rounded=float(value.replace("−","-"))))
    a=pd.DataFrame(rows)
    assert a.groupby("day").quarter.nunique().max()==1 and a.groupby("day").rounded.nunique().max()==1
    f=a.groupby(["day","quarter","rounded"]).size().rename("copies").reset_index()
    public=Path("r1389/posted.csv")
    out(f,public)
    info=dict(url="https://www.atlantafed.org/research-and-data/data/gdpnow/current-and-past-gdpnow-commentaries",
       sha256=hashlib.sha256(b).hexdigest(),derived=hashlib.sha256(public.read_bytes().replace(b"\r\n",b"\n")).hexdigest())
    if lock.exists():assert read(lock)==info
    else:put(lock,info)
    return f
def run():
    a=facts()
    z=pd.read_csv("r1387/nowcasts.csv",parse_dates=["day"])
    x=z[z.day.between(a.day.min(),a.day.max())].merge(a,on=["day","quarter"],how="outer",indicator=True)
    x["same_rounding"]=(x.estimate-x.rounded).abs().le(.05000001).where(x._merge=="both")
    x=x.rename(columns={"_merge":"source"})
    out(x[["day","quarter","estimate","rounded","source","same_rounding"]],"r1389/comment_check.csv")
    print(x.groupby("source",observed=True).same_rounding.agg(["size","count","sum"]))
if __name__=="__main__":run()
