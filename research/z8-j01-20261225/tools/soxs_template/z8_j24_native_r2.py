"""J22-J25 native rerun. A resting or partially filled V7 position remains collateralized."""
from .z8_j24_checks import *
from tools.market.jm8_v11 import write_frozen
from . import z8_j24_math as overlay,z8_j24_checks as first
second=root.with_name('z8-j22-25-native-r2_20261225')
def rerun():
    write_frozen(native_dir/'failed_run.json',dict(strategy_id='Z8.J22-J25-native',protocol_sha256=digest(native_dir/'protocol.json'),
       error='初次原生复核J01累计回报相差0.00022082。原生日历需保留真实模拟未平数量，不能以昨日计划额覆盖。未形成原生成绩。长窗按原日净记账，J01独立逐日校验。'))
    second.mkdir(exist_ok=True)
    p=read_json(native_dir/'protocol.json')
    p.update(strategy_id='Z8.J22-J25-native-r2',data_visibility=dict(p['data_visibility'],retry=digest(Path(__file__)),overlay=digest(Path(overlay.__file__)),failed=digest(native_dir/'failed_run.json')))
    freeze(second,p)
    src=inspect.getsource(overlay.engine)
    old='if prior_v is not None:shadow[4:]=prior_v'
    assert src.count(old)==1
    src=src.replace(old,'''if prior_v is not None and mult[at-1]<1.:
                shadow[4:]=np.where(abs(prior_v)>abs(shadow[4:]),prior_v,shadow[4:])''')
    ns=dict(vars(overlay));exec(compile(src,'<native inventories>','exec'),ns)
    locally(short0.native,short=probe,home=root,engine=ns['engine'],refs=refs,testdir=second)()
    finish(second,dict(controls=refs,forward=0));print(verified(second))
def check():
    body=inspect.getsource(joined.run)
    line=next(line for line in body.splitlines()if line.startswith('    native='))
    body=body.replace(line,'    native=second').replace('code=digest(Path(__file__))','code=digest(Path(__file__)),library=digest(Path(joined.__file__))')
    ns=dict(vars(joined),second=second,style=j1,__file__=__file__,joined=joined)
    exec(compile(body,'<paired assessment>','exec'),ns)
    ns['run'](model24,SimpleNamespace(out=history))
if __name__=='__main__':
    import sys
    if 'audit' in sys.argv:check()
    else:rerun()
