"""US-SPF-DIRECT and US-SPF-PATH v1.1. Run after expect429 with archived inputs."""
from expect429 import survey,mechanical,implied,load,rolling,direction,reversal,Path,np,pd,json
from update import put
import subprocess
LOCK="4f37dc40d5b824eed2cad34010de7f8158a68015"
def check():
    # Only change against discovery code is the incomplete confirmation-quarter cutoff.
    frozen=subprocess.check_output(["git","show",LOCK+":./expect429.py"]).decode().replace("\r\n","\n")
    assert Path("expect429.py").read_text(encoding="utf8")==frozen.replace(
        '            z=rolling(a,s,c,extra,40,i!=427)',
        '            a=a[a.mature<=pd.Period("2026Q3")]\n            z=rolling(a,s,c,extra,40,i!=427)')
    for f in ["design418.md","design426.md","freeze430.md","turn422.py","cycle416.py","r426/inputs.json","r414/inputs.json"]:
        a=subprocess.check_output(["git","show",LOCK+":./"+f])
        assert a.replace(b"\r\n",b"\n")==Path(f).read_bytes().replace(b"\r\n",b"\n")
def probabilities(diff,L):
    n=len(diff)
    rng=np.random.default_rng(20261214)
    count=0
    m=(n+L-1)//L
    for j in range(0,19999,512):
        ix=rng.integers(0,n,size=(min(512,19999-j),m))
        ix=(ix[:,:,None]+np.arange(L))%n
        boot=diff[ix.reshape(len(ix),-1)[:,:n]].mean(axis=1)
        count+=int((boot>=2*diff.mean()).sum())
    return (1+count)/20000
def test(z,b,k,primary):
    cur=(z[k]-z.y).abs()
    ref=(z[b]-z.y).abs()
    a=ref**2
    delta=a-cur**2
    def gain(mask):
        return float(delta[mask].sum()/a[mask].sum()) if a[mask].sum()>0 else -1.
    def ex(start,end):
        return gain((z.origin.dt.year>end)|(z.mature.dt.year<start))
    value=gain(z.y.notna())
    t=dict(skill=value,ref=float(a.mean()),loss=float(cur.pow(2).mean()),abs_gain=float(1-cur.sum()/ref.sum()))
    t["pass"]=value>0
    if primary:
        m=delta.rolling(4).sum().to_numpy()
        _,i,j=max((m[i]+m[j],i,j) for i in range(3,len(z)-4) for j in range(i+4,len(z)))
        mask=np.ones(len(z),dtype=bool)
        mask[i-3:i+1]=False;mask[j-3:j+1]=False
        yrs=delta.groupby(z.origin.dt.year).sum()
        t.update(positive_years=int(yrs.gt(0).sum()),years=len(yrs),ex2020=ex(2020,2021),
             worst_year=min(ex(y,y) for y in range(z.origin.min().year,z.mature.max().year+1)),
             drop=gain(~z.index.isin(delta.nlargest(2).index)),blocks=gain(mask),
             blocks_end=[str(z.origin.iloc[i]),str(z.origin.iloc[j])])
        for L in [4,12]:
            p=probabilities(delta.to_numpy(),L)
            t["p"+str(L)]=p
            t["adj"+str(L)]=min(1,p*40)
        t["pass"]=bool(value>=.01 and (k!="spf" or t["abs_gain"]>0) and
            2*t["positive_years"]>len(yrs) and min(t[s] for s in ["ex2020","worst_year","drop","blocks"])>0 and
            max(t["adj4"],t["adj12"])<=.05)
    return t
def flatpath(levels,q,h):
    old=levels.loc[q-5:q-1,q]
    v=100*((old.iloc[-1]/old.iloc[-2])**4-1)
    delta=implied(old,[v]*3)
    d=np.sign(np.where(np.abs(delta)<1e-10,0,delta))
    return int((d[:h]==d[0]).all() and d[h]!=d[0] and d[h]==d[h+1])
def main():
    check()
    f=survey()
    mech=mechanical(f)
    raw=load()
    for n in [430,431]:
        target="spf" if n==430 else "mechanical"
        primary=["S","C","Sx","Cx"] if n==430 else ["S","C","flat"]
        aux=["U","hold"] if n==430 else ["U","zero"]
        allrows=[];summ={}
        for j,k in enumerate("gp"):
            for h in ([1] if n==430 else [1,2]):
                a=f.copy()
                a["mature"]=a.index+h+1
                add=[k+s for s in ["now","next","revision"]]
                if n==430:
                    a["y"]=a[k+"first"].shift(-1)
                    other="pg"[j]
                    s=[k+"known",k]
                    c=s+[other,k+"_recent",other+"_recent"]
                    a=a[a.mature<=pd.Period("2026Q3")]
                    z=rolling(a,s,c,add,40,False)
                    z["spf"]=a[k+"next"].loc[z.origin].values
                    z["hold"]=a[k+"known"].loc[z.origin].values
                else:
                    a["y"]=reversal(a[k],h)
                    a["zero"]=a[k].eq(0).astype(float)
                    a["direction"]=direction(a[k])
                    a["lag"]=a[k].shift()
                    s=[k,"direction","zero"]
                    c=s+["lag",k+"_recent",k+"_prior"]
                    a=a[a.mature<=pd.Period("2026Q3")]
                    z=rolling(a,s,c,add,40,True)
                    z["mechanical"]=mech[mech.axis==k].set_index("origin").loc[z.origin,"h"+str(h)].values
                    z["flat"]=[flatpath(raw[j],q,h) for q in z.origin]
                allrows.append(z.assign(axis=k,h=h))
                z["zero"]=0.
                assert (z["last"]<z.origin).all()
                tests={b:test(z,b,target,b in primary) for b in primary+aux}
                ok=len(z)>=100 and z.origin.dt.year.nunique()>=20 and (n==430 or min(z.y.sum(),len(z)-z.y.sum())>=30)
                status="BLOCKED" if not ok else "HISTORICAL_LIMITED" if all(t["pass"] for t in tests.values()) else "REJECTED"
                summ[f"{k}-{h}"]=dict(n=len(z),status=status,tests=tests)
                print(n,k,h,status,[(b,round(t["skill"],4),t.get("adj12"),t.get("pass")) for b,t in tests.items()],flush=True)
        path=Path("r"+str(n));path.mkdir(exist_ok=True)
        pd.concat(allrows,ignore_index=True).to_csv(f".local/r{n}.csv",index=False,lineterminator="\n")
        put(path/"results.json",summ)
if __name__=="__main__":main()
