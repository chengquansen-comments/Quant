from shares256 import sources,pd,np,write
if __name__=="__main__":
    x,_=sources()
    rows=[]
    for k in ["SSG","USD"]:
        a=pd.read_csv(".local/"+k+"256.csv",index_col=0,parse_dates=[0]).sort_index().reindex(x.index)
        v=a["Shares Outstanding (000)"]*1000
        dx=x[k].diff(5)
        # A reported change smaller than two half grid steps does not bound the direction.
        for year,b in dx.groupby(dx.index.year):
            flat=v.diff(5).loc[b.index].eq(0)
            hidden=flat&b.abs().gt(1e-6)
            rows.append(dict(symbol=k,year=year,unchanged=flat.sum(),implied_change=hidden.sum(),
                max_hidden_log=b[hidden].abs().max(),nav_move=a.NAV.pct_change().loc[b.index].abs().max()))
    z=pd.DataFrame(rows)
    write(z,"r256/precision.csv")
    print(z.groupby("symbol").agg({"max_hidden_log":"max","implied_change":"sum","nav_move":"max"}))
