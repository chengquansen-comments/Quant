from paper333 import pd,np,write,Path
def panels():
    d=pd.read_csv(".local/r334.csv")
    d=d[d.status.eq("matched")].copy()
    d["year"]=d.quarter.str[:4].astype(int)
    groups=[("all",d),("2007_2009",d[d.year<2010]),("2010_2019",d[d.year.between(2010,2019)]),
            ("2020_on",d[d.year>=2020]),("ex_two",d.drop(d.shock.abs().nlargest(2).index))]
    cells=[]
    overview=[]
    for name,a in groups:
        if a.empty:continue
        assert a.shock.notna().all()
        for indicator in ["short","finance","total","supply","demand"]:
            h=a.dropna(subset=[indicator,"shock"])
            if h.empty:continue
            xp,yp=h.shock,h[indicator]
            for i in [-1,0,1]:
                for j in [-1,0,1]:
                    g=h[np.sign(xp).eq(i)&np.sign(yp).eq(j)]
                    cells.append(dict(period=name,indicator=indicator,asset_relative=i,indicator_sign=j,n=len(g),years=g.year.nunique()))
            overview.append(dict(period=name,indicator=indicator,n=len(h),years=h.year.nunique(),
                corr=xp.corr(yp) if len(h)>2 and yp.nunique()>1 else None,
                same=(xp*yp).gt(0).sum(),opposite=(xp*yp).lt(0).sum(),zero=(xp*yp).eq(0).sum()))
    annual=[]
    for y,a in d.groupby("year"):
        s=a.shock.abs()
        annual.append(dict(year=y,n=len(a),positive=a.shock.gt(0).sum(),negative=a.shock.lt(0).sum(),
            first=a.quarter.iloc[0],last=a.quarter.iloc[-1],extreme=a.quarter[s.idxmax()],
            max_abs_log=s.max(),top_two=s.nlargest(2).sum()/s.sum(),
            signs_after_two=len(set(np.sign(a.shock.drop(s.nlargest(2).index)))) if len(a)>2 else None))
    return pd.DataFrame(cells),pd.DataFrame(overview),pd.DataFrame(annual)
if __name__=="__main__":
    Path("r335").mkdir(exist_ok=True)
    a,b,c=panels()
    write(a,"r335/signs.csv")
    write(b,"r335/comparison.csv")
    write(c,"r334/years.csv")
    print(b[b.period.isin(["all","ex_two"])].round(3).to_string(index=False))
    print(c.head(4).to_string(index=False))
