from delivery90 import inputs,keys,plan
from participation24 import score,pd,prices,Path,write
from signals21 import rates,lock

def case(k,z,f):
    if k=="BTCETHUSDT":
        return k,z.ETHUSDT-z.BTCUSDT,f.ETHUSDT-f.BTCUSDT,None,"2026"
    return k,z[k],f[k],None,"2026"
if __name__=="__main__":
    z=inputs()
    assert z.BTCUSDT.isna().equals(z.ETHUSDT.isna())
    contracts=plan().code
    contracts.index+=pd.Timedelta(days=1)
    code=contracts[z.BTCUSDT.notna()]
    actual=code.ne(code.shift()) & code.shift().notna()
    audit=pd.DataFrame(dict(first=code.groupby(code).apply(lambda x:x.index.min()),n=code.groupby(code).size()))
    audit["intended"]=contracts.groupby(contracts).apply(lambda x:x.index.min())
    audit["gap"]=(audit["first"]-audit.intended).dt.days
    write(audit.rename_axis("expiry").reset_index(),"r90/roll.csv")
    # First *observed* day of each new contract after any gap.
    z["roll"]=actual.reindex(z.index,fill_value=False)
    f=rates()
    lock(f,"r22/input.json")
    prices["BTCETHUSDT"]=prices["BTCUSDT"]/prices["ETHUSDT"]
    for folder,assets in [("r91",keys),("r92",["BTCETHUSDT"])]:
        Path(folder).mkdir(exist_ok=True)
        score(folder,[case(k,z,f) for k in assets])
        a=pd.read_csv(folder+"/scores.csv")
        for i,k in enumerate(assets):
            g=pd.read_csv(f".local/{folder}-{k}.csv",index_col=0,parse_dates=[0])
            ordinary=g[~z.roll.loc[g.index]]
            skill=1-(ordinary.y-ordinary.X).pow(2).sum()/(ordinary.y-ordinary.B).pow(2).sum()
            a.loc[i,"without_roll"]=skill
            a.loc[i,"dropped_rolls"]=len(g)-len(ordinary)
            if k=="BTCETHUSDT" and a.loc[i,"X"]>=.25 or skill<=0:
                a.loc[i,"pass_screen"]=False
                if a.loc[i,"outcome"]=="EXPLORATORY":
                    a.loc[i,"outcome"]="REJECTED"
        write(a,folder+"/scores.csv")
        print(a[["asset","skill","without_roll","dropped_rolls","outcome"]].to_string(index=False))
