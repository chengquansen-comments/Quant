from vintages import *
from macro import two

if __name__=="__main__":
    g=run_bridge()
    g["origin"]=g.index
    g["known"]=g.known.cummax()
    g=g.drop_duplicates("known",keep="last").set_index("known")
    cases={}
    for key,(asset,x) in two().items():
        if not key.startswith("nfci"):
            continue
        t=g.reindex(x.index,method="ffill",tolerance=14*day)
        use=x.index.to_series()-t.origin<=28*day
        assert np.allclose(t["first"].where(use),x,equal_nan=True)
        cases[key]=(asset,t.common.where(use))
    run(cases,"r12")
    summary={}
    for key in cases:
        first,other=[pd.read_csv(".local/"+f+"-"+key+".csv",index_col=0) for f in ["r02","r12"]]
        assert first.index.equals(other.index) and (first[["y","B"]]==other[["y","B"]]).all().all()
        summary[key]=1-((other.X-other.y)**2).sum()/((first.X-first.y)**2).sum()
    print(summary)
    Path("r12/versus_first.json").write_text(json.dumps(summary,indent=2)+"\n")
