from award262 import run,inputs,np,pd,Path,write
def read(k,tag):
    return pd.read_csv(f".local/r262-{tag}-{k}.csv",index_col=0,parse_dates=[0])
def evaluate(x,m):
    a=x[[m,m+"x"]].sub(x.y,axis=0).pow(2).mean()
    return a[m+"x"]-a[m]
if __name__=="__main__":
    Path("r263").mkdir(exist_ok=True)
    a=inputs()[1]
    dates=pd.to_datetime(["2019-07-01","2021-12-09"])
    assert a.loc[dates,"n"].eq(1).all()
    remaining=a.drop(dates)
    rows=[]
    details=[]
    for k in ["BTCUSDT","ETHUSDT","SOXS"]:
        full=read(k,"original")
        b=full.drop(dates)
        c,_=run(remaining,k)
        d=read(k,"ordinary")
        assert b.index.equals(c.index) and b.index.equals(d.index)
        assert b.y.equals(c.y) and b.y.equals(d.y)
        for m in ("S","C"):
            v=[evaluate(x,m) for x in [full,b,c,d]]
            diff=np.diff(v)
            assert abs(diff.sum()-(v[-1]-v[0]))<1e-13
            rows.append(dict(asset=k,model=m,all_days=v[0],only_score_removed=v[1],
                train_removed=v[2],ordinary=v[3],score_effect=diff[0],train_effect=diff[1],
                reference_effect=diff[2],total=v[-1]-v[0]))
            for date in dates:
                x=full.loc[date]
                details.append(dict(asset=k,model=m,day=date.date(),y=x.y,base=x[m],extended=x[m+"x"],
                    delta=(x[m+"x"]-x.y)**2-(x[m]-x.y)**2,award=a.loc[date,"award"],cover=a.loc[date,"cover"]))
    out=pd.DataFrame(rows)
    write(out,"r263/steps.csv")
    write(pd.DataFrame(details),"r263/events.csv")
    print(out.to_string(index=False),pd.DataFrame(details).head(4).to_string(index=False),sep="\n")
