"""Extended robustness checks on the reconciled and separate-obligation paths."""
from .z8_jlr_net import *
from . import z8_jlr_check as check0
allspec=family|pairs4|netset
sources=stamps+[(D4,pairs4),(D5,netset)]
locate=d.locally(site,stamps=sources)
fetch=d.locally(loadr,site=locate)
def solver(c,k,s='normal',scale=None):
    if k in pairs4:return separate(c,allspec[k],s,scale)
    if k in netset:return settled(c,allspec[k],s,scale)
    return calc(c,k,s,scale)
verify1=d.locally(check0.run,site=locate,family=allspec,calc=solver,loadr=fetch)
if __name__=='__main__':verify1(sys.argv[1])

