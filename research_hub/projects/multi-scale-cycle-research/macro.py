from screen import *

def macro(k,n,ix,ttl,max_age,log=True):
    g=first_release(k)
    g["x"]=(np.log(g.value) if log else g.value).diff(n)
    g["origin"]=g.index
    g["known"]=g.known.cummax()
    latest=g.drop_duplicates("known",keep="last").set_index("known")
    take=latest.reindex(ix,method="ffill",tolerance=ttl*day)
    return take.x.where(ix.to_series()-take.origin<=max_age*day)

def two():
    btc,us=prices["BTCUSDT"].index,prices["SOXX"].index
    return {"nfci_btc":("BTCUSDT",macro("NFCI",4,btc,14,28,False)),
            "nfci_soxx":("SOXX",macro("NFCI",4,us,14,28,False)),
            "ip":("SOXX",macro("HH2027__IPG3344S",3,us,50,100)),
            "usd":("BTCUSDT",macro("HH2027__DTWEXBGS",21,btc,12,21)),
            "corr":("SOXX",np.log(prices["QQQ"]).diff().rolling(63).corr(np.log(prices["TLT"]).diff()))}

def revision():
    g=series("NFCI")
    changes=[g.drop_duplicates("dt",keep=t).set_index("dt").value.diff(4).round(6).dropna() for t in ("first","last")]
    a,b=changes
    assert a.index.equals(b.index)
    data=dict(weeks=len(a),different=int((a!=b).sum()),sign_change_including_zero=int((np.sign(a)!=np.sign(b)).sum()),
              opposite=int((a*b<0).sum()),median_abs_diff=float((a-b).abs().median()))
    h,i=[first_release("HH2027__"+k) for k in ("BAMLH0A0HYM2","BAMLC0A0CM")]
    joint=h[["value","known"]].join(i[["value","known"]],how="inner",rsuffix="_ig")
    joint["known"]=joint[["known","known_ig"]].max(axis=1).cummax()
    joint["x"]=(joint.value-joint.value_ig).diff(21)
    ix=prices["SOXX"].index
    x=align(joint.drop_duplicates("known",keep="last").set_index("known").x,ix)
    dates=x.dropna().index
    data.update(credit_start=str(dates.min().date()),credit_end=str(dates.max().date()),
                credit_dates=len(dates),max_disjoint_5d=(ix.get_loc(dates.max())-ix.get_loc(dates.min()))//5)
    print(data)
    Path("r02/coverage.json").write_text(json.dumps(data,indent=2),encoding="utf8")

if __name__=="__main__":
    run(two(),"r02")
    revision()
