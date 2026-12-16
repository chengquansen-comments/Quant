"""DISJOINT-REAL-WINDOWS 1.0. Future months never coincide with measured current growth."""
from macro1055 import pd,np,history,move,out
from market1146 import bond,stock
def run():
    d=pd.read_csv("r1142/inputs.csv",parse_dates=["date"])
    labels=pd.read_csv("r1141/labels.csv",parse_dates=["origin"])
    prices=pd.read_csv("r690/actions.csv",parse_dates=["date"]).set_index("date")
    snapshots=[]
    for k,src in [("I","ipt"),("P","pcpi")]:
        v=history(src)
        z=d[d["flag"+k].eq(1)]
        old=labels[labels.axis==k].set_index(["origin","h"])
        for row in z.itertuples():
            date=row.date
            t=date.to_period("M")
            u=t-1
            growth=move(v,t,u,3)
            prev=move(v,t,u-3,3)
            single=move(v,t,u,1)
            assert abs((growth if k=="I" else growth-prev)-getattr(row,"new"+k))<1.e-8
            adj=prices[(prices.index<=date)&(prices.index>date-pd.Timedelta(days=93))].delta.sum()
            for h in [3,6,12]:
                ver=t+h+1
                mature=(ver+1).end_time.normalize()
                actual=move(v,ver,t+h,h) if mature<=pd.Timestamp("2026-11-30") else np.nan
                q=old.loc[(date,h)]
                snapshots.append(dict(asset=k,origin=date,regime=row.regime,h=h,known_end=u,start=(t+1).start_time,
                      end=(t+h).end_time.normalize(),edition=ver,mature=mature,realized=actual,preceding=growth,
                      earlier=prev,single=single,annualized_proxy=growth*h/3,rolling_target=q.y,
                      other=row.newP if k=="I" else row.newI,policy=row.newM,policy93=adj,credit=row.newC,
                      demand=row.newDemand,**{a:getattr(row,a) for a in stock+bond}))
    x=pd.DataFrame(snapshots).sort_values(["asset","regime","h","origin"])
    assert not x.duplicated(["asset","regime","h","origin"]).any()
    x=x.rename(columns={"annualized_proxy":"carry"})
    out(x,"r1159/panel.csv")
    z=x[x.regime.eq("fast")].dropna(subset=["realized"]).copy()
    z["slowing"]=z.realized<z.carry
    z["negative"]=z.realized<0
    out(z.groupby(["asset","h"]).agg(n=("origin","size"),slowing=("slowing","sum"),negative=("negative","sum"),
          first=("origin","min"),last=("origin","max")).reset_index(),"r1160/labels.csv")
    print(len(x),len(z))
if __name__=="__main__":run()
