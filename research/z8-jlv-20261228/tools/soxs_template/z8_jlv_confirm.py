"""Final selection: preserve the original withdrawal calculator and pass reduced facts only."""
from .z8_jlv_compact import *
def test_final(k):
    def adapt(fn):
        return d.locally(fn,cm=SimpleNamespace(unified=generate),arms8=whole8,view8=readall,origin=archive8,solve8=playall,
                         count8=lambda a:shape8(k))
    adapt(check)(k)
    adapt(withdraw)(k)
    adapt(withdraw)(k,parent)
if __name__=='__main__':
    ix=int(sys.argv[1]);order=choices10();print(order,flush=True)
    if ix<len(order):test_final(order[ix])

