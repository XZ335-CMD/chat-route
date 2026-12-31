"""Paired, synthetic regression checks for both offline workers."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parent
SIDE = "侧边对话（/side）"
NEW = "新对话"
FORK = "分支（/fork）"
PLAN = "当前对话  +  计划模式"
LOOP = "当前对话  +  持续模式"

# The same draft either advances the stated goal or belongs elsewhere.
# Columns: draft, related context, unrelated context, expected change.
SAME_DRAFT = (
    ("顺便问一下，什么是视差？",
     "今天专门学习视差和三角测距，先讲双眼成像。",
     "正在汇总野外样方的地衣覆盖率，按月份做表。", SIDE),
    ("插一句，拉曼位移是什么意思？",
     "这节课要讲解拉曼光谱的术语，下一项是拉曼位移。",
     "正在检查潮汐观测表中的缺测日期。", SIDE),
    ("顺带问一句，什么是留一法？",
     "教我交叉验证的基础知识，重点是留一法。",
     "正在给显微镜的光路图标注焦平面。", SIDE),
    ("临时问个基础问题，消光比是怎么定义的？",
     "我在复习偏振光基础，想弄懂消光比的定义。",
     "正在整理矿物样品的采集坐标。", SIDE),
    ("帮我设计一份天文观测课程的教学大纲。",
     "这门天文观测课程的大纲要包含夜间实习和结课考核。",
     "正在排查数据采集软件的登录错误。", NEW),
    ("给我写一段介绍光谱仪的展览文案。",
     "展览文案面向中学生，第一件展品是光谱仪。",
     "正在比较图像分类器的训练时间。", NEW),
    ("我想做一套管理显微图像的数据库。",
     "显微图像数据库要支持按物镜和倍率查询。",
     "正在给天文课程安排期末考试。", NEW),
    ("帮我起草一份野外样本运输的采购清单。",
     "野外样本运输的采购清单需要单列周转箱。",
     "正在修复网站的登录页面。", NEW),
    ("帮我设计一套给岩石照片分类的算法。",
     "岩石照片分类算法需要区分三种纹理。",
     "正在核对实验室采购订单的金额。", NEW),
    ("给我写一份材料学期刊的投稿信。",
     "材料学期刊的投稿信要说明稿件和专刊的关联。",
     "正在编写气象站的设备驱动程序。", NEW),
)

# A new term in a follow-up is still on topic. A reference to the same
# work should not suppress an explicit alternative or a change of mode.
# Columns: context, ordinary follow-up, actionable draft, expected change.
SAME_CONTEXT = (
    ("正在估计土样的平均含水量，已算出区间。",
     "这批样本可能有偏态，能用自助法估区间吗？",
     "保留这批样本的原始估计，另做一版自助法结果对照。", FORK),
    ("刚画好了湖底地形图。",
     "刚才的图里，等高线间距表示什么？",
     "保留刚才的图，另做一版，先比较几种插值方案。", FORK + "  +  计划模式"),
    ("正在校准实验室的称量仪器。",
     "这台仪器为什么会出现零位漂移？",
     "这台仪器的校准路线还没定，先比较几种方案。", PLAN),
    ("正在检查光度计的一组读数。",
     "这组读数里的暗电流是怎么算的？",
     "每隔十分钟检查这组读数，直到漂移回到阈值以内。", LOOP),
    ("试了几轮降噪，信号的失真仍然偏大。",
     "我们这次为什么没用小波变换？",
     "这几轮都没改善，先退一步重新评估我们的降噪路线。", PLAN),
)


def pairs():
    for draft, related, unrelated, title in SAME_DRAFT:
        yield (related, draft), (unrelated, draft), title
    for context, follow_up, change, title in SAME_CONTEXT:
        yield (context, follow_up), (context, change), title


class ContextTests(unittest.TestCase):
    def test_mini(self):
        self.check_pairs("mini_worker.pyz", "mini")

    def test_full(self):
        self.check_pairs("bridge.py", "ml")

    def check_pairs(self, worker, status):
        # A -> B -> A in one process also checks for a stale context cache.
        cases = []
        for index, (a, b, title) in enumerate(pairs(), 1):
            for (context, draft), expected in ((a, ""), (b, title), (a, "")):
                msg = dict(history=[context], draft=draft, mode="normal", side=False)
                cases.append((index, msg, expected))
        # Same last message and same draft. Only earlier turns differ.
        linked = ["我们用自助法看误差。", "核对自助法估计的误差。", "先排查区间。"]
        other = ["比较不同处理组。", "核对估计的误差。", "先排查区间。"]
        for history, expected in ((linked, ""), (other, SIDE), (linked, "")):
            cases.append(("history", dict(history=history, draft="自助法是什么意思？"), expected))
        for draft, expected in [
            ("不要创建副本，原稿不改动，先比较两种布局。", PLAN),
            ("原图不动，/fork 一版试试。", FORK),
            ("请切换到持续模式，监控每个文件的变动。", LOOP),
            ("请写一份引用说明，标题用“不要停，持续执行直到达标”。", ""),
            ("请帮我把‘给我制定计划列出接下来的步骤’翻译成英文。", ""),
            ("帮我写一份简短的结尾，别再建议切换了。", ""),
            ("请写一个简短的结束语，放到最后。", ""),
            ("定时器的周期改了吗？", ""),
            ("帮我给这份数据设计一个抽样脚本。", ""),
            ("加上第二台仪器后的总误差呢？", ""),
        ]:
            cases.append(("intent", dict(history=["我们在修改展览宣传页的行距和图片尺寸。"]
                          if "数据" not in draft and "误差" not in draft and "定时器" not in draft
                          else ["记录定时器控制的仪器采集数据，分析误差。"], draft=draft), expected))
        data = "".join(json.dumps(msg, ensure_ascii=False) + "\n" for _, msg, _ in cases)
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR") if k in os.environ}
        proc = subprocess.run(
            [sys.executable, "-I", "-B", "-S", "-u", str(ROOT / worker), "--local-worker"],
            input=data.encode("utf-8"), capture_output=True, env=env, timeout=10)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, b"")
        lines = proc.stdout.splitlines()
        self.assertEqual(len(lines), len(cases))
        for (index, msg, expected), line in zip(cases, lines):
            with self.subTest(pair=index, **msg):
                reply = json.loads(line)
                self.assertEqual(reply["status"], status)
                text = reply["text"]
                self.assertEqual(text.partition("\n")[0] if expected else text, expected)


if __name__ == "__main__":
    unittest.main()
