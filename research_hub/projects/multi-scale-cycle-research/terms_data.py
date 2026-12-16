"""Render the cumulative, strictly dated scores from R1194, retaining the earlier segmented views."""
from pathlib import Path
import re,json
import pandas as pd
def main():
    p=Path("cycle-terms.html")
    a=pd.read_csv("r1194/paths.csv.gz")
    s=pd.read_csv("r1195/scores.csv")
    data={}
    for h,b in a.groupby("h"):
        begin=b.origin;end=b.mature
        clean=((end<"2008-01")|(begin>"2009-12"))&((end<"2020-01")|(begin>"2021-12"))
        eras=dict(full=begin.notna(),historical=begin<"2015-02",published=begin>="2015-02",no_crises=clean)
        out={}
        for era,mask in eras.items():
            rows={}
            for (source,target),v in b[mask].groupby(["source","target"]):
                m=v[["S","Sx","C","Cx","U"]].sub(v.y,axis=0).pow(2).mean()
                vals=[1-m.Sx/m.S,1-m.Cx/m.C,1-m.Cx/m.U]
                if era=="full":
                    r=s[(s.h==h)&(s.source==source)&(s.target==target)].iloc[0]
                    assert len(v)==r.n and abs(r.S_gain-vals[0])<1e-8 and abs(r.C_gain-vals[1])<1e-8
                rows[source+target]=[len(v)]+[round(x,8) for x in vals]
            assert len(rows)==12
            out[era]=rows
        data["m"+str(h)]=out
    text=p.read_text(encoding="utf-8-sig")
    text,n=re.subn("(?m)^  const terms=.*$","  const terms="+json.dumps(data,allow_nan=False,separators=(",",":")),text)
    assert n==1
    p.write_text(text,encoding="utf8",newline="\n")
if __name__=="__main__":main()
