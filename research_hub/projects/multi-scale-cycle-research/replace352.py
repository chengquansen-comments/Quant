from calendar341 import build,np,pd,write,Path
def compare(d,period):
    out=[]
    before=d.y
    for label,frame in [("all",d),("announced",d[d.scheduled==1]),("on_time",d[(d.scheduled==1)&d.real]),
            ("missed",d[(d.scheduled==1)&~d.real]),("regular",d[d.scheduled==0]),("drop_false",d[(d.scheduled==0)|d.real])]:
        if frame.empty:continue
        for base,x in [("S","Sx"),("C","Cx"),("A","Sx"),("A","Cx")]:
            init=(frame[base]-frame.y)**2-(frame[x]-frame.y)**2
            for name,target in [("actual",frame.y),("fixed_two",frame.fixed_two)]:
                err=(frame[base]-target)**2
                gain=err-(frame[x]-target)**2
                component=2*(frame[x]-frame[base])*(target-frame.y)
                assert (gain-init-component).abs().max()<1e-11
                out.append(dict(period=period,label=label,n=len(frame),base=base,extended=x,kind=name,
                    skill=gain.sum()/err.sum(),sum_gain=gain.sum(),change=component.sum(),positive=gain.gt(0).sum()))
    return pd.DataFrame(out)
if __name__=="__main__":
    for n in (351,352):Path(f"r{n}").mkdir(exist_ok=True)
    cal=build()
    older=pd.read_csv(".local/r347-RATIOUSDT.csv",index_col=0,parse_dates=[0])
    z=pd.read_csv(".local/r350.csv",index_col=0,parse_dates=[0])
    y=pd.read_csv(".local/r349.csv",index_col=0,parse_dates=[0])
    assert y.loc[z.index,"y"].sub(z.y).abs().max()<1e-13
    a=compare(older.assign(real=cal.real,fixed_two=older.y),"early")
    b=compare(z.assign(real=cal.real,fixed_two=y.two),"late")
    write(b[b.label.isin(["all","announced","regular"])],"r351/paired.csv")
    write(pd.concat([a,b])[lambda t:t.kind.eq("actual")],"r352/contributions.csv")
    rows=[]
    for (state,actual),g in y.join(cal[["real"]]).groupby([y.event.fillna(-1),"real"]):
        for k in ["y","two"]:
            rows.append(dict(known_flag=state,actual=actual,composition=k,n=len(g),median=np.exp(g[k].median()),mean=np.exp(g[k]).mean()))
    write(pd.DataFrame(rows),"r352/known.csv")
    print(b[(b.extended=="Cx")&b.label.isin(["all","announced","missed","drop_false"])].round(5).to_string(index=False))
    print(pd.DataFrame(rows).round(4).to_string(index=False))
