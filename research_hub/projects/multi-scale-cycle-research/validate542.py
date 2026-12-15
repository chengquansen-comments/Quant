"""US-CURVATURE v1.1. Exact original appendix and frozen two-leg migration."""
from weekly541 import rates,weekly,replay,Path,pd,np,json,hashlib
from validate431 import probabilities
from update import put
import subprocess
LOCK="257d2d8528dbbb43027762e7489154fd4c84bb4a"
cases={"risk":["ETH","ETH_BTC"],"up":["BTC","ALT","ETH_BTC"]}
def build():
    for name in ["design534.md","freeze542.md","weekly541.py","turn422.py","validate431.py","basket.json","snapshot.json"]:
        frozen=subprocess.check_output(["git","show",LOCK+":./"+name]).replace(b"\r\n",b"\n")
        if name=="weekly541.py":
            token=b'        idx=t.get_indexer(dates,method="bfill",tolerance=pd.Timedelta(days=3))'
            frozen=frozen.replace(token,b"        # Do not treat the start of an incomplete archive as a Monday holiday.\n        if dates[0]<t[0]:continue\n"+token)
        assert frozen==Path(name).read_bytes().replace(b"\r\n",b"\n")
    path=Path(".local/basket.csv")
    assert hashlib.sha256(path.read_bytes()).hexdigest()==json.loads(Path("basket.json").read_bytes())["panel_sha"]
    raw=pd.read_csv(path,index_col=0,parse_dates=[0])
    assert raw.index.equals(pd.date_range("2021-09-01","2026-12-04"))
    x=np.log(raw)
    assert x.hype.first_valid_index()==pd.Timestamp("2025-09-04")
    assert abs(x.basket.diff()-x[["eth","sol","hype"]].diff().mean(axis=1)).max()<1e-12
    ts=dict(BTC=x.btc,ETH=x.eth,ALT=x.basket,ETH_BTC=x.eth-x.btc)
    r=rates()
    rows=[]
    for y,assets in cases.items():
        for k in assets:
            z=replay(weekly(ts[k],r),y,True)
            rows.append(z.assign(task=y,asset=k))
    g=pd.concat(rows,ignore_index=True)
    assert (g.end-g.start).dt.days.eq(7).all()
    return g
def evaluate(a,b,task):
    err=abs(a[b]-a.y)
    alt=abs(a[b+"x"]-a.y)
    delta=err**2-alt**2
    def gain(mask):
        return float(delta[mask].sum()/(err[mask]**2).sum())
    m=delta.rolling(4).sum().values
    _,i,j=max((m[i]+m[j],i,j) for i in range(3,len(a)-4) for j in range(i+4,len(a)))
    keep=np.ones(len(a),dtype=bool)
    keep[i-3:i+1]=False;keep[j-3:j+1]=False
    yrs=delta.groupby(a.origin.dt.year).sum()
    r=dict(skill=gain(a.y.notna()),loss=float(alt.pow(2).mean()),ref=float(err.pow(2).mean()),
           mae_gain=float(1-alt.sum()/err.sum()),years=len(yrs),positive_years=int((yrs>0).sum()),
           worst_year=min(gain((a.origin.dt.year>year)|(a.mature.dt.year<year)) for year in range(a.origin.dt.year.min(),a.mature.dt.year.max()+1)),
           trim=gain(~a.index.isin(delta.nlargest(2).index)),blocks=gain(keep),
           block_ends=[str(a.start.iloc[v].date()) for v in (i,j)])
    for h in [4,13]:
        p=probabilities(delta.values,h)
        r[f"p{h}"]=p;r[f"adj{h}"]=min(1,p*132)
    r["pass"]=bool(r["skill"]>=.01 and (task=="up" or r["mae_gain"]>0) and r["loss"]<((a.U-a.y)**2).mean()
            and (task=="risk" or r["loss"]<.25) and r["positive_years"]*2>len(yrs)
            and min(r["trim"],r["blocks"],r["worst_year"])>0 and max(r["adj4"],r["adj13"])<=.05)
    return r
def main():
    data=build()
    stats={}
    for (y,k),g in data.groupby(["task","asset"]):
        a=g[~g.post]
        later=g[g.post]
        assert (a["last"]<a.start).all() and later["last"].nunique()==1 and later["last"].iat[0]<=pd.Timestamp("2025-09-04")
        support=len(a)>=100 and a.origin.dt.year.nunique()>=3 and len(later)>=30
        if y=="up":support=support and min(a.y.sum(),len(a)-a.y.sum())>=30
        t={b:evaluate(a,b,y) for b in ["S","C"]}
        transfer={b:float(1-((later[b+"x"]-later.y)**2).sum()/((later[b]-later.y)**2).sum()) for b in ["S","C"]}
        ok=all(v["pass"] for v in t.values()) and min(transfer.values())>0
        status="BLOCKED" if not support else "HISTORICAL_LIMITED" if ok else "REJECTED"
        stats[y+"-"+k]=dict(n=len(a),migration_n=len(later),status=status,tests=t,transfer=transfer)
        print(y,k,status,t["C"]["skill"],t["C"]["p4"],t["C"]["p13"],transfer)
    Path("r542").mkdir(exist_ok=True)
    put("r542/results.json",stats)
    data.drop(columns=["origin","mature"]).to_csv(".local/r542.csv",index=False,lineterminator="\n")
if __name__=="__main__":main()
