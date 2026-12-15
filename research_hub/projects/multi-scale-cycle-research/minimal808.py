"""Same dates, same targets. Can survey readings stand alone?"""
from turn422 import pd,np,ridge,out
def run():
    d=pd.read_csv("r798/signs.csv",index_col=0).dropna(subset=["raw","mean2","cpi","input","output","y"])
    f=pd.read_csv("r799/predictions.csv").query("k=='PPI'").set_index("month")
    for month,row in f.iterrows():
        tr=d[d.mature<row.origin]
        assert len(tr)==row.n_train and tr.mature.max()==row["last"]
        for name,cols in [("output_only",["output"]),("two",["input","output"]),("control",["raw","cpi","mean2","input","output"])]:
            f.loc[month,name]=ridge(tr[cols].to_numpy(),tr.y.values,d.loc[month,cols].to_numpy(float))
    assert (f.control-f.Cx).abs().max()<1e-9
    out(f.reset_index(),"r808/minimal.csv")
    rows=[]
    for k in ["S","C","U","zero","hold","Sx","Cx","output_only","two"]:
        loss=(f[k]-f.y).abs()
        rows.append(dict(model=k,n=len(f),mse=loss.pow(2).mean(),mae=loss.mean(),correct=(np.sign(f[k])==np.sign(f.y)).sum(),
             over_output=1-loss.pow(2).sum()/(f.output_only-f.y).pow(2).sum(),
             over_two=1-loss.pow(2).sum()/(f.two-f.y).pow(2).sum()))
    out(pd.DataFrame(rows),"r808/comparison.csv")
    q=pd.read_csv("r791/facts.csv").query("kind=='PPI' and timely").set_index("month")
    q.index=pd.PeriodIndex(q.index,freq="M")
    rows=[]
    for t,s in f.iterrows():
        m=pd.Period(t)
        if not all(e in q.index for e in [m,m-1,m-12]):continue
        old=q.loc[m-1];now=q.loc[m];base=q.loc[m-12]
        if max(old.known,base.known)>=s.origin:continue
        def estimate(x):return 100*((1+old.yoy/100)*(1+x/100)/(1+base.mom/100)-1)
        rows.append(dict(t=t,last_yoy=old.yoy,old_base=base.mom,actual=now.yoy,change=now.yoy-old.yoy,
                    from_rounded=estimate(now.mom),rounding_gap=now.yoy-estimate(now.mom),
                    flat=estimate(0),Sx=estimate(s.Sx),Cx=estimate(s.Cx),new_mom=now.mom,output=estimate(s.output_only)))
    z=pd.DataFrame(rows)
    out(z,"r809/annual.csv")
    out(pd.DataFrame([dict(method=k,n=len(z),mae=(z[k]-z.actual).abs().mean(),mse=(z[k]-z.actual).pow(2).mean(),
                direction=(np.sign(z[k]-z.last_yoy)==np.sign(z.change)).sum()) for k in ["last_yoy","flat","Sx","Cx","output","from_rounded"]]),"r809/compare.csv")
if __name__=="__main__":run()
