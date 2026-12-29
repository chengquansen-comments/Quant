"""Read-only public research interface for the multi-asset stage. No file or network access."""
import numpy as np
from .z8_jms100_daily import indications
from .z8_jms93_cycle import regimes
from .z8_jmt_features import bitcoin
from .z8_ms_kernel import decisions,brake

MODES={'MS01':(False,'half'),'MS02':(True,'half'),'MS03A':(False,'step'),'MS03B':(True,'step')}

def targets(tape, floors, days, bars, eligible_from, version):
    """Return daily BTC and member requests in caller order. This is not the account allocation."""
    tilt,pool=MODES[version]
    px={d:p for d,_,p,*_ in tape}
    inputs=[]
    for rows in bars:
        feat=indications(rows,px)
        if tilt:
            changes=np.diff(np.log([row[1]for row in rows]))
        for i,row in enumerate(rows):
            q=feat.get(row[0])
            if q is not None:
                q.pop('strength',None)
                if tilt and i>=10:
                    q['up10']=float(np.mean(np.maximum(changes[i-10:i],0.)**2)**.5)
        inputs.append(feat)
    return decisions(days,regimes(tape,floors,dict(sma=True)),bitcoin(tape),inputs,
                     eligible_from,tilt=tilt,pool=pool)

def v7_retention(nav):
    """A ceiling on the age multiplier. The original pressure checks still apply."""
    return 1.-brake(np.asarray(nav,float))
