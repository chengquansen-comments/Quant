from study_r2 import *
import calculate as calc,view
from tools.soxs_template import z3_short_lots as tier
def main():
    wx.freeze(out,protocol())
    aux,data,log=calc.read(out)
    def stress(held,eq):return tier.g.stress(held,tier.g.SEVERE,eq,tier.TABLE)
    tab=calc.compute(aux,data,log,stress)
    tab.update(robust.analyze(aux['dates'].tolist(),data,family,neighbors,groups))
    for name,rr in tab.items():
        if not rr:raise ValueError(name)
        path=out/(name+'.csv')
        buf=calc.encode(rr)
        if path.is_file():assert path.read_bytes()==buf,name
        else:wx.atomic_write(path,buf)
    wx.finish(out,dict(primary=K,paths=len(data),forward=0,orders=False,auto_promote=False,
        audit={p:wx.digest(HOME/p) for p in ['seal.py','episodes.py','calculate.py','view.py']},
        note='权益和权重按原始账本重放，V7长窗为日级损益与目标代理。SV02原始开盘账本另列。'))
    print('verified',wx.verified(out))
    view.build(out,wx.cat(out)/'SV01.html')
if __name__=='__main__':main()

