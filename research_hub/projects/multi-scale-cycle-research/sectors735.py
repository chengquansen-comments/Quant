"""US-Z1-VINTAGES 1.0 conditional prediction, limited by publication history."""
from vintages732 import split,qend,quarters,build,pd,out,np,Path
from money557 import quarterly,assets
from turn422 import metrics,valid,rolling
def scoreboard(f,s,c,k,tag,h):
    x=f.assign(mature=f.index+h)
    x=x[(x.mature<=qend)&x.hold.notna()]
    z=rolling(x,s,c,[k+"a",k+"b"],40,False)
    assert len(z) and (z["last"]<z.origin).all() and z.origin.is_unique
    z["hold"]=x.hold.loc[z.origin].to_numpy()
    info={};ok=True
    for power in [2,1]:
        r=metrics(z,power)
        r["other"]=z.y.sub(z.hold).abs().pow(power).mean()
        ok &= valid(r) and max(r["Sx"],r["Cx"])<r["other"]
        if power==2:ok &= min(r["S_gain"],r["C_gain"])>=.01
        mask08=(z.mature.dt.year<2008)|(z.origin.dt.year>2009)
        mask20=(z.mature.dt.year<2020)|(z.origin.dt.year>2021)
        for b in ["S","C"]:
            ref=z.y.sub(z[b]).abs().pow(power)
            delta=ref-z.y.sub(z[b+"x"]).abs().pow(power)
            for name,m in [("ex08",mask08),("exboth",mask08&mask20)]+(
                  [("phase"+str(j),z.origin.array.asi8%4==j) for j in range(4)] if h==5 else []):
                r[b+name]=delta[m].sum()/ref[m].sum()
                ok &= r[b+name]>0
        if power==2:info.update(r)
        else:info.update({"mae_"+b:v for b,v in r.items() if b not in ["first","final","years"]})
    enough=(len(z)>=80 and info["years"]>=20)
    key=k+"-"+tag
    return dict(id=key,asset=tag,n=len(z),pass_screen=bool(ok and enough),skill=info["C_gain"],
           outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED",**info),z.assign(id=key)
def save(i,items):
    scores=pd.DataFrame([r for r,z in items])
    out(scores,f"r{i}/scores.csv")
    out(pd.concat([z for r,z in items],ignore_index=True),f"r{i}/predictions.csv")
    print(scores[["id","n","first","final","S_gain","C_gain","outcome"]].round(4).to_string(index=False))
def run():
    raw=pd.read_csv("r729/growth.csv")
    raw.q=pd.PeriodIndex(raw.q,freq="Q")
    m=split(raw)
    f=quarterly().reindex(quarters).join(build()[["m","c","slope"]])
    fin=["m","c","slope"]
    for k in ["HH","Corp"]:
        f[k+"a"]=m["rate"][k]
        f[k+"b"]=m["move"][k]
    a=[];b=[]
    for k in ["HH","Corp"]:
        for t,other in [("g","p"),("p","g")]:
            s=[t+"year",t+"forecast"]
            c=s+[other+"year"]+fin
            a.append(scoreboard(f.assign(y=f[t+"target"],hold=f[t+"forecast"]),s,c,k,t,5))
        r=assets()
        for name in ["market","Chips","Banks","Oil","Gold"]:
            v=r[name].rolling(3).sum()
            z=100*v[v.index.month%3==0].copy()
            z.index=z.index.asfreq("Q")
            x=f.assign(past=z.shift(),annual=z.rolling(4).sum().shift(),y=z.shift(-1),hold=0.)
            s=["past","annual"]
            c=s+["gyear","pyear"]+fin
            b.append(scoreboard(x,s,c,k,name,2))
    save(733,a)
    save(734,b)
if __name__=="__main__":run()
