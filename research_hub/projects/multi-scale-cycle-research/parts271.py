from stress268 import extend,predict,scoring,pd,np,Path,write
from joint265 import ridge,dataset
def indirect(f):
    d,_,c,w=dataset(f,"q",0)
    d["btc"]=f.btc.shift(-1)
    d["eth"]=f.eth.shift(-1)
    d["z"]=f.z.shift(-1)
    out=[]
    for q,g in d[d.index>="2024"].groupby(lambda t:t.to_period("Q")):
        tr=d[d.end<q.start_time]
        a=g[["end","y"]].copy()
        for key in ["btc","eth","z","direct"]:
            b=tr.assign(y=tr[key]) if key!="direct" else tr
            for suffix,cols in [("",c),("full",c+w)]:
                a[key+suffix]=ridge(b,g,cols)
        out.append(a)
    z=pd.concat(out)
    for k,key in [("q","direct"),("z","z")]:
        v=predict(f,k,0,"2024","2027")
        scoring(k,v,0)
        assert v.index.equals(z.index)
        for suffix in ["","full"]:assert abs(z[key+suffix]-v["C"+suffix]).max()<1e-12
    for m in ("","full"):
        a,b=np.exp(z["btc"+m]),np.exp(z["eth"+m])
        for j in ("","full"):
            r=np.tanh(z["z"+j])
            z["plug"+str(int(bool(m)))+str(int(bool(j)))]=.5*np.log((a-b)**2+2*a*b*(1-r))
    return z
def scores(z):
    rows=[]
    for period,g in [("original",z[z.end<="2026-10-21"]),("recent",z[z.end>"2026-10-21"])]:
        for year,a in [("all",g),*g.groupby(g.index.year)]:
            l=a[["direct","directfull","plug00","plug10","plug01","plug11"]].sub(a.y,axis=0).pow(2).mean()
            margins=((l.plug00-l.plug10)+(l.plug01-l.plug11))/2
            corr=((l.plug00-l.plug01)+(l.plug10-l.plug11))/2
            assert abs(margins+corr-l.plug00+l.plug11)<1e-14
            rows.append(dict(period=period,year=year,n=len(a),**l,legs=margins,corr=corr,
                gain=1-l.plug11/l.plug00,direct_gain=1-l.directfull/l.direct))
    return pd.DataFrame(rows)
if __name__=="__main__":
    Path("r271").mkdir(exist_ok=True)
    z=indirect(extend()[0])
    z.to_csv(".local/r271.csv",index_label="day")
    a=scores(z)
    write(a,"r271/attribution.csv")
    print(a.to_string(index=False))
