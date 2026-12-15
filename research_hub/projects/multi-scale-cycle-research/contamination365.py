from revision363 import features,merged,pd,np,Path,write,separate
from screen import fit
def predict(a):
    rows=[]
    for q,g in a.groupby(a.index.to_period("Q")):
        tr=a[a.end<q.start_time]
        if len(tr)<500:continue
        b=g[["y","end","old_net7","new_net7"]].copy()
        b["last_train_label"]=tr.end.max()
        b["n_train"]=len(tr)
        for m,base in [("S",["down"]),("C",["t","dd","v","down","ew"])]:
            def pred(cols):return fit(tr[cols].values,tr.y.values,g[cols].values)
            b[m]=pred(base)
            for u in ["old","new"]:
                c=base+[u+"_turn7"]
                b[m+u]=pred(c)
                for v in ["old","new"]:
                    b[m+u+v]=pred(c+[v+"_net7"])
        rows.append(b)
    return pd.concat(rows)
def stats(z,key):
    rows=[]
    for m in ["S","C"]:
        for u in ["old","new"]:
            for v in ["old","new"]:
                name=m+u+v
                b=m+u
                loss=z[[m,b,name]].sub(z.y,axis=0).pow(2)
                def gain(g):return 1-g[name].sum()/g[b].sum()
                d=loss[b]-loss[name]
                w=np.convolve(d,np.ones(28),"valid")
                i=np.argmax(np.maximum.accumulate(w[:-28])+w[28:])+28
                j=np.argmax(w[:i-27])
                drop=gain(loss.drop(loss.index[np.r_[i:i+28,j:j+28]]))
                large=(z.old_net7-z.new_net7).abs().nlargest(2).index
                clean=gain(loss.drop(large))
                years={str(y):gain(g) for y,g in loss.groupby(loss.index.year)}
                other=z[m+"newnew"]-z[m+"oldold"]
                rows.append(dict(asset=key,model=m,turnover=u,flow=v,n=len(z),separated=len(separate(z)),
                    first=z.index[0].date(),last=z.index[-1].date(),base=loss[b].mean(),expanded=loss[name].mean(),
                    gain=gain(loss),against_price=1-loss[name].sum()/loss[m].sum(),drop_blocks=drop,drop_changes=clean,
                    max_prediction_change=other.abs().max(),avg_prediction_change=other.abs().mean(),
                    status="INVALID_VINTAGE_DIAGNOSTIC",**years))
    return rows
if __name__=="__main__":
    Path("r365").mkdir(exist_ok=True)
    rows=[]
    f=features()
    for k in ["BTCUSDT","ETHUSDT","BTCETHUSDT"]:
        a=merged(k,f)
        z=predict(a)
        z.to_csv(f".local/invalid365-{k}.csv",index_label="day")
        rows+=stats(z,k)
    b=pd.DataFrame(rows)
    write(b,"r365/invalid.csv")
    print(b[(b.model=="C")&(b.turnover==b.flow)][["asset","flow","n","separated","gain","against_price","drop_blocks","avg_prediction_change","max_prediction_change"]].round(5).to_string(index=False))
