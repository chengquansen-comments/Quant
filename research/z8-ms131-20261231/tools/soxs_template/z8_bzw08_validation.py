"""BZW08 post-hoc role audit and independent validations. No order interface."""
from .z8_bzw07_test import *
extra0=home/'04-attribution'
def validate():
 for d in (prep,prev.decomp,decomp,risk,validation):
  chk=verify(d)
  assert read_json(binding(d))['artifacts_sha256']=={'protocol.json':digest(d/'protocol.json'),'results.json':chk}
  for q,v in read_json(d/'protocol.json')['data_visibility']['files'].items():assert digest(Path(__file__).with_name(q))==v
 p=market()
 for c in COST:
  t=load_rows(c);ins=info(trial,c,'F')
  for i,r in enumerate(t):
   j=assets.index(r['asset']);n=i+p.lo
   assert abs(np.expm1(sum(r[k]for k in ['d5','d15','d40','d45']))-r['r105'])<1.e-10
   assert abs(np.log1p(r['r20'])-r['d5']-r['d15'])<1.e-10
   if r['role']in targets:
    assert float(ins[i-109]['goal'])>1.e-8 and (r['held']>1.e-8)==(r['role']=='hold')
   if i+5<1409 and np.isfinite(r['carry']):
    gain=p.px[n+5,j];fee=.001 if c=='main'else .003
    if r['case']=='oil':assert j==3 and n>=p.tr
    cr=p.fcl[n+5]-p.fcl[n]if n>=p.tr and j==3 else 0
    assert abs((gain*(1-fee)+cr)/p.px[n,j]-1-r['carry'])<1.e-9
  # Perturb future rows. Training predictions for an earlier month cannot change.
  x=next(v for v in predict(t,c) if v['mode']=='structure'and v['date']=='2026-01-29')
  changed=[dict(r)for r in t]
  for r in changed:
   if r['date']>='2026-01-01':r['f5']=.91
  z=next(v for v in predict(changed,c) if v['mode']=='structure'and v['date']=='2026-01-29')
  assert x['y']!=z['y']
  for k in ('expected','win','pay','es','q10','loss5'):assert x[k]==z[k]
 for r in readtab(risk,'forecasts'):
  assert r['cut']<r['date'][:7]+'-01'
  assert 0<=float(r['win'])<=1 and float(r['es'])<=float(r['q10'])+1e-8
  assert float(r['crps'])>=-1.e-12
 paths=np.load(validation/'account.npz')
 for c in COST:
  for lag in (0,1):
   v,g,u,_=solo.replay(p,0,.001 if c=='main'else .003,lag)
   np.testing.assert_allclose(paths[c+'_H_'+str(lag)][:,0],v,rtol=1.e-11)
  for k in modes0:
   v=paths[c+'_'+k+'_0']
   assert len(v)==1410 and v[0,0]==1 and min(v[:,0])>0 and min(v[:,1])>=0 and max(v[:,1])<1+1e-8
 print('Checks passed: protocol and evidence bindings; 105/20 identities; primary carry; roles; label embargo; perturbation; original account and gross.')
def follow():
 validate()
 if (extra0/'results.json').exists():verify(extra0);return
 spec(extra0,'BZW08-post',dict(role='Post-hoc condition: approved same-name increase within hold. A bounce is 5-positive, 20-negative. No trading changes. Drop case spell with overlapping labels, separate 5-period spacing for overlapping losses. Diagnostics alone.'),[decomp,risk,validation],__file__)
 tables=defaultdict(list)
 for c in COST:
  rows=load_rows(c);data=loadp(trial,c,'F')
  for r in rows:
   if r['role']not in targets:continue
   i=r['i'];r['add']=r['role']=='hold' and r['goal']>r['held']+1.e-6
   r['bookNet']=data['book'][i-109,3]
   r['bookNet5']=data['book'][i-109:i-104,3].sum()if i+5<=1409 else ''
   r['clean']=all(e['case']=='other'for e in rows[i:i+6])
   tables['decisions'].append(r)
  for role in [*targets,'increase','maintenance']:
   for purge in [False,True]:
    for phase in ['all','rise','pullback','fall','bounce','slower','nonBounce']:
     group=[r for r in rows if (r['role']==role or r['role']=='hold'and ((role=='increase' and r['add'])or (role=='maintenance' and not r['add'])))and (not purge or r['clean'])and (phase=='all'or phase==r['phase']or phase=='nonBounce'and r['phase']!='bounce')and np.isfinite(r['f5'])]
     if not group:continue
     spaced=[]
     for r in group:
      if not spaced or r['i']>=spaced[-1]['i']+5:spaced.append(r)
     for label,t in [('all',group),('spaced',spaced)]:
      tables['post'].append(dict(cost=c,role=role,purge=int(purge),phase=phase,frequency=label,months=len(set(r['month']for r in t)),spells=len(set(r['spell']for r in t)),**empirical([r['f5']for r in t])))
  for r in rows:
   if c!='main':continue
   tables['parts'].append(dict(date=r['date'],asset=r['asset'],role=r['role'],phase=r['phase'],full=r['r105'],last5=r['r5'],last20=r['r20'],prior85=np.expm1(r['d40']+r['d45']),bucket1to5=np.expm1(r['d5']),bucket6to20=np.expm1(r['d15']),bucket21to60=np.expm1(r['d40']),bucket61to105=np.expm1(r['d45']),log1to5=r['d5'],log6to20=r['d15'],log21to60=r['d40'],log61to105=r['d45'],outgoingLog=-r['rolloff'],fiveDayScoreChangeLog=r['change5'],recentPositiveShare=r['recentShare']))
 save(extra0,tables,qa=True)
if __name__=='__main__':follow()

