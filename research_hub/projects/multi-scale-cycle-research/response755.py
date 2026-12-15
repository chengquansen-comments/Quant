"""US-MONEY-PRICE. Compare signed SPF surprises and known asset baselines with no event lookahead."""
from long752 import pd,np,product,out,qend,status,data,split,bands
from money557 import quarterly,assets
def run():
    survey=quarterly()
    r=100*assets()[["market","Chips","Banks","Gold","Oil"]].rolling(3).sum()
    r=r[r.index.month%3==0].copy()
    r.index=r.index.asfreq("Q")
    inputs=data()
    macro=[];pairs=[]
    for lag,width in product([2,1],bands):
        f=inputs[lag]
        for tag,part in [("all",f),("earlier",f[f.index<split]),("later",f[f.index>=split])]:
            x=status(part,lag,width)
            for t,row in x.iterrows():
                if not row.Malert or not row.Psign:continue
                end=qend if tag!="earlier" else split-1
                sign=int(row.Malert)
                entry=dict(q=t,lag=lag,band=width,period=tag,direction=sign,opposed=bool(sign*row.Psign<0))
                assert t<=end
                if t+5<=end and np.isfinite(survey.at[t,"ptarget"]+survey.at[t,"pforecast"]):
                    err=survey.at[t,"ptarget"]-survey.at[t,"pforecast"]
                    macro.append(dict(**entry,through=t+4,mature=t+5,error=err,aligned=sign*err))
                if t+2<=end:
                    tr=r.loc[:t-2].dropna()
                    if len(tr)<20:continue
                    for k in r:
                        pairs.append(dict(**entry,key=k,realized=r.at[t+1,k],diff=r.at[t+1,k]-tr[k].mean(),
                                ex=(((t+2).year<2008 or t.year>2009) and ((t+2).year<2020 or t.year>2021))))
    a=pd.DataFrame(macro);b=pd.DataFrame(pairs)
    out(a,"r753/surprises.csv")
    out(b,"r754/returns.csv")
    base=["period","lag","band","opposed"]
    reports=[]
    for (tag,lag,band,op),z in a.groupby(base):
        for sign in [-1,0,1]:
            s=z[z.direction==sign] if sign else z
            if not len(s):continue
            v=s.aligned
            reports.append(dict(period=tag,lag=lag,band=band,opposed=op,sign=sign,n=len(s),
                 correct=(v>0).sum(),mean=v.mean(),median=v.median(),trim=v.drop(v.nlargest(2).index).mean()))
    out(pd.DataFrame(reports),"r753/summary.csv")
    out(b.groupby(base+["direction","key"]).agg(n=("q","size"),years=("q",lambda x:x.dt.year.nunique()),
        avg=("diff","mean"),med=("diff","median"),higher=("diff",lambda x:(x>0).sum())).join(
          b[b.ex].groupby(base+["direction","key"]).agg(ex=("diff","mean"),ex_n=("q","size"))).reset_index(),"r754/summary.csv")
    rows=[]
    for n in [750,751]:
        s=pd.read_csv(f"r{n}/signals.csv")
        for (tag,lag,band),g in s.groupby(["tag","lag","band"]):
            v=g[g.valid];early=v[v.hit==1]
            d=early.drop_duplicates("economic")
            rows.append(dict(source=n,period=tag,lag=lag,band=band,n=len(v),events=len(d),
              up=(d.side==1).sum(),down=(d.side==-1).sum(),median=d.lead.median() if len(d) else None,
              one=(d.lead==1).sum(),two=(d.lead==2).sum(),three=(d.lead==3).sum(),four=(d.lead==4).sum(),
              status="BLOCKED" if len(d)<20 or min((d.side==1).sum(),(d.side==-1).sum())<10 else "DIAGNOSTIC"))
    out(pd.DataFrame(rows),"r755/leads.csv")
if __name__=="__main__":run()
