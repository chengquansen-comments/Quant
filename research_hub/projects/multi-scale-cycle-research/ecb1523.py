"""Read ECB SPF in-memory. Never extract absolute member paths or expose individual records."""
from get1522 import root,urls,files,pd,out,Path,hashlib,zipfile
from update import read,put
import numpy as np,csv,re,io
fields={"HICP":"1_HICP.csv","RGDP":"3_RGDP.csv"}
def flat(code,k):
    result=[]
    for raw in sorted(k.namelist()):
        if not re.fullmatch(r"\d{4}Q[1-4]\.csv",raw):continue
        q=raw[:6]
        mode=None
        for parts in csv.reader(io.StringIO(k.read(raw).decode("latin1"))):
            if not parts:continue
            key=parts[0].strip()
            if key.startswith("INFLATION EXPECTATIONS"):mode="HICP"
            elif key.startswith("GROWTH EXPECTATIONS"):mode="RGDP"
            elif key.startswith(("CORE INFLATION","EXPECTED UNEMPLOYMENT","ASSUMPTIONS")):mode=None
            if mode!=code or not re.fullmatch(r"\d{4}",key) or len(parts)<3 or not parts[2].strip():continue
            if int(key)-int(q[:4]) not in [0,1,2]:continue
            result.append([q,int(key),int(parts[1]),float(parts[2])])
    return pd.DataFrame(result,columns=["period","year","id","other"])
def get():
    fingerprints={f:dict(url=link,sha256=hashlib.sha256((root/f).read_bytes()).hexdigest()) for f,link in urls.items()}
    p=Path("r1522/sources.json")
    if p.exists():assert read(p)==fingerprints
    else:p.parent.mkdir(exist_ok=True);put(p,fingerprints)
    rounds,variables=[zipfile.ZipFile(root/f) for f in files[:2]]
    assert len(rounds.namelist())==112
    for name in variables.namelist():
        tail=name.split("/")[-1]
        if name!=tail:assert variables.read(name)==variables.read(tail)
    dates=pd.read_csv(variables.open("0_Round_dates.csv"),parse_dates=["publication_date","start_date","end_date"]).rename(columns={"ref_round":"period"})
    assert dates.publication_date.dropna().is_monotonic_increasing and dates.publication_date.dropna().is_unique
    assert (dates.end_date>=dates.start_date).all() and not (dates.end_date>dates.publication_date).any()
    dates["delay"]=(dates.publication_date-dates.end_date).dt.days
    inputs=[];audit=[]
    for code,k in fields.items():
        t=pd.read_csv(variables.open(k))
        z=t[(t.table_name=="Point")&t.target_period_type.str.fullmatch("A_YEAR_[012]_AHEAD")].copy()
        z=z.rename(columns={"forecaster_id":"id","ref_round":"period"})
        z=z[z.id.astype(str).str.isnumeric()].copy()
        z["id"]=z.id.astype(int)
        z["year"]=z.target_period.astype(int)
        assert ((z.year-z.period.str[:4].astype(int))==z.target_period_type.str[7].astype(int)).all()
        item=["period","year","id"]
        d=z[item+["value"]].merge(flat(code,rounds),on=item,how="outer",indicator=True,validate="one_to_one")
        d["gap"]=(d.value-d.other).abs()
        assert (d.value-d.value.round(5)).abs().max()<1e-10
        d["strict"]=d.gap<=1.e-6
        d["valid"]=(d.gap<=.00000500001)&d._merge.eq("both")
        d["axis"]=code
        audit.append(d.groupby(["period","year","axis"]).agg(n=("id","size"),original_tolerance=("strict","sum"),common=("valid","sum"),
             missing_round=("other",lambda r:r.isna().sum()),missing_variable=("value",lambda r:r.isna().sum()),
             max_gap=("gap","max")).reset_index())
        inputs.append(d.loc[d.valid,item+["axis","value"]])
    check=pd.concat(audit,ignore_index=True)
    return pd.concat(inputs,ignore_index=True),check,dates
def run():
    x,check,dates=get()
    out(check,"r1522/coverage.csv")
    print(check.groupby("axis").agg(rows=("n","sum"),matched=("common","sum"),gap=("max_gap","max"),
          no_variable=("missing_variable","sum"),no_round=("missing_round","sum")))
    loans=pd.read_csv("r1516/dates.csv",parse_dates=["resolved"])
    d=dates.merge(loans[["period","resolved"]],on="period",how="left",validate="one_to_one")
    d["joint"]=d[["resolved","publication_date"]].max(axis=1).where(d.resolved.notna()&d.publication_date.notna())
    d["loan_lead"]=(d.publication_date-d.resolved).dt.days
    d["before_fieldwork"]=d.resolved.lt(d.start_date)
    d["before_deadline"]=d.resolved.lt(d.end_date)
    policy=pd.read_csv("r1500/policy.csv",parse_dates=["decision"])
    years=policy.decision
    d["policy_cut_ok"]=d.publication_date.between(years.min(),years.max())
    d["policy_between"]=[int(((years>a)&(years<=b)).sum()) if ok else None for a,b,ok in zip(d.end_date,d.publication_date,d.policy_cut_ok)]
    out(d,"r1523/timing.csv")
    print(d[d.joint.notna()].loan_lead.describe())
if __name__=="__main__":run()
