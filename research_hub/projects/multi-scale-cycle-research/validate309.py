from advance308 import predict,assets,pd,np,Path,events,assess,write
from notices307 import notices
from update import put
def run():
    cal=events()
    table=notices()
    errors=table[table.target.notna()&table.actual.notna()&table.target.ne(table.actual)]
    rows=[]
    details=[]
    stats={}
    for k in assets:
        z=predict(k,cal,stop="2027",start="2025")
        assert z.index.max()<=pd.Timestamp("2026-10-21") and z.index.year.nunique()==2
        z.to_csv(f".local/r309-{k}.csv",index_label="day")
        s=assess(z)
        s["status"]="BLOCKED"
        s["freeze"]="517598cc70e38d3a37903e123e7c4cf75da5193a"
        s["support"]=["two_years"]+(["few_notices"] if s["meetings"]<30 else [])
        stats[k]=s
        print(k,s["n"],s["meetings"],s["failure"])
        for tag in ["S","C"]:
            t=s["tests"][tag+"_28"]
            print(tag,t["skill"],s["tests"][tag+"_3"]["skill"],t["ordinary"],max(q["adjusted"] for name,q in s["tests"].items() if name.startswith(tag)))
            d=(z[tag]-z.y).pow(2)-(z[tag+"x"]-z.y).pow(2)
            for e in errors.itertuples():
                for ref,day in [("announced",e.target),("actual",e.actual)]:
                    details.append(dict(asset=k,model=tag,source=e.name,kind=ref,date=day.date(),scoreable=day in z.index,
                        forecast=cal.scheduled.get(day),delta=d.get(day)))
            for label,m in [("all",z.scheduled.eq(1)),("cpi",z.cpi.eq(1)),("jobs",z.jobs.eq(1)),("ordinary",z.scheduled.eq(0))]:
                a=z[m]
                rows.append(dict(asset=k,model=tag,group=label,n=len(a),positive=d[m].gt(0).sum(),
                    net=d[m].sum(),skill=1-(a[tag+"x"]-a.y).pow(2).sum()/(a[tag]-a.y).pow(2).sum()))
    put("r309/results.json",stats)
    write(pd.DataFrame(rows),"r309/groups.csv")
    write(pd.DataFrame(details),"r309/discrepancies.csv")
if __name__=="__main__":
    Path("r309").mkdir(exist_ok=True)
    run()
