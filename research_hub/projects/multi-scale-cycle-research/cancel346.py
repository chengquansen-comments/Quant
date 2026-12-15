from bridge344 import pd,np,write,Path,symbols,prior
if __name__=="__main__":
    for k in (345,346):Path(f"r{k}").mkdir(exist_ok=True)
    rows=[]
    matches=[]
    parts=[]
    for k in symbols:
        x=pd.read_csv(f".local/r344-{k}.csv",index_col=0,parse_dates=[0])
        assert max(abs(x.window-x.offset-x.net))<1e-12
        for year,a in [("all",x),*x.groupby(x.index.year)]:
            for key,t in a.groupby("event"):
                rows.append(dict(asset=k,year=year,event=key,n=len(t),same=t.same.sum(),**t[["pre","window","post","terminal","width","share","offset","net"]].mean().to_dict()))
        evt=x[x.event.eq(1)].index
        ctrl=x[x.event.eq(0)].index
        gap=pd.Timedelta(days=7)
        ix=evt[(evt-gap).isin(ctrl)&(evt+gap).isin(ctrl)]
        for col in ["pre","window","post","terminal","width","share","offset","net"]:
            v=x[col]
            d=v[ix]-.5*(v[ix-gap].values+v[ix+gap].values)
            matches.append(dict(asset=k,metric=col,n=len(ix),larger=d.gt(0).sum(),avg=d.mean(),med=d.median(),
                drop_two=d.drop(d.nlargest(2).index).mean(),peak=d.idxmax().date()))
        for (event,same),g in x.groupby(["event","same"]):
            parts.append(dict(asset=k,event=event,same=same,n=len(g),sum_gain=g.gain.sum(),positive=g.gain.gt(0).sum(),
                 window=g.window.mean(),offset=g.offset.mean(),net=g.net.mean(),actual=g.terminal.mean()))
    b=pd.DataFrame(rows)
    c=pd.DataFrame(matches)
    d=pd.DataFrame(parts)
    write(b,"r345/windows.csv")
    write(c,"r345/paired.csv")
    write(d,"r346/alignment.csv")
    print(b[b.year=="all"].round(5).to_string(index=False))
    print(c[c.metric.isin(["window","terminal","share","net"])].round(6).to_string(index=False))
    print(d[d.event==1].round(6).to_string(index=False))
