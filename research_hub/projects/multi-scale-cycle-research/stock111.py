from participation24 import prices,score,pd,np,json,Path,write,lock
import urllib.request

def amount(tokens):
    t=pd.to_datetime([r["date"] for r in tokens],unit="s")
    assert t.is_monotonic_increasing and t.is_unique and t.equals(t.normalize())
    return pd.Series([r.get("circulating",{}).get("peggedUSD") for r in tokens],index=t,dtype="float64")
def inputs():
    group={}
    starts=[]
    for k,asset in [("1","USDT"),("2","USDC")]:
        p=Path(".local/stable"+k+".json")
        if not p.exists():
            p.write_bytes(urllib.request.urlopen("https://stablecoins.llama.fi/stablecoin/"+k,timeout=60).read())
        a=json.loads(p.read_bytes())
        assert a["symbol"]==asset and a["pegType"]=="peggedUSD"
        group[asset]=amount(a["tokens"])
        for net in ["Ethereum","Tron","BSC","Solana","Omni"]:
            if net not in a["chainBalances"]:
                continue
            b=amount(a["chainBalances"][net]["tokens"]).loc[:"2026-12-14"]
            starts.append(dict(asset=asset,net=net,first=b.index.min().date(),last=b.index.max().date(),
                records=b.count(),gap=(b.index.max()-b.index.min()).days+1-b.count()))
            if net=="Ethereum":
                group[asset+"_eth"]=b
    z=pd.DataFrame(group).reindex(pd.date_range("2022-05-12","2026-10-20"))
    lock(z,"r110/input.json")
    total=z.USDT+z.USDC
    onchain=z.USDT_eth+z.USDC_eth
    frac=onchain/total
    days=pd.concat([total,onchain],axis=1).gt(0).all(axis=1)
    valid=days.rolling(29).sum().eq(29)
    data=pd.DataFrame(dict(x=np.log(total).diff(28),control=np.log(onchain).diff(28))).where(valid)
    data.index+=pd.Timedelta(days=7)
    audit=pd.DataFrame(dict(share=frac,change=np.log(total).diff()))
    summary=audit.groupby(audit.index.year).agg(n=("share","count"),min_share=("share","min"),max_share=("share","max"),
        min_change=("change","min"),max_change=("change","max"))
    write(summary.rename_axis("year").reset_index(),"r110/coverage.csv")
    write(pd.DataFrame(starts),"r110/networks.csv")
    print(len(z),valid.sum(),summary)
    return data,audit.change
if __name__=="__main__":
    for k in ["r110","r111"]:
        Path(k).mkdir(exist_ok=True)
    f,change=inputs()
    prices["BTCETHUSDT"]=prices["BTCUSDT"]/prices["ETHUSDT"]
    score("r111",[(k,f.x,f.control,None,"2026") for k in ["BTCUSDT","ETHUSDT","BTCETHUSDT"]])
    path="r111/scores.csv"
    a=pd.read_csv(path)
    for i,k in enumerate(a.asset):
        g=pd.read_csv(".local/r111-"+k+".csv",index_col=0,parse_dates=[0])
        used=change.loc[g.index.min()-pd.Timedelta(days=34):g.index.max()-pd.Timedelta(days=7)]
        day=used.abs().idxmax()
        keep=g[~g.index.isin(pd.date_range(day+pd.Timedelta(days=7),periods=28))]
        skill=1-(keep.y-keep.X).pow(2).sum()/(keep.y-keep.B).pow(2).sum()
        a.loc[i,"largest_source_day"]=str(day.date())
        a.loc[i,"omitted"]=len(g)-len(keep)
        a.loc[i,"skill_remaining"]=skill
        if skill<=0 or (k=="BTCETHUSDT" and a.loc[i,"X"]>=.25):
            a.loc[i,"pass_screen"]=False
            if a.loc[i,"outcome"]=="EXPLORATORY":
                a.loc[i,"outcome"]="REJECTED"
    write(a,path)
    print(a[["asset","largest_source_day","omitted","skill_remaining","outcome"]])
