from signals21 import np,pd,Path,connect,prices,write,lock,frame,report
d=connect("bars")
a=d.sql("""select session,symbol,close,volume,available_at from bars where market='us_equity' and source='alpaca'
    and symbol in ('SOXS','SOXL','SOXX') and interval='1d' and adjustment='split' and quality='PASS'
    order by session,symbol,available_at""").df().drop_duplicates()
a["day"]=pd.to_datetime(a.pop("session"))
Path("r52").mkdir(exist_ok=True)
rev=a.groupby(["symbol","day"]).agg(n=("volume","size"),v1=("volume","first"),v2=("volume","last"),prices=("close","nunique"))
assert rev.prices.max()==1
rev=rev[rev.n>1]
write((rev.v2/rev.v1-1).rename("revision").reset_index(),"r52/revisions.csv")
a=a.drop_duplicates(["day","symbol"])
v=a.pivot(index="day",columns="symbol",values="volume")
p=a.pivot(index="day",columns="symbol",values="close")
assert v.index.equals(prices["SOXS"].index) and v.ge(0).all().all() and p.gt(0).all().all()
assert prices["SOXS"].equals(p.SOXS) and prices["SOXX"].equals(p.SOXX)
for folder in ("r52","r53"):
    Path(folder).mkdir(exist_ok=True)
lock(v,"r52/volume.json")
lock(p,"r52/close.json")
b=a.groupby(["symbol",a.day.dt.year]).volume.agg(n="size",zeros=lambda x:x.eq(0).sum(),unique="nunique",minimum="min",median="median")
write(b.reset_index(),"r52/quality.csv")
print(b.loc["SOXS"].head(6))
print("zero volumes",v.eq(0).sum().to_dict())
w=(p*v)[["SOXL","SOXX"]]
assert w.gt(0).all().all()
x=np.log(w/w.shift().rolling(21).median())
for k,stop in [("SOXS","2023"),("SOXX","2024")]:
    report("r53-"+k,[(k,k,*frame(k,x.SOXL,x.SOXX))],stop)
    for name in ("scores","annual"):
        src=Path("r53-"+k,name+".csv")
        dest=Path("r53",k+"-"+name+".csv")
        src.replace(dest)
    Path("r53-"+k).rmdir()
scores=pd.concat([pd.read_csv("r53/"+k+"-scores.csv") for k in ["SOXS","SOXX"]])
assert scores.separated.ge(100).all() and scores.separated_events.ge(30).all()
write(scores,"r53/scores.csv")
