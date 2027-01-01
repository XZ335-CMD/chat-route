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
    ("插一句，编辑器里的自动换行在哪里关？",
     "已经确定是自动换行导致的错位。",
     "正在核对博物馆藏品的购入年份。", SIDE),
    ("顺带问一句，拱顶里的拱心石起什么作用？",
     "这堂课只讲古代桥梁，下一节是拱心石。",
     "正在整理演出节目的出场顺序。", SIDE),
    ("选室内还是室外更合适？",
     "请把纪要里的原话摘出来。",
     "还没选定场地，噪声和采光都要考虑。", PLAN),
    ("终端里怎么查当前目录？",
     "教我在命令行里管理文件。",
     "正在给一组油画写展签。", SIDE),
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
        # Guard each decision separately, including the case where only
        # one dimension has been explicitly suppressed.
        analysis = "分析不同采样率下的语音失真。"
        for context, draft, mode, expected in [
            (analysis, "软件里怎么设置快捷键？", None, SIDE),
            (analysis, "表格里有好几万条订单，怎么快速找出同时买了两种商品的人？", None, NEW),
            ("正在检查快捷键设置。", "软件里怎么设置快捷键？", None, ""),
            (analysis, "窗口长度应该取多少？", None, ""),
            (analysis, "帮我清理一下系统盘的缓存目录。", None, NEW),
            ("在逐步清理系统盘。", "帮我清理一下系统盘的缓存目录。", None, ""),
            (analysis, "不要再提醒我，请清理系统盘的缓存目录。", None, ""),
            (analysis, "不创建新对话，帮我清理系统盘。", None, ""),
            (analysis, "原版保留，不要另做一个版本。", None, ""),
            (analysis, "我不用普通模式。", "persistent", ""),
            (analysis, "请在侧边对话解释一下相位误差，不要切换模式。", None, SIDE),
            (analysis, "不开分支，每隔十分钟重新检查，直到全部通过。", None, LOOP),
            (analysis, "先不切换执行模式，保留原来的流程，另做一版对比。", None, FORK),
            (analysis, "对比一下这两次的设置，先别改。", None, ""),
            (analysis, "这个问题如果单独开分支有什么好处？", None, ""),
            (analysis, "要不要改成每隔两分钟就检查，直到数据都处理完？", None, ""),
            (analysis, "模型表现没改善，先退一步，重审哪条路线合适。", "persistent", PLAN),
        ]:
            msg = dict(history=[context], draft=draft, mode=mode, side=False)
            cases.append(("scope", msg, expected))
        cases.append(("inside side chat", dict(history=[analysis], draft="软件里怎么设置快捷键？", side=True), ""))
        # Same approval following different histories, served by one process.
        keep = "先保留原稿，原稿还要用。"
        other = "我想另写一版给新读者。"
        yes = "那就按这个做。"
        context = [keep, other, "用词要简单一些。"]
        for history, draft, expected in [
            (context, yes, FORK),
            (["请在原稿上编辑。", "用词要简单一些。"], yes, ""),
            ([keep], "再写一版给新读者。", FORK),
            ([keep, "改一下排版。"], yes, ""),
            ([keep, "帮我做个备份。"], yes, ""),
            ([keep, other, "先比较几种方案，方向还没定。"], yes, FORK + "  +  计划模式"),
            (context, "每隔十分钟重新检查，直到全部通过。", LOOP),
            (context, "那就按这个做，每隔十分钟检查，直到全部完成。", FORK + "  +  持续模式"),
            (context, "不要分支，就按这个做。", ""),
            (context, "那就按这个做，不要切换模式。", FORK),
            (context, "现在进展如何？", ""),
            (context, "继续优化这个版本。", ""),
            (context, "先别执行，我还有问题。", ""),
            (context + [yes], yes, ""),
            (context + ["分支已经开好了。"], yes, ""),
            (context + ["原地改，不再保留两版。"], yes, ""),
            (context + ["新版本已经写好了。"], yes, ""),
            (context + ["换个话题，先处理文档格式。"], yes, ""),
            (context + ["先帮我整理一份行程。"], yes, ""),
            (["正在讨论观测方法。", "刚才的统计思路可以再展开。"],
             "把这个统计思路单开一个对话，继续写方法部分。", FORK),
            (["我们在修改观测工具的手册。", "旧手册还得照常给老用户用。",
              "我想从它再发展一套面向新手的教程，今后分开维护。"],
             "先把第一节写出来。", FORK),
            (["我们在修改观测工具的手册。", "以前的手册已经停用了。",
              "现在就在新手版里改个错字。"], "先把第一节写出来。", ""),
            (["用同一组数据检查变体一的误差。", "变体一还得继续测。"],
             "把变体一的误差再算一下。", ""),
            ([keep, "【本地】私密消息", other], yes, ""),
            ([keep, "/fork", other], yes, ""),
            (["下面是例句“保留原版，另做一份”。"], yes, ""),
            (context + ["字号保持一致。", "标题放左边。"], yes, ""),
            (context, yes, FORK),
        ]:
            cases.append(("pending", dict(history=history, draft=draft), expected))
        cases.append(("active side", dict(history=context, draft=yes, side=True), ""))
        cases.append(("mode already set", dict(history=[keep,other,"路线未定。"], draft=yes,mode="plan"), FORK))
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
