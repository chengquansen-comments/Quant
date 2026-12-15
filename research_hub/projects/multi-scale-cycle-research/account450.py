"""Ex post covariance accounting. Never use realised release errors as predictors."""
from dispersion449 import panel,assets,features,out,np,pd
def split(a,name):
    columns=["gnext","pnext","G","P"]
    x=a[columns]-a[columns].mean()
    y=100*(a.y-a.y.mean())
    fit=x@np.linalg.lstsq(x.to_numpy(),y.to_numpy(),rcond=None)[0]
    def r2(cols):
        z=x[cols].to_numpy()
        b=np.linalg.lstsq(z,y.to_numpy(),rcond=None)[0]
        return 1-np.mean((y-z@b)**2)/np.mean(y**2)
    both=1-(y-fit).pow(2).mean()/y.pow(2).mean()
    expected=r2(columns[:2])
    surprises=r2(columns[2:])
    assert both+1e-10>=max(expected,surprises)
    return dict(sample=name,n=len(a),expected=expected,unexpected=surprises,combined=both,
                extra_after_expected=both-expected,extra_after_surprise=both-surprises)
def main():
    f=panel()
    x=assets()
    rows=[]
    for k in x:
        b=features(k,x,f)
        for t in "gp":b[t.upper()]=f[t+"first"].shift(-1)-b[t+"next"]
        b=b.dropna(subset=["gnext","pnext","G","P","y"])
        for name,a in [("all",b),("ex2020",b[~(b.index+1).year.isin([2020,2021])])]:
            rows.append(dict(asset=k,**split(a,name)))
    z=pd.DataFrame(rows)
    out(z,"r450/variance.csv")
    print(z[z["sample"]=="all"].round(4).to_string(index=False))
if __name__=="__main__":main()
