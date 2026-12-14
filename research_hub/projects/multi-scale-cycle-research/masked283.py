from activity281 import candles,pd,np,Path,write,scored
def simulate(c):
    assert not c.ETHUSDT_zero.any() and not c.BTCUSDT_zero.any()
    t=c.index.normalize()
    price=c.ETHUSDT-c.BTCUSDT
    start=(c.ETHUSDT_o-c.BTCUSDT_o).groupby(t).first()
    real=np.c_[start,price.values.reshape(-1,288)]
    frozen=real.copy()
    bad=c.ETHBTC_zero.values.reshape(-1,288)
    for j in range(288):
        frozen[bad[:,j],j+1]=frozen[bad[:,j],j]
    rv=lambda p:.5*np.log((np.diff(p,axis=1)**2).sum(axis=1))
    a=pd.DataFrame(dict(normal=rv(real),masked=rv(frozen),inactive=bad.any(1),
        terminal_error=np.abs(frozen[:,-1]-real[:,-1])),index=start.index)
    assert a[~a.inactive].normal.equals(a[~a.inactive].masked)
    assert np.max(abs(np.diff(frozen,axis=1).sum(1)-(frozen[:,-1]-real[:,0])))<1e-12
    return a
def analyze(a):
    out=[]
    for label in ["old","recent"]:
        z=scored("q",label).set_index("end").join(a)
        assert z.terminal_error.max()<1e-14
        for m in ("S","C"):
            for tag in ["full","weekend"]:
                v=z[m+tag]
                u=z[m]
                d=(u-z.normal)**2-(v-z.normal)**2
                change=2*(v-u)*(z.masked-z.normal)
                assert (change-((u-z.masked)**2-(v-z.masked)**2-d)).abs().max()<1e-13
                gap=d[z.inactive].mean()-d[~z.inactive].mean()
                for key,g in [("all",z),("inactive",z[z.inactive]),("complete",z[~z.inactive])]:
                    delta=change.loc[g.index].mean()
                    gain=lambda y:1-(v.loc[g.index]-y).pow(2).sum()/(u.loc[g.index]-y).pow(2).sum()
                    out.append(dict(period=label,model=m,tag=tag,group=key,n=len(g),mean_abs_shift=(g.normal-g.masked).abs().mean(),
                        max_shift=(g.normal-g.masked).abs().max(),original=gain(g.normal),held=gain(g.masked),
                        mechanical=delta,group_gap=gap,relative=delta/gap if gap else None))
    return pd.DataFrame(out)
if __name__=="__main__":
    a=analyze(simulate(candles()))
    write(a,"r283/mechanical.csv")
    print(a[a.model.eq("C")&a.tag.eq("full")].to_string(index=False))
