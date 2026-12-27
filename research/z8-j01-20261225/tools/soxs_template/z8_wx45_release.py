"""WX45–46 corrected aggregate matching. Final offline release."""
from . import z8_wx45_report as prior
from .z8_wx45_gross import Z46
from .z8_wx45_report import *
def release():
    code=inspect.getsource(prior.run)
    code=code.replace('Z8.WX45-46-review','Z8.WX45-46-release').replace('[B46,C46,L46,H46]','[B46,C46,Z46,H46]')
    code=code.replace("if k in variants46:return H46", """if s=='era' and c=='main' and k in ['earth','pool']:return Z46/f'{c}-{k}.npz'
        if k in variants46:return H46""")
    msg=prior.note45.replace('两者都从开账重跑','首版完成两核心配平后，第三仓变化导致主成本收紧版前段与只限合计后段的总名义偏差为 0.104 和 0.118 个百分点。保留失败记录，并只按敞口误差调整对应 V7 恒定系数。重跑后所有对照的单仓、两核心合计和组合总名义均达标。两者都从开账重跑')
    code=code.replace('assert max(abs(q)for q in dev)<=.001','assert max(max(abs(q)for q in dev),abs(dev[0]+dev[1]))<=.001')
    env=dict(vars(prior),__file__=__file__,Z46=Z46,bundles=prior.bundles+[Z46],E46=dest('wx46-release'),note45=msg)
    exec(compile(code,'<WX46 release>','exec'),env);env['run']()
if __name__=='__main__':release()
