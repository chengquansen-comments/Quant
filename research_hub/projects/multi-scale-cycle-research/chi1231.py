"""ACTIVITY-ARCHIVE 1.0. Date-clustered archive metadata and vintage validation."""
from get1230 import root,hashlib,links,provider
from turn422 import pd,np,out,Path
import datetime,re,openpyxl
def parse(w,n,k,collisions):
    g=w[k]
    # Calendar labels vary from month-start to month-end and text serializations.
    values=g.values
    names=next(values)
    rows=[]
    for record in values:
        if record[0] is None:continue
        date=record[0]
        q=pd.Period(pd.Timestamp(date),freq="M")
        rows.append([q]+[float(v) if isinstance(v,(float,int)) else np.nan for v in record[1:]])
    cols=[str(t).strip() for t in names[1:]]
    a=pd.DataFrame(rows,columns=["month"]+cols).set_index("month")
    assert a.index.is_unique and a.index.is_monotonic_increasing,(n,k)
    dup=a.columns.duplicated(keep=False)
    for j in np.flatnonzero(dup):
        b=a.iloc[:,j]
        collisions.append(dict(archive=n,field=k,ordinal=j+2,name=a.columns[j],through=b.last_valid_index(),
                           prior=a.columns[j-1],after=a.columns[j+1]))
    a=a.loc[:,~dup]
    return a
def extract():
    raw=[dict(name=f,url=v,sha256=hashlib.sha256((root/f).read_bytes()).hexdigest()) for f,v in {"current.raw":provider,**links()}.items()]
    dest=Path("r1230/registry.csv")
    if dest.exists():assert pd.read_csv(dest).to_dict("records")==raw
    out(pd.DataFrame(raw),dest)
    calendars=[];facts=[];dropped=[];collisions=[]
    for i,p in enumerate(sorted(root.glob("cfnai-realtime-*-xlsx.xlsx")),1):
        w=openpyxl.load_workbook(p,read_only=True,data_only=True)
        log=list(w["release_dates"].values)
        assert log[16][0:3]==("release_date","cfnai_month","as_of_date")
        cal=pd.DataFrame([list(r[:10]) for r in log[17:] if r[0] is not None],columns=log[16][:10])
        cal["archive"]=i
        cal["month"]=cal.cfnai_month.dt.to_period("M")
        assert cal.month.is_unique
        calendars.append(cal)
        sets={k:parse(w,i,k,collisions) for k in w.sheetnames if k!="release_dates"}
        sheet=sets["cfnai_realtime"]
        for r in sheet.columns:
            m=re.fullmatch(r"CF(\d{1,2})(\d{4})",r)
            if m is None or int(m[1])>12:
                if not r.startswith("CF3") and r!="None":dropped.append(dict(archive=i,item=r,reason="unexpected_name"))
                continue
            a=m[1]+m[2];q=pd.Period(year=int(m[2]),month=int(m[1]),freq="M")
            cols={"index":("cfnai_realtime","CF"+a),"ma3":("cfnai_realtime","CF3"+a),
                 "production":("P&I","PI"+a),"jobs":("EU&H","EUH"+a),"house":("C&H","CH"+a),
                 "orders":("SO&I","SOI"+a),"diffusion":("Diffusion","DIFF"+a)}
            found={}
            for var,(key,name) in cols.items():
                if key not in sets or name not in sets[key]:
                    if var!="diffusion":dropped.append(dict(archive=i,item=name,reason="missing_component"))
                    continue
                v=sets[key][name]
                found[var]=v.get(q,np.nan)
                found[var+"_prior"]=v.get(q-1,np.nan)
                if var=="index":
                    found["two_back"]=v.get(q-2,np.nan)
                    found["last_value"]=v.last_valid_index()
            facts.append(dict(archive=i,month=q,**found))
        print(i,len(cal),len(facts),len(dropped),flush=True)
        w.close()
    out(pd.DataFrame(collisions),"r1230/collisions.csv")
    out(pd.DataFrame(dropped,columns=["archive","item","reason"]),"r1230/fields.csv")
    cal=pd.concat(calendars,ignore_index=True);book=pd.DataFrame(facts)
    out(cal,"r1230/calendar.csv")
    z=book.merge(cal.drop(columns=["cfnai_month"]),on=["archive","month"],how="outer",validate="one_to_one",indicator=True)
    z["sum_gap"]=z[["production","jobs","house","orders"]].sum(axis=1,min_count=4)-z["index"]
    z["mean_gap"]=z[["index","index_prior","two_back"]].mean(axis=1,skipna=False)-z.ma3
    z["dates_ok"]=(z.as_of_date<=z.release_date)&(z.release_date.dt.to_period("M")>z.month)
    z["valid"]=z.dates_ok&(z.last_value==z.month)&z["index"].notna()&z.ma3.notna()
    out(z,"r1231/raw.csv")
    print(z.groupby(["archive","_merge","valid"],observed=True).size())
if __name__=="__main__":extract()
