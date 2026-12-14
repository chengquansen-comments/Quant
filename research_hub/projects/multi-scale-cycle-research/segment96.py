from venue95 import panel,pd,np,prices,write,Path
from participation24 import score
z=panel()
prices["BTCETHUSDT"]=prices["BTCUSDT"]/prices["ETHUSDT"]
cases=[("BTCUSDT",z.btc.abs(),z.cash.abs(),None,"2026"),("ETHUSDT",z.eth.abs(),z.cash.abs(),None,"2026"),
       ("BTCETHUSDT",z.relative,z.price,None,"2026")]
Path('r96').mkdir(exist_ok=True)
score('r96',cases)
s=pd.read_csv("r96/scores.csv")
for i,(k,x,*_) in enumerate(cases):
    a=pd.read_csv(f".local/r96-{k}.csv",index_col=0,parse_dates=[0])
    month=a.index.to_period("M")
    worst=x.loc[a.index].abs().groupby(month).mean().nlargest(2).index
    g=a[~month.isin(worst)]
    gain=1-(g.X-g.y).pow(2).sum()/(g.B-g.y).pow(2).sum()
    s.loc[i,"omit_extreme"]=gain
    s.loc[i,"months"]="|".join(map(str,worst))
    if gain<=0 or (k=="BTCETHUSDT" and s.loc[i,"X"]>=.25):
        s.loc[i,"pass_screen"]=False
        if s.loc[i,"outcome"]=="EXPLORATORY":
            s.loc[i,"outcome"]="REJECTED"
write(s,"r96/scores.csv")
print(s[["asset","skill","omit_extreme","months","outcome"]].to_string(index=False))
