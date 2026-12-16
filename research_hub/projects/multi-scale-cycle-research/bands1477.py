"""Descriptive robustness by disclosed magnitudes; no optimal cutoff selection."""
from events1475 import pd,np,out
def run():
    rows=[]
    for file,left,right,press in [("r1473/phases.csv","opening","press_move",True),("r1473/phases.csv","opening","whole",True),
             ("r1476/same_days.csv","whole","daily",False)]:
        x=pd.read_csv(file,parse_dates=["meeting"])
        if press:x=x[x.press]
        for k,g in x.groupby("item"):
            for bound in [0,.5,1.,2.]:
                eligible=(g[left].abs()>bound+1e-9)&(g[right].abs()>bound+1e-9)
                z=g[eligible]
                opposite=z[left]*z[right]<0
                rows.append(dict(item=k,left=left,right=right,bound=bound,total=len(g),eligible=len(z),opposite=opposite.sum(),
                   initial_positive=z[left].gt(0).sum(),initial_negative=z[left].lt(0).sum(),years=z.meeting.dt.year.nunique(),
                   different_years=z.meeting[opposite].dt.year.nunique(),rate=opposite.mean()))
    out(pd.DataFrame(rows),"r1477/resolution.csv")
if __name__=="__main__":run()
