"""Direct rate predictor, untouched Sx from US-CURVE v1.0."""
from curve475 import series,mask_features,rolling,front,pd,np,Path
from validate431 import probabilities
from update import put
import subprocess
LOCK="48f091dda5a82029a8c639c5b1dc725a27f97d36"
def forecast():
    f=series()
    f["p"]=f.infl-f.infl_old
    a,s,c,extra=mask_features(f,"funds",472)
    z=rolling(a,s,c,extra,84,False)
    z["W"]=a.loc[z.origin,front].sum(axis=1).values
    z["Z"]=0.
    assert (z.origin>z["last"]).all() and (z.mature==z.origin+8).all()
    assert (z.mature<=pd.Period("2026-11")).all()
    return z
def compare(z,b):
    base=abs(z[b]-z.y)
    err=abs(z.Sx-z.y)
    delta=base**2-err**2
    def gain(mask):
        return float(delta[mask].sum()/(base[mask]**2).sum())
    def clean(y1,y2):
        return (z.origin.dt.year>y2)|(z.mature.dt.year<y1)
    years=delta.groupby(z.origin.dt.year).sum()
    joint=delta.rolling(12).sum().values
    _,i,j=max((joint[i]+joint[j],i,j) for i in range(11,len(z)-12) for j in range(i+12,len(z)))
    rows=np.ones(len(z),dtype=bool)
    rows[i-11:i+1]=False;rows[j-11:j+1]=False
    phases=z.origin.array.asi8%6
    r=dict(skill=gain(z.y.notna()),abs_gain=float(1-err.sum()/base.sum()),positive_years=int(years.gt(0).sum()),
        worst_year=min(gain(clean(y,y)) for y in range(z.origin.dt.year.min(),z.mature.dt.year.max()+1)),
        without_2020=gain(clean(2020,2021)),without_crises=gain(clean(2008,2009)&clean(2020,2021)),
        published=gain(z.origin>=pd.Period("2015-02")),phases=[gain(phases==k) for k in range(6)],
        drop=gain(~z.index.isin(delta.nlargest(2).index)),blocks=gain(rows),block_ends=list(map(str,z.origin.iloc[[i,j]])))
    for L in [12,24]:
        p=probabilities(delta.to_numpy(),L)
        r[f"p{L}"]=p
        r[f"adjusted{L}"]=min(1,p*800)
    r["pass"]=bool(r["skill"]>=.01 and r["abs_gain"]>0 and 2*r["positive_years"]>len(years) and
        sum(v>0 for v in r["phases"])>=4 and min(r[k] for k in ["drop","blocks","published","worst_year","without_2020","without_crises"])>0
        and max(r["adjusted12"],r["adjusted24"])<=.05)
    return r
if __name__=="__main__":
    for name in ["freeze478.md","design471.md","curve475.py","turn422.py","month437.py","r437/months.csv","validate431.py"]:
        assert subprocess.check_output(["git","show",LOCK+":./"+name]).replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
    z=forecast()
    reference=pd.read_csv(".local/curve472.csv").query("axis=='funds'")
    assert reference.origin.tolist()==list(map(str,z.origin)) and np.max(abs(reference.Sx.values-z.Sx.values))<1e-9
    z.to_csv(".local/r478.csv",index=False,lineterminator="\n")
    limit=None;n_sep=0
    for q in z.origin:
        if limit is None or q>=limit:
            limit=q+6
            n_sep+=1
    x=z[["S","C","Sx","Cx","Z","W","U"]].sub(z.y,axis=0)
    tests={b:compare(z,b) for b in ["S","C","Z","W"]}
    years=z.origin.dt.year.nunique()
    ok=all(r["pass"] for r in tests.values()) and all((abs(x.Sx)**p).sum()<(abs(x.U)**p).sum() for p in [1,2])
    status="BLOCKED" if len(z)<120 or n_sep<30 or years<10 else "HISTORICAL_LIMITED" if ok else "REJECTED"
    summary=dict(n=len(z),separated=n_sep,years=years,mse=x.pow(2).mean().to_dict(),mae=x.abs().mean().to_dict(),
                 tests=tests,status=status)
    Path("r478").mkdir(exist_ok=True)
    put("r478/results.json",summary)
    print(status,n_sep)
    for k,r in tests.items():print(k,r["skill"],r["without_crises"],r["blocks"],r["p12"],r["p24"])
