"""Offline end-to-end checks. Run with python -I -B -S test_mini.py."""
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parent
WORKER = ROOT / "mini_worker.pyz"
ASIDE = "顺便问一下，什么是透视法？"
LOOP = "每隔十分钟检查一次，直到全部完成。"
ALT = "保留原菜单，另做一版，先比较几种方案。"
SIDE = "侧边对话（/side）"
FORK = "分支（/fork）"


def request(draft, **fields):
    return {"history": ["正在整理食谱和菜单。"], "draft": draft, **fields}


# A failed network call could otherwise be swallowed by a fallback. Record
# attempts before rejecting them, then check even if the worker exits cleanly.
GUARD = """
import os, runpy, sys
attempts = []
def check(event, args):
    if (event.startswith(('socket.', 'subprocess.')) or event == 'os.system'
            or event == 'open' and args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT)):
        attempts.append(event)
        raise PermissionError(event)
sys.addaudithook(check)
sys.argv.pop(0)
runpy.run_path(sys.argv[0], run_name='__main__')
if attempts:
    raise SystemExit(str(attempts))
"""


class MiniTests(unittest.TestCase):
    def worker(self, frames, *, guarded=False):
        data = b"".join((f if isinstance(f, bytes) else json.dumps(
            f, ensure_ascii=False).encode("utf-8")) + b"\n" for f in frames)
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR") if k in os.environ}
        cmd = [sys.executable, "-I", "-B", "-S", "-u"]
        if guarded:
            env["OPENAI_API_KEY"] = "DUMMY_ENV_MARKER"
            cmd.extend(["-c", GUARD])
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copyfile(WORKER, Path(tmp) / WORKER.name)
            proc = subprocess.run(cmd + [WORKER.name, "--local-worker"], cwd=tmp,
                                  env=env, input=data, capture_output=True, timeout=10)
            self.assertEqual(os.listdir(tmp), [WORKER.name])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, b"")
        lines = proc.stdout.splitlines()
        self.assertEqual(len(lines), len(frames))
        replies = [json.loads(line) for line in lines]
        for reply in replies:
            self.assertEqual(set(reply), {"status", "text"})
            self.assertIsInstance(reply["text"], str)
            self.assertIsInstance(reply["status"], str)
            self.assertNotIn("MARKER", reply["text"])
        return replies

    def test_bridge_compatibility(self):
        cases = [
            (ASIDE, SIDE),
            ("换个话题，起草一份租房申请。", "新对话"),
            ("保留原菜单，另做一版素食菜单。", FORK),
            (ALT, FORK + "  +  计划模式"),
            (LOOP, "当前对话  +  持续模式"),
            ("这次菜单里为什么没算甜点？", ""),
            ("现在进度如何？", ""),
        ]
        messages = [request(d) for d, _ in cases]
        replies = self.worker(messages)
        with patch.dict(os.environ, OPENAI_API_KEY=""):
            decide = runpy.run_path(str(ROOT / "bridge.py"))["decide"]
            for msg, (_, title), reply in zip(messages, cases, replies):
                with self.subTest(title=title):
                    other = decide(dict(msg, engine="rules"))
                    self.assertEqual(other["text"].partition("\n")[0], title)
                    self.assertEqual(reply["status"], "skip" if other["status"] == "skip" else "mini")
                    self.assertEqual(reply["text"].partition("\n")[0], title)
                    if title:
                        self.assertTrue(reply["text"].partition("\n")[2].strip())
                    else:
                        self.assertEqual(reply["text"], "")

    def test_context_and_modes_change_in_one_process(self):
        cases = [
            (request(ASIDE), SIDE),
            (request(ASIDE, history=["今天专门学习透视法的定义。"]), ""),
            (request(ASIDE, history=[]), ""),
            (request(ASIDE, side=True), ""),
            (request(ASIDE), SIDE),
            (request(ALT, mode="plan"), FORK),
            (request(LOOP, mode="persistent"), ""),
            (request("连续几轮都没有进展，退一步重新评估路线。", mode="persistent"),
             "当前对话  +  计划模式"),
            (request("就做这一次，完成后停止。", mode="persistent"), "当前对话  +  普通模式"),
        ]
        replies = self.worker([msg for msg, _ in cases])
        self.assertEqual([r["status"] for r in replies], ["mini"] * len(cases))
        self.assertEqual([r["text"].partition("\n")[0] for r in replies],
                         [title for _, title in cases])

    def test_engine_override_and_privacy(self):
        msg = request(ASIDE + " DRAFT_MARKER", history=["整理菜单 CONTEXT_MARKER"],
                      title="TITLE_MARKER", mainline="SUMMARY_MARKER")
        plain, forced, sensitive, filtered, skipped = self.worker([
            msg, dict(msg, engine="gpt"),
            request("密码是DUMMY_MARKER，换个话题。", engine="gpt"),
            request(ASIDE, history=["密码是DUMMY_MARKER"]),
            request("【继续】换个话题，起草一份申请。"),
        ], guarded=True)
        self.assertEqual(forced, plain)
        self.assertEqual(plain["status"], "mini")
        self.assertTrue(plain["text"].startswith(SIDE + "\n"))
        self.assertEqual(sensitive, {"status": "sensitive", "text": ""})
        self.assertEqual(filtered, {"status": "mini", "text": ""})
        self.assertEqual(skipped, {"status": "skip", "text": ""})

    def test_invalid_frames_do_not_break_the_next_request(self):
        bad = [b"{MARKER", b"\xff", {}, {"draft": None}]
        replies = self.worker(bad + [request(ASIDE)])
        self.assertEqual(replies[:-1], [{"status": "mini_error", "text": ""}] * len(bad))
        self.assertEqual(replies[-1]["status"], "mini")
        self.assertTrue(replies[-1]["text"].startswith(SIDE + "\n"))


if __name__ == "__main__":
    unittest.main()
