"""Market risk after activity releases. Separate forecast content from improvements due to implied risk."""
from implied1255 import pd,np,out,Path
from turn422 import ridge
from predict956 import nonoverlap
from effects959 import indices,variables
import gzip
keys=["regime","sample","vintage","h"]
def forecasts(g,sample):
    d=g.sort_values("origin")
    if sample=="clean":d=d[(d.day.dt.year>2021)|(d.mature.dt.year<2020)]
    m=d.mature.to_numpy(dtype="datetime64[ns]")
    o=d.origin.to_numpy(dtype="datetime64[ns]")
    n=np.searchsorted(m,o,side="left")
    ix=np.where(n>=60)[0]
    assert np.all(m[1:]>=m[:-1]) and np.all(m[n[ix]-1]<o[ix])
    s=["r21","v21","earlier","older"]
    c=s+["r63","v63","job","ip"]
    macro=["v1","v2"]
    y=d.truth.to_numpy()
    def estimate(cols):
        x=d[cols].to_numpy(float)
        return np.array([ridge(x[:n[i]],y[:n[i]],x[i]) for i in ix])
    z=d.iloc[ix][["day","origin","end","mature","regime","period","mode","h","sessions","truth","hold","side"]].copy()
    z["n_train"]=n[ix];z["last"]=pd.to_datetime(m[n[ix]-1])
    z["sample"]=sample;z["measure"]="risk"
    z["U"]=[y[:n[i]].mean() for i in ix]
    z["price"]=estimate(["r21","v21","r63","v63"])
    z["S0"]=estimate(s);z["C0"]=estimate(c)
    z["S0x"]=estimate(s+macro);z["C0x"]=estimate(c+macro)
    z["separate"]=nonoverlap(z)
    rows=[]
    for vintage in ["prior","buffer","close"]:
        v=z.copy();v["vintage"]=vintage
        iv=d[vintage].to_numpy(float)
        v["raw"]=iv[ix]
        v["bias"]=iv[ix]+[(y[:n[i]]-iv[:n[i]]).mean() for i in ix]
        for label,base in [("S",s),("C",c)]:
            v[label]=estimate(base+[vintage])
            v[label+"x"]=estimate(base+[vintage]+macro)
        rows.append(v)
    return rows
def run():
    d=pd.read_csv(".local/vol1254.csv",parse_dates=["day","origin","end","mature"])
    z=pd.concat([r for _,g in d.groupby(["h","regime","mode"]) for sample in ["all","clean"] for r in forecasts(g,sample)],ignore_index=True)
    assert z.notna().all().all() and (z["last"]<z.origin).all()
    path=Path("r1256/paths.csv.gz");path.parent.mkdir(exist_ok=True)
    path.write_bytes(gzip.compress(z.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    prior=pd.read_csv("r1244/paths.csv.gz").query("asset=='Market' and measure=='risk'")
    tag=["h","period","regime","sample","mode"]
    m=z[(z.h!=30)&(z.vintage=="prior")].merge(prior,on=tag,suffixes=("","_old"),validate="one_to_one")
    assert len(m)==len(prior)
    assert max(abs(m[a]-m[b]).max() for a,b in [("S0","S_old"),("C0","C_old"),("S0x","Sx_old"),("C0x","Cx_old")])<1e-7
    later={k:v for k,v in z[z["mode"]=="delay"].groupby(keys)}
    scores=[];contrast=[]
    for k,v in z[z["mode"]=="base"].groupby(keys):
        meta=dict(zip(keys,k))
        result=indices(v,later[k])
        labs=variables+["price","raw","bias","S0","C0","S0x","C0x"]
        mae=v[labs].sub(v.truth,axis=0).abs()
        for name,power in [("mae",1),("mse",2)]:
            avg=mae.pow(power).mean()
            contrast.append(dict(**meta,metric=name,n=len(v),S_vix=1-avg.S/avg.S0,C_vix=1-avg.C/avg.C0,
                S_report=1-avg.Sx/avg.S,C_report=1-avg.Cx/avg.C,**avg.to_dict()))
            if max(avg.Sx,avg.Cx)>=min(avg.raw,avg.bias):
                result["pass_screen"]=False
                if result["outcome"]=="EXPLORATORY":result["outcome"]="REJECTED"
        scores.append(dict(**meta,**result))
    s=pd.DataFrame(scores)
    out(pd.DataFrame(contrast),"r1257/baselines.csv")
    out(s,"r1258/metrics.csv")
    summary=[]
    for h,g in s.groupby("h"):
        assert len(g)==12
        ok=g.pass_screen.all()
        summary.append(dict(id=f"VIX-ACT-{h}",asset="Market",h=h,n=g.n.min(),distinct=g.independent.min(),skill=g.C_gain.min(),best=g.C_gain.max(),
                     passes=g.pass_screen.sum(),pass_screen=ok,outcome="BLOCKED" if g.outcome.eq("BLOCKED").any() else "EXPLORATORY" if ok else "REJECTED"))
    f=pd.DataFrame(summary)
    out(f,"r1259/scores.csv")
    print(len(z),len(m),f.round(4).to_string(index=False))
if __name__=="__main__":run()
