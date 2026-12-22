"""Directional K from completed observations, with a cost-aware convex objective."""
from dataclasses import dataclass
import numpy as np

VERSION = "FH-DUAL-K@1.0.1"
HORIZON = 5
NATURAL = {"SOXS":4., "GLD":0., "SLV":0., "RATIO":0.}
MODELS = {
    "dual":("all",756,1.,1.),
    "pooled":("pooled",756,1.,1.),
    "time":("time",756,1.,1.),
    "total":("total",756,1.,1.),
    "only_up_vol":("up",756,1.,1.),
    "only_down_vol":("down",756,1.,1.),
    "no_change":("static",756,1.,1.),
    "no_long":("short",756,1.,1.),
    "no_friction":("gross",756,1.,1.),
    "raw":("raw",756,1.,1.),
    "narrow":("all",756,.75,1.),
    "wide":("all",756,1.25,1.),
    "less_penalty":("all",756,1.,.75),
    "more_penalty":("all",756,1.,1.25),
    "rolling504":("all",504,1.,1.),
    "expanding":("all",0,1.,1.),
}
NEIGHBORS=["narrow","wide","less_penalty","more_penalty"]
SIDES=["up_only","down_only"]
CANDIDATES=[*MODELS,*SIDES]
VARIANTS=["parent",*CANDIDATES]


@dataclass
class Market:
    days: list
    price: np.ndarray
    opening: np.ndarray
    symbol: str
    # For the relative transfer the two trade legs determine the cash flows.
    pair_close: np.ndarray | None = None
    pair_open: np.ndarray | None = None

    def prefix(self,n):
        return Market(self.days[:n], self.price[:n], self.opening[:n], self.symbol,
                      None if self.pair_close is None else self.pair_close[:n],
                      None if self.pair_open is None else self.pair_open[:n])


def contrasts(first, second):
    return np.divide(first-second,first+second,out=np.zeros_like(first),where=first+second>1e-20)


def features(price, short=False):
    # Row t uses returns ending at t-1. All normalizations use local windows.
    r=np.diff(np.log(price),prepend=np.log(price[0]))
    if short:
        r=-r
    positive=np.maximum(r,0.)**2
    negative=np.minimum(r,0.)**2
    def power(values,n):
        sums=np.r_[0.,np.cumsum(values)]
        out=np.full(len(price),np.nan)
        out[n+1:]=(sums[n+1:-1]-sums[1:-n-1])/n
        return np.maximum(out,0.)
    powers={n:(power(positive,n),power(negative,n)) for n in (5,21,63,252)}
    def slopes(side):
        levels={n:(sum(v) if side is None else v[side]) for n,v in powers.items()}
        return np.column_stack([contrasts(levels[a],levels[b]) for a,b in ((5,21),(21,63),(63,252))])
    up,down,total=(slopes(j) for j in (0,1,None))
    balance={n:contrasts(d,u) for n,(u,d) in powers.items()}
    tilt=np.column_stack([balance[21],balance[5]-balance[21],balance[21]-balance[63],
                          balance[63]-balance[252]])
    def change(values):
        out=np.full_like(values,np.nan)
        out[5:]=(values[5:]-values[:-5])*.5
        return out
    static=np.column_stack([up,down,tilt])
    fields={"all":np.column_stack([static,change(up),change(down)]),
            "total":np.column_stack([total,change(total)]),
            "up":np.column_stack([up,change(up)]),
            "down":np.column_stack([down,change(down)]),
            "short":np.column_stack([up[:,:2],down[:,:2],tilt[:,:3],change(up[:,:2]),change(down[:,:2])]),
            "static":static}
    assert np.isfinite(fields["all"][258:]).all()
    return fields


def labels(market):
    """Close-normalized command and realized incremental move between two future opens."""
    p,op=market.price,market.opening
    x=np.r_[0.,np.diff(p)/p[1:]]
    size=len(p)-HORIZON-1
    entry=op[1:1+size]
    leave=op[1+HORIZON:]
    y=(leave-entry)/p[:size]
    cost=.001*(leave+entry)/p[:size]
    if market.symbol=="SOXS":
        x=-x/3.
        days=np.diff(np.asarray(market.days,dtype="datetime64[D]")).astype(float)
        funding=sum(p[j:j+size]*days[j:j+size] for j in range(1,HORIZON+1))
        y=-(y+.03*funding/(365*p[:size]))/3.
        cost=cost/3.
    if market.symbol=="RATIO":
        a=market.pair_open[1:1+size]
        b=market.pair_open[HORIZON+1:]
        close=market.pair_close[:size]
        difference=(b-a)/close
        y=difference[:,0]-difference[:,1]
        cost=.001*((b+a)/close).sum(1)
    return x,y,cost


def solve(x, y, c, weights, penalty):
    """Maximize weighted incremental log wealth minus a quadratic inventory penalty."""
    value=-x*y
    expense=abs(x)*c
    edge=weights@value
    friction=weights@expense
    if abs(edge)<=friction:
        return 0.
    sign=1 if edge>0 else -1
    a=sign*value-expense
    regularizer=penalty*(weights@(x*x))
    if regularizer<=1e-16:
        return 0.
    def score(k):
        gross=1.+k*a
        if gross.min()<=0:
            return -np.inf
        return weights@(a/gross)-regularizer*k
    upper=4.
    if score(upper)>=0:
        return sign*upper
    # The objective is concave for fixed local weights. Newton is bracketed for extreme days.
    lo=0.
    k=min(upper,(abs(edge)-friction)/regularizer)
    for _ in range(20):
        g=score(k)
        if abs(g)<1e-13:
            break
        if g>0:
            lo=k
        else:
            upper=k
        if np.isfinite(g):
            hess=weights@((a/(1+k*a))**2)+regularizer
            new=k+g/hess
        else:
            new=upper
        k=new if lo<new<upper else (lo+upper)/2
    return float(sign*k)


def train(market, models=MODELS):
    n=len(market.days)
    states=features(market.price,market.symbol=="SOXS")
    change=np.r_[0.,np.diff(market.price)/market.price[:-1]]
    x,y,c=labels(market)
    predictions={name:np.zeros((n,2)) for name in models}
    available={name:np.zeros(n,dtype=bool) for name in models}
    # 0 is the instrument rising, 1 is the instrument falling, also for the inverse product.
    support=np.zeros((n,2,3))
    for i in range(258+HORIZON+1,n):
        stop=i-HORIZON
        # The newest included j=i-6 has a label ending at the current open.
        for side in (0,1,2):
            sample=np.arange(258,stop)
            if side<2:
                sample=sample[(change[sample]>0) if side==0 else (change[sample]<0)]
            else:
                sample=sample[change[sample]!=0]
            if len(sample)<30:
                continue
            age=(stop-1)-sample
            decay=np.exp2(-age/252)
            distance={}
            for group,state in states.items():
                gap=state[sample]-state[i]
                distance[group]=np.einsum("ij,ij->i",gap,gap)
            for name,(form,window,width,penalty) in models.items():
                if (side==2)!=(form=="pooled"):
                    continue
                keep=age<window if window else np.ones(len(age),bool)
                ix=sample[keep]
                if len(ix)<30:
                    continue
                time_weight=decay[keep]
                group=form if form in distance else "all"
                weight=time_weight if form=="time" else time_weight*np.exp(-distance[group][keep]/(2*width**2))
                weight=weight/weight.sum()
                kish=1./(weight@weight)
                if name=="dual":
                    support[i,side]=[len(ix),kish,ix[-1]+6]
                if kish < 30:
                    continue
                if side==2 or (side==0 and change[i]>0) or (side==1 and change[i]<0):
                    available[name][i]=True
                drift=0. if form=="raw" else time_weight@y[ix]/time_weight.sum()
                coeff=solve(x[ix],y[ix]-drift,c[ix] if form!="gross" else np.zeros(len(ix)),weight,penalty)
                if side==2:
                    predictions[name][i]=coeff
                else:
                    predictions[name][i,side]=coeff
    selected={}
    for name,both in predictions.items():
        selected[name]=np.where(change>0,both[:,0],np.where(change<0,both[:,1],0.))
    selected["parent"]=np.zeros(n)
    if "dual" in models:
        selected["up_only"]=np.where(change>0,selected["dual"],0.)
        selected["down_only"]=np.where(change<0,selected["dual"],0.)
        available["up_only"]=available["dual"] & (change>0)
        available["down_only"]=available["dual"] & (change<0)
    available["parent"]=np.zeros(n,dtype=bool)
    return dict(both=predictions,chosen=selected,available=available,change=change,support=support)
