"""MACRO-CALIBRATION 1.0. Incremental macro news vs corrected implied risk."""
from daily1263 import markets,pd,np,out,Path,read,sha256,gzip
from effects959 import indices,nonoverlap,variables
from turn422 import ridge
flags=["flag"+k for k in "IPMC"]
updates=["diff"+k for k in "IPMC"]+["diffDemand"]
s=["iv","ret21","rv21"]
c=s+["ret63","rv63","iv_move"]+flags+["old"+k for k in "IPMC"]+["oldDemand"]
def panel():
    path=Path(".local/VIX.csv")
    assert sha256(path.read_bytes()).hexdigest()==read("r1254/inputs.json")["sha256"]
    iv=pd.read_csv(path,index_col=0,parse_dates=True).CLOSE
    m=next(x for k,x in markets() if k=="Market")
    r=m.diff();ix=m.index
    data=pd.read_csv("r1128/panel.csv",parse_dates=["date"])
    dates=data.date
    first=ix.searchsorted(dates,side="right")
    previous=ix.searchsorted(dates,side="left")-1
    vint=iv.index.searchsorted(dates,side="left")-1
    assert (ix[first]>dates).all() and (ix[previous]<dates).all()
    sq=r.pow(2).cumsum().to_numpy()
    for length in [21,63]:
        data[f"ret{length}"]=m.diff(length).to_numpy()[previous]
        data[f"rv{length}"]=np.log(r.pow(2).rolling(length).mean().pow(.5).to_numpy()[previous])
    panels=[]
    for name,sessions in [("prior",0),("buffer",2)]:
        x=data.copy();u=vint-sessions
        x["iv"]=np.log(iv.to_numpy()[u]/np.sqrt(252))
        x["iv_move"]=np.log(iv.to_numpy()[u]/iv.to_numpy()[u-21])
        x["known"]=iv.index[u]
        x["clock"]=name
        for tag,i in [("base",first),("delay",first+1)]:
            for h in [5,21,30,63,126,252]:
                if h==30:
                    cutoff=ix[i]+pd.Timedelta(days=30)
                    j=ix.searchsorted(cutoff,side="right")-1
                else:
                    j=i+h;cutoff=ix[np.minimum(j,len(ix)-1)]
                due=cutoff+pd.Timedelta(days=94)
                good=(j<len(ix))&(due<pd.Timestamp("2026-12-16"))
                v=x[good].copy()
                q=i[good];stop=j[good]
                v["mode"]=tag;v["h"]=h;v["origin"]=ix[q];v["end"]=ix[stop];v["mature"]=due[good]
                v["truth"]=.5*np.log((sq[stop]-sq[q])/(stop-q))
                v["gap"]=v.truth-v.iv
                panels.append(v)
    g=pd.concat(panels,ignore_index=True)
    assert g.notna().all().all() and (g.date>g.known).all() and (g.origin>g.date).all()
    out(g.groupby(["clock","mode","h"]).agg(n=("origin","size"),mean=("gap","mean"),median=("gap","median"),
              first=("date","min"),last=("date","max")).reset_index(),"r1267/clock.csv")
    return g
def forecast(g,sample):
    d=g.copy()
    if sample=="clean":d=d[(d.mature.dt.year<2020)|(d.date.dt.year>2021)]
    dates=d.origin.to_numpy(dtype="datetime64[ns]");m=d.mature.to_numpy(dtype="datetime64[ns]")
    assert (dates[1:]>dates[:-1]).all() and (m[1:]>=m[:-1]).all()
    n=np.searchsorted(m,dates,side="left")
    i=np.flatnonzero(n>=120);sizes=n[i]
    assert (m[sizes-1]<dates[i]).all()
    z=d.iloc[i][["origin","date","end","mature","h","clock","mode","iv","truth","gap","rv21","which"]+flags].copy()
    z["n_train"]=sizes;z["last"]=pd.to_datetime(m[sizes-1])
    z["sample"]=sample;z["period"]=z.date;z["measure"]="risk";z["side"]=0
    z["separate"]=nonoverlap(z)
    y=d.gap.to_numpy()
    x=d.iv.to_numpy()
    fit=[]
    for j in sizes:
        a=x[:j];b=y[:j]
        fit.append((a.mean(),b.mean(),(a-a.mean())@(b-b.mean())/((a-a.mean())@(a-a.mean()))))
    mu,base,beta=np.array(fit).T
    z["U"]=z.iv+base
    z["ols"]=z.U+(z.iv-mu)*beta
    z["hold"]=z.rv21
    for label,cols in [("S",s),("C",c),("Sx",s+updates),("Cx",c+updates)]:
        X=d[cols].to_numpy(float)
        z[label]=z.iv+np.array([ridge(X[:n[t]],y[:n[t]],X[t]) for t in i])
    return z
def run():
    g=panel()
    d=pd.concat([forecast(v,sample) for _,v in g.groupby(["h","clock","mode"]) for sample in ["all","clean"]],ignore_index=True)
    path=Path("r1268/paths.csv.gz");path.parent.mkdir(exist_ok=True)
    path.write_bytes(gzip.compress(d.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    keys=["h","clock","sample"]
    late={k:v for k,v in d[d["mode"]=="delay"].groupby(keys)}
    scores=[];additional=[];parts=[]
    for k,v in d[d["mode"]=="base"].groupby(keys):
        meta=dict(zip(keys,k))
        r=indices(v,late[k])
        for lab in ["plus","minus","flat"]:r.pop(lab)
        ok=True
        enough=r["n"]>=60 and r["independent"]>=20 and r["years"]>=8
        for power in [2,1]:
            e=v[variables+["iv","ols"]].sub(v.truth,axis=0).abs().pow(power)
            avg=e.mean()
            additional.append(dict(**meta,power=power,n=len(v),**avg.to_dict()))
            for label in ["S","C"]:
                ok &= avg[label+"x"]<min(avg.U,avg.hold,avg.iv,avg.ols,avg[label])
                if power==2:ok &= r[label+"_gain"]>=.01 and min(r[label+"_"+q] for q in ["drop","year","clean","separate","delay"])>0
        r.update(pass_screen=bool(ok and enough),outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED")
        scores.append(dict(**meta,**r))
        for label,sub in [(name,v[v[name]==1]) for name in flags]+[("prior_2020",v[v.mature.dt.year<2020]),("after_2021",v[v.date.dt.year>2021])]:
            if len(sub)==0:continue
            mse=sub[variables+["iv","ols"]].sub(sub.truth,axis=0).pow(2).mean()
            parts.append(dict(**meta,group=label,n=len(sub),C_gain=1-mse.Cx/mse.C,S_gain=1-mse.Sx/mse.S,bias=sub.gap.mean(),**mse.to_dict()))
    out(pd.DataFrame(additional),"r1269/baselines.csv")
    s0=pd.DataFrame(scores);out(s0,"r1270/diagnostics.csv")
    rows=[]
    for h,v in s0.groupby("h"):
        assert len(v)==4
        ok=v.pass_screen.all()
        rows.append(dict(id=f"VIX-MACRO-{h}",asset="Market",h=h,n=v.n.min(),independent=v.independent.min(),skill=v.C_gain.min(),
                    best=v.C_gain.max(),passes=v.pass_screen.sum(),pass_screen=ok,
                    outcome="BLOCKED" if v.outcome.eq("BLOCKED").any() else "EXPLORATORY" if ok else "REJECTED"))
    f=pd.DataFrame(rows)
    out(f,"r1271/scores.csv");out(pd.DataFrame(parts),"r1272/conditions.csv")
    print(f.round(4).to_string(index=False))
if __name__=="__main__":run()
