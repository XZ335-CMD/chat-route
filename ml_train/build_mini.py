"""Rebuild tiny policies from synthetic training only. No gradient iterations."""
import base64, io, os, runpy, zipfile, re, hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
HERE=ROOT/'ml_train'
OUT=ROOT/'preview/mini_route.pyz'
def load_data():
    return sum((runpy.run_path(str(HERE/name))['examples']()
                for name in ('seed.py','contrast.py','anchors.py')),[])
def reduce_terms(src,rows):
    """Ablation: keep only observed literal alternatives in topic hints.

    Never modify opt-outs, side chat suppression or any executable logic.
    """
    corpus='\n'.join([s.lower() for r in rows for s in [r['draft'],*r['history']]])
    def keep(m):
        domain=m[1]
        lines=[]
        for row in domain.splitlines():
            items=[t for t in row.split('|') if not t.isalnum() or t in corpus]
            lines.append('|'.join(items) or '(?!)')
        return 'domains="""'+'\n'.join(lines)+'"""'
    return re.sub('domains="""(.*?)"""',keep,src,flags=re.S)
def fitted(ridge=3.,threshold=5,profile='full'):
    for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
    import numpy as np
    path=HERE/'mini_policy.py'
    rows=load_data()
    src=path.read_text(encoding='utf8')
    if profile=='micro':
        src=reduce_terms(src,rows)
        import tempfile
        with tempfile.TemporaryDirectory(dir=HERE) as root:
            tiny=Path(root)/'mini.py'
            tiny.write_text(src,encoding='utf8')
            policy=runpy.run_path(str(tiny))
    else:
        policy=runpy.run_path(str(path))
    def extract(r):
        p=re.sub(r'“[^”]*”|「[^」]*」|"[^"]*"|\x60[^\x60]*\x60',' ',r['draft'].lower().strip())
        return policy['features'](p,' '.join(r['history'][-4:]).lower())
    x=np.asarray([extract(r) for r in rows],dtype=float)
    compact=profile in ('slim','logic','micro')
    if compact:x=x[:,:28]
    y=np.asarray([[float(r['chat']==c) for c in policy['C']] for r in rows])
    # Compare 3 actions against staying in place. No fourth vector needed.
    y=y[:,1:]-y[:,:1]
    w=np.linalg.solve(x.T@x+ridge*np.eye(x.shape[1]), x.T@y)
    # Signed values in [-128,127] stored with an unsigned offset.
    a=np.round(w*96).clip(-128,127)
    raw=(128+a).astype('uint8').tobytes()
    src=src.replace("W=b85decode(b'')",'W=b85decode('+repr(base64.b85encode(raw))+')')
    src=src.replace('\nT=0\n','\nT='+str(threshold)+'\n')
    if compact:
        src=src[:src.index('explore,transform,\n')]+ 'explore,transform]\n\n'+src[src.index('def classify('):]
    if profile=='logic':
        src=src[:src.index('from base64')] + src[src.index('C=('):src.index('W=b85')] + src[src.index('domains='):]
        src=src[:src.index('        z=[sum')] + (
            '        z=[65*x[4]+55*x[5]+35*x[3]-60,65*x[13]+60*x[14]+25*x[15]-85,\n'
            '           50*x[23]+45*x[25]+35*x[24]+20*x[8]-75]\n'
        )+src[src.index('        aside=x'):]
    src=src[src.index('import re'):]
    src='\n'.join(l for l in src.splitlines() if not l.startswith('#'))+'\n'
    link=(ROOT/'preview/context_link.py').read_text(encoding='utf8')
    # Publish readable sources; leave comments and docstrings out of the
    # self-contained worker. Use Python's parser to preserve string literals.
    import ast
    tree = ast.parse(src+'\n'+link)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.Module)) and ast.get_docstring(node):
            node.body.pop(0)
    packed = ast.unparse(tree)
    if ast.dump(ast.parse(packed)) != ast.dump(tree):
        raise ValueError("Mini source changed while packing")
    return (packed+'\n').encode('utf8')
def pack(files):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        for name,data in files.items():
            ent=zipfile.ZipInfo(name,date_time=(2026,1,1,0,0,0))
            ent.create_system=0
            z.writestr(ent,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    return buf.getvalue()
def deploy(data,out=OUT):
    tmp=out.with_suffix('.pending')
    tmp.write_bytes(pack({'__main__.py':data}))
    probe=runpy.run_path(str(tmp))
    assert probe['classify']('把刚才那张表发我',['整理结果'])['chat']=='current'
    print('source',len(data),'bundle',tmp.stat().st_size,'sha256',hashlib.sha256(tmp.read_bytes()).hexdigest())
    tmp.replace(out)
def adapter():
    """Extract only approved, local-only definitions. No network or history reader."""
    import ast
    parts=[]
    for path,names in [
        ('preview/gpt_route.py',('_SENSITIVE','blocks_side')),
        ('preview/bridge.py',('PROGRESS_ONLY','local_history')),
        ('plugins/chat-route/route.py',('LOOP','TITLES','MODE_NAMES'))]:
        src=(ROOT/path).read_text(encoding='utf-8-sig')
        for name in names:
            node,=[n for n in ast.parse(src).body if
                   (isinstance(n,ast.FunctionDef) and n.name==name) or
                   (isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name)
                    and n.targets[0].id==name)]
            parts.append(ast.get_source_segment(src,node))
    parts.append((HERE/'mini_adapter.py').read_text(encoding='utf8'))
    return ('\n'.join(parts)+'\n').encode('utf8')

if __name__=='__main__':
    core=fitted(profile='slim')
    deploy(core)
    deploy(core+adapter(),OUT.with_name('mini_worker.pyz'))
