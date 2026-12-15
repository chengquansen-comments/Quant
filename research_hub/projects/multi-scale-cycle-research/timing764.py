"""US-SPF-TURN-TIMING 1.0. Full opportunities before knowing which quarter turns."""
from money557 import quarterly,assets,pd,np,load,root,out
from turn422 import rolling,metrics,valid
from quantity743 import events,qend
cut=pd.Period("1999Q2")
origins=pd.period_range("1968Q4",qend,freq="Q")
def identify(start,last,steps):
    for j,v in enumerate(steps):
        if not np.isfinite(v):return np.nan
        sign=int(np.sign(v))
        if last==sign==-start:return j-2
        last=sign
    return 99
def kind(step):
    if pd.isna(step):return None
    return "none" if step==99 else "earlier" if step<=0 else "ahead"
def project(levels,scenario):
    vec=np.r_[levels,scenario]
    return vec[4:]-vec[:-4]
def prepare():
    f=quarterly()
    rows=[];coverage=[]
    for k,book,prices in zip(["g","p"],["RGDP","PGDP"],load()):
        sp=pd.read_excel(root/"medianGrowth.xlsx",sheet_name=book)
        sp.index=pd.PeriodIndex.from_fields(year=sp.YEAR,quarter=sp.QUARTER,freq="Q")
        estimates=25*np.log1p(sp.iloc[:,2:7]/100)
        moves=[]
        for t in origins:
            w=100*np.log(prices.loc[t-7:t-2,t])
            moves.append(w.iloc[-1]-w.iloc[-2]-w.iloc[1]+w.iloc[0] if len(w)==6 and w.notna().all() else np.nan)
        clock=pd.DataFrame({k:np.round(moves,10)},index=origins)
        phase=events(clock,2,0).set_index("q")
        for q in origins:
            seq=prices.loc[q-6:q-1,q]
            spath=estimates.loc[q].to_numpy(float)
            eligible=bool(phase.at[q,"phase"] and seq.notna().all() and np.isfinite(spath).all())
            complete=q+6<=qend and phase.loc[q+1:q+6,"valid"].all()
            coverage.append(dict(k=k,q=q,initialized=phase.at[q,"phase"]!=0,origin=eligible,
               confirmed=complete,econ=q-2,first_target=q+1,last_target=q+3,mature=q+6))
            if not eligible:continue
            past=100*np.diff(np.log(seq.values))
            sign=phase.at[q,"phase"];last=phase.at[q,"sign"]
            def detect(path):
                return identify(sign,last,np.round(project(past,path),10))
            row=dict(k=k,q=q,mature=q+6,sign=sign,age=np.log1p(phase.at[q,"age"]),last_side=last,
                **{"p"+str(i):value for i,value in enumerate(past[-4:])},now=spath[0])
            for name,path in [("mean",np.repeat(past[-4:].mean(),5)),("flat",np.repeat(spath[0],5)),("spf",spath)]:
                step=detect(path)
                row[name+"_lead"]=step if step!=99 else None
                row[name+"_case"]=kind(step)
                row[name+"_ahead"]=int(kind(step)=="ahead")
                row[name+"_earlier"]=int(kind(step)=="earlier")
            if complete:
                z=phase.loc[q+1:q+6]
                realized=identify(sign,last,z.reading.to_numpy())
                matched=z[z.turn]
                assert (not len(matched) and realized==99) or (len(matched) and matched.index[0]-3==q+realized)
                row.update(actual=kind(realized),lead=realized if realized!=99 else None,
                    economic=q+realized if realized!=99 else None,y=int(kind(realized)=="ahead"))
                first=25*np.log1p(f.loc[q:q+4,k+"first"].to_numpy()/100)
                if np.isfinite(first).all():
                    v=detect(first)
                    row.update(first_case=kind(v),first_lead=v if v!=99 else None)
            rows.append(row)
    x=pd.DataFrame(rows)
    out(pd.DataFrame(coverage),"r762/clock.csv")
    out(x,"r762/windows.csv")
    return x
def classify(x):
    rows=[];matrix=[]
    for k,g in x.dropna(subset=["actual"]).groupby("k"):
        for name in ["mean","flat","spf"]:
            for label,w in [("all",g),("early",g[g.q<cut]),("recent",g[g.q>=cut]),("clean",g[
                ((g.mature.dt.year<2008)|(g.q.dt.year>2009))&((g.mature.dt.year<2020)|(g.q.dt.year>2021))])]:
                p=w[name+"_ahead"]==1
                y=w.y==1
                ok=w[p&y]
                for side in [0,1,-1]:
                    a=w if not side else w[w.sign==-side]
                    u=a[name+"_ahead"]==1
                    v=a.y==1
                    hit=a[u&v]
                    rows.append(dict(axis=k,path=name,sample=label,direction=side,n=len(a),alerts=u.sum(),future=v.sum(),
                        hits=len(hit),same_quarter=hit.lead.eq(hit[name+"_lead"]).sum(),false=(u&~v).sum(),
                        precision=len(hit)/u.sum() if u.sum() else None,recall=len(hit)/v.sum() if v.sum() else None,
                        unique=a[v].economic.nunique(),identified=hit.economic.nunique(),base=v.mean()))
                if label=="all":
                    for a,b in [(i,j) for i in ["earlier","ahead","none"] for j in ["earlier","ahead","none"]]:
                        matrix.append(dict(k=k,path=name,predicted=a,actual=b,n=((w[name+"_case"]==a)&(w.actual==b)).sum()))
    d=pd.DataFrame(rows)
    out(d[d["sample"]=="all"],"r763/counts.csv")
    out(pd.DataFrame(matrix),"r763/matrix.csv")
    out(d[d["sample"]!="all"],"r764/periods.csv")
if __name__=="__main__":classify(prepare())
