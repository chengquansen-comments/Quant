"""MS89. Replay public crypto fills in actual simulated order. Never used in decisions."""
from .z8_msx_run import *
from . import z8_msupr_intraday as intra,z8_wx06_water as quote
from datetime import datetime, timezone
M=H/'05-minute'
def pair():
    k=champion()
    return [(b,s)for s in ('normal','half','half3','stuck')for b in ('69L',k)]+[('69J','normal')]
def collect(c,k,s):
    fn=quote.flowdetail;captured=[]
    def tap(y):
        result=fn(y);captured.append(intra.capture(y));return result
    with patch.object(quote,'flowdetail',tap):
        x,_=source.late(c,k,s)if k in refs else late(c,k,s)
    assert len(captured)==1 and len(x['nav'])==1301
    y=points(c,k,s)
    for n,v in x.items():np.testing.assert_array_equal(v,y[n],err_msg=k+s+n)
    v=intra.finish(c,x,captured[0])
    # Marked close collateral uses owed; the historical sheet uses settlement value.
    expect=guard.pressures(x['core'],x['decision'][:,22],1.3,.45,.15)
    np.testing.assert_allclose(expect,v['end_stress'],atol=1.e-8)
    assert np.min(v['peak_pending']-v['peak_equity'])>-1.e-8
    h.store(M/f'{c}-{k}-{s}.npz',**v)
    return v
def workerM(c):
    summary=[];critical=[]
    for k,s in pair():
        v=collect(c,k,s)
        stamp=lambda q:datetime.fromtimestamp(int(q)*.001,tz=timezone.utc).isoformat()
        for tag in ['fixed','equity','pending','buy_first','tie_first']:
            y=v['peak_'+tag]
            i=int(np.argmax(y))
            summary.append(dict(cost=c,key=k,case=s,mark=tag,top=y[i],day=dates[CUT+i],end=dates[CUT+i+1],
                n=len(y),hits=int(sum(y>=1)),warn=int(sum(y>=.95)),minutes=int(sum(v['minutes'])),
                nearHits=int(sum(v['risky_minutes'])),pendingHits=int(sum(v['pending_minutes'])),
                maxSubmittedError=max(v['submit_error']),maxCloseError=max(v['close_error'])))
        for i in np.flatnonzero((v['peak_pending']>=.95)|(v['peak_equity']>=.95)|(v['peak_fixed']>=.95)):
            critical.append(dict(cost=c,key=k,case=s,day=dates[CUT+i],end=dates[CUT+i+1],utc=stamp(v['peak_stamp'][i]),pending_utc=stamp(v['pending_stamp'][i]),
             held=v['pending_held'][i],oldV=v['pending_pre'][i]-v['pending_held'][i],remainingC=v['peak_pending'][i]-v['pending_pre'][i],
             reserved=v['peak_pending'][i],realized=v['peak_equity'][i],minutes=int(v['risky_minutes'][i]),pendingMinutes=int(v['pending_minutes'][i])))
        print(c,k,s,'checked',flush=True)
    tab(M/f'summary-{c}.csv',summary);tab(M/f'detail-{c}.csv',critical)
def runM():
    valid(E);valid(P)
    assert digest(Path(intra.__file__))=='f5f650c21dcf54656df137885f19103d4efa4b3bc169aa7b0a0f4176b45298d0'
    lock(M,'MS89-intraday',[P,E,D],dict(pairs=pair(),file=digest(Path(intra.__file__)),method='事后独立核查，不产生时点。逐分钟加密持仓、资金费、手续费和跨日余单，按原模拟时间结转。V7为当日核准，第三仓用已承诺额，固定名义和加密动态权益均列。V7与第三仓日损益于结束入账。全买先行是假设，剩余挂单加旧V7义务是保守上界。原生不沿用混合估算。'),names)
    with ProcessPoolExecutor(2)as ex:list(ex.map(workerM,COST))
    done(M,count=len(pair())*2)
if __name__=='__main__':
    try:runM()
    except Exception as e:fail(M,e);raise
