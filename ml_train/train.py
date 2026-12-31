"""Rebuild both L2-regularized linear classifiers. No runtime NumPy dependency."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
from pathlib import Path
import runpy, json
from collections import Counter

ROOT=Path(__file__).resolve().parents[1]
model=runpy.run_path(str(ROOT/'preview/local_ml.py'))
program=runpy.run_path(str(ROOT/'ml_train/program_weights.py'))

def examples():
    rows=runpy.run_path(str(ROOT/'ml_train/seed.py'))['examples']()
    for name in ('contrast.py','anchors.py'):
        rows.extend(runpy.run_path(str(ROOT/'ml_train'/name))['examples']())
    return rows

def vector(r):
    result=model['features'](r['draft'],r['history'],r['mode'],r['side'])
    # Keep hand-set interactions out of fitting, including in future rebuilds.
    for name in program['DELTA']:
        result.pop(name,None)
    return result

def fit(rows):
    import numpy as np
    f=[vector(r) for r in rows]
    counts=Counter(k for a in f for k in a)
    cols=sorted(k for k,n in counts.items() if n>=2 or not k.startswith('#'))
    x=np.array([[a.get(k,0.) for k in cols] for a in f],dtype=float)
    weights=[]
    for target,labels in [('chat',model['CHATS']),('stage',model['MODES'])]:
        y=np.array([[r[target]==name for name in labels] for r in rows],dtype=float)
        assert (y.sum(axis=1)==1).all()
        freq=y.sum(axis=0)
        sw=(y@((len(rows)/4/freq)**.25)).reshape(-1,1)
        w=np.zeros((len(cols),4))
        # Full-batch multinomial logistic regression with a ridge penalty.
        # The step is bounded by the top eigenvalue of the weighted Gram matrix.
        v=np.ones((len(cols),1))
        for _ in range(14):
            v=x.T@((x@v)*sw)
            norm=np.linalg.norm(v)
            v/=norm
        ridge=.54
        lr=1/(.5*norm+ridge)
        u=w.copy()
        for i in range(240):
            z=x@u
            e=np.exp(z-z.max(axis=1,keepdims=True))
            grad=x.T@((e/e.sum(axis=1,keepdims=True)-y)*sw)+ridge*u
            nxt=u-lr*grad
            u=nxt+(i/(i+3))*(nxt-w)
            w=nxt
        print(target,dict(zip(labels,freq.astype(int).tolist())))
        weights.append(w)
    matrix=np.round(1000*np.hstack(weights)).astype(int)
    return dict(version=model['VERSION'],labels=list(model['CHATS']+model['MODES']),
                examples=len(rows),weights={k:v.tolist() for k,v in zip(cols,matrix) if abs(v).max()>=5})

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--candidate',action='store_true',help='Stage weights without changing the running version')
    args=parser.parse_args()
    rows=examples()
    obj=fit(rows)
    path=ROOT/'ml_train/candidate.json' if args.candidate else program['SOURCE']
    temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8')
    temp.replace(path)
    if not args.candidate:program['build'](obj)
    print(len(rows),'training rows',len(obj['weights']),'features',path.stat().st_size,'bytes')
