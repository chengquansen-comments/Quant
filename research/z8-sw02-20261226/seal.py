"""Seal measurements, including the prior failed protocol, via shared writers."""
from study_r2 import *
import measure,render,hashlib
from tools.soxs_template import z3_short_lots as tier
def metrics(root,primary=joint,family=keys,near=neighbors):
    aux,data=measure.getdata(root)
    def press(h,e):
        return tier.g.stress(h,tier.g.SEVERE,e,tier.TABLE)
    tables=measure.summarize(aux,data,primary,press)
    tables.update(robust.analyze(aux['dates'].tolist(),data,family,near,groups))
    return tables,data
def finalize():
    wx.freeze(out,protocol())
    tables,data=metrics(out)
    for c in costs:
        for k,h in [(joint,cash),(base,cash0)]:
            p,q=[data[c,t,'fixed'] for t in [k,h]]
            for field in ('target','held'):
                np.testing.assert_allclose(p[field],q[field],atol=1e-8)
            np.testing.assert_allclose(p['legs'][:,:2],q['legs'][:,:2],atol=1e-8)
    for name,rows in tables.items():
        buf=measure.asbytes(rows)
        file=out/(name+'.csv')
        if file.is_file():assert buf==file.read_bytes()
        else:wx.atomic_write(file,buf)
    wx.finish(out,dict(replays=len(data),primary=joint,independent_forward=0,orders_enabled=False,
        scripts={n:wx.digest(here/n)for n in ['measure.py','seal.py','render.py']},
        recovery='统一归还分母，按实际共同交易期验算。核心恢复和复利必须分别通过。',status='历史研究，禁止晋升'))
    print('verified',wx.verified(out),flush=True)
    render.render(out,wx.cat(out)/'SW02.html')
if __name__=='__main__':finalize()
