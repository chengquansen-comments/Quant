"""ECB-REFERENCE-TURN. Exact target matching, no substitution with a later month or a revised official value."""
from ecb1523 import pd,np,root,files,zipfile,read,hashlib,out,fields
import datetime
def period(x,k):
    if k=="RGDP":return pd.Period(x,freq="Q")
    return pd.Period(datetime.datetime.strptime(x,"%Y%b"),freq="M")
def series():
    path=root/files[1]
    assert hashlib.sha256(path.read_bytes()).hexdigest()==read("r1522/sources.json")[path.name]["sha256"]
    calendar=pd.read_csv("r1523/timing.csv",parse_dates=["publication_date","start_date","end_date"]).set_index("period")
    book=zipfile.ZipFile(path)
    observations=[];checks=[]
    for k,file in fields.items():
        f=pd.read_csv(book.open(file),dtype={"forecaster_id":str}).query("table_name=='Point'")
        reference=f[(f.forecaster_id=="ECB")&f.target_period_type.str.fullmatch("[QM]_REFERENCE")].set_index("ref_round")
        assert len(reference)==112 and reference.target_period.is_unique
        known={period(v.target_period,k):dict(round=q,value=v.value,public=calendar.at[q,"publication_date"],
                     date=calendar.at[q,"start_date"]) for q,v in reference.iterrows()}
        a=f[f.target_period_type.str.fullmatch("[QM]_YEAR_[12]_AHEAD")]
        keys=["ref_round","target_period_type","target_period"]
        ind=a[a.forecaster_id.str.isnumeric()].groupby(keys).value.agg(["mean","median","size","std"])
        agg=a[a.forecaster_id.eq("AGG")].set_index(keys).value
        check=ind.join(agg,how="outer")
        assert len(check)==224 and check.notna().all().all()
        assert (check["mean"]-check.value).abs().max()<1e-5
        for (q,kind,date),v in check.iterrows():
            t=period(date,k);h=int(kind[7]);den=4 if k=="RGDP" else 12
            current=reference.loc[q]
            ref=period(current.target_period,k)
            earlier=ref-(1 if k=="RGDP" else 3)
            prior=known.get(earlier)
            day=calendar.at[q,"publication_date"]
            item=dict(period=q,axis=k,h=h,origin=day,deadline=calendar.at[q,"end_date"],reference=str(ref),
                   target=str(t),start=t.start_time,end=t.end_time.normalize(),distance=t.ordinal-ref.ordinal,
                   expected=h*den,year=t.year,value=v.value,people=int(v["size"]),rounded=v.value-v["mean"],
                   median_vote=v["median"],disagreement=v["std"],hold=current.value)
            state="ok"
            if pd.isna(day):state="no_publication"
            elif t not in known:state="no_exact_target" if t<max(known) else "pending"
            elif known[t]["public"]<=day or t.start_time<=day:state="not_future"
            checks.append(dict(**item,status=state))
            if state!="ok":continue
            y=known[t]
            available=[u["value"] for u in known.values() if pd.notna(u["public"]) and u["public"]<day]
            observations.append(dict(**item,real_round=y["round"],y=y["value"],mature=y["public"],input_to_next=y["date"],
                latest_known=prior["value"] if prior is not None and prior["public"]<day else np.nan,
                mean=np.mean(available) if len(available)>=8 else np.nan,history=len(available),
                until_start=(t.start_time-day).days,until_end=(t.end_time.normalize()-day).days,
                until_next=(y["date"]-day).days,until_public=(y["public"]-day).days))
    return pd.DataFrame(checks),pd.DataFrame(observations)
def errors(v):
    d=[];rates=[]
    for (k,h),z in v.groupby(["axis","h"]):
        z=z.copy();z["constant"]=2.
        for name in ["hold","value","median_vote","mean"]+(["constant"] if k=="HICP" else []):
            g=z.dropna(subset=[name]);err=g[name]-g.y
            d.append(dict(axis=k,h=h,method=name,n=len(g),years=g.year.nunique(),bias=err.mean(),
                          mae=err.abs().mean(),rmse=np.sqrt((err**2).mean())))
            for target in ["positive","slower","reversal"]:
                if target=="positive":t=g;truth=g.y.gt(0);pred=g[name].gt(0)
                elif target=="slower":t=g;truth=g.y.lt(g.hold);pred=g[name].lt(g.hold)
                else:
                    t=g.dropna(subset=["latest_known"])
                    before=t.hold-t.latest_known
                    truth=(t.y-t.hold)*before<0;pred=(t[name]-t.hold)*before<0
                rates.append(dict(axis=k,h=h,method=name,target=target,n=len(t),events=truth.sum(),hits=(truth&pred).sum(),
                      missed=(truth&~pred).sum(),false=(~truth&pred).sum(),correct=truth.eq(pred).sum()))
    out(pd.DataFrame(d),"r1543/errors.csv");out(pd.DataFrame(rates),"r1543/directions.csv")
def compare(z):
    a=z[z.h==1].merge(z[z.h==2],on=["axis","year","target"],suffixes=("_near","_far"),validate="one_to_one")
    assert a.y_near.eq(a.y_far).all() and (a.origin_far<a.origin_near).all()
    a["delay"]=(a.origin_near-a.origin_far).dt.days
    a["near_error"]=(a.value_near-a.y_near).abs();a["far_error"]=(a.value_far-a.y_far).abs()
    a["gain"]=a.far_error-a.near_error
    out(a[["axis","year","target","origin_far","origin_near","delay","value_far","value_near","y_near",
           "mature_near","far_error","near_error","gain"]],"r1544/pairs.csv")
    rows=[]
    for k,g in a.groupby("axis"):
        yearly=g.groupby("year").gain.sum();best=yearly.nlargest(2).index
        for name,v in [("all",g),("clean",g[~g.year.isin([2020,2021])]),("energy",g[~g.year.isin([2022,2023])]),
                     ("trim",g[~g.year.isin(best)])]:
            rows.append(dict(axis=k,sample=name,n=len(v),years=v.year.nunique(),delay=v.delay.median(),mae_early=v.far_error.mean(),
                     mae_later=v.near_error.mean(),improvement=1-v.near_error.sum()/v.far_error.sum(),better=v.gain.gt(0).sum(),
                     worse=v.gain.lt(0).sum(),remove=" ".join(map(str,best)) if name=="trim" else None))
    out(pd.DataFrame(rows),"r1545/effects.csv")
def run():
    calendar,d=series()
    out(calendar,"r1541/targets.csv")
    out(d,"r1542/measurements.csv")
    out(d.groupby(["axis","h"]).agg(n=("origin","size"),years=("year","nunique"),shortest=("until_start","min"),
        median=("until_start","median"),longest=("until_start","max"),end=("until_end","median"),next_date=("until_next","median"),
        publication=("until_public","median")).reset_index(),"r1542/lead.csv")
    errors(d);compare(d)
    print(calendar.groupby(["axis","h","status"]).size())
if __name__=="__main__":run()
