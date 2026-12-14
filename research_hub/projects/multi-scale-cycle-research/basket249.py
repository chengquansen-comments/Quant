from basket248 import process,sample,Path,switch,write,pd
from fund247 import predict,metrics
if __name__=="__main__":
    Path("r249").mkdir(exist_ok=True)
    scenarios=process()
    records=[]
    for asset in ["RATIOUSDT","Z2ALTUSDT"]:
        common=None
        for mode,q in scenarios.items():
            f=sample(asset,q)
            z,cols=predict(f[f.end<switch])
            assert (z.end<switch).all() and z["last"].lt(z.index).all()
            if common is None: common=z.index
            assert common.isin(z.index).all()
            z.to_csv(f".local/r249-{asset}-{mode}.csv",index_label="day")
            r=metrics(asset,z.loc[common],cols)
            if asset=="RATIOUSDT" and r["Cx"]>=.25:
                r["pass_screen"]=False
                if r["outcome"]=="EXPLORATORY":r["outcome"]="REJECTED"
            r["mode"]=mode
            records.append(r)
    b=pd.DataFrame(records)
    write(b[b["mode"]=="strict"],"r249/scores.csv")
    write(b[b["mode"]=="observed"],"r249/sensitivity.csv")
    print(b[["asset","mode","n","separated","sep_events","S_gain","C_gain","C_omit","C_drop","S0","Cx","outcome"]].to_string(index=False))
