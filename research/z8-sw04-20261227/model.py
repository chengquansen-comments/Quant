"""SW04: daily reserve release and an observation period before funding the next asset."""
from pathlib import Path
import sys
HOME=Path(__file__).resolve().parent
UP=HOME.with_name('z8-sw02-20261226')
sys.path.insert(0,str(UP))
from fix03 import *
import fix03 as prior
import strategy_r2 as s
import measure
out=R/'z8-sw04_20261227'
def sid(name):return 'Z8.SW04-'+name+'@0.1.0'
joint,blank,water,wood,oldpool,cash,now,flat=[sid(x) for x in ('confirm5','exit-first','release5','paper5','six','cash','instant','no-idle')]
cash3=sid('delay-cash03')
neighbors=[sid(x)for x in ('look4','look6','keep3','keep7')]
# periods of release memory; daily positive confirmations; continuous spare history; gas eligible
rules={joint:(5,5,5,1),blank:(0,0,0,0),water:(5,0,0,0),wood:(0,5,5,1),oldpool:(5,5,5,0),
       now:(1,5,5,1),flat:(-1,0,0,0)}
rules.update(dict(zip(neighbors,[(5,4,5,1),(5,6,5,1),(3,5,5,1),(7,5,5,1)])))
keys=[base,*rules,*prior.keys[1:]]
controls=[base,joint,cash,cash0,no,prior.joint]
@lru_cache(None)
def observation(sub,ext):
    ds,px,*_=prices(sub)
    return qualify(signal(ds,px,ext)[0],leaders(sub))
def qualify(lead,incumbent):
    streak=0;last=-1;weak=0;history=[]
    for row,inc in zip(lead,incumbent):
        j,_,_,z,u,v=row
        if j<0 or j==inc:j=-1
        if j!=last:streak=weak=0
        if j<0:streak=weak=0
        elif z>0:streak+=1;weak=0
        else:weak+=1;streak=0
        history.append([int(j),streak,weak,z,u,v])
        last=j
    return np.asarray(history)

class Fund(prior.Nursery):
    def __init__(self,*args):
        super().__init__(*args)
        self.free=[]
    def rule(self,i):return rules.get(self.series[self.offset+i])
    def ceiling(self,i,cap):
        if self.rule(i) is None:return super().ceiling(i,cap)
        return cap
    def returned(self,i):
        n=self.rule(i)[0]
        if n==-1:return 1.
        t=i+self.offset
        return max((self.call[t-a]*(n-a)/n for a in range(min(n,i+1))),default=0.)
    def select(self,i,old,cap,B,feature):
        rule=self.rule(i)
        if rule is None:
            self.free.append(0.)
            return super().select(i,old,cap,B,feature)
        _,k,h,ext=rule
        prev=np.asarray(old)
        raw=np.zeros(len(old))
        raw[:6]=du.guard.goals(old[:6],cap,B,feature)
        pace=.025 if self.last<=1.e-10 else .05
        left=max(0.,pace-np.maximum(raw-prev,0.).sum())
        t=self.offset+i
        row=observation(self.sub,ext)[t]
        j,streak,weak,z,u,v=row;j=int(j)
        # A single envelope for the incumbent, remaining stock, and the new trial.
        # Only the amount beyond already-held inventory can finance a new buy.
        inactive=np.maximum(prev,raw)
        holding=0.
        if k and j>=0:
            assert j!=leaders(self.sub)[t] and raw[j]<=1.e-10
            holding=prev[j]
        room=max(0.,cap-(inactive.sum()-holding)-self.returned(i))
        self.free.append(room if k else 0.)
        if k and j>=0:
            stable=min(self.free[-h:]) if len(self.free)>=h else 0.
            # A zero watch grade never opens an order. The old quantity can run down.
            limit=0.
            if streak>=k and u>0:limit=.005
            if streak>=2*k and u>0 and v>0:limit=.025
            if limit>0:
                aim=min(limit,holding+(.005 if holding<1.e-10 else .01))
            else:
                aim=max(0.,holding-.01) if weak<2 else 0.
            if self.call[t]>1.e-10:aim=min(aim,holding)
            raw[j]=min(aim,room,holding+left,max(holding,stable))
            if raw[j]>holding+1.e-10:
                assert streak>=k and u>0 and self.call[t]<=1.e-10
                assert np.maximum(raw,prev).sum()+self.returned(i)<=cap+1.e-9
                assert np.maximum(raw-prev,0.).sum()<=pace+1.e-9
        if np.any(prev>raw+1.e-10):raw=np.minimum(prev,raw)
        return raw.tolist()
    def idle(self,i,x):
        if self.rule(i) is None:return super().idle(i,x)
        if self.lag and i==0:return x
        return max(0.,x-self.returned(i-self.lag))

def playback(c,k,tag,mode,sch,subs,ref):
    # In the legacy delay run the overlay reads yesterday's 351 request. The
    # paired cash path uses today's actual reserve and that effective request.
    late=tag in ('delay','lag1')
    if late and ref is not None:
        ref=ref.copy();ref[:,1:3]=np.vstack((np.zeros((1,2)),ref[:-1,1:3]))
    case='delay' if late else tag if tag in shocks else 'normal'
    args=dict(Policy=Fund,sleeve=priority_sleeve,joint=joint,wood=wood,
              neighbors=tuple(t for t in rules if t!=oldpool),cash=cash if k!=cash3 else cash3)
    if tag=='lag1':
        # Control for the second lag in quote classification. V7 net path is unchanged.
        engine=s.private_fn(jm.engine,[('delayed=late','delayed=False')])
        args['jm']=NS(**(vars(jm)|dict(engine=engine)))
    return jm.locally(s.run,**args)(c,k,case,sch,subs,mode,ref)

