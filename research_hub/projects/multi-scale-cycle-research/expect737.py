"""US-VULNERABLE 1.0. Compare medians of individual spreads and differences of medians."""
from expect429 import survey,root,hashlib,pd,np,out
from md432 import build
from update import read
from long436 import assets
def panel():
    src=root/"medianLevel.xlsx"
    assert hashlib.sha256(src.read_bytes()).hexdigest()==read("r683/inputs.json")[src.name]
    book=pd.ExcelFile(src)
    def term(sheet):
        f=book.parse(sheet)
        f.index=pd.PeriodIndex.from_fields(year=f.YEAR,quarter=f.QUARTER,freq="Q")
        assert f.index.equals(pd.period_range("1968Q4","2026Q4",freq="Q"))
        assert f.columns[4].endswith("3") and f.columns[5].endswith("4")
        return f.iloc[:,4:6].set_axis(["next","then"],axis=1).loc[:"2026Q3"]
    a=survey().loc["1992Q1":"2026Q3"].copy()
    rows=[];diffs=[]
    for k,s,hi,lo in [("credit","SPR_AAA_TBOND","BOND","TBOND"),("slope","SPR_TBOND_TBILL","TBOND","TBILL"),
                           ("quality","SPR_BAA_AAA","BAABOND","BOND")]:
        x=term(s)
        alt=term(hi)-term(lo)
        a[k]=x.next
        a[k+"_rev"]=x.next-x.then.shift(1)
        for style,v,b in [("next",a[k],alt.next),("revision",a[k+"_rev"],alt.next-alt.then.shift())]:
            d=pd.DataFrame(dict(survey=v,sub=b)).loc[a.index].dropna()
            d=(d*10000).round(0)/10000
            error=(d.survey-d["sub"]).round(5)
            rows.append(dict(source=k,series=style,n=len(d),first=d.index.min(),last=d.index.max(),
                 positive=(d.survey>0).sum(),negative=(d.survey<0).sum(),zero=(d.survey==0).sum(),
                 different=(error.abs()>1e-6).sum(),opposite=(d.survey*d["sub"]<0).sum(),
                 median_bp=100*error.abs().median(),max_bp=100*error.abs().max(),largest=error.abs().idxmax()))
            diffs.extend(dict(source=k,series=style,q=t,difference_bp=100*u) for t,u in error.items())
    out(pd.DataFrame(rows),"r736/summary.csv")
    out(pd.DataFrame(diffs),"r736/difference.csv")
    a["bill"]=term("TBILL").next
    f=build()[["m","c","level_c","level_m","slope"]].rename(columns={"slope":"term"})
    a=a.join(f)
    r=assets()
    for k in ["market","Chips","Banks","Gold","Oil"]:
        v=r[k].rolling(3).sum()*100
        z=v[v.index.month%3==0].copy()
        z.index=z.index.asfreq("Q")
        a[k]=z.shift()
        a[k+"year"]=z.rolling(4).sum().shift()
        a[k+"future"]=z.shift(-1)
    stats=[]
    for k in ["credit","credit_rev","slope","slope_rev"]:
        for name in ["g","p","gnext","pnext","bill","grevision","prevision","quality","quality_rev",
                     "m","c","level_c","level_m","term","market","Banks","Chips"]:
            d=a[[k,name]].dropna()
            stats.append(dict(source=k,known=name,n=len(d),first=d.index.min(),end=d.index.max(),
                      rank=d[k].round(7).rank().corr(d[name].round(7).rank())))
    out(pd.DataFrame(stats),"r737/concurrent.csv")
    out(a.reset_index(names="q"),".local/expect737.csv")
if __name__=="__main__":panel()
