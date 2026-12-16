"""Reconstruct blinded audit selection. Print the short clauses locally, do not publish them."""
from parse1807 import pd,np,Path,out,root,details,sentences,hashlib
def sample():
    x=pd.read_csv("r1807/sentences.csv.gz").query("expect==0 & status=='matched'").copy()
    x["era"]=np.where(x.code.str[:4].astype(int)<2017,"early","late")
    v=x.sort_values(["axis","era","digest","code","i"]).drop_duplicates(["axis","era","digest"])
    a=v.groupby(["axis","era"]).head(6).reset_index(drop=True)
    a.index.name="case"
    return a
def review():
    a=sample()
    b=pd.read_csv("r1805/catalog.csv").set_index("code",drop=False)
    for r in a.itertuples():
        m,parts=details(b.loc[r.code])
        _,phrase=list(sentences(parts))[r.i]
        assert hashlib.sha256(phrase.encode()).hexdigest()==r.digest
        print(r.Index,r.axis,r.sign,phrase[:300])
def run():
    z=sample().reset_index()
    x=pd.read_csv("decisions1807.csv")
    assert len(x)==len(z) and set(x.verified).issubset({0,1})
    t=z.merge(x,on="case",validate="one_to_one")
    assert len(t)==len(z)
    out(t,"r1807/audit.csv")
    out(t.groupby(["axis","era"]).verified.agg(["size","sum"]).reset_index(),"r1807/checked.csv")
if __name__=="__main__":run()
