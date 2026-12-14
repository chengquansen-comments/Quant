from survey188 import pd,np,Path,write,get
from update import put,read
import hashlib

def audit():
    # Local chart transcription. Preserve dates and differences, not full source tables.
    b=Path(".local/survey198.csv").read_bytes()
    z=pd.read_csv(".local/survey198.csv",index_col="quarter",parse_dates=["updated"])
    z.index=pd.PeriodIndex(z.index,freq="Q")
    assert z.index.equals(pd.period_range("2006Q1","2010Q2",freq="Q"))
    assert z.updated.dt.to_period("Q").eq(z.index).all() and z.chart.is_unique
    cols=["standards","spread","demand"]
    checks=z[cols].copy()
    ref=z[["reference_"+i for i in cols]].copy()
    ref.columns=cols
    assert checks.notna().all().all() and checks.abs().le(100).all().all()
    assert ref.notna().all().all()
    checks=checks-ref
    checks.columns=[c+"_diff_pp" for c in cols]
    checks["chart"]=z.chart
    checks["updated"]=z.updated
    checks["report"]=z.chart.str.replace("chartdata.htm","default.htm",regex=False)
    write(checks.reset_index(),"r198/sources.csv")
    vintages=pd.read_csv("r188/vintages.csv")
    rates={}
    for q in z.index:
        for k in ["DGS2","DRTSCILM","DRSDCILM"]:
            prior=vintages[(vintages.quarter==str(q))&vintages.series.eq(k)].iloc[0]
            if prior.status!="OK":
                continue
            r=get((q,k))
            assert prior.sha256==r["sha256"] and r["status"]=="OK"
            if k=="DGS2":
                rates[q]=r["value"]
            else:
                assert q==pd.Period("2010Q2") and np.isclose(z.loc[q,"standards" if k=="DRTSCILM" else "demand"],r["value"])
    meta=dict(input=hashlib.sha256(b.replace(b"\r\n",b"\n")).hexdigest(),n=len(z),matched_rates=len(rates),
        different_fields=int((checks.iloc[:,:3].abs()>1e-9).sum().sum()))
    if Path("r198/metadata.json").exists():
        assert read("r198/metadata.json")==meta
    put("r198/metadata.json",meta)
    z["short"]=pd.Series(rates)
    print(meta)
    return z.dropna()

if __name__=="__main__":
    Path("r199").mkdir(exist_ok=True)
    z=audit()
    mask=(z.index>=pd.Period("2007Q3"))&(z.index<=pd.Period("2009Q2"))
    rows=[]
    for name,g in [("all",z),("stress",z[mask]),("other",z[~mask])]:
        down=g.short<0
        rows.append(dict(period=name,n=len(g),rates_down=down.sum(),down_tighter=(down&(g.standards>0)).sum(),
            down_easier=(down&(g.standards<0)).sum(),down_flat=(down&(g.standards==0)).sum(),
            higher_spreads=(g.spread>0).sum(),demand_weaker=(g.demand<0).sum(),
            different_direction=(np.sign(g.standards)!=np.sign(g.spread)).sum(),
            spread_minus_standards_mean=(g.spread-g.standards).mean(),standards_rate_corr=g.standards.corr(g.short)))
    a=pd.DataFrame(rows)
    write(a,"r199/direction.csv")
    print(a.to_string(index=False))
