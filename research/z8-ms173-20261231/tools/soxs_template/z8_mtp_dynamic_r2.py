"""Scale at the instant of each decision for continuous nested paths."""
from .z8_mtp_core_r1 import *
class ClockScale:
    __array_priority__=10000
    def __init__(self,scales):
        self.values=np.asarray(scales,float)
        assert self.values.shape==(1300,) and all(u in beta for u in self.values)
        self.turnlog=[];self.calls=[]
    def at(self,i):return float(self.values[i])
    def __mul__(self,other):return np.multiply(self,other)
    def __rmul__(self,other):return np.multiply(other,self)
    def __array_ufunc__(self,func,method,*inputs,**kw):
        assert func==np.multiply and method=='__call__',(func,method)
        other=next(v for v in inputs if v is not self)
        assert isinstance(other,np.ndarray)and len(other)in (1300,1301),type(other)
        self.calls.append((other.shape,bool('out'in kw)))
        scale=self.values if len(other)==1300 else np.r_[self.values,self.values[-1]]
        if other.ndim==2:
            if 'out' in kw:self.before=other.copy()
            scale=scale[:,None]
        v=np.multiply(other,scale,**kw)
        if other.ndim==1 and 'out'not in kw:
            assert len(v)==1300 and len(self.correction)==1300
            v[1:]+=self.correction[:-1]
        if other.ndim==2 and 'out'not in kw:
            # Restore the original gross-turn benchmark in each period's own units.
            assert other.shape==(1301,3)
            d=np.abs(np.diff(v,axis=0)).sum(1)-scale[1:,0]*np.abs(np.diff(other,axis=0)).sum(1)
            self.correction=d if np.ptp(self.values)>0 else np.zeros(1300)
            self.turnlog.append(np.sum(np.abs(d)))
        return v
def timed(c,lab,seq,scales):
    obj=ClockScale(scales)
    raw=inspect.getsource
    def adjust(fn):
        code=raw(fn)
        if fn is a.adapter0.late:
            assert code.count('*leverage*initial')==2
            code=code.replace('*leverage*initial','*leverage.at(i)*initial')
        return code
    with patch.object(inspect,'getsource',adjust):
        x,t,m=branch(c,lab,obj,route=seq)
    assert obj.turnlog and len(obj.calls)%4==0,obj.calls
    return x,t,m
