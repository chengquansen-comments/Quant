from options61 import load,Path,write,pd
from stress31 import sample,C,HAR,ridge,np
from screen import prices
from validate30 import paired

def walk(k,first="2021",stop="2026"):
    f=sample(k)
    source,_=load(k[:3])
    f["iv"]=np.log(source).shift(freq='D')
    f["rv"]=np.log(np.log(prices[k]).diff().rolling(30).std()).shift()
    f=f.dropna()
    days=[f"d_{i}" for i in range(7)]
    parts=[]
    for q,g in f[(f.index>=first)&(f.end<stop)].groupby(lambda t:t.to_period("Q")):
        tr=f[f.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["y","weekend"]].copy()
        z["n_train"]=len(tr)
        z["latest"]=tr.end.max()
        for name,c in [("C",C),("HAR",HAR)]:
            for suffix,x in [("",[]),("iv",["iv"]),("rv",["rv"])]:
                z[name+suffix]=ridge(tr,g,c+days+x)
        parts.append(z)
    return pd.concat(parts)
def score(k,z):
    a=z.drop(columns=["y","weekend","n_train","latest"]).sub(z.y,axis=0).pow(2)
    years=a.groupby(a.index.year).sum()
    groups=a.groupby(z.weekend).sum()
    r=dict(id=k,asset=k,n=len(z),first=z.index[0].date(),last=z.index[-1].date(),**a.mean().to_dict())
    good=len(years)>=3
    for b in ["C","HAR"]:
        x=b+"iv"
        annual=1-years[x]/years[b]
        omit=(1-(a[x].sum()-years[x])/(a[b].sum()-years[b])).min()
        gain=1-r[x]/r[b]
        day=1-groups[x]/groups[b]
        q=paired(a[b],a[x])
        good=good and gain>=.01 and r[x]<r[b+"rv"] and (annual>0).mean()>.5 and min(omit,q["omit2"])>0 and day.min()>=-.01
        r.update({b+"_skill":gain,b+"_worst_year_out":omit,b+"_omit2":q["omit2"],b+"_weekday":day[0.],b+"_weekend":day[1.]})
        r.update({b+str(i):v for i,v in annual.items()})
    r.update(skill=r["C_skill"],pass_screen=bool(good))
    return r
if __name__=="__main__":
    Path("r62").mkdir(exist_ok=True)
    rows=[]
    for k in ("BTCUSDT","ETHUSDT"):
        z=walk(k)
        z.to_csv(".local/r62-"+k+".csv",lineterminator="\n")
        rows.append(score(k,z))
    a=pd.DataFrame(rows)
    print(a.to_string(index=False))
    write(a,"r62/scores.csv")

