from minute173 import local,Path,pd,np,write,lock
from counts146 import raw,sample,paired,ridge,C,HAR

def data(k):
    v=pd.read_csv(local/(k+".csv"),parse_dates=[0],index_col=0)
    lock(v,"r174/"+k+".json")
    f=sample(k).join(v).join(raw(k)[["q"]])
    g=f.dropna(subset=["rv","continuous","q"])
    info=[]
    for y,t in g.groupby(g.index.year):
        info.append(dict(asset=k,year=y,n=len(t),rv_corr=t.rv.corr(t.today),bv_ratio_min=np.exp(t.continuous.min()),
            bv_ratio_max=np.exp(t.continuous.max()),bv_above=t.continuous.gt(0).sum(),
            max_date=t.rv.idxmax().date(),concentration=np.exp(2*t.rv).nlargest(3).sum()/np.exp(2*t.rv).sum()))
    return f,info

def predict(f,lag,start="2020",stop="2024"):
    a=f.copy()
    cols=["q","rv","continuous"]
    a[cols]=f[cols].reindex(pd.date_range(f.index[0],f.index[-1])).shift(lag).reindex(f.index)
    a=a[(a.index>="2020")&(a.end<stop)].dropna()
    d=[f"d_{j}" for j in range(7)]
    rows=[]
    for period,g in a[a.index>=start].groupby(lambda t:t.to_period("Q")):
        tr=a[a.end<period.start_time]
        if len(tr)<500:
            continue
        z=g[["y","end","weekend"]].copy()
        z["last_train_end"]=tr.end.max()
        z["n_train"]=len(tr)
        for model,names in [("C",C),("HAR",HAR)]:
            for j,tag in enumerate(["","q","rv","bv"]):
                z[model+tag]=ridge(tr,g,names+d+cols[:j])
        rows.append(z)
    return pd.concat(rows)
def losses(z):
    return z.drop(columns=["end","y","weekend","n_train","last_train_end"]).sub(z.y,axis=0).pow(2)
def score(z,late,k,stage):
    a=losses(z)
    delayed=losses(late)
    yearly=a.groupby(z.index.year).sum()
    groups=a.groupby(z.weekend).sum()
    r=dict(id=k+"-"+stage,asset=k,n=len(z),lag_n=len(late),first=z.index[0].date(),last=z.index[-1].date(),**a.mean().to_dict())
    good=len(yearly)>=3
    for model in ["C","HAR"]:
        base=model+("q" if stage=="rv" else "rv")
        x=model+stage
        def gain(t):
            return 1-t[x]/t[base]
        annual=gain(yearly)
        omit=gain(yearly.rsub(a.sum(),axis=1)).min()
        trim=paired(a[base],a[x])["omit2"]
        skill=gain(a.sum())
        lag=gain(delayed.sum())
        good=good and skill>=.01 and (annual>0).mean()>.5 and min(trim,omit,lag)>0 and r[x]<r[model] and gain(groups).min()>=-.01
        r.update({model+"_gain":skill,model+"_lag":lag,model+"_omit2":trim,model+"_minyear":omit,
             model+"_weekday":gain(groups)[0.],model+"_weekend":gain(groups)[1.],
             **{model+str(i):s for i,s in annual.items()}})
    r.update(skill=r["C_gain"],pass_screen=bool(good))
    return r
if __name__=="__main__":
    for folder in ("r174","r175"):
        Path(folder).mkdir(exist_ok=True)
    audits=[]
    rows=[]
    for k in ["BTCUSDT","ETHUSDT"]:
        f,info=data(k)
        audits+=info
        v,w=[predict(f,lag) for lag in [0,1]]
        v.to_csv(".local/r175-"+k+".csv",lineterminator="\n")
        w.to_csv(".local/lag175-"+k+".csv",lineterminator="\n")
        for tag in ("rv","bv"):
            rows.append(score(v,w,k,tag))
    write(pd.DataFrame(audits),"r174/variation.csv")
    out=pd.DataFrame(rows)
    write(out,"r175/scores.csv")
    print(out[["id","n","C_gain","HAR_gain","C_lag","HAR_lag","C_minyear","C_omit2","pass_screen"]].to_string(index=False))
