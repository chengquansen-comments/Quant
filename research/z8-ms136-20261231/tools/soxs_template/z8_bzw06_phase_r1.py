"""Reconcile BNO open with BNO signal peak; measure BZ separately. Decisions frozen."""
from .z8_bzw06_phase import *
from . import z8_bzw06_phase as prev
decomp=home/'01-phase-r1'
def corrected():
 if (decomp/'results.json').exists():verify(decomp);return
 spec(decomp,'BZW06-07-r1',dict(correct='Supersedes initial openDD only. Signal drawdown in BNO ETF units, actual BZ opening relative to BZ mark on that very same signal peak. No mixed dollar levels. No change to decisions, features or crossings.'),[prep,prev.decomp],__file__)
 p=market();f=np.load(feature);op=f['op'];idx={day:i for i,day in enumerate(p.days)}
 rows=readtab(prev.decomp,'breaches')
 for r in rows:
  r['bzMove']=''
  if r['asset']=='BNO'and r['earliest'] and r['earliest']>='2026-04-01':
   k=idx[r['earliest']];i=idx[r['peak']]
   r['openDD']=1-op[k-p.lo-109,3]/p.cl[i,3]
   if i>=p.tr:r['bzMove']=p.op[k,3]/p.px[i,3]-1
  if r['earliest']:assert abs(float(r['openDD']))<1.
 for n in ['features','detection','changes']:atomic_write(decomp/(n+'.csv'),(prev.decomp/(n+'.csv')).read_bytes())
 write(decomp,'breaches',rows);complete(decomp,signal_unchanged=True)
if __name__=='__main__':corrected()

