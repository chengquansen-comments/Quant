"""Supplement the fixed-panel audit with an extra scenario replay of JLC56-cool."""
from .z8_jlv_full import *
from . import z8_jlv_full as full
auditdir=path8('validation')
def reviewed():
    keys,paths=full.reviewed()
    return [*keys,'JLC56-cool'],[*paths,full.auditdir,tcase('JLC56-cool')]
def test_plus():
    def seal(f,tag,m,detail,links):
        lock8(f,'validation',m,detail|dict(posthoc='原72条全数不变。额外复核JLC56-cool与JLC60-R对正式版本的反证，未追认独立样本。'),links)
    d.locally(full.test,reviewed=reviewed,auditdir=auditdir,lock8=seal)()
if __name__=='__main__':
    try:test_plus()
    except Exception as e:record_failure(auditdir,e);raise

