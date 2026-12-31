"""SV43-46. Pure transition for R's 40% direction sleeve. No account I/O."""
REF='R'
E='SV43-exact'
K='SV44-shared'
P='SV44-floor'
H='SV44-hold'
B='SV45-waitCash'
# stage, ordinary sub-200 permission, recovery, monthly relative, outer sizing, net deletions
SPECS={
 REF:('original','both',True,'both',0),E:('regular','both',True,'both',0),
 K:('slope','both',True,'both',1),P:('deep','both',True,'both',2),
 H:('hold','both',True,'both',1),'SV44-holdSlope':('holdSlope','both',True,'both',2),
 'SV44-price':('regular','price',True,'both',1),
 'SV44-live':('regular','both',False,'both',1),'SV44-sharedLive':('slope','both',False,'both',2),
 B:('regular','cash',True,'both',0),'SV45-sharedCash':('slope','cash',True,'both',1),
 'SV45-floorCash':('deep','cash',True,'both',2),
 'SV45-alwaysWait':('regular','uniform',True,'both',0),
 'SV46-noBoost':('regular','both',True,'cut',1),'SV46-noCut':('regular','both',True,'boost',1),
 'SV46-fixed':('regular','both',True,'flat',2),'SV46-floorFixed':('deep','both',True,'flat',4),
 'SV46-few':('deep','cash',False,'flat',5)}
NEAR=[P,H,'SV44-holdSlope','SV44-price','SV44-sharedLive','SV45-sharedCash']
def version(k):
    return 'Z8.JLC60-R@0.1.0' if k==REF else 'Z8.'+k+'@0.1.0'
# Store the scarce TOP / DEFENSE / NORMAL / ADD1 facts. A different prior SOXL
# is implied by age zero, so its dedicated "L" state can be removed.
def step(row,weak,last,cold,policy):
    access,restart,_,_,_=policy
    above,bull=row['above200'],row['bull']
    draw=row['dd'];deep=draw>=(.20 if bull else .40)
    prior,age=(None,0) if row['flip'] else (last,cold)
    defense=.90 if bull else .50
    def safe(tag):return (tag,'SMH',.50) if above else (tag,None,0.)
    if row['top']or(prior=='T' and above):return safe('TOP')
    if not above and draw<.15:return 'CASH',None,0.
    ordinary=not above and not deep
    if ordinary:
        if access=='deep':return 'DEFENSE','SMH',defense
        permit=row['rising20']if access in ('slope','holdSlope')else row['above20']
        if not permit:return 'DEFENSE','SMH',defense
    if above and not bull and draw<.15:return 'NORMAL','SMH',.50
    if bull and weak:return safe('FADE')
    rising=row['above20']if restart=='price'else row['rising20']
    if not deep and age and (not rising or (age==1 and (not bull or restart=='uniform'))):
        if restart!='cash' and prior=='D':return 'WAIT','SMH',defense
        return 'WAIT_CASH',None,0.
    if row['bubble']:return safe('FADE')
    if ordinary:
        if access in ('hold','holdSlope'):
            if prior is None or age or prior=='A1':return 'DEFENSE','SMH',defense
        else:
            if prior=='A1':return 'ADD2','SOXL',.66
            if prior is None or (age and prior!='N'):return 'ADD1','SOXL',.33
    return ('DEEP'if not above and deep else 'ATTACK'if draw>=.15 else 'NORMAL'),'SOXL',.99

def carry(state,asset,age,flip):
    code={'TOP':'T','NORMAL':'N','WAIT':'D','DEFENSE':'D','ADD1':'A1'}.get(state,'X')
    return code,0 if asset=='SOXL'else min(2,1+(0 if flip else age))

def direction(signals,warm,mode,first):
    weak=False;month=None;prior=None;cold=0;out={}
    for day,bars in signals.items():
        row=bars['SMH'];k=mode(day)
        if k not in SPECS:k=E
        policy=SPECS[k]
        if policy[2]:
            if row['bull'] and row['relative']<0:weak=True
            elif month!=day[:7]and row['relative']>=0:weak=False
        else:weak=row['relative']<0
        month=day[:7]
        if day<first:
            out[day]=warm[day];state,asset,_,_=warm[day]
        else:
            state,asset,amt=step(row,weak,prior,cold,policy)
            tol=.20 if state=='NORMAL'and prior=='N'else .05
            if asset=='SMH':asset,amt,tol='SOXS',-amt/3,tol/3
            out[day]=state,asset,amt,tol
        prior,cold=carry(state,asset,cold,row['flip'])
    return out

