from nav258 import premium,write,pd,Path,np
from shares257 import factors,forecast,score
if __name__=="__main__":
    Path("r259").mkdir(exist_ok=True)
    f,_=factors()
    ref=pd.read_csv(".local/r257.csv",index_col=0,parse_dates=[0])
    for lag in [2,3]:
        v=premium().x.shift(lag)
        z,cols=forecast(f.assign(fund=v,pair=v.abs()))
        assert z.index.equals(ref.index)
        for col in ["y","U","T","S0","C0","S","C"]:
            assert np.max(abs(z[col]-ref[col]))<1e-13
        z.to_csv(f".local/r259-{lag}.csv",index_label="day")
        out=[]
        for k,label in [("fund","signed"),("pair","absolute")]:
            m=score(z,cols,k)
            m["id"]=label
            m["lag"]=lag
            out.append(m)
        a=pd.DataFrame(out).rename(columns={k:k.replace("fund","signed").replace("pair","absolute") for k in cols})
        write(a,"r259/"+("scores" if lag==2 else "delay")+".csv")
        print(a[["id","lag","n","S_gain","C_gain","C_omit","C_shock","C_drop","C_sep","outcome"]].to_string(index=False))
