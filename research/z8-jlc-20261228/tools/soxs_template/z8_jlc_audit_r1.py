from .z8_jlc_audit import *
from . import z8_jlc_audit as source
from .z8_jlc_restore import fixed as rcase
paths0=[rcase('JLC41')if q==source.rcase('JLC41')else q for q in source.paths0]
if __name__=='__main__':
    try:d.locally(source.test,paths0=paths0)()
    except Exception as e:record_failure(auditdir,e);raise

