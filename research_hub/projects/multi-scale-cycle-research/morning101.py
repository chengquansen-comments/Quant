from premarket99 import observations,pd,np,Path,write
from signals21 import connect,prices,lock,fit
from sip67 import source
from direct import direct,panel
from validate30 import ridge,paired

def inputs():
    p=observations()
    y,_=direct()
    d=connect("bars")
    a=d.sql("""select session,high,low,close from bars where symbol='SOXS' and source='alpaca'
        and market='us_equity' and interval='1d' and quality='PASS' and adjustment='split'
        order by session,available_at""").df().drop_duplicates("session")
    a["day"]=pd.to_datetime(a.pop("session"))
    a=a.set_index("day")
    assert a.close.equals(prices["SOXS"]) and a.low.gt(0).all()
    lock(a,"r100/input.json")
    b,_=source()
    hi=b[b.slot.isin([0,1])].pivot(index="day",columns="slot",values="h").max(axis=1,skipna=False)
    v,_=panel("inverse",a.close)
    f=v[["t","dd","v","down","ew"]].shift().reindex(p.index)
    f["range_day"]=np.log(a.high/a.low).shift()
    f["g"]=np.log(p.c/a.close.shift())
    f["abs_g"]=f.g.abs()
    f["x"]=np.log(p.h/p.l)
    f["activity"]=np.log1p(p.n)
    f["risk"]=y.shift()
    f["remaining"]=np.log(hi/p.c)
    f["end_risk"]=a.index.to_series().shift(-4)
    f["end_remaining"]=p.index
    valid=p.n.gt(0)&p.c.between(p.l,p.h)&p.l.gt(0)
    return f[valid]
B=["t","dd","v","down","ew"]
S=["g","abs_g","v"]
C=S+["t","dd","down","ew","range_day"]
def walk(f,k,start="2017",stop="2023"):
    cont=k=="remaining"
    designs={"U":[],"gap":["g"],"BG":B+["g"],"DG":["down","g"],"B":B,
        "S":S,"C":C,"Splus":S+["x"],"Cplus":C+["x"],"Sn":S+["activity"],"Cn":C+["activity"]}
    a=f.assign(y=f[k],end=f["end_"+k]).dropna(subset=C+["x","activity","end","y"])
    a=a[a.end<stop]
    rows=[]
    for q,g in a[a.index>=start].groupby(lambda t:t.to_period("Q")):
        tr=a[a.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["y","end","g"]].copy()
        z["n_train"]=len(tr)
        z["last_label"]=tr.end.max()
        for name,cols in designs.items():
            if not cols:
                z[name]=tr.y.mean()
            elif cont:
                z[name]=ridge(tr,g,cols)
            else:
                z[name]=fit(tr[cols].values,tr.y.values,g[cols].values)
        if cont:
            z["zero"]=0.
        rows.append(z)
    return pd.concat(rows)
def evaluate(z,k):
    a=z.drop(columns=["y","end","g","n_train","last_label"]).sub(z.y,axis=0).pow(2)
    y=a.groupby(a.index.year).sum()
    cont=k=="remaining"
    row=dict(id=k,asset="SOXS",n=len(z),first=z.index[0].date(),last=z.index[-1].date(),**a.mean().to_dict())
    ok=row["Cplus"]<a.drop(columns=["Cplus","Splus"]).mean().min()
    enough=len(y)>=3 and len(z)>=500
    if not cont:
        t=pd.Timestamp.min
        ix=[]
        for date,r in z.iterrows():
            if date>t:
                ix.append(r.y)
                t=r.end
        row.update(events=int(z.y.sum()),separated=len(ix),separated_events=int(sum(ix)))
        enough=enough and len(ix)>=100 and sum(ix)>=30
    for b in ["C","S"]:
        x=b+"plus"
        annual=1-y[x]/y[b]
        omit=(1-(a[x].sum()-y[x])/(a[b].sum()-y[b])).min()
        p=paired(a[b],a[x])
        gain=1-row[x]/row[b]
        ok=ok and gain>=.01 and row[x]<row[b+"n"] and (annual>0).mean()>.5 and min(omit,p["omit2"])>0
        row.update({b+"_gain":gain,b+"_omit2":p["omit2"],b+"_min_year":omit,**{b+str(i):v for i,v in annual.items()}})
        if cont:
            trimmed=a.drop(z.y.abs().nlargest(3).index)
            row[b+"_trim"]=1-trimmed[x].sum()/trimmed[b].sum()
            ok=ok and row[b+"_trim"]>0
    row.update(skill=row["C_gain"],pass_screen=bool(enough and ok),
        outcome="BLOCKED" if not enough else ("EXPLORATORY" if ok else "REJECTED"))
    return row
if __name__=="__main__":
    for folder in ["r100","r101"]:
        Path(folder).mkdir(exist_ok=True)
    f=inputs()
    rows=[]
    for k in ["risk","remaining"]:
        z=walk(f,k)
        z.to_csv(".local/r101-"+k+".csv",lineterminator="\n")
        r=evaluate(z,k)
        if k=="risk":
            print("known update",1-r["BG"]/r["B"],r["separated"],r["separated_events"])
            write(pd.DataFrame([{i:r[i] for i in ("n","events","B","BG","DG","gap")}]),"r100/risk.csv")
        else:
            total=z.y+z.g
            extra=dict(n=len(z),total_zero=total.pow(2).mean(),update=z.y.pow(2).mean(),update_mean=r["U"],
                observed_cov=z.g.cov(total)/total.var(),remaining_cov=z.y.cov(total)/total.var())
            print(extra)
            write(pd.DataFrame([extra]),"r100/remaining.csv")
        rows.append(r)
    b=pd.DataFrame(rows)
    write(b,"r101/scores.csv")
    print(b[["id","n","C_gain","S_gain","C_omit2","C_min_year","C","Cplus","Cn","outcome"]].to_string(index=False))
