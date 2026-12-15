"""US-LEAD-MATRIX 1.1. Concentration and credit-channel differences."""
from match463 import panel as updated
from turn422 import frames,out,pd,np,Path,json,hashlib,corr
from month437 import data
from paper333 import collect,panel as paper
from itertools import combinations
def concentrate():
    rows=[];terms=[]
    for i,h in [(594,5),(595,8),(596,14)]:
        x=pd.read_csv(f".local/lead{i}.csv")
        for k,g in x.groupby("id"):
            g=g.copy()
            g.origin=pd.PeriodIndex(g.origin,freq="M")
            g.mature=pd.PeriodIndex(g.mature,freq="M")
            assert ((g.mature==g.origin+h)&(g.mature<=pd.Period("2026-11"))).all()
            for b in ["S","C"]:
                err=(g[b]-g.y)**2
                gain=err-(g[b+"x"]-g.y)**2
                best=gain.nlargest(5).index
                month=g.origin.loc[best].sort_values()
                later=None;count=0
                for d in month:
                    if later is None or d>=later+3:count+=1;later=d
                rows.append(dict(id=k,h=h,base=b,n=len(g),contribution=gain.sum(),first5=gain.loc[best].sum(),
                    top5_share=gain.loc[best].sum()/gain.sum() if gain.sum()>0 else None,
                    months=" ".join(map(str,month)),separated=count,
                    omit=gain.drop(best).sum()/err.drop(best).sum()))
                for name,d in [("origin",g.origin),("label",g.mature)]:
                    for year,v in gain.groupby(d.dt.year):
                        terms.append(dict(id=k,h=h,base=b,clock=name,year=year,n=len(v),delta=v.sum(),
                            loss_base=err.loc[v.index].sum()))
    out(pd.DataFrame(rows),"r602/top.csv");out(pd.DataFrame(terms),"r602/years.csv")
def records():
    old=frames()[0]
    late=updated()
    m=data().loc[:"2026-11"].copy()
    subset=m[m.index.month%3==0].copy()
    subset.index=subset.index.asfreq("Q")
    early=subset[["m","c"]].join(late[["m","c"]],rsuffix="_late").dropna()
    rows=[]
    for k in ["m","c"]:
        a,b=early[k],early[k+"_late"]
        rows.append(dict(name=k,n=len(a),same=(a*b>0).sum(),opposite=(a*b<0).sum(),zero=(a*b==0).sum(),
                         rank=a.rank().corr(b.rank()),max_month_gap_bp=(a-b).abs().max()*100))
    out(pd.DataFrame(rows),"r603/timing.csv")
    _,pages=collect()
    raw=paper(pages)
    raw.index=pd.PeriodIndex(raw.quarter,freq="Q")
    cp=raw.finance+raw.nonfin
    cp=100*cp.where(raw.status=="matched")
    q=old[["supply","demand"]].join(subset[["c","loans","ip","infl","m"]])
    q["paper"]=cp
    # Economic months q+1 are t+1..t+3; t+5 is the only eligible label release.
    end=q.index.asfreq("M")+5
    q["future"]=m.ip.reindex(end).values
    q["mature"]=end
    q["next_survey"]=old.supply.shift(-1)
    q["next_demand"]=old.demand.shift(-1)
    q["spread"]=q.c
    q["bank"]=-q.loans
    q["bill"]=-q.paper
    return q
def describe(x):
    raw=x[["supply","demand","spread","bank","bill"]]
    out(pd.DataFrame([dict(series=k,n=raw[k].count(),first=raw[k].first_valid_index(),last=raw[k].last_valid_index(),
                 positive=raw[k].gt(0).sum(),negative=raw[k].lt(0).sum(),zero=raw[k].eq(0).sum()) for k in raw]),"r604/coverage.csv")
    pairs=[]
    for l,r in combinations(["spread","bank","bill","supply"],2):
        joint=raw[[l,r]].dropna()
        product=joint[l]*joint[r]
        pairs.append(dict(left=l,right=r,n=len(joint),same=(product>0).sum(),opposite=(product<0).sum(),
                   zero=(product==0).sum(),rank=joint[l].rank().corr(joint[r].rank())))
    out(pd.DataFrame(pairs),"r605/pairs.csv")
    tx=x.dropna(subset=["spread","bank","bill","supply","demand"]).copy()
    y=np.sign(tx[["spread","bank","bill"]])
    signs=y.rename_axis("origin").copy()
    signs["supply"]=np.sign(tx.supply)
    signs["demand"]=np.sign(tx.demand)
    out(signs.reset_index(),"r605/states.csv")
    rows=[]
    for l in ["bank","bill"]:
        for name,flag in [("both_tight",(tx.spread>0)&(tx[l]>0)),("both_easy",(tx.spread<0)&(tx[l]<0)),
                 ("spread_only",(tx.spread>0)&(tx[l]<0)),("quantity_only",(tx.spread<0)&(tx[l]>0))]:
            for clock,s,d in [("as_of","supply","demand"),("next_release","next_survey","next_demand")]:
                z=tx[flag].dropna(subset=[s,d])
                rows.append(dict(quantity=l,case=name,clock=clock,n=len(z),years=z.index.year.nunique(),
                     tight=z[s].gt(0).sum(),weak=z[d].lt(0).sum(),median_standard=z[s].median(),
                     median_demand=z[d].median()))
    out(pd.DataFrame(rows),"r606/demand.csv")
    usable=tx.dropna(subset=["future","infl","ip","m"])
    terms=[]
    for col in ["spread","bank","bill","supply","demand"]:
        for label,g in [("all",usable),("without_shock",usable[(usable.index.year<2019)|(usable.index.year>2021)])]:
            z=g[[col,"future","ip","infl","m"]]
            terms.append(dict(predictor=col,period=label,first=g.index.min(),last=g.index.max(),
                 n=len(z),years=g.index.year.nunique(),raw=corr(z,0),own=corr(z.iloc[:,:3],1),
                 partial=corr(z,1),outcome="BLOCKED" if len(z)<80 or g.index.year.nunique()<20 else "DESCRIPTIVE"))
    out(pd.DataFrame(terms),"r607/associations.csv")
    print(pd.DataFrame(pairs).round(3).to_string(index=False))
    print(pd.DataFrame(terms).round(3).to_string(index=False))
if __name__=="__main__":
    concentrate()
    describe(records())
