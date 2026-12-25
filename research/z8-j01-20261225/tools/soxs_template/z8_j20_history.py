"""Append the frozen J15-J17 keys only after checking the J12-J14 prefix."""
from .z8_j20_run import *

def run():
    # Extend the exact historical family, retaining every unselected and failed variant.
    src=inspect.getsource(prev.run)
    anchor='    focus=primary'
    assert src.count(anchor)==1
    src=src.replace(anchor,"""    assert verified(prev.root) and verified(prev.out)
    for c in cost:store0[c].append(get(prev.root,prev.family,c)[start:])
    prior+=prev.family
    assert prior==[v['key']for v in data(prev.out,'history')]
    assert verified(prior17.root) and verified(prior17.history)
    for c in cost:store0[c].append(get(prior17.root,prior17.family,c)[start:])
    prior+=prior17.family
    assert prior==[r['key'] for r in data(prior17.history,'history')]
    focus=primary""").replace("Z8.J12-14-history","Z8.J18-20-history").replace("dict(source=verified(root)","dict(source=verified(root),prior17=verified(prior17.history),lib=digest(Path(prev.__file__))")
    ns=dict(vars(prev),root=root,out=history,primary=primary,family=family,prev=prev,prior17=prior17,__file__=__file__)
    exec(compile(src,'<J15-J17 cumulative>','exec'),ns)
    ns['run']()
if __name__=='__main__':run()
