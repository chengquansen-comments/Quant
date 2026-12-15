"""US growth and GDP prices. Quarterly vintage calendars, no imputation."""
from macro413 import root,write,hashlib,json,pd,np,Path
V=pd.period_range("1965Q4","2026Q4",freq="Q")
def load():
    frames=[]
    hashes={}
    for prefix,name in [("ROUTPUT","ROUTPUTQvQd.xlsx"),("P","p414.xlsx")]:
        path=root/name
        sha=hashlib.sha256(path.read_bytes()).hexdigest()
        if prefix=="ROUTPUT":assert sha==json.loads(Path("r411/inputs.json").read_bytes())[name]["sha256"]
        hashes[prefix]=dict(file=name,sha256=sha,url="https://www.philadelphiafed.org/-/media/FRBP/Assets/Surveys-And-Data/real-time-data/data-files/xlsx/"+prefix+"QvQd.xlsx")
        a=pd.read_excel(path,index_col=0)
        assert list(a)==[prefix+str(q)[2:] for q in V]
        a.columns=V
        a.index=pd.PeriodIndex(a.index.str.replace(":",""),freq="Q")
        assert a.index.equals(pd.period_range("1947Q1","2026Q3",freq="Q"))
        assert (a.dropna(how="all").min()>0).all()
        for q in V:assert a[q].last_valid_index()<q
        frames.append(a)
    f=Path("r414/inputs.json")
    if f.exists():assert json.loads(f.read_bytes())==hashes
    else:f.write_text(json.dumps(hashes,indent=2)+"\n",encoding="utf8")
    return frames
def state(d):
    return "".join("+" if a>0 else "-" if a<0 else "0" for a in [d["g"],d["p"]])
def calc(frames,vintage,end):
    d={}
    for key,frame in zip(["g","p"],frames):
        series=frame.loc[end-4:end,vintage]
        if len(series)!=5 or series.isna().any():return {}
        a,b,c=series.iloc[[0,2,4]]
        past=100*((b/a)**2-1)
        now=100*((c/b)**2-1)
        d.update({key+"_prior":past,key+"_recent":now,key:now-past})
    d["state"]=state(d)
    return d
def measure():
    data=load()
    rows=[]
    for v in V:
        a=calc(data,v,v-1)
        b=calc(data,V[-1],v-1)
        rows.append(dict(vintage=v,end=v-1,status="missing" if not a else "ongoing" if v==V[-1] else "history",
                **a,**{"updated_"+k:val for k,val in b.items()}))
    f=pd.DataFrame(rows).set_index("vintage")
    write(f.reset_index(),"r414/quarterly.csv")
    return f
def samples(f):
    f=f.loc[f.status.eq("history")]
    return {"full":f,"since1992":f[f.end>=pd.Period("1992Q1")],
            "ex2020":f[(f.end<pd.Period("2020Q1"))|(f.end>pd.Period("2021Q4"))]}
def compare(samples):
    rows=[]
    for label,g in samples.items():
        for col in ["g","p","state"]:
            a,b=g[col],g["updated_"+col]
            mask=a.ne(b) if col=="state" else np.sign(a)!=np.sign(b)
            r=dict(sample=label,axis=col,n=len(a),changed=mask.sum(),fraction=mask.mean())
            if col!="state":
                gap=abs(a-b)
                r.update(median_flipped=abs(a[mask]).median(),median_kept=abs(a[~mask]).median(),
                    largest_change=gap.max(),largest_end=g.end.at[gap.idxmax()])
            rows.append(r)
    write(pd.DataFrame(rows),"r415/revision.csv")
def transitions(samples):
    rows=[]
    for label,g in samples.items():
        pair=g.state.reindex(V)
        states=sorted(g.state.unique())
        for s in states:
            ok=pair.eq(s)
            nxt=pair.shift(-1)[ok].dropna()
            runs=(ok&~ok.shift(fill_value=False)).sum()
            for t in states:
                m=nxt[nxt==t]
                rows.append(dict(sample=label,origin=s,next=t,n=ok.sum(),runs=runs,
                    pairs=len(nxt),count=len(m),frequency=len(m)/len(nxt) if len(nxt) else None,
                    years=(m.index-1).year.nunique()))
    z=pd.DataFrame(rows)
    write(z,"r416/transitions.csv")
    return z
if __name__=="__main__":
    for i in range(414,417):Path(f"r{i}").mkdir(exist_ok=True)
    f=measure()
    print(f[f.status.ne("history")].iloc[:,:9].tail(10))
    g=samples(f)
    compare(g)
    r=transitions(g)
    print(r[(r["sample"]=="full")].to_string(index=False))
