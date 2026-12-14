from cash230 import inputs,path,pd,np,Path,write
def main():
    a,_,sc=inputs()
    rows=[]
    for n,pairs in [(102,[("B","BG"),("Down","DG")]),(126,[("S","SG"),("C","CG"),("PZ","SG"),("PZ","CG")])]:
        d=pd.read_csv(f".local/r{n}.csv",parse_dates=["day","end"])
        d=d[d.end<=a.index[-1]].copy()
        k=a.index.get_indexer(d.day)-(1 if n==102 else 2)
        assert (k>=0).all() and (a.index[k+5]==d.end).all() and d.day.is_unique
        if n==126: assert (a.index[k]==pd.to_datetime(d.origin)).all()
        for name,c in sc.items():
            first=path(a,c,.05)["first"].iloc[k].to_numpy()
            g=d.assign(label=(first>0).astype(int))
            if n==126: g=g[first!=1]
            if name=="base": assert len(d)==len(g) and g.y.eq(g.label).all()
            for m,v in pairs:
                b=(g[m]-g.label).pow(2).mean()
                e=(g[v]-g.label).pow(2).mean()
                rows.append(dict(ref=n,scenario=name,n=len(g),excluded=len(d)-len(g),
                    changed=g.y.ne(g.label).sum(),events=g.label.sum(),base=m,update=v,
                    before=b,after=e,improvement=1-e/b,bias_before=(g[m]-g.label).mean(),bias_after=(g[v]-g.label).mean()))
    Path("r231").mkdir(exist_ok=True)
    write(pd.DataFrame(rows),"r231/impact.csv")
    print(pd.DataFrame(rows).to_string(index=False))
if __name__=="__main__": main()
