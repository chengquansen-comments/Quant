from dispersion327 import etf,pair,events,Path,pd,np,write
if __name__=="__main__":
    Path("r332").mkdir(exist_ok=True)
    h,v=etf()
    pre=h[h.symbol=="SOXS"].c
    rows=[]
    summary=[]
    for n,file in [(329,".local/r329-rise.csv"),(330,".local/r330.csv")]:
        a=pd.read_csv(file,index_col=0,parse_dates=[0])
        o=pair(v,a.index,570)
        a["gap_ret"]=np.log(o.o/pre.loc[a.index])
        a["peak"]=np.log(o.h/o.o)
        assert a.peak.ge(0).all()
        assert abs((a.gap_ret+a.peak).clip(lower=0)-a.y).max()<1e-12
        for model in ["S","C"]:
            a["loss"]=(a[model+"0"]-a.y)**2
            a["delta"]=a.loss-(a[model+"1"]-a.y)**2
            score=np.convolve(a.delta.values,np.ones(28),"valid")
            i=np.argmax(np.maximum.accumulate(score[:-28])+score[28:])+28
            j=np.argmax(score[:i-27])
            for begin in [j,i]:
                block=a.iloc[begin:begin+28]
                summary.append(dict(ref=n,model=model,first=block.index.min().date(),last=block.index.max().date(),
                    notices=block.scheduled.sum(),gain=block.delta.sum(),best=block.delta.idxmax().date()))
            for key,x in [("all",a),("notices",a[a.scheduled==1]),("regular",a[a.scheduled==0]),("positive_gap",a[a.gap_ret>0]),
                         ("nonpositive_gap",a[a.gap_ret<=0]),("clipped",a[a.y==0]),*a.groupby(a.index.year)]:
                rows.append(dict(ref=n,model=model,group=key,n=len(x),zero=x.y.eq(0).sum(),positive=x.delta.gt(0).sum(),
                    mean_gap_bps=x.gap_ret.mean()*1e4,mean_high_bps=x.peak.mean()*1e4,total=x.delta.sum(),
                    skill=x.delta.sum()/x.loss.sum(),best=x.delta.idxmax().date(),top2=x.delta.nlargest(2).sum()/x.delta.clip(lower=0).sum()))
    z=pd.DataFrame(rows)
    write(z,"r332/parts.csv")
    write(pd.DataFrame(summary),"r332/blocks.csv")
    print(z[z.model.eq("C")&z.group.isin(["all","notices","regular","positive_gap","nonpositive_gap"])].round(5).to_string(index=False))
