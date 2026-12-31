import sys
sys.setrecursionlimit(4500)
from tools.soxs_template import z8_ms185em_review as rv
import numpy as np
q=np.arange(253,dtype=float)
marks=np.stack([np.exp(.001*q+.0005*np.sin(q)),np.exp(.001*q+.01*np.sin(q))],axis=1).tolist()
prev=dict(semi_base=1.,granted=[0.,0.],prevnom=[0.,0.],intention=[0.]*7,age_cut=[0.,0.],deferred=0.,recovering=False,next_v7=[0.]*3)
f=dict(held=[0.]*11,pending=[0.]*11,unboosted_core=[0.,.2,.2,0.,-.1,0.,0.],prior_core=[0.]*7,inventory_age=[0.]*7,day='2026-12-30',semi_base=1.4,semi_used=1.2,scale=1.075,third=[0.]*4,reserve=0.,third_limit=0.,brake=0.,sleeve_marks=marks)
z=rv.close(f,prev,75000.)
assert z['strategy']=='Z8.MS185EM@0.1.0'and not z['submission_approved'] and z['review_pending']
assert np.allclose(z['enhancement']['boost'],[1.05,1.])
for bad in [dict(scale=1.062114),dict(semi_used=1.4),dict(sleeve_marks=marks[:-1]),dict(prior_core=[0.1]+[0.]*6),dict(pending=[0.]*10+[.01])]:
 try:rv.close(dict(f,**bad),prev,75000.)
 except ValueError:pass
 else:raise AssertionError('invalid input accepted')
print('synthetic independent close and 5 denials OK')
