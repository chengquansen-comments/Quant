"""Write derived evidence once via the shared research writer, then verify."""
from freeze import w,home,out,protocol
from audit import compute,sha,verify
import numpy as np

def main():
    w.freeze(out,protocol())
    data=compute(out)
    for name,raw in data.items():
        dest=out/name
        if dest.exists():assert dest.read_bytes()==raw,name
        else:w.atomic_write(dest,raw)
    code={f:sha(home/f) for f in ['freeze.py','extract.py','audit.py','seal.py']}
    w.finish(out,dict(code=code,costs=['main','stress'],paths=2,periods=1300,
        independent_forward=0,orders=False,promotion=False,
        status='历史诊断。独立前瞻与全池缺失。bounded_plan_posthoc 为附加解释，不参与选型。'))
    print(w.verified(out))
    verify()
if __name__=='__main__':main()
