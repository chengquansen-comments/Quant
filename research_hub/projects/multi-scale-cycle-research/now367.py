from check319 import sources
from signals21 import pd,np,prices,hashlib,Path,write,json
from update import put,read
def pointdates(m,period):
    points={}
    labels=[x["label"] for x in m["categories"][0]["category"]]
    mismatches=0
    for k,name in [("c","CPI Inflation"),("b","Core CPI Inflation"),("y","Actual CPI Inflation"),("z","Actual Core CPI Inflation")]:
        part=next(x for x in m["dataset"] if x["seriesname"]==name)
        v={}
        for j,p in enumerate(part["data"]):
            if not str(p["value"]).strip():continue
            a=p["tooltext"].split("{br}")
            mon,day=map(int,a[1].split("/"))
            yr=period.year+int(mon<period.month-6)-int(mon>period.month+6)
            date=pd.Timestamp(yr,mon,day)
            assert abs(date-period.start_time)<pd.Timedelta(days=125)
            assert date not in v and abs(float(a[2])-float(p["value"]))<1e-9
            v[date]=float(p["value"])
            if k=="y" and a[1]!=labels[j]:mismatches+=1
        points[k]=pd.Series(v,dtype=float)
    return pd.DataFrame(points).sort_index(),mismatches
def records():
    p=Path(".local/month367.json")
    h=dict(url="https://www.clevelandfed.org/-/media/files/webcharts/inflationnowcasting/nowcast_month.json?sc_lang=en",
        sha256=hashlib.sha256(p.read_bytes()).hexdigest(),attribution="Federal Reserve Bank of Cleveland, inflation nowcasting, derived statistics, CC BY 4.0")
    src=Path("r367/input.json")
    if src.exists():assert h==read(src)
    else:put(src,h)
    data={pd.Period(x["chart"]["subcaption"],freq="M"):x for x in read(p)}
    us=prices["SOXX"].index
    rel=pd.read_csv("r156/releases.csv",parse_dates=["day"])
    rows=[]
    for x in rel[rel.name=="cpi"].sort_values("day").itertuples():
        m=pd.Period(x.period,freq="M")
        t=x.day
        e=dict(period=x.period,release=t,status="not_matched")
        rows.append(e)
        a,mis=pointdates(data[m],m)
        e["position_date_mismatch"]=mis
        obs=a.dropna(subset=["y","z"])
        if len(obs)!=1 or obs.index[0]!=t:continue
        if x.period=="2025-11":
            e["status"]="cross_month"
            continue
        f=a.dropna(subset=["c","b"])
        for suffix,steps in [("",1),("_week",6)]:
            when=us[us.get_loc(t)-steps] if t in us else us[us.searchsorted(t)-steps]
            valid=f[(f.index<=when)&(f.index>=when-pd.Timedelta(days=6))]
            if valid.empty:continue
            if steps==1 and (t-valid.index.max()).days>7:continue
            e["now"+suffix]=valid.index.max()
            e["headline"+suffix]=valid.c.iloc[-1]
            e["core"+suffix]=valid.b.iloc[-1]
        if "now" not in e:
            e["status"]="no_recent"
            continue
        e.update(status="OK",headline_error=obs.y.iloc[0]-e["headline"],core_error=obs.z.iloc[0]-e["core"])
    return pd.DataFrame(rows)
if __name__=="__main__":
    Path("r367").mkdir(exist_ok=True)
    z=records()
    write(z[["period","release","position_date_mismatch","status","now","now_week"]],"r367/clocks.csv")
    z.to_csv(".local/r367.csv",index=False)
    print(z.status.value_counts(),z.position_date_mismatch.sum(),z.now_week.count())
    print(z[z.status!="OK"][["period","release","status"]].head(12))
