"""Compare the independent implied-risk reconstruction on identical dates and paths."""
from validate1260 import tags,pd
from update import read,put
def run():
    a=pd.read_csv("r1260/primary.csv");b=pd.read_csv("r1260/independent.csv")
    z=a.merge(b,on=tags+["day","origin","end","last","mature","n_train"],validate="one_to_one",suffixes=("","_i"))
    assert len(z)==len(a)==len(b)==10560
    dif={name:float(abs(z[name]-z[name+"_i"]).max()) for name in ["truth","raw","bias","U","price","hold","ols"]}
    assert max(dif.values())<1e-7
    def index(g):return {(v["h"],v["control"],v["L"]):v["p"] for v in g["tests"]}
    tests=index(read("r1260/results.json"))
    assert tests==index(read("r1260/independent.json")) and len(tests)==16
    put("r1260/pairs.json",dict(n=len(z),paths=z.groupby(tags).ngroups,dates=z.day.nunique(),
                     max_diff=dif,clock_mismatches=0,bootstrap_checks=len(tests)))
    print(dif)
if __name__=="__main__":run()
