"""R / JLC56-cool equivalent daily direction kernel (SV43-exact). No I/O."""
def advance(r, weak, last, age):
    high, bull, draw = r['above200'], r['bull'], r['dd']
    if r['flip']:
        last, age = None, 0
    def protect(name):
        return (name, 'SMH', .5) if high else (name, None, 0.)
    if r['top'] or (last == 'T' and high):
        return protect('TOP')
    deep = draw >= (.20 if bull else .40)
    defense = .90 if bull else .50
    if not high:
        if draw < .15:
            return 'CASH', None, 0.
        if not deep and not r['above20']:
            return 'DEFENSE', 'SMH', defense
    elif not bull and draw < .15:
        return 'NORMAL', 'SMH', .50
    if bull and weak:
        return protect('FADE')
    if not deep and age and (not r['rising20'] or (not bull and age == 1)):
        return ('WAIT', 'SMH', defense) if last == 'D' else ('WAIT_CASH', None, 0.)
    if r['bubble']:
        return protect('FADE')
    if not high and not deep:
        if last == 'A1':
            return 'ADD2', 'SOXL', .66
        if last is None or (age and last != 'N'):
            return 'ADD1', 'SOXL', .33
    return ('DEEP' if not high and deep else 'ATTACK' if draw >= .15 else 'NORMAL'), 'SOXL', .99

def day(state, stamp, r):
    """Input after original warm-up. Output next memory and signed direction request."""
    last, age, weak, month = state
    if r['bull'] and r['relative'] < 0:
        weak = True
    elif stamp[:7] != month and r['relative'] >= 0:
        weak = False
    label, asset, weight = advance(r, weak, last, age)
    tolerance = .20 if label == 'NORMAL' and last == 'N' else .05
    code = {'TOP':'T', 'NORMAL':'N', 'WAIT':'D', 'DEFENSE':'D', 'ADD1':'A1'}.get(label,'X')
    age = 0 if asset == 'SOXL' else 1 if r['flip'] else min(age+1, 2)
    if asset == 'SMH':
        asset, weight, tolerance = 'SOXS', -weight/3, tolerance/3
    return (code, age, weak, stamp[:7]), (label, asset, weight, tolerance)
