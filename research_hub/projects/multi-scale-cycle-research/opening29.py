from signals21 import pd,np,Path,write,connect,lock,direct,json
def bars():
    d=connect("bars")
    a=d.sql("""select session,open,high,close from bars where source='alpaca' and symbol='SOXS'
      and market='us_equity' and interval='1d' and adjustment='split' and quality='PASS'
      order by session""").df().drop_duplicates()
    a["day"]=pd.to_datetime(a.pop("session"))
    a=a.set_index("day")
    assert a.index.is_unique and a.open.gt(0).all() and a.high.ge(a.open).all()
    b=pd.read_csv(".local/soxs.csv",index_col=0,parse_dates=[0])
    assert b.equals(a[["high","close"]])
    lock(a,"r29/input.json")
    return a
def touch(a,rate):
    fee=(a.close.shift()*a.index.to_series().diff().dt.days*rate/365).fillna(0).cumsum()
    t=pd.DataFrame(index=a.index[:-5])
    t["first"]=0
    t["at_open"]=False
    for j in range(1,6):
        threshold=(a.close*1.15-(fee.shift(-j)-fee))/1.00036
        hit=(a.high.shift(-j)>=threshold).reindex(t.index)&t["first"].eq(0)
        t.loc[hit,"first"]=j
        t.loc[hit,"at_open"]=(a.open.shift(-j)>=threshold).reindex(t.index)[hit]
    return t
if __name__=="__main__":
    Path("r29").mkdir(exist_ok=True)
    y,_=direct()
    a=bars()
    rows=[]
    for ref in json.loads(Path("r06/labels.json").read_bytes()):
        t=touch(a,ref["apr"])
        assert (t["first"]>0).sum()==ref["events"]
        if ref["apr"]==.05:
            assert (t["first"]>0).equals(y.dropna().eq(1))
        def record(group,g):
            x=g["first"]
            rows.append(dict(apr=ref["apr"],group=group,n=len(g),events=x.gt(0).sum(),open=g.at_open.sum(),
                day1=x.eq(1).sum(),day1_open=(g.at_open&x.eq(1)).sum(),later=x.gt(1).sum(),
                later_open=(g.at_open&x.gt(1)).sum(),high_only=(x.gt(0)&~g.at_open).sum()))
        record("all",t)
        for j in range(5):
            record("phase"+str(j),t.iloc[j::5])
        for year,g in t.groupby(t.index.year):
            record(str(year),g)
    b=pd.DataFrame(rows)
    write(b,"r29/touch.csv")
    print(b[b.group=="all"].to_string(index=False))
