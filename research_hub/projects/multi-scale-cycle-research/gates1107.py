"""IP-THRESHOLD-PREVIEW 1.0. Pre-release assumptions are never replaced by post-release levels."""
from preview1103 import numbers,firsts,original,point,pd,np,out,Path,file,root,url,sha256,json
def extract():
    dest=Path("r1104/registry.csv")
    r=pd.read_csv(dest if dest.exists() else root/"progress.csv")
    v=pd.read_csv("r1100/comparison.csv").query("status=='ok'").sort_values("day")
    headers=pd.read_csv("r1100/registry.csv").set_index("day").sha256
    states=pd.read_csv("r1101/trace.csv").query("variant=='warm'").set_index("day")
    dated=v.set_index("unit")
    assert r.release.iloc[0]=="2026-12-16" and r.release.tolist()[1:]==v.day.tolist()[::-1]
    daily=firsts()
    reference=json.loads(Path("r1103/preview.json").read_text())
    rows=[];missing=[]
    for row in r.itertuples():
        t=row.release;b=row.asof
        assert row.url==url(b) and (pd.Timestamp(t)-pd.Timestamp(b)).days==3
        if row.status!="ok":
            missing.append(dict(day=t,reason="missing_version"));continue
        assert sha256(file(b).read_bytes()).hexdigest()==row.sha256
        before=numbers(file(b),b)
        if t==reference["publication"]:
            assert row.sha256==reference["sha256"] and point(before,daily)==reference["pre"]
            continue
        e=pd.Period(t[:7])-1;old=str(e-1)
        if old not in dated.index or before.index.max()!=e-1:
            missing.append(dict(day=t,reason="no_adjacent_release",latest=str(before.index.max()),required=old))
            continue
        day0=dated.loc[old,"day"]
        for day in [t,day0]:assert sha256(original(day).read_bytes()).hexdigest()==headers[day]
        known=numbers(original(day0),day0)
        new=numbers(original(t),t)
        assert known.index.max()==e-1 and new.index.max()==e and day0<=b<t
        pub=daily[daily.issued<=b]
        assert len(pub)>=60 and (pub.month<=old).all()
        a=point(known,pub);x=point(before,pub);new_cut=point(new.iloc[:-1],pub)
        change=100*np.log(new[e]/new[e-1])
        growth=100*np.log(new[e]/new[e-3])
        assert abs(change-new_cut["threshold_log"]-growth)<1e-8
        prior=v[v.day<=b]
        state=states.loc[t]
        assert np.sign(growth)==state.sign_exact
        rounded=float(dated.loc[old,"cut_rounded"])
        old_emp=pub.rate.tail(60).lt(rounded).mean()
        rows.append(dict(day=t,prior=day0,asof=b,period=str(e),history_start=x["history_start"],history_end=x["history_end"],
            n_past=len(prior),threshold_initial=a["threshold_log"],threshold_pre=x["threshold_log"],threshold_final=new_cut["threshold_log"],
            threshold_rounded=rounded,update=x["threshold_log"]-a["threshold_log"],fresh=new_cut["threshold_log"]-x["threshold_log"],
            change=change,growth=growth,y=int(growth<0),state_before=state.prior_exact,classification=state.case_exact,
            first_alert=state.case_exact=="watch",confirmed=state.case_exact=="turn",
            corrected_move=int((growth<0)!=(change<x["threshold_log"])),
            zero=x["zero"],median=x["median_call"],initial=a["frequency"],updated=x["frequency"],
            rounded=old_emp,U=(prior.exact<0).mean(),neutral=.5))
    out(r,dest)
    out(pd.DataFrame(missing),"r1104/omissions.csv")
    d=pd.DataFrame(rows).sort_values("day").reset_index(drop=True)
    out(d,"r1105/observations.csv")
    return d
def run():
    d=extract()
    rows=[];calibration=[]
    for label,x in [("all",d),("at_least24",d[d.n_past>=24]),("clean",d[~d.day.str[:4].isin(["2020","2021"])]),
                   ("changed",d[d["update"].abs()>1e-7]),("positive_phase",d[d.state_before==1])]:
        if not len(x):continue
        for k in ["zero","median","rounded","initial","updated","U","neutral"]:
            y=x.y==1
            a=x[k]>.5
            rows.append(dict(subset=label,model=k,n=len(x),truth=y.mean(),mean=x[k].mean(),
                      brier=((x[k]-x.y)**2).mean(),tp=sum(y&a),tn=sum(~y&~a),fp=sum(~y&a),fn=sum(y&~a)))
            if k in ["updated","initial"]:
                for band,v in x.groupby(pd.cut(x[k],[0,.25,.5,.75,1],include_lowest=True),observed=True):
                    calibration.append(dict(subset=label,model=k,band=str(band),n=len(v),avg=v[k].mean(),rate=v.y.mean(),
                        exactly_zero=sum(v[k]==0),exactly_one=sum(v[k]==1)))
    out(pd.DataFrame(rows),"r1106/metrics.csv")
    out(pd.DataFrame(calibration),"r1106/calibration.csv")
    out(d[(d["update"].abs()>1e-7)|(d.corrected_move==1)],"r1107/affected.csv")
    print(len(d),len(d[d["update"].abs()>1e-7]),sum(d.corrected_move))
if __name__=="__main__":run()
