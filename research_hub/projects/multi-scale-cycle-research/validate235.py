from size233 import run,lock,rates,pair,Path,pd,np
from update import put
def test(loss,k,L):
    base=k[0]+("0" if k[1]=="w" else "")
    d=(loss[base]-loss[k]).values
    n=len(d)
    s=np.random.default_rng(20261214).integers(0,n,size=(19999,(n+L-1)//L))
    idx=(s[:,:,None]+np.arange(L))%n
    delta=(d-d.mean())[idx.reshape(len(s),-1)[:,:n]].mean(axis=1)
    p=(1+(delta>=d.mean()).sum())/20000
    return dict(skill=1-loss[k].mean()/loss[base].mean(),raw=p,adjusted=min(1,36*p))
if __name__=="__main__":
    f=rates()
    lock(f,"r22/input.json")
    z=run("ETHUSDT",pair()[1],f.ETHUSDT,True)
    a=pd.read_csv(".local/r233-ETHUSDT.csv",index_col=0,parse_dates=[0])
    names=["y","U","T","S0","C0","S","C","Sx","Cx"]
    assert a.index.equals(z.index) and np.allclose(a[names],z[names],rtol=0,atol=1e-14)
    keys=names[1:]+["Sp","Cp","Sw","Cw"]
    z[["y"]+keys].to_csv(".local/r235.csv",index_label="day")
    loss=z[keys].sub(z.y,axis=0).pow(2)
    tests={k+"_"+str(L):test(loss,k,L) for k in keys[-6:] for L in [4,12]}
    assert z.y[z.w>0].sum()<30
    Path("r235").mkdir(exist_ok=True)
    put("r235/results.json",dict(freeze="8441fd807dc4afc77606722b3a1030b24445a0f3",
        n=len(z),status="BLOCKED",loss=loss.mean().to_dict(),tests=tests))
    print(loss.mean(),pd.DataFrame(tests).T)
