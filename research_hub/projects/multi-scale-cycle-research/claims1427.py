"""Check the known interrupted DOL schedule without replacing missing historical releases."""
from dol1423 import root,urls,pd,out,hashlib,Path
def run():
    t="2025-11-20"
    f=root/("dol-"+t+".pdf")
    expected=Path("r1423/government.csv")
    if expected.exists() and not f.exists():
        digest=pd.read_csv(expected).query("day==@t").sha256.iloc[0]
    else:digest=hashlib.sha256(f.read_bytes()).hexdigest()
    out(pd.DataFrame([dict(day=k,url=v,access="official_pdf" if k==t else "http_403",sha256=digest if k==t else "") for k,v in urls.items()]),expected)
    a=pd.read_csv("r1423/issues.csv")
    z=a[a.day==t].set_index("axis")
    assert z.at["ICSA","week"]=="2025-11-15" and z.at["CCSA","week"]=="2025-11-08"
    assert z.at["ICSA","level"]==220000 and z.at["CCSA","level"]==1974000
    assert z.added.eq(8).all() and z.calendar_gap.eq(56).all()
    out(a[(a.added.ne(1)&a.added.notna())|a.calendar_gap.gt(8)|a.calendar_gap.lt(6)],"r1423/exceptions.csv")
    g=pd.read_csv("r1424/panel.csv")
    rows=[]
    for days,d in g[g.valid].groupby("same_day"):
        for k in ["ICSA","CCSA"]:
            for col in ["near","quarter"]:
                a=d[k+"_current_"+col];b=d[k+"_common_"+col]
                rows.append(dict(same_day=days,series=k,window=col,n=len(d),changed=((a>0)!=(b>0)).sum(),
                         opposite=(a*b<0).sum(),median=(a-b).abs().median(),maximum=(a-b).abs().max()))
    out(pd.DataFrame(rows),"r1426/alignment.csv")
    print(z[["week","level","added"]].to_string())
if __name__=="__main__":run()
