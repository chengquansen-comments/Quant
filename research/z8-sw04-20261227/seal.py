"""Seal a completed SW04 run. Does not write to earlier research runs."""
from study import *
import account, view
from tools.soxs_template import z3_short_lots as tier
def seal():
    wx.freeze(out,protocol())
    aux,data=account.read(out)
    def stress(held,eq):return tier.g.stress(held,tier.g.SEVERE,eq,tier.TABLE)
    tab=account.book_tables(aux,data,stress)
    tab.update(robust.analyze(aux['dates'].tolist(),data,keys,neighbors,groups))
    for name,rows in tab.items():
        assert len(rows),name
        buf=measure.asbytes(rows)
        file=out/(name+'.csv')
        if file.is_file():assert file.read_bytes()==buf,file
        else:wx.atomic_write(file,buf)
    wx.finish(out,dict(primary=joint,paths=len(data),new_paths=sum(r['source']=='SW04' for r in wx.read_json(out/'index.json')),
        base=base,costs=costs,independent_forward=0,orders=False,promotion=False,
        audit={n:wx.digest(HOME/n) for n in ['account.py','view.py','seal.py','causes.py','bounds.py']},
        recovery='沿用目标与库存逐日无恶化要求。主窗V7为目标代理。下界为冻结当前旧仓的单日乐观检查。'))
    print('verified',wx.verified(out))
    view.build(out,wx.cat(out)/'SW04.html')
if __name__=='__main__':seal()

