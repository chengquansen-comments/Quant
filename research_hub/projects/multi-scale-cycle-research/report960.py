"""Compact per-horizon diagnostics. Do not pool nominal days with exchange sessions."""
from turn422 import pd,np,out
from windows953 import main
def run():
    z=pd.read_csv("r957/comparisons.csv")
    assert not z.pass_screen.any()
    assert z.shape[0]==2146
    rows=[]
    for row in z.itertuples():
        tags=[]
        if row.n<60:tags.append("fewer_than_60")
        if row.years<8:tags.append("short_years")
        if row.independent<20:tags.append("overlap")
        if min(row.plus,row.minus)<10:tags.append("sparse_direction")
        if row.measure=="direction" and min(row.positive,row.n-row.positive)<15:tags.append("class")
        assert bool(tags)==(row.outcome=="BLOCKED")
        if min(row.S_gain,row.C_gain)<.01:tags.append("primary")
        if max(row.Sx,row.Cx)>=min(row.U,row.hold):tags.append("naive")
        if row.measure!="direction" and min(row.S_mae,row.C_mae)<=0:tags.append("absolute")
        for k in ["separate","drop","year","clean","delay"]:
            if not all(getattr(row,b+"_"+k)>0 for b in ["S","C"]):tags.append(k)
        rows.append(dict(event=row.event,asset=row.asset,h=row.h,measure=row.measure,regime=row.regime,
               n=row.n,independent=row.independent,year_span=row.years,status=row.outcome,flags=" ".join(tags)))
    out(pd.DataFrame(rows),"r960/gates.csv")
    q=z[z.h.isin(main)]
    result=[]
    for labels,a in q.groupby(["event","h","measure"]):
        eligible=a[a.outcome!="BLOCKED"]
        result.append(dict(zip(["event","h","measure"],labels),n=len(a),tested=len(eligible),blocked=len(a)-len(eligible),
                 positive_C=(a.C_gain>0).sum(),both_one=((a.C_gain>=.01)&(a.S_gain>=.01)).sum(),
                 both_supported=((eligible.C_gain>=.01)&(eligible.S_gain>=.01)).sum(),
                 passes=a.pass_screen.sum()))
    out(pd.DataFrame(result),"r960/summary.csv")
    g=q[(q.event=="US_CPI")&(q.asset=="SOXX_SPY")]
    a=g[g.measure=="return"].set_index("h")
    b=g[g.measure=="direction"].set_index("h")
    c=g[g.measure=="risk"].set_index("h")
    f=pd.DataFrame(dict(complete=a.n,separate=a.independent,S_return=a.S_gain,C_return=a.C_gain,
              base_hit=b.C_accuracy,extended_hit=b.Cx_accuracy,base_rate_hit=b.U_accuracy,
              C_brier=b.C_gain,C_risk=c.C_gain,return_delay=a.C_delay,gate=a.outcome)).reset_index()
    out(f,"r960/semiconductors.csv")
    print(z.shape[0],(z.outcome=="BLOCKED").sum(),(z.outcome=="REJECTED").sum())
if __name__=="__main__":run()
