"""Offline Codex UserPromptSubmit hook. No model calls or prompt logs."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time

TITLES = {"new": "新对话", "side": "侧边对话（/side）", "fork": "分支（/fork）"}
WINDOW = 300
LIMIT = 4 * 1024 * 1024


def history(path, prompt, packet):
    """Inspect bounded tail. Ignore system instructions, tool output and assistant text."""
    if not path or not Path(path).is_file():
        return [], None, False
    messages, legacy = [], []
    current = "plan" if packet.get("permission_mode") == "plan" else None
    active = packet.get("turn_id")
    with open(path, "rb") as f:
        head = f.readline(262144)
        if head.endswith(b"\n"):
            meta = json.loads(head).get("payload", {})
            source = str(meta.get("thread_source", "")) + str(meta.get("source", ""))
            if re.search("subagent|side_chat|sidechat", source, re.I):
                return [], None, False
        size = f.seek(0, 2)
        f.seek(max(0, size - LIMIT))
        if size > LIMIT:
            f.readline(LIMIT)
        for line in f:
            if len(line) > 262144 or not any(key in line for key in (b'"user', b'"task_started"', b'"turn_context"')):
                continue
            try:
                event = json.loads(line)
                item = event.get("payload", {})
                if active and item.get("turn_id") == active and (
                        item.get("type") == "task_started" or event.get("type") == "turn_context"):
                    mode = item.get("collaboration_mode_kind") or (item.get("collaboration_mode") or {}).get("mode")
                    if mode in ("plan", "persistent"):
                        current = mode
                if event.get("type") == "response_item" and item.get("role") == "user":
                    body = " ".join(x.get("text", "") for x in item["content"]
                                    if x.get("type") in ("input_text", "text")).strip()
                    if body and not body.startswith(("<", "# AGENTS.md", "# Context from my IDE")):
                        messages.append(body[:2000])
                elif event.get("type") == "event_msg" and item.get("type") == "user_message":
                    legacy.append(item["message"].strip()[:2000])
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
    lines = messages or legacy
    if lines and lines[-1] == prompt[:2000]:
        lines.pop()
    return lines[-4:], current, True


EXEC = r"正在|执行|版图|后仿|仿真|跑一下|跑完|实现|开发|调试|修复|优化|验证|修改|排查|搭建|重构|设计|提取|流片|撰写|编写|测试|生成|绘制|部署|\b(?:run|implement|build|fix|debug|simulate|optimize|deploy|review)\b"
ACTION = r"实现|尝试|试试|试一下|做一?个|做一?版|做套|验证|仿真|各跑|跑一|优化|修改|探索|设计|搭建|重写|开发|推进|调研|\b(?:implement|try|build|simulate|explore|test)\b"
ALT = r"另(?:外)?一?(?:套|版|种|条路线|个(?:方案|版本|架构|方向|思路|分支))|备选|替代(?:路线|架构|方案|设计)|并行.{0,8}(?:方案|版本|路线)|保留.{0,10}(?:原|现有|当前|基线).{0,18}(?:再|试|新|改|做|用)|(?:独立|单独).{0,7}(?:修改|改一版|新建|做一版)|(?:基于|沿用).{1,14}(?:新版本|新方案)|\b(?:alternative (?:design|approach)|another version|in parallel)\b"
ASK = r"为什么|为何|原理|解释|怎么理解|什么意思|是什么|有什么区别|有何区别|会不会|怎么样|什么影响|会怎样|是否可能|有可能吗|能不能|是否可行|有没有可能|可不可以|假设|如果|要是|\b(?:what if|explain|why|how does)\b"
ASIDE = r"^(?:顺便(?:问|请教)|插(?:一)?句|插个题外话|题外话|岔开一下|临时问|先问个|好奇问|by the way|quick aside)"
RESET = r"从零开始.{0,10}(?:审|评|复核)|重新独立|不要参考.{0,10}(?:之前|前面|已有|先前|上文)|抛开.{0,10}(?:之前|前面|已有|先前|上文)|不受.{0,12}(?:影响|干扰).{0,8}(?:评|审)|独立(?:审查|复核|评审|审阅)|第二意见|全新视角|fresh eyes|independent review|second opinion"
DOMAINS = {
    "rf": r"n[- ]?path|射频|电路|晶体管|芯片|接收机|版图|仿真|流片|地线|供电|寄生|混频|振荡器|噪声系数|地弹|功耗|增益|带宽|功放|阻抗|电容|\b(?:lna|vco|adc|pga|pex|lvs|drc|spectre|virtuoso|emx|rfic|cadence)\b",
    "tools": r"codex|插件|侧边对话|worktree|git\b|上下文|提示词|python|前端页面|数据库|脚本|编程",
    "career": r"职业规划|职业发展|找工作|跳槽|薪资|求职|简历|面试准备|就业方向",
    "travel": r"旅行攻略|旅行计划|旅游攻略|旅游计划|行程规划|订机票|游玩路线|旅游路线",
    "life": r"健身计划|减脂食谱|租房攻略|晚饭吃什么|婚礼致辞|生日祝福|做菜教程",
}


def tags(s):
    return {name for name, pattern in DOMAINS.items() if re.search(pattern, s)}


def classify(prompt, previous):
    p = prompt.strip().lower()
    if not previous or len(p) < 4 or len(p) > 1200 or p.startswith(("/", "【继续】", "<")):
        return
    if re.search(r"就在(?:这里|本对话)|留在(?:当前|本)对话|不(?:要|用)(?:提醒|分支|开新|切换)|(?:如何|怎么|需不需要|什么时候|建议我|要不要).{0,12}(?:侧边对话|分支|新对话)|(?:帮我|请)(?:开|创建|切换到).{0,5}(?:侧边对话|分支|新对话)|举例|示例提示词|(?:新对话|分支|侧边对话).{0,12}(?:区别|怎么用|何时用)", p):
        return
    p = re.sub(r'“[^”]*”|「[^」]*」|"[^"]*"|\x60[^\x60]*\x60', " ", p)
    recent = " ".join(previous).lower()
    ask = bool(re.search(ASK, p))
    if re.search(r"^(?:继续|接着|回到主线|返回主线|依据刚才|按刚才|按原计划|按上面|进度如何|不是|纠正|你刚才|你为什么|为什么你|为什么没有|为什么没|为什么不|为什么要|报错|这一步|先别|先不要|暂停|停止|取消|不要改|continue\b|resume\b)", p):
        return
    if re.search(RESET, p) and not re.search(RESET, recent) and not re.search(r"不用|不需要|不要独立|能否解释", p):
        return "new", "这次要求独立判断，原对话里的结论可能影响评估。"
    new, old = tags(p), tags(recent)
    if re.search(r"^(?:换个话题|换一个话题|聊点别的|跟.{0,8}无关|与.{0,8}无关|unrelated question)", p):
        return "new", "话题已切换，新任务可以单独开始。"
    if new and old and not new & old and new & {"career", "travel", "life"}:
        return "new", "新问题与最近的任务属于不同主题。"
    branch = re.search(ALT, p) or re.search(r"探索.{0,6}(?:新设计|新架构|新方案)", p) or re.search(r"(?:换成|改成|重新设计).{0,12}(?:架构|拓扑).{0,16}(?:验证|仿真|优化|对比)", p)
    if not ask and re.search(ACTION, p) and branch and not re.search(r"不(?:用|要|必).{0,5}(?:另|新建|并行)|取消|放弃|只(?:看|检查|比较|对比)", p):
        if not re.search(ALT, previous[-1].lower()):
            return "fork", "你准备推进另一套方案，可以继承背景并分别保留两条路线。"
    if re.search(ASIDE, p) and (ask or "?" in p or "？" in p or "问" in p[:6]):
        return "side", "这是临时追问，可以保留当前背景，单独讨论。"
    if not re.search(EXEC, recent) or not ask:
        return
    if re.search(r"失败|错误|报错|异常|崩溃|不通过|跑不|超时|结果不|不一致|原因|进度|怎么修|怎么解决|怎么改|哪一步|修复|然后|并继续|再跑|执行|重新跑|如何验证", p):
        return
    if re.search(ASK, previous[-1].lower()) and not re.search(r"帮我.{0,6}(?:跑|做|修改)", previous[-1]):
        return
    if re.search(r"原理|解释一下|解释下|什么意思|有什么区别|怎么理解|为什么.{1,36}(?:影响|导致|会|产生)|如果.{1,70}(?:影响|怎么样|会不会|怎样|如何|可行|更好)|what if|how does", p):
        return "side", "主线正在推进具体工作，这个原理或假设可以单独讨论。"



MODE_NAMES = {"plan": "计划模式", "persistent": "持续模式", "normal": "普通模式"}
COOLDOWN = 1800
STALL = (r"没(?:有)?(?:明显)?(?:改善|改进|效果|进展|提升|用|变化|起色|收敛)|无(?:效|改善|进展|提升)|"
         r"不收敛|没变|卡住|停滞|越调越差|都失败|还是不行|仍然不行|no improvement|stalled")
REPEAT = r"反复|多次|连续|几轮|多轮|[两三四五六七八九十2-9\d]+(?:次|轮|版)|反反复复|repeated"
REVIEW = r"重审|重新(?:规划|梳理|评估|考虑|审视|设计|分析)|换个?思路|复盘|调整方向|换.{0,3}路线|rethink|reassess"
UNCERTAIN = (r"(?:方案|路线|架构|方向|设计|思路|拓扑|技术路径).{0,9}(?:未定|没定|没确定|未确定|未确认|还没|没有确定|不确定|未敲定|不明确|待定|怎么选)|"
             r"(?:没想好|不确定|还没决定|没决定|尚未决定|还没选|未选定).{0,14}(?:方案|路线|架构|设计|拓扑|怎么走|怎么做)|"
             r"先(?:比较|评估|对比|梳理|规划).{0,15}(?:方案|路径|架构|路线|可行性|利弊)|undecided|not yet decided")
READY = (r"(?:方案|计划|路线|架构|目标|设计).{0,5}(?:已(?:经)?确认|已(?:经)?定|确定了|定了|敲定|确认了|确认[，,。 ]|通过了|已明确|已确定|不变)|"
         r"(?:确认|采用|选定|确定|批准).{0,5}(?:方案|路线|计划)|按(?:照)?(?:刚才|现有|原定|上述|这个|该|已定|已确认|既定).{0,4}(?:方案|计划|路线)|"
         r"(?:plan|design) (?:is )?(?:approved|confirmed)")
LOOP = (r"多轮|反复|持续(?:运行|跟踪|迭代|优化|监[控测]|仿真|验证|检查)|一轮轮|自动迭代|每隔|每.{0,4}(?:分钟|小时)检查|"
        r"(?:直到|直至|一直.{0,4}到).{1,24}(?:为止|通过|达标|结束|完成|收敛|满足|达成)|"
        r"全程自动|不用等我|无需.{0,6}(?:确认|干预)|multiple rounds|iterate until|keep (?:running|checking)")
WORK = r"跑|验证|重试|仿真|迭代|测试|检查|监[控测]|优化|调参|修复|部署|回归|综合|版图|simulate|simulation|tests?|optimize|verify|check"
SMALL = r"只(?:需|要|做|改|跑|修|生成|给|看|解释|执行|输出|写)|一次性|单次|这一处|这一个|仅(?:需|做|改|跑)|one.off|just (?:run|fix)"


def mode_advice(prompt, prev, current):
    """Return a change only for clear stage evidence. Default may also mean persistent."""
    p = re.sub(r'“[^”]*”|「[^」]*」|"[^"]*"|\x60[^\x60]*\x60', " ", prompt.strip().lower())
    if re.search(r"^(?:暂停|停止|取消|先别|先不要|不用了|进度|你刚才|为什么)|不用提醒|不要提醒|不切换模式|"
                 r"(?:计划|普通|持续)模式.{0,10}(?:区别|是什么|如何|怎么用|什么时候)|示例提示词|举例|"
                 r"不(?:用|要|必)(?:再)?(?:多轮|持续|反复|切换)|如果.{0,16}(?:失败|无效|未通过)|"
                 r"每轮.{0,6}(?:等我|确认)|等我确认|逐步确认|仅供参考|怎么设置持续模式", p):
        return
    def matches(regex):
        return re.search(regex, p)

    last = " ".join(prev[-2:]).lower()
    stuck = matches(STALL) and (matches(REPEAT) or matches(REVIEW) or re.search(STALL, last))
    stuck = stuck or (matches(REVIEW) and re.search(STALL, last) and re.search(REPEAT, last))
    decided = matches(READY)
    exploratory = matches(UNCERTAIN) or matches(r"探索.{0,8}(?:新设计|新架构|新方案|另.{0,5}架构)|先制定.{0,8}(?:路线|方案|计划)")
    active = matches(WORK)
    loop = matches(LOOP)
    confirmed = decided or (re.search(READY, last) and not re.search(UNCERTAIN, last))
    if stuck:
        target, why = "plan", "多轮尝试没有改善，先复核假设和停止条件。"
    elif exploratory and not decided and not matches(r"^(?:如果|假设|要是|顺便问)"):
        target, why = "plan", "方案尚未确定，先比较路线和验证标准。"
    elif active and loop and not matches(r"尚未批准|待确认后|方案确认后|批[准复]后|只(?:跑|做|需)一|只.{0,6}(?:报告|分析|总结|说明|解释)|已经跑|已完成|完成了|为何|如何|可否|吗[？?]?$"):
        if not (confirmed or matches(r"直到|直至|为止|每隔|无人值守|自动迭代|无需.{0,6}干预|达标|until")):
            return
        target, why = "persistent", "任务需要连续执行和复查，适合按目标迭代。"
    elif current in ("plan", "persistent") and not loop and (
          (matches(SMALL) and matches(r"跑|改|修|生成|执行|输出|写|fix|run")) or
          (current == "plan" and decided and matches(r"开始执行|直接实施|开始实现|直接修改"))):
        target, why = "normal", "这一步范围已明确，可以直接完成单次操作。"
    else:
        return
    if target != current and not (target == "persistent" and re.search(r"已(?:经)?(?:开启|打开|启用).{0,4}持续|正在持续模式", p)):
        return target, why


def advice(prompt, prev, current):
    if (len(prompt) > 1200 or len(prompt) < 4 or prompt.startswith(("/", "<", "【继续】"))
            or re.search(r"不要提醒|不用提醒|不要切换|无需提醒", prompt)):
        return None, None
    return classify(prompt, prev), mode_advice(prompt, prev, current)


def format_notice(chat, mode, current):
    title = TITLES[chat[0]] if chat else "当前对话"
    if mode:
        title += " ＋ " + MODE_NAMES[mode[0]]
    reasons = "".join(part[1] for part in (chat, mode) if part)
    if mode and mode[0] == "persistent" and current != "plan":
        reasons += "如已开启持续模式，无需再切换。"
    return {"decision": "block", "reason": f"建议使用{title}。{reasons} 本次提交已拦下，未自动切换。5 分钟内原文重发一次可放行，或在开头加【继续】。"}


def process(event, data, now):
    if event.get("hook_event_name") != "UserPromptSubmit":
        return
    sid, p = event.get("session_id"), event.get("prompt", "").strip()
    if not sid or not p or not data:
        return
    # One use even across a switch to a fork with inherited history. No raw text.
    digest = hashlib.sha256(p.encode()).hexdigest()
    ticket = Path(data) / (digest + ".retry")
    if ticket.is_file():
        age = now - ticket.stat().st_mtime
        ticket.unlink(missing_ok=True)
        if 0 <= age <= WINDOW:
            return
    if p.startswith(("【继续】", "/")):
        return
    previous, current, valid = history(event.get("transcript_path"), p, event)
    if not valid:
        return
    chat, mode = advice(p, previous, current)
    if mode:
        marker = ticket.parent / (hashlib.sha256((sid + mode[0]).encode()).hexdigest() + ".mode")
        if marker.is_file() and 0 <= now - marker.stat().st_mtime < COOLDOWN:
            mode = None
    if not (chat or mode):
        return
    ticket.parent.mkdir(parents=True, exist_ok=True)
    for old in ticket.parent.iterdir():
        if re.fullmatch(r"[0-9a-f]{64}\.(?:retry|mode)", old.name):
            if now - old.stat().st_mtime > (WINDOW if old.suffix == ".retry" else COOLDOWN):
                old.unlink(missing_ok=True)
    ticket.touch()
    if mode:
        marker.touch()
    return format_notice(chat, mode, current)


def main():
    try:
        event = json.loads(sys.stdin.buffer.read(1024 * 1024))
        response = process(event, os.getenv("PLUGIN_DATA"), time.time())
        if response:
            print(json.dumps(response, ensure_ascii=True))
    except Exception:
        # Fail open even for unsupported client formats or read-only profiles.
        return


if __name__ == "__main__":
    main()

