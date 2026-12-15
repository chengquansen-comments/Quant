"""US-SPF-REAL 1.0. Expected bill returns with matched-horizon updates."""
from turn422 import pd,np,out,corr,frames,Path,hashlib
from money557 import root,quarterly,assets,build
from update import read
def forecasts():
    book=root/"medianLevel.xlsx"
    assert hashlib.sha256(book.read_bytes()).hexdigest()==read("r683/inputs.json")[book.name]
    source=pd.ExcelFile(book)
    def load(sheet):
        t=source.parse(sheet)
        t.index=pd.PeriodIndex.from_fields(year=t.YEAR,quarter=t.QUARTER,freq="Q")
        assert t.index.equals(pd.period_range("1968Q4","2026Q4",freq="Q"))
        return t.loc[:"2026Q3"]
    x=quarterly().loc["1981Q3":"2026Q3"].copy()
    bill=load("TBILL");g=pd.read_excel(root/"medianGrowth.xlsx",sheet_name="PGDP")
    g.index=pd.PeriodIndex.from_fields(year=g.YEAR,quarter=g.QUARTER,freq="Q")
    for model in [1,2,3]:
        for index in ["PGDP","CPI"]:
            sheet=f"RR{model}_TBILL_{index}"
            a=load(sheet)
            key=f"r{model}"+index
            x[key]=a[sheet+"_3"]
            x[key+"_update"]=a[sheet+"_3"]-a[sheet+"_4"].shift()
    for h in [3,4]:
        v1=g[f"dpgdp{h}"];v2=g[f"dpgdp{h+1}"]
        f=100*np.expm1(.5*(np.log1p(v1/100)+np.log1p(v2/100)))
        x["infl"+str(h)]=f;x["nom"+str(h)]=bill["TBILL"+str(h)]
    x["nom_delta"]=x.nom3-x.nom4.shift()
    x["infl_delta"]=x.infl3-x.infl4.shift()
    x["approx"]=x.nom3-x.infl3
    x["approx_delta"]=x.nom_delta-x.infl_delta
    x["spread"]=x.r3PGDP-x.approx
    x["aggregation"]=x.r3PGDP_update-x.approx_delta
    x["arrival"]=x.r3PGDP.diff()
    cr=load("SPR_AAA_TBOND")
    x["quality"]=cr.SPR_AAA_TBOND3
    x["repricing"]=cr.SPR_AAA_TBOND2.shift(-1)-cr.SPR_AAA_TBOND3
    return x
def audit(x):
    rows=[]
    for suffix in ["","_update"]:
        primary=x["r3PGDP"+suffix]
        for k in ["r1PGDP","r2PGDP","r3CPI","r1CPI","r2CPI","approx"]:
            v=x[k+suffix] if k!="approx" else x.approx_delta if suffix else x.approx
            a=pd.DataFrame(dict(x=primary,y=v)).dropna().round(8)
            gap=100*abs(a.x-a.y)
            rows.append(dict(other=k,measure="revision" if suffix else "level",n=len(a),
                rank=a.x.rank().corr(a.y.rank()),opposite=(a.x*a.y<0).sum(),med_bp=gap.median(),
                max_bp=gap.max(),max_at=gap.idxmax()))
    out(pd.DataFrame(rows),"r932/compare.csv")
    out(x[["r3PGDP","r3CPI","nom3","infl3","approx","spread","nom_delta","infl_delta","approx_delta",
          "r3PGDP_update","aggregation","arrival"]].reset_index(names="q"),"r933/updates.csv")
    rows=[]
    for label,d in [("full",x),("earlier",x.loc[:"1999Q1"]),("later",x.loc["1999Q2":])]:
        a=d.dropna(subset=["nom_delta","infl_delta","r3PGDP_update"]).round(8)
        y=a.r3PGDP_update
        rows.append(dict(sample=label,n=len(a),pos=(y>0).sum(),neg=(y<0).sum(),flat=(y==0).sum(),
                against_nominal=(y*a.nom_delta<0).sum(),offset=(a.nom_delta*a.infl_delta>0).sum(),
                amplify=(a.nom_delta*a.infl_delta<0).sum(),aggregation_flip=(a.approx_delta*y<0).sum(),
                moving_horizon_flip=(a.arrival*y<0).sum(),largest=y.abs().max(),at=y.abs().idxmax()))
    out(pd.DataFrame(rows),"r933/changes.csv")
def credit(x):
    x=x.join(frames()[0][["supply","demand"]]).join(build()[["c","m","slope"]])
    rows=[]
    for k in ["r3PGDP","r3PGDP_update"]:
        for other in ["repricing","supply","demand","c","grevision","prevision"]:
            for lag in ([0] if other in ["repricing","grevision","prevision"] else [0,1,4]):
                a=pd.DataFrame(dict(x=x[k],target=x[other].shift(-lag),baseline=x.quality if other=="repricing" else x[other]))
                a=a.dropna().round(8)
                if other=="repricing":a=a[a.index+1<=pd.Period("2026Q3")]
                horizon=lag if other!="repricing" else 1
                s=a[((a.index+horizon).year<2020)|(a.index.year>2021)]
                rows.append(dict(signal=k,variable=other,lead=horizon,n=len(a),first=a.index.min(),last=a.index.max(),
                    raw=corr(a,0),partial=corr(a,1) if horizon else None,ex=corr(s,int(horizon>0))))
    out(pd.DataFrame(rows),"r934/credit.csv")
if __name__=="__main__":
    x=forecasts()
    assert np.allclose(x.infl3,100*np.expm1(.5*(np.log1p(x.pnext/100)+np.log1p(x.pthen/100))),equal_nan=True)
    audit(x);credit(x)
