from bridge_r2 import *
import portfolio,roles
def finalize():
    freeze(targetdir,protocol())
    aux,data=meas.reader(targetdir)
    aux1=np.load(ref1/'paths.npz')
    ds=aux['dates'].tolist()
    np.testing.assert_array_equal(aux1['dates'],ds)
    npstore(targetdir,'evaluation',repairs=aux1['repairs'],sector=aux1['prices'].mean(1))
    def shock(held,capital):return tier.g.stress(held,tier.g.SEVERE,capital,tier.TABLE)
    table,curves,dates=portfolio.full(targetdir,shock)
    table.update(roles.cycles(source5,targetdir))
    table.update(sv.robust.analyze(dates,curves,keys,protocol()['parameters']['neighbors'],a.events))
    table['portfolio_rank']=table.pop('rb_folds')
    table['schedule']=meas.rows(source5/'folds.csv')
    for n,items in table.items():save(targetdir,n,items)
    finish(targetdir,dict(primary=K,secondary=A,paths=len(data),orders=False,forward=0,promotion=False,
        audit={p:digest(H/p)for p in ['roles.py','portfolio.py','seal6.py']}))
if __name__=='__main__':finalize()
