import runpy
from pathlib import Path
suggest = runpy.run_path(str(Path(__file__).with_name('suggest.py')))['suggest']
cases = [
    ('顺便问一下，为什么寄生电容会影响放大器的增益？','侧边对话'),
    ('保留当前版本，再做一版对比仿真。','分支'),
    ('换个话题，帮我分析一下博士毕业后的职业发展方向。','新对话'),
    ('探索另一种接收机架构，目前方案尚未确定，先比较几种技术路线。','分支（/fork）  +  计划模式'),
    ('方案已经确认，继续多轮仿真验证，反复优化直到所有指标达标。','当前对话  +  持续模式'),
    ('连续优化了五轮都没有明显改善，需要重新评估技术路线。','当前对话  +  计划模式'),
    ('请简单介绍一下这个插件的功能。',''),
    ('【继续】换个话题，帮我分析一下职业发展方向。',''),
]
for draft, expected in cases:
    result = suggest(draft)
    assert (result and result.startswith(expected) if expected else not result), (draft,result)
    assert '拦下' not in result
assert not suggest(cases[4][0],mode='persistent')
assert not suggest(cases[5][0],mode='plan')
assert not suggest(cases[0][0],side=True)
print('8 prompts + 3 suppression tests passed')
