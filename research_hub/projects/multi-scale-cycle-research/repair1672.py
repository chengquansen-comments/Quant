"""EA-NEWS-MATRIX 1.2. Replay all directed comparisons with the corrected Eurostat month join."""
import news1667,matrix1671
from news1667 import pd,np,out
def run():
    news1667.panel(corrected=True)
    matrix1671.run(corrected=True)
    original=pd.read_csv("r1665/announcements.csv")
    amended=pd.read_csv("r1672/announcements.csv")
    delta=amended.merge(original,how="outer",indicator=True)
    change=delta[delta._merge!="both"]
    assert len(change)==1 and change.origin.iloc[0]=="2017-07-31" and change.source.iloc[0]=="P"
    before=pd.read_csv("r1667/information.csv")
    after=pd.read_csv("r1672/information.csv")
    oldnew=before.merge(after,how="outer",indicator=True)
    updates=oldnew[oldnew._merge!="both"]
    out(updates,"r1672/changes.csv")
    left=pd.read_csv("r1671/scores.csv")
    right=pd.read_csv("r1671/revised.csv")
    z=left.merge(right,on=["id","asset","source","h"],validate="one_to_one",suffixes=("_original","_fixed"))
    assert len(z)==len(left)==len(right)==45
    z["difference"]=z.skill_fixed-z.skill_original
    out(z,"r1672/impact.csv")
    print("revised",z.difference.ne(0).sum(),"status changes",(z.outcome_original!=z.outcome_fixed).sum())
    a=pd.read_csv("r1637/earlier.csv")
    b=pd.read_csv("r1631/published.csv")
    orig=pd.concat([a[a.period<"2017-07"],b]).query("release=='FIN'").sort_values("period")
    fixed=pd.concat([a,b]).drop_duplicates(["period","release"]).query("release=='FIN'").sort_values("period")
    assert orig[["period","day","value"]].reset_index(drop=True).equals(fixed[["period","day","value"]].reset_index(drop=True))
if __name__=="__main__":run()
