"""Separate latest archived values, first prints and a common-vintage estimate."""
from screen import *

def run_bridge():
    v=series("NFCI")
    v["release"]=pd.to_datetime(v.vintage_start)
    assert not v.groupby(["dt","release"]).value.nunique().gt(1).any()
    v=v.drop_duplicates(["dt","release"])
    groups={k:g.set_index("release").value.sort_index() for k,g in v.groupby("dt")}
    rows=[]
    for date,cur in groups.items():
        before=date-28*day
        if before not in groups:
            continue
        prev=groups[before]
        at=cur.index.min()
        available=prev[prev.index<=at]
        assert len(available)
        rows.append(dict(dt=date,known=at+day,first=cur.iloc[0]-prev.iloc[0],
                         common=cur.iloc[0]-available.iloc[-1],final=cur.iloc[-1]-prev.iloc[-1]))
    g=pd.DataFrame(rows).set_index("dt").round({k:6 for k in ("first","common","final")})
    out=[]
    for name,q in [("all",g),*g.groupby(g.index.year)]:
        for a,b in [("first","common"),("common","final"),("first","final")]:
            out.append(dict(year=name,left=a,right=b,n=len(q),opposite=int((q[a]*q[b]<0).sum()),
                sign_different=int((np.sign(q[a])!=np.sign(q[b])).sum()),
                median_abs_difference=float((q[a]-q[b]).abs().median())))
    df=pd.DataFrame(out)
    assert len(g)==520 and out[2]["opposite"]==114
    Path("r11").mkdir(exist_ok=True)
    df.to_csv("r11/vintages.csv",index=False,float_format="%.8g",lineterminator="\n")
    print(df.head(3).to_string(index=False))
    print(df[df.left=="common"].to_string(index=False))
    return g

if __name__=="__main__":
    run_bridge()

