"""Bind the follow-up analysis without touching the previous frozen tables."""
from fix03 import *
import measure,render,hashlib
from tools.soxs_template import z3_short_lots as tier
def finalize():
    wx.freeze(out,protocol())
    aux,data=getdata(out)
    def press(h,e):return tier.g.stress(h,tier.g.SEVERE,e,tier.TABLE)
    tables=jm.locally(measure.summarize,CASH=cash)(aux,data,joint,press)
    tables.update(robust.analyze(aux['dates'].tolist(),data,keys,neighbors,groups))
    for c in costs:
        for k,h in [(joint,cash),(base,cash0)]:
            for scenario in ('fixed','native'):
                p,q=[data[c,t,scenario] for t in [k,h]]
                for field in ('target','held'):
                    np.testing.assert_allclose(p[field],q[field],atol=1e-8)
                np.testing.assert_allclose(p['legs'][:,:2],q['legs'][:,:2],atol=1e-8)
    for name,rows in tables.items():
        buf=measure.asbytes(rows)
        file=out/(name+'.csv')
        if file.is_file():assert buf==file.read_bytes()
        else:wx.atomic_write(file,buf)
    wx.finish(out,dict(replays=len(data),primary=joint,independent_forward=0,orders_enabled=False,
        scripts={n:wx.digest(here/n)for n in ['measure.py','seal_fix.py','render.py','final_board.py']},
        recovery='固定共同需求分母，SW03相对原版与归还版逐日判断。',status='见过SW02的后续历史研究，禁止晋升'))
    print('verified',wx.verified(out),flush=True)
    from final_board import build
    build(st.out,out,wx.cat(out)/'SW02-SW03.html')
if __name__=='__main__':finalize()

