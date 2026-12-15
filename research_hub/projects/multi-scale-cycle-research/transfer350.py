from validate347 import inputs,share,forecast,assess,Path,write,pd,np,put
from baseline348 import compare,means
if __name__=="__main__":
    Path("r350").mkdir(exist_ok=True)
    cal,dates,values=inputs()
    k="RATIOUSDT"
    y=share(dates,values[2])
    ref=pd.read_csv(".local/r347-RATIOUSDT.csv",index_col=0,parse_dates=[0])
    old=forecast(k,y,cal)
    keys=["y","scheduled","S","C","Sx","Cx","U","W","A","H"]
    assert old.index.equals(ref.index) and (old[keys]-ref[keys]).abs().max().max()<1e-12
    new=pd.read_csv(".local/r349.csv",index_col=0,parse_dates=[0])
    assert old.index.max()<new.index.min()
    joined=forecast(k,pd.concat([y,new.y]),cal,False)
    assert (joined.loc[ref.index,keys]-ref[keys]).abs().max().max()<1e-12
    z=joined[~joined.two]
    assert z.index.equals(new.dropna().index) and z.scheduled.eq(new.loc[z.index,"event"]).all()
    z.to_csv(".local/r350.csv",index_label="day")
    result=assess(z)
    assert result["status"]=="BLOCKED"
    result["original_freeze"]=result.pop("freeze")
    result["transfer_freeze"]="7a6f460c7d0ec2d7749ee366b7ef27e4d4405497"
    put("r350/results.json",result)
    a=compare(z,False)
    write(a,"r350/versus_mean.csv")
    b=means(z)
    write(b,"r350/groups.csv")
    print(result["n"],result["meetings"],result["status"],result["failures"])
    for m in ["S","C"]:print(m,result["tests"][m+"_28"],result["tests"][m+"_3"]["skill"])
    print(a.round(5).to_string(index=False))
