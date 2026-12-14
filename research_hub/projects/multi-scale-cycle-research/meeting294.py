from meeting292 import tables,event,sign,pd,np,Path,write
def summarize(a):
    rows=[]
    clocks=[]
    for k,g in a.groupby("asset"):
        if k=="SOXS":
            for key,u in [("all",g),("paired",g[g.matched]),*g.groupby(g.day.dt.year)]:
                clocks.append(dict(period=key,n=len(u),**{t:u["first"].eq(t).sum() for t in ["none","before","statement","press","after"]}))
        for name in ["statement","press","whole"]:
            for kind in ["range","ret"]:
                key=name+"_"+kind
                for year,t in [("all",g),*g.groupby(g.day.dt.year)]:
                    z=t[t.matched]
                    d=z[key+"_contrast"]
                    assert d.notna().all()
                    v=z[key].abs()
                    rows.append(dict(asset=k,year=year,window=name,metric=kind,all_n=len(t),all_avg=t[key].abs().mean(),
                        n=len(z),larger=d.gt(0).sum(),avg=v.mean(),control=(v-d).mean(),mean_delta=d.mean(),
                        median_delta=d.median(),omit_two=d.drop(d.nlargest(2).index).mean()))
    return pd.DataFrame(rows),pd.DataFrame(clocks)
def reverse(a):
    f=event(*tables())
    f["same"]=sign(f.statement)*sign(f.conference)
    rows=[]
    for k,v in a[a.matched].groupby("asset"):
        t=v.set_index("day").join(f[["same","UST2Y"]])
        t["opposite"]=sign(t.statement_ret)*sign(t.press_ret)
        t["whole_rate"]=sign(t.whole_ret)*sign(t.UST2Y)
        for yr,b in [("all",t),*t.groupby(t.index.year)]:
            for s,g in b.groupby("same"):
                h=g[g.opposite.ne(0)]
                rows.append(dict(asset=k,year=yr,rate_sign_product=s,n=len(g),nonzero=len(h),reverse=h.opposite.lt(0).sum(),
                    press_larger=h.press_ret.abs().gt(h.statement_ret.abs()).sum(),press_avg=h.press_ret.abs().mean(),
                    statement_avg=h.statement_ret.abs().mean(),whole_matches_rate=h.whole_rate.gt(0).sum(),
                    whole_opposes_rate=h.whole_rate.lt(0).sum()))
    return pd.DataFrame(rows)
if __name__=="__main__":
    for n in (293,294):Path(f"r{n}").mkdir(exist_ok=True)
    x=pd.read_csv(".local/r292.csv",parse_dates=["day"])
    a,b=summarize(x)
    c=reverse(x)
    write(a,"r293/contrast.csv")
    write(b,"r293/touches.csv")
    write(c,"r294/reversals.csv")
    print(a[a.year.eq("all")&a.metric.eq("range")][["asset","window","n","larger","avg","control","mean_delta","omit_two"]].to_string(index=False))
    print(b.head(2).to_string(index=False))
    print(c[c.year.eq("all")][["asset","rate_sign_product","n","nonzero","reverse","press_larger"]].to_string(index=False))
