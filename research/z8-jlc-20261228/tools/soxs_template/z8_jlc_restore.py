"""For JLC41 reuse the original reset-aware dispatcher for both sides of a switch."""
from .z8_jlc_review import *
from . import z8_jlc_review as before
def fixed(k):
    return path7('withdraw-jlc41-r1')if k=='JLC41'else before.rcase(k)
def run():
    vsource.schemes.update({k:vsource.bearspec['guarded']for k in ('merge','exact')})
    def choose(k,r,weak,prev,age):
        if k=='merge':return merge5.unify(k,r,weak,prev,age)
        return vsource.rule('guarded',r,weak,prev,age)
    src=inspect.getsource(before.withdraw)
    a=src.index('                from .z8_jlc_semi import compact_vector')
    b=src.index('        def custom',a)
    src=src[:a]+"""                fn=sv.bind(sv.runone,vector=sv.bind(vsource.vector,direction=choose))
"""+src[b:]
    def checkpoint(f,tag,models,notes,links):
        seal7(f,tag+'-r1',models,notes|dict(correction='旧合并方向回放未先应用flip重置，空撤回比对失败。改用原始SMH切换器，对候选与母版分别核对完整重演，计数和风险规则不变。',failed=digest(before.rcase('JLC41')/'failed_run.json')),links)
    env=dict(vars(before),choose=choose,rcase=fixed,seal7=checkpoint)
    exec(compile(src,'<reset-aware>','exec'),env)
    env['withdraw']('JLC41')
if __name__=='__main__':run()

