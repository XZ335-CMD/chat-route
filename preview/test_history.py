"""Synthetic branch history and API isolation checks, fully offline."""
import json
import os
from pathlib import Path
import runpy
import sqlite3
from tempfile import TemporaryDirectory
from unittest.mock import patch

bridge = runpy.run_path(str(Path(__file__).with_name('bridge.py')))
source, api = bridge['source'], bridge['api']
ids = [str(i)*36 for i in range(3)]

with TemporaryDirectory() as tmp, patch.dict(os.environ, CODEX_HOME=tmp, OPENAI_API_KEY='fake-test-key'):
    root = Path(tmp)
    (root/'sessions').mkdir()
    db = sqlite3.connect(root/'state_5.sqlite')
    db.execute('CREATE TABLE threads(id,name,title,archived,thread_source,rollout_path)')
    limit = 0
    for i, tid in enumerate(ids):
        path = root/'sessions'/(tid+'.jsonl')
        db.execute("INSERT INTO threads VALUES(?,?,NULL,0,'user',?)",(tid,str(i),str(path)))
        meta = dict(id=tid)
        if i:
            meta.update(history_base=dict(thread_id=ids[i-1],end_ordinal_exclusive=limit,end_byte_offset=offset))
        with path.open('wb') as f:
            def write(n,kind,data):
                f.write(json.dumps(dict(ordinal=n,type=kind,payload=data)).encode()+b'\n')
            write(limit,'session_meta',meta)
            limit += 1
            for t in ['phase'+str(i),'password: hidden','update'+str(i),'ok','excluded']:
                if t=='excluded':
                    offset=f.tell()
                    if i==2:
                        break
                write(limit,'event_msg',dict(type='item_completed',item=dict(type='UserMessage',content=[dict(type='text',text=t)])))
                if t!='excluded':
                    limit += 1
    db.commit()
    db.close()
    def fetch(bubbles):
        return source['resolve']('2',bubbles,api['_SENSITIVE'])
    assert not fetch(['ok']) and not fetch(['unrelated','ok'])
    history=['update2','ok']
    bg=fetch(history)
    assert bg['older']+bg['recent']==[x for i in range(3) for x in ('phase'+str(i),'update'+str(i),'ok')]
    assert len(bg['recent'])==4 and len(source['select_samples'](list(range(99))))==24
    seen=[]
    def post(payload,key):
        data=json.loads(payload['input'])
        seen.append(data)
        result = (dict(mainline='short summary') if 'older' in data else
                  dict(chat='current',mode='keep',chat_clear=False,mode_clear=False,reason=''))
        return dict(status='completed',output=[dict(type='message',content=[dict(type='output_text',text=json.dumps(result))])])
    with patch.dict(api['route'].__globals__,_post=post):
        msg=dict(title='2',history=history,draft='test only')
        first=bridge['decide'](msg)
        second=bridge['decide'](dict(msg,**first))
        assert first['summarySource']=='fresh' and second['summarySource']=='cached'
        assert len(seen)==3 and seen[0]==dict(older=bg['older'])
        assert seen[1]==seen[2] and 'older' not in seen[1] and seen[1]['history']==bg['recent']
        assert bridge['decide'](dict(msg,side=True))['status']=='ok' and 'mainline' not in seen[-1]
        assert bridge['decide'](dict(msg,fingerprint='wrong',mainline='foreign'))['summarySource']=='fresh'
    db=sqlite3.connect(root/'state_5.sqlite')
    db.execute("UPDATE threads SET name='2' WHERE name='1'")
    db.commit()
    db.close()
    assert not fetch(history)
print('History: nested forks, matching, privacy, isolated summary and cache passed')
