"""MS190–193. Closed-day requests only. No persistent or external inputs."""
import numpy as np
GROUPS=(('190P','190W'),('191G','191WG'),('192F','192WF','192A'),('193S','193L'))
RULES=dict(zip(sum(GROUPS,()),('P','W','G','WG','F','WF','WGF','WGS','L')))
TEXT=['仅回收未承诺现金','再限制第三仓新增','加密已减部分抵扣额外缓冲','收回与抵扣联合','势能确认后分步恢复','限制第三仓并分步恢复','三项联合','复用原增量状态统一恢复与抵扣','只用一个比例协调第三仓新增与缓冲']
def proposals(native,mother,states,cushion,code,strength=1.):
    # Input is pre-overlay authorized requests. Keep BTC and the approved component set untouched.
    w=mother.copy()
    size=native[:,1:].sum(1);before=w[:,1:].sum(1)
    r=np.zeros(len(size));prev=0.
    if 'F'in code:
        for i in range(len(size)):
            goal=np.clip(states[i,0],0.,1.)
            prev=prev+np.clip(goal-prev,-.25,.125) if before[i]>0 and size[i]>0 else 0.
            r[i]=prev
    elif 'S'in code:r=states[:,2].copy()
    # Only replace a missing part of the original authorized amount in that component.
    missing=np.maximum(0.,size-before)
    slots=np.maximum(0.,native[:,1:]-w[:,1:])*(w[:,1:]>0.)
    room=slots.sum(1)
    repair=np.minimum(1.,strength*r)*np.minimum(missing,room)
    w[:,1:]+=slots*np.divide(repair,room,out=np.zeros_like(room),where=room>1.e-12)[:,None]
    gap=np.maximum(0.,size-w[:,1:].sum(1))
    ratio=np.minimum(1.,strength*np.divide(gap,size,out=np.zeros_like(size),where=size>1.e-12))
    guard=cushion.copy()
    if 'G'in code:guard=np.maximum(0.,guard-ratio)
    if code=='L':guard*=1.-ratio
    assert np.array_equal(w[:,0],native[:,0]) and not np.any(w[mother==0.])
    assert np.all(w[:,1:]<=np.maximum(native[:,1:],mother[:,1:])+1.e-10)
    assert np.all((guard>=0.)&(guard<=cushion+1.e-12))
    return w,guard,np.stack((gap*strength,ratio,repair,r),1)
def park(proposed,held,cap,total,amount,ratio,code):
    if proposed<=held or ('W'not in code and code!='L'):return proposed
    if code=='L':return held+(proposed-held)*(1.-ratio)
    return held+min(proposed-held,max(0.,cap-total-amount))
def uncommitted(free,amount,code):
    # No release of initial buffer, actual assets, or committed principal.
    return free-min(.05,amount,max(0.,free-.025)) if 'W'in code or 'P'in code else free
