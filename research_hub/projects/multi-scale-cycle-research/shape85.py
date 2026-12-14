from direct import direct,pd,np,prices,panel
from opening29 import bars,Path,write
from screen import walk
from validate30 import paired

def prepare(k):
    if k=="SOXS":
        d=bars()
        y,_=direct()
        fee=(d.close.shift()*d.index.to_series().diff().dt.days*.05/365).fillna(0).cumsum()
        peak=(d.high*1.00036+fee).rolling(5).max().shift(-5)-fee
        x=np.log(peak/d.close)
        f,h=panel("inverse",x)
        f["y"]=y
        cut=np.log(1.15)
    else:
        c=prices[k]
        f,h=panel(k,c)
        x=np.log(c/c.rolling(h).min().shift(-h))
        cut=-np.log(1-(.07 if h==7 else .05))
    f["x"]=x/f.ew
    live=f.dropna()
    assert (x.reindex(live.index)>=cut).eq(live.y).all()
    return f,cut,h
def estimate(k,first="2016",stop="2024"):
    f,cut,h=prepare(k)
    z=walk(f,first,stop).drop(columns="X")
    for q,g in z.groupby(z.index.to_period("Q")):
        tr=f[f.end<q.start_time].dropna()
        assert g.n_train.eq(len(tr)).all()
        v=np.sort(tr.x.values)
        z.loc[g.index,"shape"]=1-v.searchsorted(cut/f.loc[g.index,"ew"].values,side="left")/len(v)
    assert z["shape"].between(0,1).all()
    return z,h
def score(k,z,h):
    a=z[["U","B","EWMA","Down","shape"]].sub(z.y,axis=0).pow(2)
    annual=a.groupby(a.index.year).sum()
    years=1-annual["shape"]/annual.B
    omit=(1-(a["shape"].sum()-annual["shape"])/(a.B.sum()-annual.B)).min()
    gain=1-a["shape"].sum()/a.B.sum()
    p=paired(a.B,a["shape"])
    phases=[]
    pos=prices["SOXS" if k=="SOXS" else k].index.get_indexer(a.index)
    for j in range(h):
        u=a[(pos-pos[0])%h==j]
        phases.append(1-u["shape"].sum()/u.B.sum())
    sep=[]
    earliest=pd.Timestamp.min
    for t,row in z.iterrows():
        if t>=earliest:
            sep.append(row.y)
            earliest=row.end
    enough=len(sep)>=100 and sum(sep)>=30 and len(annual)>=3
    good=bool(gain>=.01 and a["shape"].sum()<a.drop(columns="shape").sum().min() and (years>0).mean()>.5 and min(omit,p["omit2"])>0)
    return dict(id=k,asset=k,n=len(z),events=int(z.y.sum()),separated=len(sep),separated_events=int(sum(sep)),**a.mean().to_dict(),
        skill=gain,min_leave_year_out=omit,omit2=p["omit2"],phase_min=min(phases),phase_max=max(phases),pass_screen=bool(enough and good),
        outcome="BLOCKED" if not enough else ("EXPLORATORY" if good else "REJECTED"),
        **{str(i):v for i,v in years.items()},**{f"phase{i}":v for i,v in enumerate(phases)})
if __name__=="__main__":
    Path("r85").mkdir(exist_ok=True)
    rows=[]
    for k in ["SOXS","SOXX","SMH","BTCUSDT","ETHUSDT"]:
        z,h=estimate(k,stop="2023" if k=="SOXS" else "2024")
        z.to_csv(".local/r85-"+k+".csv",lineterminator="\n")
        rows.append(score(k,z,h))
    a=pd.DataFrame(rows)
    write(a,"r85/scores.csv")
    print(a.iloc[:,:17].to_string(index=False))
