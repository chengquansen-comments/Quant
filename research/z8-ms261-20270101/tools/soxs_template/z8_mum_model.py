"""Pure, symmetric, basket-wide permission. All weights are pre-gate requests."""
def tilt(k,v,m,score,center,amp):
    d=min(1.,max(-1.,score-center))
    if amp<=0. or v<=1e-12 or m<=1e-12 or d<=0.:return d
    if k=='260L':
        target=min(1.,d*m/v)
    else:
        z=(m-v)/max(m,v)
        debit=d*min(z,0.) if k in ('257V','259J')else 0.
        gain=(1.-d)*max(0.,score)*max(z,0.) if k in ('258R','259J')else 0.
        target=d+debit+gain
    return min(1.,max(0.,d+amp*(target-d)))
