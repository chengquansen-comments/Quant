from screen import *

def direct():
    p=Path(".local/soxs.csv")
    assert hashlib.sha256(p.read_bytes()).hexdigest()==Path("soxs.sha256").read_text().strip()
    a=pd.read_csv(p,index_col=0,parse_dates=[0])
    prices["inverse"]=1/a.close
    interest=(a.close.shift()*a.index.to_series().diff().dt.days*.05/365).fillna(0).cumsum()
    peak=(a.high*1.00036+interest).rolling(5).max().shift(-5)
    y=((peak-interest)>=a.close*1.15).astype(float).where(peak.notna())
    soxx=prices["SOXX"]
    g=np.log(soxx).diff()
    assert int(y.sum())==json.loads(Path("r06/labels.json").read_bytes())[1]["events"]
    factors=dict(excursion=np.log(a.high/a.close).rolling(21).mean(),
                 sector_down=g.clip(upper=0).pow(2).rolling(30).mean().pow(.5),
                 tracking=np.log(a.close).diff().rolling(21).corr(g))
    return y,factors

if __name__=="__main__":
    y,factors=direct()
    rows,years=[],[]
    for key,x in factors.items():
        df,h=panel("inverse",x)
        df["y"]=y
        z=walk(df,stop="2023")
        z.to_csv(".local/r07-"+key+".csv",lineterminator="\n")
        a,annual=metrics(z)
        a["pass_screen"]=bool(a["pass_screen"] and a["X"]<a["Down"])
        rows.append(dict(id=key,asset="SOXS",h=h,**a))
        years.append(annual.rename(key))
    Path("r07").mkdir(exist_ok=True)
    for name,data in [("scores",pd.DataFrame(rows)),("annual",pd.DataFrame(years).rename_axis("id").reset_index())]:
        print(data.to_string(index=False))
        data.to_csv("r07/"+name+".csv",index=False,float_format="%.10g",lineterminator="\n")
