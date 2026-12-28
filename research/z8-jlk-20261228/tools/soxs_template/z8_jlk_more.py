"""Subsequent validation of the compact industry merge. No additional model selection."""
from .z8_jlk_follow import *
merge='JLS59-Merge'
def see(c,k,s='normal'):
    if k in ctrl:return ledger(c,k,s)
    return dict(np.load((G5 if s=='normal' else case5(k))/f'{s}-{c}-{k}.npz'))
def revalue(c,k,s='normal',scale=None):
    if k in ctrl:return solver(c,k,s,scale)
    return extra_path(c,extraarms[k],s,scale)
def include(f,t,m,v,links):
    lock(f,t,m,v|dict(why='事后观察到两档重亏天数缩短，追加全量执行反证。无新增调参，无独立前瞻。',paths={c:digest(G5/f'normal-{c}-{merge}.npz')for c in cost},study=digest(G5/'protocol.json')),links)
if __name__=='__main__':
    d.locally(check,read5=see,solve5=revalue,site5=lambda k:W,arms=extraarms,lock=include)(merge)

