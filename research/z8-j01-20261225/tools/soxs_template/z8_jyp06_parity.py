"""Parity audit of the pre-age handoff against the unchanged JYP06 research replay."""
from . import z8_jyp_lock as sim
from . import z8_jyp06_review as book
import numpy as np


def verify_case(case):
    previous=dict(hair=0.,sign=0,deferred=0.,up=0,age_cut=[0.,0.])
    checks=[]
    class Probe(sim.Valve):
        def start(self,i,total,snap,common):
            self.ages=snap[3].tolist()
            super().start(i,total,snap,common)

        def account(self,universe,q,wanted,cl,eq):
            super().account(universe,q,wanted,cl,eq)
            self.old3=[q.get(s,0)*cl[s]/eq for s in universe]
            self.new3=[wanted[s]*cl[s]/eq for s in universe]
            # The live six-name basket omits inactive research-only slots.
            assert not any(self.old3[6:]+self.new3[6:])

        def apply(self,i,raw,share,r,common,fv):
            nonlocal previous
            held=np.r_[self.pos,self.old3[:6]]
            pending=np.r_[self.pending,np.zeros(6)]
            frame=dict(strategy=book.ID,day=sim.d34[i],modules=book.SLEEVES,cost='main',
                       stage='post_allocation_pre_age',reconciled=True,assets=list(book.account.ASSETS),
                       pre_age_core=raw.tolist(),prior_core=self.carry5.tolist(),inventory_age=self.ages,
                       third=np.array(self.new3[:6]).tolist(),reserve=1.-share,third_limit=float(r['ceiling_trade']),
                       account=dict(held=(held*sim.size).tolist(),pending=(pending*sim.size).tolist(),equity=sim.size))
            check=book.calculate(frame,previous)
            previous=check['state']
            ratio=super().apply(i,raw,share,r,common,fv)
            np.testing.assert_allclose(check['core'],common*share,atol=1.e-10,rtol=1.e-10,err_msg=frame['day'])
            np.testing.assert_allclose([check['pressure_before'],check['pressure_after']],self.rec[-1][1:3],atol=1.e-10)
            checks.append(check['core'])
            return ratio
    x=sim.d.locally(sim.sim5,Valve=Probe)('main','JYP06',case)
    np.testing.assert_allclose(x['nav'],sim.read5('main','JYP06',case)['nav'],rtol=1.e-10)
    return len(checks)


if __name__=='__main__':
    sim.boot()
    print('third',sim.j.names,flush=True)
    for case in ['normal','stuck','half']:
        print(case,verify_case(case),flush=True)

