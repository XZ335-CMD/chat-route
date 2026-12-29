"""No network. Drive classification through the same Python bridge as the overlay."""
from pathlib import Path
import runpy
from unittest.mock import patch
import os

m=runpy.run_path(str(Path(__file__).with_name("bridge.py")))
decide=m['decide']
g=decide.__globals__
api=g['api']
draft='我想做一个讲哲学的公众号，告诉我应该怎么做。'
last=['当前任务是插件界面改造']
seen=[]
def fake(p,h,mode,side):
    seen.append((p,h,mode,side))
    return dict(chat='new' if h==last else 'current',mode="keep",reason="话题已经改变",status='ok')
with patch.dict(api,route=fake):
    assert decide(dict(draft=draft,history=last))["text"]=="新对话\n话题已经改变"
    assert seen[-1]==(draft,last,None,False)
    assert not decide(dict(draft=draft,history=["公众号要如何选题？"]))["text"]
    assert not decide(dict(draft="【继续】继续跑多轮仿真"))["text"]
    assert len(seen)==2
with patch.dict(os.environ,OPENAI_API_KEY=""):
    assert decide(dict(draft="保留当前版本，再做一版对比仿真。",history=last))['text'].startswith("分支")
    assert decide(dict(draft="【本地】我想讨论一个新问题"))['status']=="sensitive"
    assert not decide(dict(draft="顺便问一下，什么是地弹？",history=last,side=True))["text"]
print("Bridge: context, suppression and offline fallback passed")

