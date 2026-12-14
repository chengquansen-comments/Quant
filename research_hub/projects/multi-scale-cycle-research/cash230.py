from actions229 import archive,write,np,pd,Path,json
from opening29 import touch
from screen import prices
ISSUER={"2024-03-19":.04133,"2024-06-25":.27477,"2024-09-24":.23429,"2024-12-23":.30199,
        "2025-03-25":.18461,"2025-09-23":.05628,"2025-12-23":.04087,
        "2026-03-24":.28685,"2026-06-23":.03750,"2026-09-22":.43641}
def inputs():
    a,c,log,b,h,u=archive()
    assert h==json.loads(Path("r229/inputs.json").read_bytes())
    pay=log.loc[log.kind=="cash_dividends"].copy()
    pay["issuer_match"]=pay.ex_date.isin(ISSUER)
    assert pay.loc[pay.issuer_match].set_index("ex_date").value.to_dict()==ISSUER
    pay["source"]=pay.ex_date.map(lambda d:"https://www.direxion.com/product/daily-semiconductor-bull-bear-3x-etfs"
        if d>="2026" else f"https://www.direxion.com/press-release/{d[:4]}-etf-distributions" if d in ISSUER else "")
    write(pay.drop(columns=["kind","value"]),"r229/exdates.csv")
    return a,u,{"base":c*0,"issuer":c.where(c.index.isin(pd.to_datetime(list(ISSUER))),0),"archive":c}
def path(a,c,rate):
    sw=lambda x:np.lib.stride_tricks.sliding_window_view(np.asarray(x),5)
    cost=sw((a.close.shift()*a.index.to_series().diff().dt.days*rate/365+c).iloc[1:]).cumsum(axis=1)
    risk=lambda x:(sw(x.iloc[1:])*1.00036+cost)/a.close.to_numpy()[:-5,None]-1
    high=risk(a.high)
    hit=high>=.15
    v=prices["SOXX"].loc[a.index]
    f=pd.DataFrame(dict(first=np.where(hit.any(axis=1),hit.argmax(axis=1)+1,0),
        close=(risk(a.close)>=.15).any(axis=1),severity=high.max(axis=1).clip(min=0),
        proxy=sw(v.iloc[1:]).min(axis=1)<=.95*v.to_numpy()[:-5]),index=a.index[:-5])
    assert sw(c.gt(0).iloc[1:]).sum(axis=1).max()<=1
    f["ex"]=c.index.to_series().where(c.gt(0)).shift(-1).bfill(limit=4).reindex(f.index)
    return f
if __name__=="__main__":
    Path("r230").mkdir(exist_ok=True)
    a,u,sc=inputs()
    rows=[]
    changes=[]
    for rate in [0,.05,.1]:
        base=path(a,sc["base"],rate)
        assert base["first"].equals(touch(a,rate)["first"])
        for name,c in sc.items():
            t=path(a,c,rate)
            alt=path(u,c,rate)
            damage=(t.severity-base.severity)*10000
            assert damage.min()>=-1e-6 and not ((base["first"]>0)&(t["first"]==0)).any()
            for day in t.index[t["first"]!=base["first"]]:
                changes.append(dict(apr=rate,scenario=name,origin=str(day.date()),ex=str(t.at[day,"ex"].date()),
                    old=base.at[day,"first"],new=t.at[day,"first"],extra_bps=damage.at[day]))
            for j in [-1,0,1,2,3,4]:
                g=t if j==-1 else t.iloc[j::5]
                d=damage.loc[g.index]
                e=g["first"]>0
                z=base["first"].loc[g.index]
                add=e&(z==0)
                rows.append(dict(apr=rate,scenario=name,phase=j,n=len(g),hits=e.sum(),cross=g.ex.count(),
                    dates=g.ex.nunique(),added=add.sum(),added_dates=g.ex[add].nunique(),earlier=(e&(z>g["first"])).sum(),
                    missed_close=(e&~g.close).sum(),missed_soxx=(e&~g.proxy).sum(),both=(e&~g.close&~g.proxy).sum(),
                    changed_peak=(d>1e-6).sum(),peak_avg_cross_bps=d[g.ex.notna()].mean(),peak_max_bps=d.max(),
                    raw_timing_diff=(g["first"]!=alt.loc[g.index,"first"]).sum()))
    b=pd.DataFrame(rows)
    write(b,"r230/paths.csv")
    write(pd.DataFrame(changes,columns=["apr","scenario","origin","ex","old","new","extra_bps"]),"r230/changes.csv")
    print(b[b.phase==-1].to_string(index=False))
