"""Route using the verified foreground thread, otherwise use the panel alone."""
import os
import json
import re
import runpy
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
api = runpy.run_path(str(root / "gpt_route.py"))
local = runpy.run_path(str(root / "suggest.py"))
router = local["router"]
source = runpy.run_path(str(root / "history_source.py"))
_learner = None


def local_history(history, sensitive):
    # Do not join instructions across a private turn, a command or an opt-out.
    visible = []
    for text in history[-4:]:
        if (not isinstance(text, str) or not text.strip() or sensitive.search(text)
                or text.lstrip().startswith(("# AGENTS.md", "<", "/", "【继续】"))):
            visible.clear()
        else:
            visible.append(text[:500])
    return visible


def classify_local(p, history, mode, side):
    global _learner
    if _learner is None:
        _learner = runpy.run_path(str(root / "local_ml.py"))
    safe = local_history(history, api["_SENSITIVE"])
    result = _learner["classify"](p, safe, mode, side)
    if result["chat"] == "side" and api["blocks_side"](p):
        result["chat"] = "current"
    return result

# Only a complete status question may bypass routing. A schedule, an action,
# or a second question must still go through the normal decision.
PROGRESS_ONLY = re.compile(
    r"(?:请问|问一下|顺便问一下)?[，,]?(?:现在|目前|当前)?"
    r"(?:仿真|后仿|任务|测试|验证)?(?:现在|目前)?"
    r"(?:进度(?:如何|怎么样|到哪(?:里|一步)?)|(?:跑|做|进行)到哪(?:里|一步)?|"
    r"(?:跑|做|测)完了[吗没]|有进展吗)了?[？?。！!]*")


def local_aside(p, history):
    """Without semantic context, require positive evidence of a digression."""
    if not history or api["blocks_side"](p):
        return False
    if re.search(r"怎么用|怎么开|什么时候|示例|测试|提醒|插件|用法|提示词", p):
        return False
    if re.search(r"(?:开个?|到|用|在)\s*(?:侧边对话|/side\b|side chat)", p, re.I):
        return True
    if re.search(r"这次|这[个两一]|我们|实际|本次|刚才|结果|还能|怎么改|是否满足|为什么没|重跑|再跑",
                 re.sub(r"(?:不用|无需|不要)(?:分析|考虑|讨论|结合)我们", "", p)):
        return False
    if re.search(r"专门学|教我|给我讲课|学习一下", " ".join(history[-2:])):
        return False
    return bool(re.search(router["ASIDE"], p, re.I) or
                re.search(r"补个基础|补一课|补个背景|只讲原理|只解释定义|单独讲一下", p))


def decide(msg):
    p = msg["draft"].strip()
    history = msg.get("history", [])
    side, mode = bool(msg.get("side")), msg.get("mode")
    none = {"text": "", "status": "skip"}
    if not 4 <= len(p) <= 1200 or p.startswith(("【继续】", "/", "<", "# AGENTS.md", "\x60\x60\x60")):
        return none
    if PROGRESS_ONLY.fullmatch("".join(p.split())):
        return none
    # Unversioned clients used the original GPT protocol. The new desktop
    # requests an engine explicitly; unknown values never select the network.
    engine = msg.get("engine", "gpt")
    if api["_SENSITIVE"].search(p):
        return dict(none, status="sensitive")
    bg = None
    stats = {}
    if engine == "gpt" and msg.get("title") and not side and os.getenv("OPENAI_API_KEY"):
        try:
            bg = source["resolve"](msg["title"],history,api["_SENSITIVE"])
        except Exception:
            bg = None
    if engine == "ml":
        try:
            r = classify_local(p,history,mode,side)
        except Exception:
            r = {"status":"ml_error"}
    elif engine != "gpt":
        r = {"status":"rules"}
    elif bg:
        history = bg["recent"]
        stats["count"] = str(bg["count"])
        if bg["older"]:
            stats["fingerprint"] = bg["fingerprint"]
            if msg.get("fingerprint")==bg["fingerprint"] and msg.get("mainline"):
                bg["mainline"] = msg["mainline"]
                stats["mainline"] = bg["mainline"]
            stats["summarySource"] = "cached" if bg.get("mainline") else "fresh"
        r = api["route"](p,history,mode,side,bg)
        if r.get("mainline"):
            stats["mainline"] = r["mainline"]
    else:
        r = api["route"](p, history, mode, side)
    status = r["status"]
    if status in ("skip", "sensitive"):
        return dict(none, status=status)
    if status not in ("ok","ml"):
        chat, stage = router["advice"](p, history or [""], mode)
        allow_aside = not side and local_aside(p, history)
        if chat and chat[0] == "side" and not allow_aside:
            chat = None
        if not chat and allow_aside and re.search(router["ASK"] + r"|[?？]|什么是|区别|补一课|讲一|说说", p, re.I):
            chat = ("side", "")
        if not chat and not stage:
            return {"text": local["suggest"](p, mode, not allow_aside), "status": status}
        r = dict(chat=chat[0] if chat else "current", mode=stage[0] if stage else "keep", reason="")
    # Continuing the main task does not ask the side chat to keep running.
    if (r["chat"] == "side" and r["mode"] == "persistent"
            and not re.search(router["LOOP"] + r"|持续模式|定期|持续执行|周期性|persistent mode", p, re.I)):
        r = dict(r, mode="keep", reason="临时补充背景，主线可继续")
    if r["chat"] == "current" and r["mode"] == "keep":
        return dict(none, status=status, **stats)
    title = router["TITLES"].get(r["chat"], "当前对话")
    if r["mode"] != "keep":
        title += "  +  " + router["MODE_NAMES"][r["mode"]]
    return dict(text=title + "\n" + (r["reason"] or "本地规则"), status=status, **stats)


def local_line(line):
    # No title resolution, API access or retained prompt cache in this process.
    try:
        msg = json.loads(line)
        msg["engine"] = "ml"
        return json.dumps(decide(msg))
    except Exception:
        return '{"text":"","status":"ml_error"}'


if __name__ == "__main__" and sys.argv[1:] == ["--local-worker"]:
    for line in sys.stdin.buffer:
        print(local_line(line), flush=True)
        del line
elif __name__ == "__main__":
    try:
        sys.stdout.buffer.write(json.dumps(decide(json.loads(sys.stdin.buffer.read(65536)))).encode("ascii"))
    except Exception:
        print('{"text":"","status":"error"}')

