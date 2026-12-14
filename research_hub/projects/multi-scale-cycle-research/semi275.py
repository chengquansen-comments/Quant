from joint264 import grid,frozen,Path,write,lock,np,pd
def decompose():
    base=frozen()
    ix,x=grid("BTCUSDT")
    j,y=grid("ETHUSDT")
    assert ix.equals(j) and ix.equals(base.index)
    keep=base.z.notna()
    x,y=x[keep],y[keep]
    norm=lambda a:np.sqrt((a*a).sum(1))
    unit=lambda a:a/norm(a)[:,None]
    u,v=unit(x),unit(y)
    pp=lambda t:np.maximum(t,0)
    nn=lambda t:np.minimum(t,0)
    dot=lambda a,b:(a*b).sum(1)
    a=pd.DataFrame(dict(pp=dot(pp(u),pp(v)),nn=dot(nn(u),nn(v)),pn=dot(pp(u),nn(v)),npair=dot(nn(u),pp(v)),
        plus=np.log(norm(u+v)),minus=np.log(norm(u-v)),sum_log=np.log(norm(x+y)),diff_log=np.log(norm(x-y)),
        dx=norm(nn(u))**2,dy=norm(nn(v))**2,rx=x.sum(1),ry=y.sum(1)),index=ix[keep])
    a["D"]=a.nn-a.pp
    w=np.ones_like(u)
    w[np.arange(len(u)),abs(x*y).argmax(axis=1)]=0
    b,c=unit(w*x),unit(w*y)
    a["D_trim"]=dot(nn(b),nn(c))-dot(pp(b),pp(c))
    z=base.loc[a.index]
    assert (a.pp+a.nn+a.pn+a.npair-z.rho).abs().max()<1e-13
    assert (a.plus-a.minus-z.z).abs().max()<1e-12
    assert (np.exp(2*z.q)-dot(x,x)-dot(y,y)+2*dot(x,y)).abs().max()<1e-14
    return a.reindex(ix)
def read():
    a=pd.read_csv(".local/r275.csv",index_col=0,parse_dates=[0])
    lock(a,"r275/input.json")
    return a
def measure(a):
    a=a.join(frozen()[["z","btc","eth"]])
    keep=a.index.dayofweek==6
    d=a.diff()[keep].dropna()
    rows=[]
    for yr,g in [("all",d),*d.groupby(d.index.year)]:
        assert abs(g.z.mean()-g.plus.mean()+g.minus.mean())<1e-12
        rows.append(dict(year=yr,pairs=len(g),higher=g.z.gt(0).sum(),change=g.z.mean(),normalized_sum=g.plus.mean(),
            normalized_difference=-g.minus.mean(),sum_log=g.sum_log.mean(),relative_log=g.diff_log.mean(),
            btc=g.btc.mean(),eth=g.eth.mean(),pp=g.pp.mean(),nn=g.nn.mean(),opposite=(g.pn+g.npair).mean()))
    b=pd.DataFrame(rows)
    write(b,"r275/weekly.csv")
    print(b[["year","pairs","higher","change","normalized_sum","normalized_difference","sum_log","relative_log"]].to_string(index=False))
def support(a):
    rows=[]
    for yr,g in a.dropna().groupby(lambda t:t.year):
        X=np.column_stack([np.ones(len(g)),g[["rx","ry","dx","dy"]]])
        r=g.D-X@np.linalg.lstsq(X,g.D,rcond=None)[0]
        rows.append(dict(year=yr,n=len(g),positive=g.D.gt(0).sum(),negative=g.D.lt(0).sum(),trim_flip=(g.D*g.D_trim<0).sum(),
            avg_abs_change=(g.D-g.D_trim).abs().mean(),r_squared=1-r.var()/g.D.var(),
            max_abs=g.D.abs().max(),peak=g.D.abs().idxmax().date()))
    b=pd.DataFrame(rows)
    write(b,"r276/support.csv")
    print(b[["year","n","positive","negative","trim_flip","r_squared"]].to_string(index=False))
if __name__=="__main__":
    Path("r275").mkdir(exist_ok=True)
    Path("r276").mkdir(exist_ok=True)
    decompose().to_csv(".local/r275.csv",index_label="day")
    a=read()
    measure(a)
    support(a)
