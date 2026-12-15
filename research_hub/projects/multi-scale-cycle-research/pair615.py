import pandas as pd
from update import put
def compare():
    ref=pd.read_csv(".local/review615.csv")
    main=pd.concat([pd.read_csv(".local/null-"+name+".csv").assign(generator=name).rename_axis("idx").reset_index()
                    for name in ["normal","empirical","no_overlap"]],ignore_index=True)
    common=ref.merge(main,on=["generator","idx"],suffixes=("_ref",""),validate="1:1")
    assert len(common)==len(ref)==32 and common.zeros.sum()==main.zeros.sum()==8
    assert common.n.eq(common.n_ref).all() and common.hits.eq(common.hits_ref).all()
    gaps={k:float(abs(common[k]-common[k+"_ref"]).max()) for k in ["S","B","F","U"]}
    assert max(gaps.values())<1e-9,gaps
    return dict(total=len(main),selected=len(common),zeros=int(common.zeros.sum()),maximum=gaps)
if __name__=="__main__":put("r615/pairs.json",compare())
