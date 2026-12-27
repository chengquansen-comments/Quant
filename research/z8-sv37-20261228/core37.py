"""SV37–39 unit inventory and pure reduction policies. No execution or account access."""
LABELS=['周度基础风险与分段退出','日线急震保护','天气等级控仓','相对弱势禁止新增','相对弱势专用恢复','模型减仓与再武装','模型专用恢复','普通补空折扣','天气额外回补','同类重复加倍',
        '方向牛熊与长均线','顶部锁定','15%回撤分段','深跌进攻分段','252日回撤复核','弱区20日线上方进攻','相对弱势月度记忆','均线斜率恢复','最短等待期','Sahm衰退复核','泡沫限制',
        '日线破位减档','普通进攻加档','低位反转加档','RSI延长']
def inventory(mode,gear):
    removed=set();added=[]
    if mode in ('cut','bare','cash','macro','skinny','middle','trim'):removed.update([5,7,15])
    if mode in ('cut','bare','cash','macro','skinny','middle'):removed.update([8,9,10])
    if mode in ('cut','bare','cash','macro'):removed.update([13,14,16,19])
    if mode in ('cut','bare','cash','skinny','middle'):removed.add(20)
    if mode=='skinny':removed.add(19)
    if mode=='bare':removed.add(18)
    if mode=='cash':added.append('弱区全现金')
    if gear!='original':removed.update([24,25])
    if gear.startswith('ratio'):
        removed.add(22);added.append('归一化跌幅减档')
    return sorted(removed),added
def direction(r,symbol,weak,prev,age,mode):
    bull=r['bull'];above=r['above200'];defense=.9 if bull else .5
    if r['top']or (prev=='TOP'and above):state,target,weight='TOP','SPY',.9
    elif not above:
        state,target,weight=('CASH',None,0.) if mode=='cash'else ('DEFENSE',symbol,defense)
    elif bull and weak:state,target,weight='RELATIVE',symbol,.99
    elif age and mode!='bare' and not r['rising20']:
        state,target,weight=('WAIT',symbol,defense)if prev in ('DEFENSE','WAIT')else ('WAIT_CASH',None,0.)
    else:state,target,weight=('NORMAL','SOXL',.99)if bull else ('NORMAL',symbol,.50)
    if mode=='macro' and r['sahm'] is not None and r['sahm']>=.5 and not above and not r['above50']:
        return 'SAHM',None,0.
    if target=='SOXL'and r['bubble']:
        return ('BUBBLE',symbol,.50)if above and r['above50']else ('BUBBLE',None,0.)
    return state,target,weight
def gear(cut,enabled,level,up,down):
    if cut:return down
    if enabled:return up
    return 1.

