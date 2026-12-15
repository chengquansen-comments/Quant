from update import put
import pandas as pd
def check(suffix,index,columns):
    a,b=[pd.read_csv(".local/"+tag+"526"+suffix+".csv").set_index(index).sort_index() for tag in ["r","review"]]
    assert a.index.is_unique and a.index.equals(b.index)
    assert a[columns].isna().equals(b[columns].isna())
    gap=(a[columns]-b[columns]).abs().max()
    assert gap.max()<1e-10
    return dict(n=len(a),max_error=gap.to_dict())
if __name__=="__main__":
    a=check("a",["origin"],["y","n","prior"])
    b=check("",["source","origin","asset"],["y","n_a","a","n_b","b","n_c","c","n_d","d"])
    put("r526/pairs.json",dict(a=a,b=b))
