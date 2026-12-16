"""HICP-BASE-NEWS 1.0. Compare information sets at identical cutoffs without selecting a winning month."""
from base1720 import pd,np,out,Path
from predict956 import nonoverlap
pairs=[("latest","zero"),("Cx","zero"),("Cx","C"),("Sx","S"),("Cx","S"),("Cx","latest"),("S","latest"),
       ("Cx","Cx_blind"),("S","S_blind"),("Cx","seasonal"),("Cx","uniform"),("seasonal","latest")]
def compare(g,k,b):
    a=g.sort_values("origin").dropna(subset=[k,b])
    n=len(a)
    if n==0:return None
    sep=nonoverlap(a.assign(end=a.mature+pd.Timedelta(days=1)))
    i,j=np.where(a.mature.values[:,None]<a.origin.values[None,:])
    result=dict(model=k,ref=b,n=n,distinct=a.target.nunique(),independent=sep.sum())
    for p,label in [(2,"mse"),(1,"mae")]:
        loss=(a[b]-a.truth).abs()**p
        delta=loss-(a[k]-a.truth).abs()**p
        vec=delta.to_numpy()
        def gain(mask):
            den=loss[mask].sum()
            return delta[mask].sum()/den if den>0 else np.nan
        keep=np.zeros(n,dtype=bool)
        if len(i):
            top=np.argmax(vec[i]+vec[j]);keep=~np.isin(np.arange(n),[i[top],j[top]])
        result[label]=gain(a.origin.notna())
        result[label+"_sep"]=gain(sep)
        result[label+"_trim"]=gain(keep)
        den=loss.groupby(a.target).mean().sum()
        result[label+"_equal"]=delta.groupby(a.target).mean().sum()/den if den else np.nan
    return result
def run():
    for n in [1721,1722]:Path("r"+str(n)).mkdir(exist_ok=True)
    z=pd.read_csv("r1718/accounting.csv").merge(pd.read_csv("r1720/blind.csv"),on=["origin","source"],validate="one_to_one")
    for col in ["origin","mature"]:z[col]=pd.to_datetime(z[col])
    z["joint"]=z.groupby("target").source.transform("nunique").eq(3)
    y=z.origin.dt.year;e=z.mature.dt.year
    rows=[]
    for sample,v in [("all",z),("joint",z[z.joint]),("pending",z[z.pending]),("released",z[~z.pending]),
               ("clean",z[(y>2023)|(e<2020)]),("aligned",z[z.available&~z.conflict.eq(True)&~z.break2026.eq(True)])]:
        for source,g in v.groupby("source"):
            for k,b in pairs:
                values=compare(g,k,b)
                if values is not None:rows.append(dict(sample=sample,source=source,**values))
    d=pd.DataFrame(rows)
    out(d,"r1721/comparisons.csv")
    summary=[]
    for k,g in z.groupby("source"):
        loss=g[["zero","S","Sx","C","Cx","latest","Cx_blind"]].sub(g.truth,axis=0).pow(2).mean()
        diff=loss.zero-loss.Cx
        summary.append(dict(source=k,n=len(g),pending=g.pending.sum(),carry=1-loss.latest/loss.zero,
          complex=1-loss.Cx/loss.zero,existing=1-loss.C/loss.zero,extra=1-loss.Cx/loss["C"],
          simple_extra=1-loss.Sx/loss.S,relative_to_flash=1-loss.Cx/loss.latest,
          relative_to_S=1-loss.Cx/loss.S,without_flash=1-loss.Cx_blind/loss.zero,
          reduction_by_carry=(loss.zero-loss.latest)/diff))
    x=pd.DataFrame(summary)
    out(x,"r1722/summary.csv");print(x.round(4).to_string(index=False))
    print(d.query("sample=='clean' & model=='Cx' & ref=='latest'")[["source","n","mse","mae"]].round(4).to_string(index=False))
if __name__=="__main__":run()
