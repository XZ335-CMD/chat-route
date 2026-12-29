"""Local, single-draft classifier. stdin only; never writes prompts to disk."""
import json
from pathlib import Path
import runpy
import re
import sys

router = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'plugins' / 'chat-route' / 'route.py'))


def suggest(body, mode=None, side=False):
    body = body.strip()
    if not 4 <= len(body) <= 1200 or body.startswith(('/', '【继续】', '<', '# AGENTS.md', '\x60\x60\x60')):
        return ''
    if re.search(r'不要提醒|无需提醒|不用提醒|不要切换|(?:侧边对话|分支|新对话|持续模式|计划模式).{0,14}(?:测试|提醒|用法|区别)|测试.{0,6}(?:插件|分流|提示词|提醒)', body):
        return ''
    # Preview has no transcript. Enable only self-contained requests, no fabricated history.
    chat, stage = router['advice'](body, [''], mode)
    if not chat and not side and not body.startswith(('继续','你','为什么你','为什么没','为什么要','怎么')):
        if (re.search(r'为什么.{2,25}(?:影响|导致|会产生)|如果.{1,60}(?:什么影响|会不会|会怎样|可行吗)',body)
                and re.search(r'寄生|电容|地线|地弹|噪声|增益|架构|阻抗|混频|带宽|供电|信号|仿真|电路',body)
                and not re.search(r'然后|继续|失败|报错|异常|执行|怎么改|解决|修复|你|为何不',body)):
            chat = ('side', '假设或原理问题可以单独讨论。')
    if chat and side and chat[0] == 'side':
        chat = None
    if not (chat or stage):
        return ''
    title = router['TITLES'][chat[0]] if chat else '当前对话'
    if stage:
        title += '  +  ' + router['MODE_NAMES'][stage[0]]
    why = ''.join(part[1] for part in (chat, stage) if part)
    return title + '\n' + why


if __name__ == '__main__':
    try:
        msg = json.loads(sys.stdin.buffer.read(16384))
        answer = suggest(msg['draft'], msg.get('mode'), msg.get('side',False))
        sys.stdout.buffer.write(answer.encode('utf-8'))
    except Exception:
        pass

