"""WX41 editorial release. Format raw rates directly, preserving all original research evidence."""
from .z8_wx40_report import *
from . import z8_wx40_report as draft
import inspect
def publish():
    src=inspect.getsource(draft.run).replace("strategy_version='0.4.0'","strategy_version='0.4.1'")
    note=TEXT.replace('−0.09%／−0.38%','−0.085%／−0.377%').replace('−0.38%／−0.60%','−0.376%／−0.595%').replace('−0.17%／−0.16%','−0.169%／−0.165%').replace('+0.52%／+0.48%','+0.515%／+0.484%')
    ns=dict(vars(draft),Z=dest('wx41-release'),TEXT=note,__file__=__file__)
    exec(compile(src,'<WX41 release>','exec'),ns)
    ns['run']()
if __name__=='__main__':publish()
