import pandas as pd,numpy as np
from signals21 import Path,write
if __name__=="__main__":
    Path("r331").mkdir(exist_ok=True)
    t=pd.read_csv(".local/r324.csv",index_col=0,parse_dates=[0])
    a,b=[pd.read_csv(f".local/r326-{k}USDT.csv",index_col=0,parse_dates=[0]) for k in ["BTC","ETH"]]
    assert a.index.equals(b.index) and a.scheduled.equals(b.scheduled)
    d=t.loc[a.index,["actual","scheduled"]]
    assert d.scheduled.equals(a.scheduled)
    for k,f in [("btc",a),("eth",b)]:
        d[k]=f.y
        d[k+"_loss"]=(f.C-f.y)**2
        d[k+"_gain"]=d[k+"_loss"]-(f.Cx-f.y)**2
    d["gain"]=.5*(d.btc_gain+d.eth_gain)
    d["loss"]=.5*(d.btc_loss+d.eth_loss)
    d["event"]=d.scheduled.eq(1)
    tab=d.groupby(["event","btc","eth"]).size().reset_index(name="days")
    write(tab,"r331/overlap.csv")
    rows=[]
    for label,x in [("all",d),("ordinary",d[~d.event]),("event",d[d.event]),("on_time",d[d.event&d.actual]),("missed",d[d.event&~d.actual])]:
        left=x.drop(x.gain.nlargest(2).index)
        rows.append(dict(group=label,n=len(x),same_label=x.btc.eq(x.eth).sum(),both_positive=(x.btc.eq(1)&x.eth.eq(1)).sum(),
            both_gain=(x.btc_gain.gt(0)&x.eth_gain.gt(0)).sum(),gain=x.gain.sum(),skill=x.gain.sum()/x.loss.sum(),
            omit2=left.gain.sum()/left.loss.sum() if len(left) else None))
    b=pd.DataFrame(rows)
    write(b,"r331/parts.csv")
    print(b.to_string(index=False))
