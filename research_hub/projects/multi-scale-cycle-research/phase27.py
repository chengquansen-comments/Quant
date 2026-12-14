from participation24 import pd, np, evaluate, inventory, frame, write, Path
def measure(seg,phase,g):
    a=g[["B","X","Down","EWMA"]].sub(g.y,axis=0).pow(2)
    gain=(a.B-a.X).sort_values(ascending=False)
    tail=a.drop(index=gain.index[:2])
    return dict(segment=seg,position=phase,n=len(g),events=int(g.y.sum()),
        skill=1-a.X.sum()/a.B.sum(),vs_Down=1-a.X.sum()/a.Down.sum(),vs_EWMA=1-a.X.sum()/a.EWMA.sum(),
        worst_delete=1-((a.X.sum()-a.X)/(a.B.sum()-a.B)).max(),
        remove_two=1-tail.X.sum()/tail.B.sum(),largest=str(gain.index[0].date()))
z=inventory()
df,h=frame("SOXS",z.growth,z.trend)
a=evaluate(df,"2020-07","2027")
rows=[]
for name,g in [("early",a[a.end<"2024"]),("late",a.loc["2024":])]:
    q=g.index.to_period("Q")
    head=g.groupby(q).head(1)
    if name=="early":
        old=pd.read_csv(".local/r26-SOXS.csv",index_col=0,parse_dates=[0])
        assert old.index.equals(head.index) and np.allclose(old.X,head.X)
    rows.append(measure(name,"all_first",head))
    u=g[g.groupby(q).y.transform("size")>=20]
    ix=u.groupby(u.index.to_period("Q")).cumcount()
    for j in range(20):
        rows.append(measure(name,j+1,u[ix==j]))
out=pd.DataFrame(rows)
Path("r27").mkdir(exist_ok=True)
write(out,"r27/positions.csv")
for n,g in out.groupby("segment"):
    print(n,g.iloc[0].to_dict())
    s=g.iloc[1:]
    print(len(s),s.n.min(),s.skill.median(),(s.skill>0).sum(),(s.remove_two>0).sum(),s.iloc[0].skill)
