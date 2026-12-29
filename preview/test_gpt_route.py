"""Offline protocol and decision tests. Never requests a live model."""
import json
import os
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch
from urllib import error

route = runpy.run_path(str(Path(__file__).with_name("gpt_route.py")))["route"]
module = route.__globals__
draft = "我想做一个讲哲学的公众号，告诉我应该怎么做。"
prior = ["给这个插件换个外观。", "Tab 采纳建议能做吗？"]


def response(**changes):
    data = dict(chat="new", mode="keep", chat_clear=True, mode_clear=False,
                reason="话题与正在进行的工作无关")
    data.update(changes)
    return dict(status="completed", output=[dict(type="message", content=[
        dict(type="output_text", text=json.dumps(data))])])


class RouterTests(unittest.TestCase):
    def setUp(self):
        key = patch.dict(os.environ, OPENAI_API_KEY="offline-only")
        net = patch("urllib.request.build_opener")
        key.start()
        self.transport = net.start()
        self.addCleanup(key.stop)
        self.addCleanup(net.stop)
        self.opener = self.transport.return_value.open
        self.read = self.opener.return_value.__enter__.return_value.read
        self.fake(response())

    def fake(self, result):
        self.read.return_value = json.dumps(result).encode()

    def test_protocol(self):
        self.assertEqual(route(draft, prior)["chat"], "new")
        req = self.opener.call_args.args[0]
        self.assertEqual(req.full_url, "https://api.openai.com/v1/responses")
        self.assertEqual(self.opener.call_args.kwargs["timeout"], 4)
        body = json.loads(req.data)
        self.assertFalse(body["store"])
        self.assertTrue(body["text"]["format"]["strict"])
        self.assertNotIn("offline-only", str(body))
        self.assertEqual(json.loads(body["input"])["history"], prior)

    def test_no_context(self):
        self.assertEqual(route(draft, [])["chat"], "current")

    def test_omit_sensitive_history(self):
        route(draft, ["discard", "密码是abcdef", "x"*500, "OPENAI_API_KEY=abc", "实验室"])
        body = json.loads(self.opener.call_args.args[0].data)
        history = json.loads(body["input"])["history"]
        self.assertEqual([len(x) for x in history], [240, 3])

    def test_never_send(self):
        for p in ["【本地】这个问题", "sk-abcdefghijklmn", "token=foo", "offline-only"]:
            self.assertEqual(route(p, prior)["status"], "sensitive")
        for p in ["/goal", "【继续】继续完成", "A"*1201, ""]:
            self.assertEqual(route(p, prior)["status"], "skip")
        os.environ["OPENAI_API_KEY"] = ""
        self.assertEqual(route(draft, prior)["status"], "no_key")
        self.transport.assert_not_called()

    def test_suppressions(self):
        self.fake(response(chat="side", mode="plan", mode_clear=True))
        self.assertEqual(route(draft, prior, mode="plan", side=True),
                         dict(chat="current", mode="keep", status="ok", reason=""))
        self.fake(response(chat_clear=False, mode="normal", mode_clear=True))
        self.assertEqual(route(draft, prior)["mode"], "keep")
        self.assertEqual(route(draft, prior, mode="persistent")["mode"], "normal")

    def test_combined(self):
        self.fake(response(chat="fork", mode="plan", mode_clear=True, reason="launch.exe"))
        item = route(draft, prior)
        self.assertEqual((item["chat"], item["mode"]), ("fork", "plan"))
        self.assertNotIn("exe", item["reason"])

    def test_bad_outputs(self):
        for packet in [response(chat="delete"), response(chat_clear=1), response(more=True),
                       {}, {"status": "incomplete"}, {"status": "completed", "output": [
                           {"type": "message", "content": [{"type": "refusal"}]}]}]:
            self.fake(packet)
            self.assertEqual(route(draft, prior)["status"], "error")

    def test_errors(self):
        for code, expected in [(401, "auth"), (403, "auth"), (429, "quota"), (500, "error")]:
            self.opener.side_effect = error.HTTPError("/", code, "mock", {}, None)
            self.assertEqual(route(draft, prior)["status"], expected)
        self.opener.side_effect = error.URLError(TimeoutError())
        self.assertEqual(route(draft, prior)["status"], "timeout")


if __name__ == "__main__":
    unittest.main()
