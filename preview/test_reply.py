"""Synthetic offline checks for reply matching and fallback."""
import json,sqlite3,tempfile,runpy
from pathlib import Path
preview=Path(__file__).resolve().parent
mini=runpy.run_path(str(preview/'mini_worker.pyz'))
h=['正在整理测量报告，保留原始数据。','下一步你建议怎么做？']
a='我建议保留当前报告作为基线，另写一版按仪器归类的报告，两版分别维护。'
p='那就按你说的做。'
def reply(**kw):
 return mini['decide'](dict(dict(history=h,draft=p),**kw))['text']
assert reply(assistant=a).startswith('分支')
for alt in ['建议保留原稿，别开分支。','保留原稿，另开分支？我不建议这样做。','已完成。','不用另开分支，直接改原稿。','我建议只做备份，不另写一版。','【本地】'+a,'建议继续在原稿上调整。']:
 assert not reply(assistant=alt)
assert not reply(assistant=a,draft='先别改，我只是问问。')
assert not reply(assistant=a,side=True)
with tempfile.TemporaryDirectory(dir=preview) as td:
 root=Path(td)
 folder=root/'sessions';folder.mkdir()
 path=folder/'session-test.jsonl'
 db=sqlite3.connect(root/'state_5.sqlite')
 db.execute('create table threads(id text, rollout_path text, archived int,thread_source text,name text,title text)')
 db.execute('insert into threads values (?,?,0,"user",null,"A")',('test',str(path)))
 db.commit()
 def event(kind,**fields):
    return json.dumps(dict(type='event_msg',payload=dict(type=kind,**fields)),ensure_ascii=False)+'\n'
 def user(text):
    return event('item_completed',item=dict(type='UserMessage',content=[dict(type='text',text=text)]))
 lines=json.dumps(dict(type='session_meta',payload=dict(id='test')))+'\n'+user(h[0])+event('task_complete',last_agent_message='我建议保留原稿，另写一版')+user(h[1])+event('task_started')+event('agent_message',message='不要读取中间进度')+event('task_complete',last_agent_message=a)
 def get(context=h):
    return mini['previous_answer']('A',context,root)
 path.write_text(lines,encoding='utf8')
 assert get()==a and not get(['不同的前文',h[-1]]) and not get(['其他消息'])
 import os
 os.environ['CODEX_HOME']=str(root)
 assert reply(title='A').startswith('分支')
 for suffix in [event('turn_aborted'),event('thread_rolled_back'),user('新问题'),event('task_started'),'truncated']:
    path.write_text(lines+suffix,encoding='utf8')
    assert not get()
 path.write_text(lines,encoding='utf8')
 db.execute('insert into threads select * from threads');db.commit()
 assert not get()
 db.close()
print('verified')
