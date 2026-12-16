"""SHELTER-DIFFERENTIAL 1.0. Latest published industrial and CPI monthly changes enter as controls."""
from macro1055 import pd,np,out,history,move
from pathlib import Path
def run():
    d=pd.read_csv("r1279/panel.csv")
    d=d.merge(pd.read_csv("r1190/inputs.csv")[["origin","spread","slope","M","C"]],on="origin",validate="one_to_one")
    d.origin=pd.PeriodIndex(d.origin,freq="M")
    tables={k:history(src) for k,src in [("I","ipt"),("P","pcpi"),("K","pcpix")]}
    actions=pd.read_csv("r691/monthly.csv",index_col="month").target
    actions.index=pd.PeriodIndex(actions.index,freq="M")
    calendar=pd.read_csv("g17dates1060.csv",index_col=0).actual
    cpi=pd.concat([pd.read_csv("cpi1072.csv"),pd.read_csv("r156/releases.csv").query("name=='cpi'")]).drop_duplicates("period").set_index("period").day
    cpi.loc["2026-10"]="2026-11-10"
    rows=[]
    for r in d.itertuples():
        t=r.origin
        dates={"I":calendar.get(str(t)),"P":cpi.get(str(t-1))}
        if t==pd.Period("2025-12"):dates["I"]="2025-12-23"
        latest={}
        for k,date in dates.items():
            if pd.notna(date):assert pd.Timestamp(date).to_period("M")==t
            latest[k+"_release"]=date
            latest[k+"_fast"]=move(tables[k],t,t-1,1) if pd.notna(date) else np.nan
        for k in ["I","P","K","M"]:
            if k=="M":
                if t>pd.Period("2026-08"):continue
                recent=actions[t]-actions[t-3];prior=actions[t-3]-actions[t-6]
            else:
                recent=move(tables[k],t-1,t-2,3)
                prior=move(tables[k],t-1,t-5,3)
            for h in [1,3,6,12]:
                maturity=t+h+(1 if k=="M" else 2)
                if k=="M":
                    y=actions[t+h]-actions[t] if t+h<=pd.Period("2026-08") else np.nan
                    carry=actions[t]-actions[t-h]
                else:
                    y=move(tables[k],t+h+1,t+h,h) if maturity<=pd.Period("2026-11") else np.nan
                    carry=move(tables[k],t-1,t-2,h)
                rows.append(dict(origin=t,asset=k,h=h,mature=maturity,y=y,hold=carry,recent=recent,prior=prior,**latest))
    x=d.merge(pd.DataFrame(rows),on="origin")
    out(x,"r1281/targets.csv")
    print(len(x),x.groupby("asset").y.count())
if __name__=="__main__":run()
