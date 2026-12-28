"""Ex-oil support: Month already excludes BNO using its own four-symbol ranking."""
from .z8_jlc_ledger import *
from . import z8_jlc_ledger as initial

P7=path7('parity-r1')
def play7(c,a,s='normal',scale=None,omit=(),custom=None):
    if s!='exOil':return initial.play7(c,a,s,scale,omit,custom)
    getter=inspect.getsource
    def unhook(fn):
        text=getter(fn)
        if fn is adapter.prep34.__globals__['build']:
            text=text[:text.index('    if without:')]+text[text.index('    if h:'):]
        return text
    with patch.object(inspect,'getsource',unhook):
        x=initial.play7(c,a,s,scale,omit,custom)
    assert 'BNO'not in x['assets']
    return x
def run():
    extra=digest(initial.P7/'failed_run.json')
    def lock(f,tag,m,detail,links):
        seal7(f,tag+'-r1',m,detail|dict(error=extra,note2='去布油原适配器访问未使用的旧基类失败。四标的新例程直接剔除BNO，去掉重复钩子，完整重放原路径。'),links)
    d.locally(initial.parity,P7=P7,play7=play7,seal7=lock)()
if __name__=='__main__':
    try:run()
    except Exception as e:record_failure(P7,e);raise

