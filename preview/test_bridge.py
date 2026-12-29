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
    for question in ("现在仿真跑到哪了？", "目前进度如何了？", "测试跑完了吗？"):
        assert decide(dict(draft=question,history=last)) == dict(text="",status="skip")
    assert len(seen)==2
    for task in ("每隔十分钟检查仿真跑到哪了", "现在仿真跑到哪了？继续优化直到达标。"):
        assert decide(dict(draft=task,history=last))["status"]=="ok"
    assert len(seen)==4
with patch.dict(os.environ,OPENAI_API_KEY=""):
    assert decide(dict(draft="保留当前版本，再做一版对比仿真。",history=last))['text'].startswith("分支")
    assert decide(dict(draft="【本地】我想讨论一个新问题"))['status']=="sensitive"
    assert not decide(dict(draft="顺便问一下，什么是地弹？",history=last,side=True))["text"]
    work = ["比较两种架构的线性度和噪声，仿真还在跑。"]
    aside = "顺便问一下，B1dB 和 P1dB 有什么区别？"
    assert decide(dict(draft=aside,history=work))["text"].startswith("侧边对话")
    assert not decide(dict(draft=aside,history=[]))["text"]
    for follow_up in ("顺便问一下，这次 B1dB 是从哪里算的？",
                      "插一句，为什么这次的线性度反而更差了？",
                      "请在这里解释，什么是地弹？",
                      "先不用开侧边对话，什么是跨阻？",
                      "你能举个触发侧边对话的提示词示例吗？"):
        assert not decide(dict(draft=follow_up,history=work))["text"], follow_up
    assert not decide(dict(draft=aside,history=["今天专门学压缩点定义。"]))["text"]
with patch.dict(api, route=lambda *a: dict(status="timeout")):
    reply=decide(dict(draft=aside,history=work))
    assert reply["status"]=="timeout" and reply["text"].startswith("侧边对话")
    assert not decide(dict(draft=aside,history=work,side=True))["text"]
    assert not decide(dict(draft="顺便问一下，我们这个版本的噪声怎么这么高？",history=work))["text"]
with patch.dict(api, route=lambda *a: dict(status="ok",chat="side",mode="persistent",reason="持续监测")):
    for draft, expected in [
        ("仿真照常继续，我想临时补一课，什么是傅里叶变换？", "侧边对话（/side）"),
        ("开个侧边对话，每隔十分钟检查一次仿真进度。", "侧边对话（/side）  +  持续模式"),
    ]:
        assert decide(dict(draft=draft,history=work))["text"].splitlines()[0] == expected
print("Bridge: context, suppression and offline fallback passed")

