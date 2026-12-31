"""Local private worker tests. Never post any draft, even if a key is present."""
import runpy
import json
from pathlib import Path
from unittest.mock import patch

g=runpy.run_path(str(Path(__file__).with_name("bridge.py")))
decide=g["decide"]
msg=dict(title="ignore",history=["正在对比两个方案的实验结果。"],engine="ml",
         draft="顺便问一下，置信区间是什么意思？")
with patch.dict("os.environ", OPENAI_API_KEY="non-network-test"), \
     patch.dict(g['api'],route=lambda *a:(_ for _ in ()).throw(AssertionError("API used"))), \
     patch.dict(g['source'],resolve=lambda *a:(_ for _ in ()).throw(AssertionError("history used"))), \
     patch("socket.socket") as network:
    assert decide(msg)["text"].startswith("侧边对话")
    assert not decide(dict(msg,side=True))["text"]
    assert not decide(dict(msg,history=[]))["text"]
    assert not decide(dict(msg,history=["密码是test"]))["text"]
    assert not decide(dict(msg,draft="刚才那次实验的结果为什么跟预期不一样？"))["text"]
    assert decide(dict(msg,draft="保留原思路，另试一种方法解释这组数据。"))["text"].startswith("分支")
    assert decide(dict(msg,draft="【本地】测试侧边"))["status"]=="sensitive"
    assert decide(dict(msg,draft="【继续】测试侧边"))["status"]=="skip"
    assert decide(dict(msg,engine="rules"))["status"]=="rules"
    assert decide(dict(msg,engine="other"))["status"]=="rules"
    assert json.loads(g["local_line"](json.dumps(dict(msg,engine='gpt')).encode()))["status"]=="ml"
    assert json.loads(g["local_line"](b'bad-frame'))["status"]=="ml_error"
    with patch.dict(decide.__globals__,_learner={}):
        assert decide(msg)["status"]=="ml_error"
    fake=dict(chat="fork",mode="plan",reason="备选方案",status="ml")
    worker=decide.__globals__['_learner']
    with patch.dict(worker, classify=lambda *a:fake):
        assert "计划模式" in decide(msg)["text"]
    network.assert_not_called()
print("ML engine: classifications, opt-outs, isolation, fallback and worker protocol passed")
