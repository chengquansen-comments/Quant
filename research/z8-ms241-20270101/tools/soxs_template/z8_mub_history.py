"""Inventory of archived MS portfolios. Avoid mistaking an old diagnostic for a formal veto."""
from .z8_mub_base import *
import csv,re
source={int(k):v for k,v in {"13":"03-evaluation/stress","17":"03-review/stress-main","26":"03-risk/stress-main","41":"05-audit-r2/shock","53":"14-cross-r1/pressure","63":"04-audit-r1/risk","69":"05-audit/risk","81":"08-review/union","91":"15-comparison/union","103":"15-comparison/union","115":"07-comparison/union","119":"05-audit-r1/union","121":"09-audit-r1/peaks","126":"08-audit/peaks","131":"08-audit-r1/peaks","136":"04-review-r1/shocks","139":"04-review/risk","140":"06-assessment-r1/tails","144":"10-decision/tails","154":"07-audit-r1/stress_union","158":"06-audit/pressure_union","163":"07-audit/union","167":"07-audit/union","170":"07-audit/union","173":"07-audit/union","177":"07-audit/union","180":"08-audit/union","184":"08-audit/union","188":"03-stress/union","190":"06-risk/union","194":"06-risk/union","199":"06-risk/union","203":"06-risk/union","207":"06-risk/union","211":"06-risk/union"}.items()}
def num(q):
    try:return float(q)
    except (ValueError,TypeError):return None
def gather():
    folders={int(re.search('ms([0-9]+)',q.name)[1]):q for q in R.glob('z8-ms*')if re.match('z8-ms[0-9]',q.name)and(q/'report.md').exists()and q!=home}
    folders={k:d for k,d in folders.items()if k<=211}
    inputs={};seen=set()
    def readcsv(f):
        p=f.parent
        if not (p/'results.json').exists() or (p/'failed_run.json').exists():return []
        if p not in seen:
            meta=read(p/'results.json');assert digest(p/'protocol.json')==meta['protocol_sha256']
            seen.add(p)
        source0=read(p/'results.json')['artifacts_sha256']
        assert digest(f)==source0[f.name],str(f)
        inputs[str(f.relative_to(R))]=[digest(p/'protocol.json'),digest(p/'results.json'),source0[f.name]]
        return table(p,f.stem)
    keymap={};mrows={};allSources={};names={};original={};regmap={}
    for n,d in sorted(folders.items()):
        vals=read(d/'state.json');reg=vals.get('registry',vals.get('versions',{}))
        if not isinstance(reg,dict):reg={}
        regmap[n]=reg
        for f in sorted(d.glob('*/metrics.csv'))+list(d.glob('*/rawmetrics.csv')):
            for v in readcsv(f):
                k=v.get('key','')
                sid=v.get('id')or v.get('version')or reg.get(k,'')
                if not isinstance(sid,str)or not sid.startswith('Z8.MS') or '@'not in sid:continue
                if sid==refs[B]:continue
                mode=v.get('mode',v.get('series','raw'))
                if mode not in ('raw','risk'):continue
                ph=v.get('phase','');ph='actual'if ph=='original'else ph
                if ph not in ('actual','post','dual','late','full'):continue
                l,h=phases[ph]
                if v.get('first',v.get('start'))!=dates[l] or v.get('end')!=dates[h]:continue
                vals0=[num(v.get(u)) for u in ('multiple','calmar','dd','cagr')]
                if any(z0 is None for z0 in vals0):continue
                keymap[n,k]=sid;names[sid]=k
                if mode=='risk' and n<199:continue
                key=sid,mode,ph,v['cost']
                if key in mrows and not np.allclose(mrows[key],vals0,atol=1.e-8,rtol=1.e-8):
                    original[key]=str(f.relative_to(R));continue
                mrows[key]=vals0;allSources[key]=str(f.relative_to(R))
    signals=[];gates=[];missing=[]
    for n,d in sorted(folders.items()):
        def sid(k):
            return keymap.get((n,k),regmap[n].get(k,''))
        def take(v,key,value,src0,kind,case):
            who=sid(key);q=num(value)
            if q is None or q<0 or q>10:return
            if not isinstance(who,str)or not who.startswith('Z8.MS')or who==refs[B]:return
            signals.append(dict(version=who,run=d.name,source=str(src0.relative_to(R)),key=key,cost=v.get('cost',''),series=v.get('series',v.get('mode','')),case=case,test=kind,peak=q))
        targets=set()
        if n in source:
            f=d/(source[n]+'.csv');targets.add(f)
            if '-main.csv'in f.name:targets.add(f.with_name(f.name.replace('-main','-stress')))
        for glob in ('*/gates.csv','*/tails.csv','*/screen.csv','*/delay.csv','*/fit.csv','*/fit-main.csv','*/fit-stress.csv','*/summary.csv','*/stats-*.csv','*/risk.csv','*/scenes-main.csv','*/scenes-stress.csv','*/minute.csv','*/minutes.csv','*/execution.csv','*/stress.csv','*/risk_days.csv','*/pressure.csv','*/peaks.csv','*/stress_union.csv','*/union.csv','*/regular.csv'):
            targets.update(d.glob(glob))
        if n==26:targets.add(d/'07-limit/summary.csv')
        for f in sorted(targets):
            if not f.exists()or (n==211 and f.parent.name.startswith('16-')):continue
            for v in readcsv(f):
                k=v.get('key','D'if n==13 else '')
                if f.name=='gates.csv':
                    tag=v.get('item',v.get('gate',''));status=v.get('status',v.get('verdict',''))
                    if '150'in f.parent.name or '200'in f.parent.name:continue
                    if status=='未通过'and re.search('pressure|heavy|eight|1[.]3|1[.]5|资金缺口|超限',tag+' '+v.get('rule',v.get('reason','')),re.I):
                        gates.append(dict(version=sid(k),run=d.name,key=k,gate=tag,rule=v.get('rule',v.get('reason','')),source=str(f.relative_to(R))))
                    continue
                case=v.get('case',v.get('scenario',v.get('scene',v.get('scope',v.get('stage','')))))
                if f.name=='delay.csv':case='single'
                stage=v.get('stage',v.get('kind',''))
                power=num(v.get('mult',v.get('power',v.get('stress'))))
                if power is not None and power in (1.,1.1):continue
                kind='upper'if stage=='upper'else ('fixed15' if power==1.5 else 'combined')
                if v.get('phase','')not in ('','actual','full','original','design','earlyClean','late','post','dual','pre','native94','walk','bz'):continue
                if 'peak'in v and (('hits'in v or 'heavy'in v or 'exceed'in v)and not ('pressureDay'in v)):
                    take(v,k,v['peak'],f,kind,case)
                for h0 in ['pressurePeak','max13','stressMax','peakRisk','raw_pressure','risk_pressure','after_pressure','peak15','bound']:
                    if h0 in v:take(v,k,v[h0],f,'upper'if h0=='bound'else 'fixed15'if h0=='peak15'else 'combined',case)
                if 'pressure'in v and ('pressureDay'in v or 'after_pressure'in v):take(v,k,v['pressure'],f,'combined',case)
                if 'heavy'in v and 'exceed'in v:take(v,k,v['heavy'],f,'fixed15',case)
    baseline=table(perfB,'metrics')
    history=[];panels=[]
    versions=sorted(set(names)|{e['version']for e in signals}|{e['version']for e in gates if str(e['version']).startswith('Z8.MS')})
    for version0 in versions:
        if version0==refs[B]:continue
        evidence=[q for q in signals if q['version']==version0]
        label=names.get(version0,next((v['key']for v in evidence),''))
        high=lambda group:max([v['peak']for v in evidence if v['test']==group]or[-1.])
        pk,h15,diag=[high(x)for x in ('combined','fixed15','upper')]
        fail=[v for v in gates if v['version']==version0]
        status='原验收有压力失败项'if fail else '历史越线'if pk>=1 else '仅重冲击预警'if h15>=1 else '未检出'if pk>=0 else '缺少可比压力值'
        fields={}
        for mode in ('raw','risk'):
            results=[]
            for cost in costs:
                result={}
                for ph in ('actual','dual','post','late'):
                    key=version0,mode,ph,cost
                    value=mrows.get(key)
                    if value is None:continue
                    u=one(baseline,key=B,mode=mode,cost=cost,phase=ph)
                    value0=value[0]/float(u['multiple'])-1.;gap=value[1]-float(u['calmar']);dd=value[2]-float(u['dd'])
                    result[ph]=value
                    if ph=='post':results.append(value0>=0. and gap>=0. and dd<=0.)
                    panels.append(dict(version=version0,key=label,cost=cost,mode=mode,phase=ph,relative=value0,calmar=value[1],cmDelta=gap,dd=value[2],ddDelta=dd,cagr=value[3],origin=allSources[key],disagreement=original.get(key,'')))
                if 'actual'in result and 'post'in result:
                    fields[mode+cost+'Pre']=(result['actual'][0]/result['post'][0])/(float(one(baseline,key=B,mode=mode,cost=cost,phase='actual')['multiple'])/float(one(baseline,key=B,mode=mode,cost=cost,phase='post')['multiple']))-1.
            fields[mode+'Hype']='通过'if len(results)==2 and all(results)else '未通过'if any(not b for b in results)else '不足'
        history.append(dict(key=label,version=version0,reason=status,pressure=None if pk<0 else pk,heavy=None if h15<0 else h15,diagnostic=None if diag<0 else diag,exceeds200=max(pk,h15)>2. if max(pk,h15)>=0 else None,sourceCount=len(set(q['source']for q in evidence)),failedGates=len(fail),both='未通过' if '未通过'in (fields['rawHype'],fields['riskHype'])else '不足'if '不足'in (fields['rawHype'],fields['riskHype'])else '通过',**{k:fields.get(k,'')for k in ('rawHype','riskHype','rawmainPre','rawstressPre','riskmainPre','riskstressPre')}))
    return dict(inventory=history,observations=panels,failed=gates,pressure=signals,sources=[dict(path=k,protocol=v[0],results=v[1],artifact=v[2])for k,v in inputs.items()])
def run():
    if sealed(histB):return
    assert sealed(perfB)
    freeze(histB,[planB,perfB],dict(scope='MS01–214 历史筛查。逐张比对已完成协议及表格哈希。按版本编号去重，单列压力门槛实际失败、其他越线、重冲击预警。旧未获批申请全叠加的upper列只诊断。只比同日起止的净值指标。对配平时间与标尺不同的早期研究不认作现行配平。无HYPE累计终值从去代理与入篮收益因子相除。证据不完整禁止认定通过。'))
    try:
        tab=gather()
        for name,rows in tab.items():csvout(histB,name,rows)
        end(histB,inventory=len(tab['inventory']),artifacts=len(tab['sources']))
    except Exception:fail(histB);raise
if __name__=='__main__':run()