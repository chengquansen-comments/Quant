"""Post-selection refutation only. Reuse both IDs, retain all pre-specified perturbations."""
import follow40 as pre
from follow40 import *
inside=home37/'confirm';portfolio=home37/'combined'
K=pre.L;A=pre.tag('middle')
near=[version(41,n)for n in ('fast','slow','lower','higher','soft','firm')]
rules={ref:pre.rules[ref],K:pre.rules[K],A:pre.rules[A],
       near[0]:heat('trim',n=3),near[1]:heat('trim',n=10),near[2]:heat('trim',line=.75),near[3]:heat('trim',line=1.25),
       near[4]:heat('trim',down=.85),near[5]:heat('trim',down=.65)}
keys=poolkeys=list(rules)
def protocol():
    p=load(pre.inside/'protocol.json')
    p.update(strategy_id='Z8.SV41',variants=rules)
    p['data_visibility'].update(round40=hashes(pre.inside),confirm=digest(Path(__file__)))
    p['parameters'].update(primary=K,secondary=A,family=keys,selection=poolkeys,neighbors=near,
        premise='两项均未达到联合要求。对已看过独立仓的SV40-trim及SV40-middle作反证，复用原编号及参数。若收益来自原深跌恢复、极少数日期或要求精确择时，应在延迟、替代、事件与邻域中暴露。SV41仅将原6个邻域平移到trim，不从中挑新版本。',
        scoring='纯事后反证。原5%、20%、净删13项各自独立。K全撤回，A全执行压力。')
    return p
def boot41():
    pre.boot37()
    pre.rules=rules
def replay41():
    h.clone(pre.replay,inside=inside,keys=keys,rules=rules,K=K,A=A,poolkeys=poolkeys,protocol=protocol,boot37=boot41)()
    with np.load(pre.inside/'paths.npz')as a0,np.load(inside/'paths.npz')as a1:
        for c in costs:
            for k in (ref,K,A):
                i,j=[str(next(x['i']for x in load(d/'index.json')if (x['cost'],x['key'],x['case'])==(c,k,'normal')))+'_' for d in [pre.inside,inside]]
                for n in ('x','exp','flow','levels'):np.testing.assert_array_equal(a0[i+n],a1[j+n])
if __name__=='__main__':
    try:replay41()
    except Exception as exc:
        if (inside/'protocol.json').exists()and not (inside/'results.json').exists():
            write_frozen(inside/'failed_run.json',dict(protocol_sha256=digest(inside/'protocol.json'),error=str(exc)[:340]))
        raise
