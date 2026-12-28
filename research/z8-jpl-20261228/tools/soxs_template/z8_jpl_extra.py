from .z8_jpl_bridge import *
plans=specs|P0
def dir0(k):return Z0 if k in P0 else path(k)
load0=d.locally(arch,path=dir0)
run_check=d.locally(check1,path=dir0,arch=load0,specs=plans)
if __name__=='__main__':run_check(sys.argv[1])

