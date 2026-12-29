"""One-decision V7 delay, same frozen input as R10-V."""
from .z8_r10_semi import *
D=HOME/'z8-r10-delay_20261229'
if __name__=='__main__':
    D.mkdir(exist_ok=True)
    p=r.read_json(OUT/'protocol.json')
    p.update(strategy_id='Z8.R10-Vlate',variants=['Z8.R10-Vlate@0.1.0'],
             execution='按原 V7 延迟场景，首次适用期仍为 2017-01-03。其余不变。',
             scoring='仅用于早段延迟压力测试。',parameters=dict(mode='cool',scenario='delay',parent=verify(OUT),script=digest(Path(__file__))))
    freeze(D,p)
    try:
        fn,_=semi.engine8()
        late=semi.sv.bind(fn,main_day='2017-01-03')
        for c in ('main','stress'):
            x=late((c,'cool','delay',None))
            store(D/f'{c}-cool-late.npz',dates=semi.sv.a.history,**{k:x[k] for k in ['x','exp','flow','turn']})
        finish(D,dict(paths=2,history_only=True));print(verify(D))
    except Exception as e:
        write_frozen(D/'failed_run.json',dict(protocol_sha256=digest(D/'protocol.json'),error=str(e)[:320]));raise
