"""SPF microdata matched within forecaster and fixed target year. Write only aggregates."""
from ecb1523 import pd,np,out,get,fields
def rows():
    x,check,d=get()
    assert check.common.sum()==check.n.sum()==len(x)
    d=d.dropna(subset=["publication_date"]).set_index("period")
    book={(p,k,int(y)):a.set_index("id").value for (p,k,y),a in x.groupby(["period","axis","year"])}
    changes=[];joint=[];missing=[]
    for label,stamp in d.iterrows():
        q=pd.Period(label);old=str(q-1)
        if old not in d.index:continue
        assert d.at[old,"publication_date"]<stamp.publication_date
        for tenor in [0,1]:
            year=q.year+tenor;old_y=(q-1).year+tenor
            info=dict(period=label,day=stamp.publication_date,previous=d.at[old,"publication_date"],tenor=tenor,year=year,rolled=old_y!=year)
            aligned={}
            for key in fields:
                after=book.get((label,key,year))
                before=book.get((old,key,year))
                prior=book.get((old,key,old_y))
                if before is None or after is None or prior is None:
                    missing.append(dict(**info,axis=key,why="missing_target"));continue
                ids=after.index.intersection(before.index)
                assert len(ids)>=5
                earlier=before.loc[ids];latest=after.loc[ids];diff=latest-earlier
                aligned[key]=diff
                exit_gap=earlier.mean()-before.mean()
                within=diff.mean()
                enter_gap=after.mean()-latest.mean()
                fixed=after.mean()-before.mean()
                roll=before.mean()-prior.mean()
                raw=after.mean()-prior.mean()
                assert abs(raw-roll-fixed)<1e-10 and abs(fixed-exit_gap-within-enter_gap)<1e-10
                changes.append(dict(**info,axis=key,n0=len(before),n1=len(after),kept=len(ids),n_enter=len(after)-len(ids),
                      n_exit=len(before)-len(ids),prior_mean=prior.mean(),old=before.mean(),new=after.mean(),
                      raw=raw,roll=roll,fixed=fixed,exits=exit_gap,within=within,entries=enter_gap,composition=exit_gap+enter_gap,
                      roll_flip=fixed*raw<-1e-12,people_flip=fixed*within<-1e-12,raise_count=(diff>1e-9).sum(),
                      lower_count=(diff<-1e-9).sum(),flat=(diff.abs()<=1e-9).sum(),breadth=(np.sign(diff)).mean(),
                      median=diff.median(),sd=diff.std(ddof=0),abs_mean=diff.abs().mean()))
            if len(aligned)==2:
                g=pd.concat(aligned,axis=1,join="inner")
                assert len(g)>=5
                i=g.RGDP;p=g.HICP
                joint.append(dict(**info,n=len(g),growth=i.mean(),inflation=p.mean(),
                        both_up=((i>0)&(p>0)).sum(),both_down=((i<0)&(p<0)).sum(),
                        growth_up=((i>0)&(p<0)).sum(),growth_down=((i<0)&(p>0)).sum(),
                        tie=((i==0)|(p==0)).sum(),corr=i.corr(p) if i.std()>1e-12 and p.std()>1e-12 else np.nan))
    a=pd.DataFrame(changes);q=pd.DataFrame(joint)
    out(a,"r1524/revisions.csv")
    out(pd.DataFrame(missing),"r1524/missing.csv")
    t=a.groupby(["axis","tenor","rolled"]).agg(n=("period","size"),median_n=("kept","median"),least=("kept","min"),
              roll_flips=("roll_flip","sum"),sample_flips=("people_flip","sum"),abs_roll=("roll",lambda s:s.abs().mean()),
              abs_sample=("composition",lambda s:s.abs().mean()),abs_within=("within",lambda s:s.abs().mean())).reset_index()
    out(t,"r1525/effects.csv")
    assert (q[["both_up","both_down","growth_up","growth_down","tie"]].sum(axis=1)==q.n).all()
    out(q,"r1526/two_topics.csv")
    print(t.round(4).to_string(index=False))
    return a,q
def run():
    a,q=rows()
    dates=pd.read_csv("r1523/timing.csv")
    z=q.merge(dates[["period","start_date","end_date","delay","resolved","loan_lead","before_deadline","policy_between"]],on="period")
    z["type"]=np.select([z.resolved.isna(),z.before_deadline,z.loan_lead.eq(0)],["no_date","before_survey_end","same_publication"],default="later_than_survey")
    out(z,"r1527/overlap.csv")
    out(z.groupby(["tenor","type"]).agg(n=("day","size"),median_delay=("delay","median"),growth_up=("growth",lambda v:v.gt(0).sum()),
            inflation_up=("inflation",lambda v:v.gt(0).sum()),policy=("policy_between",lambda v:v.gt(0).sum())).reset_index(),"r1527/summary.csv")
if __name__=="__main__":run()
