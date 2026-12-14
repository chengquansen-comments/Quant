from shares256 import np,pd,prices,Path,hashlib,et,read,write
def premium():
    b=Path(".local/soxx256.xls").read_bytes()
    assert hashlib.sha256(b).hexdigest()==read("r256/inputs.json")["SOXX"]["sha"]
    h=b.split(b'<ss:Worksheet ss:Name="Historical">')[1].split(b'</ss:Worksheet>')[0]
    r=et.fromstring(b'<ss:Worksheet xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">'+h+b'</ss:Worksheet>')
    rows=[[v.text for v in x.findall(".//{*}Data")] for x in r.findall(".//{*}Row")]
    raw=pd.DataFrame(rows[1:],columns=rows[0])
    raw.index=pd.to_datetime(raw["As Of"],format="%b %d, %Y")
    c=prices["SOXX"]
    nav=pd.to_numeric(raw.loc[c.index,"NAV per Share"])
    assert nav.gt(0).all()
    f=pd.DataFrame(dict(x=np.log(c/(3*nav)),price=np.log(c).diff(),nav=np.log(nav).diff()))
    f["delta"]=f.x.diff()
    assert (f.delta-f.price+f.nav).abs().max()<1e-13
    for k in ("price","nav","delta"):f["next_"+k]=f[k].shift(-1)
    return f
if __name__=="__main__":
    Path("r258").mkdir(exist_ok=True)
    f=premium()
    stats=[]
    print((f.loc["2024-03-06":"2024-03-08","x"]*1e4).to_string())
    write((f.loc["2024-03-06":"2024-03-08",["x","delta"]]*1e4).rename(columns={"x":"bps","delta":"change_bps"}).reset_index(),"r258/split.csv")
    for label,g in [("all",f.dropna()),*f.dropna().groupby(lambda t:t.year)]:
        for trim in (0,3):
            v=g.drop(g.x.abs().nlargest(trim).index)
            slope={k:v[k].cov(v.x)/v.x.var() for k in ["price","nav","delta","next_price","next_nav","next_delta"]}
            for prefix in ("","next_"):
                assert abs(slope[prefix+"price"]-slope[prefix+"nav"]-slope[prefix+"delta"])<1e-10
            stats.append(dict(year=label,n=len(v),excluded=trim,positive=v.x.gt(0).sum(),median_bps=v.x.median()*1e4,
                max_bps=v.x.abs().max()*1e4,max_day=v.x.abs().idxmax().date(),**slope))
    a=pd.DataFrame(stats)
    write(a,"r258/slopes.csv")
    print(a.head(2).to_string(index=False))
