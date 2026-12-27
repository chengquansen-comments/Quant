from replay33_r3 import *
def seal(d):
    z=load(d/'protocol.json')
    if d==inside:freeze(d,protocol())
    seal_sv.finish(d,dict(paths=len(load(d/'index.json')),primary=z['parameters']['primary'],orders=False,promotion=False,independent_forward=0,
        finalizer=digest(Path(__file__))))
if __name__=='__main__':seal(inside if sys.argv[1]=='inside'else portfolio)
