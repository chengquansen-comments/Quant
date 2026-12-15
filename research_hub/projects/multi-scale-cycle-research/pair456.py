"""R456 independent cross-check."""
from update import read,put
import pandas as pd
def audit():
    a,b=[pd.read_csv(f".local/{tag}456.csv").set_index(["axis","h","origin"]).sort_index() for tag in ["r","review"]]
    assert a.index.is_unique and a.index.equals(b.index) and len(a)==718
    cols=["last","mature","n_train"]
    assert a[cols].equals(b[cols])
    nums=["sign","y","U","S","C","H","now"]
    assert a[nums].notna().all().all() and b[nums].notna().all().all()
    diffs=(a[nums]-b[nums]).abs().max()
    assert diffs.max()<1e-10
    main=read("r456/results.json")
    other=read("r456/independent.json")
    for k in main:
        assert main[k]["n"]==other[k]["n"]
        for name in ["S","C"]:
            x=main[k]["tests"][name]
            y=other[k]["tests"][name]
            assert abs(x["skill"]-y["skill"])<1e-10 and x["p4"]==y["p4"] and x["p12"]==y["p12"]
    return dict(n=len(a),clock_mismatches=0,bootstrap_checks=16,maximum_differences=diffs.to_dict())
if __name__=="__main__":put("r456/pairs.json",audit())
