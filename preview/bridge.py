"""Route using the verified foreground thread, otherwise use the panel alone."""
import os
import json
import runpy
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
api = runpy.run_path(str(root / "gpt_route.py"))
local = runpy.run_path(str(root / "suggest.py"))
router = local["router"]
source = runpy.run_path(str(root / "history_source.py"))


def decide(msg):
    p = msg["draft"].strip()
    history = msg.get("history", [])
    side, mode = bool(msg.get("side")), msg.get("mode")
    none = {"text": "", "status": "skip"}
    if not 4 <= len(p) <= 1200 or p.startswith(("【继续】", "/", "<", "# AGENTS.md", "\x60\x60\x60")):
        return none
    bg = None
    stats = {}
    if (msg.get("title") and not side and os.getenv("OPENAI_API_KEY")
            and not api["_SENSITIVE"].search(p)):
        try:
            bg = source["resolve"](msg["title"],history,api["_SENSITIVE"])
        except Exception:
            bg = None
    if bg:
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
    if status != "ok":
        chat, stage = router["advice"](p, history or [""], mode)
        if side and chat and chat[0] == "side":
            chat = None
        if not chat and not stage:
            return {"text": local["suggest"](p, mode, side), "status": status}
        r = dict(chat=chat[0] if chat else "current", mode=stage[0] if stage else "keep", reason="")
    if r["chat"] == "current" and r["mode"] == "keep":
        return dict(none, status=status, **stats)
    title = router["TITLES"].get(r["chat"], "当前对话")
    if r["mode"] != "keep":
        title += "  +  " + router["MODE_NAMES"][r["mode"]]
    return dict(text=title + "\n" + (r["reason"] or "本地规则"), status=status, **stats)


if __name__ == "__main__":
    try:
        sys.stdout.buffer.write(json.dumps(decide(json.loads(sys.stdin.buffer.read(65536)))).encode("ascii"))
    except Exception:
        print('{"text":"","status":"error"}')

