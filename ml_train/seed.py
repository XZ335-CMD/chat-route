"""Synthetic, hand-labelled examples for local training. No logs, credentials or network.

Each block is an independent scenario. The learner should see contrasting histories,
not just the same label for every draft with the same opening words.
"""

# In each block: task, latest action, study topic, removable aside, two follow-ups,
# parallel alternative, planning for an alternative, replan in place, long run.
_SCENARIOS = """
优化运放闭环稳定性，电源先固定。
扫过补偿电容了，把负载也算上。
想系统学零点和极点，先从定义开始。
插个问题，零点和极点有啥区别？
顺便问下，这次相位裕度是在哪个负载测的？
输出拖个探头之后那个峰值还能压住吗
现有补偿网络别碰，复制一套改用前馈补偿，最后跟原版比。
在同一套负载条件下另起一路试新补偿结构，先挑两三种路线看看。
扫了五轮都还在振，先退一步重新想想补偿怎么做。
按定好的步长自动调电容，每调一次跑一轮，直到全角相位裕度过线。

对环形振荡器做启动检查。
低温下的起振时间也导出来。
今天想补一下频率稳定度的基础，讲讲 ppm。
岔开一下，ppm 这个单位怎么理解？举个简单数字吧。
刚才你说的启动时间是从电源上升沿开始算的么？
这颗振荡器接上实际分频器以后，起振会不会更慢
把当前的结果冻住，按同样尺寸再跑一个带启动辅助的版本。
把现有版本当基线，平行研究别的起振方式，哪种好还没想好。
连续调了几天依旧不启动，重新评估一下整体架构。
低温那组一直测到收齐一百次记录，失败的重试，全部结束后统计。

查低噪声放大器的输入匹配，先跑典型条件。
引线和焊盘寄生都补进去吧。
我们今天专门学回波损耗，只讲概念。
补个基础，回波损耗为什么用分贝表示？
S11 那张图最低点怎么跑到带外去了？
封装换了以后，输入电感还要跟着改吗？给个依据。
沿用这份器件模型另外搭一套变压器匹配，不要动现在这份。
想留着这版再探索一种输入结构。先比较几种实际可落地的匹配路线。
目前这条路线噪声怎么调都达不到要求，先想几个新的方向再选。
优化流程已经确定，循环调参并重新提取，满足匹配和功耗要求后再停。

整理 ADC 的线性度测量数据。
把异常点标出来，按采样率分组。
我在复习数据转换器的非线性指标。
顺带科普下 INL 跟 DNL 有什么联系？说个玩具例子就行。
你这个 INL 用的是端点拟合还是最佳拟合？
上次少算的那两组采样点，能不能补进去重新画图？
旧图先留一份，用相同数据另做一版按温度分组的方便对照。
想在这批数据上再做一条校准路线，先讨论有哪些算法可选，原方案也留着。
按原思路校准了四轮还是不稳，停下来重新规划一下。
以后每隔半小时检查一次采集目录，有新结果就增量更新这张图。

定量比较两组行为实验的反应时间。
把不同研究中心的数据分成三张表。
我准备学点推断统计，先理解置信区间。
题外话，置信区间通俗讲是什么意思？
为什么这次把两个中心的数据合并了？我之前要分开。
这里剔除的个体都是因为什么，有没有影响到结论？
在原样本上平行做一套分层估计，之前的统计方法别覆盖。
同一批数据我还想尝试另一条分析路线，先列出可以比较的模型。
这个解释经不起重复实验了，先想想还有哪些能验证的研究假设。
按批准的流程逐批处理，直到全部中心数据都验收通过，最后发汇总给我看。

训练文本分类器来标注工单优先级。
只对低置信度样本分析错误。
今天专门学分类指标，想了解召回率。
我插一句，召回率到底是怎么定义的？举个例子就好。
刚才报的 recall 是按哪个类别算的？
这堆工单都错在同一个类别上，标签是不是反了？
保持训练集和随机种子一致，再开一版轻量模型对打，旧的先保留。
拿现在的特征另起一条路线，对比几种小模型，架构还没定。
调参一直没起色，重新评估一下还有什么办法提高少数类效果。
每晚重跑训练和评估，有任一指标下降超过两个点就提醒我。

处理一篇综述的审稿意见。
先按审稿人编号把问题列好。
现在单独学习投稿和审稿的基本概念。
顺口问句，大修和拒稿重投通常有什么区别？
审稿人二提的那个对照实验在补充材料里不是已经有了吗
这里的措辞太像推脱了，改得正面一点。
保留现有逐条回复，再写一个按主题合并的版本，两稿都给我。
基于相同意见，另做一套大改的答复方案，先讨论不同组织方式的优缺点。
改了好几次还是说不清贡献，得从头想想回复策略了。
按已选的清单逐项核对，遗漏就补，反复检查到没有未回复的条目。

精简毕业答辩的 slides。
先把方法和结果部分压到八分钟。
我在学矢量图和位图的区别。
先问个小白问题，矢量图放大为什么不会糊？
这页引用的样本量和正文怎么差了一个人？
第六页删掉的话，后面误差分析会不会接不上？
原来的讲法留着，拿同一组图再排一份从结果倒推方法的稿子。
照现有资料另想一条答辩叙事线，先列三种开场比较一下。
老师连续两次都说太散了，重排一下故事线，先给几种可行框架。
按商定的版式逐页修，每次导出后检查溢出，直到所有页面通过。

重构服务端的订单查询接口。
把慢请求按参数分组统计。
我今天先弄懂分页的几种术语。
顺便教我一下，游标分页和偏移分页的区别是什么？
你说查询很慢，那日志里究竟哪段花的时间最多？
看下新增索引以后同样条件还会超时么
保留老接口跑着，基于现有数据再做一个带缓存的版本压测对比。
复制现有的服务另试一套缓存策略，先规划几个选型再决定。
这几次提速都没啥用，这条路先放一放，重新考虑性能方案。
接下来每五分钟测一次延迟，一直测到明早，超标就记录。

处理手机端日程页布局错位的问题。
安卓小屏也截一张看看。
我想从基础学一下响应式布局单位。
暂停两秒补个概念，dp 和 px 到底差在哪儿？
为什么刚才那张截图顶部还是被挡住了？
切换系统字体大小后按钮还会不会重叠？
不要覆盖这个界面，复制一版做成周视图，后面我自己选。
用同一套组件另开一版移动端方案，导航还没决定，给我几个方向。
布局补丁已经打了好多回，还是挡住，先想个整体改法吧。
按清单循环截图比对和修正，直到每种屏幕宽度都没有遮挡。

把旧仓库迁移到新的构建工具。
先让 Linux 上的发布流程跑通。
今天来学持续集成，给我补下基础知识。
Quick aside, what's the difference between CI and CD?
Didn't we already pin this dependency in the build?
这个 CI 里的路径报错是不是刚才你改目录导致的？
Keep the current pipeline intact and try a parallel build using the same sources.
Branch off the existing build and weigh a few alternative toolchains before choosing.
Three migration attempts failed. Let's rethink the strategy and compare our options.
Poll the build every ten minutes until it passes and summarize failures along the way.

给数据清洗脚本加一个缺失值检查。
跳过第一行的表头，输出异常行号。
今天只学 Python 的空值语义。
小问题，Python 里 None 跟 NaN 是一个意思吗？
等下，刚才有效数据第一行也被跳过去了吗？
顺便检查一下空字符串算什么，按需求也要报出来。
不改原脚本，再用相同数据做个流式读取版，看内存能省多少。
从现有脚本分出一条大文件处理路线，目前技术选型没定，先做调研。
内存又爆了，前几轮都没修好，得换个解决思路，先评估备选。
按这个规则跑遍所有月份的文件，遇到格式错的修好再测，直到全过。

在整理这次访谈的编码结果。
把原句和归类放在一起，别贴个人信息。
今天想弄懂质性研究的术语。
顺便问一句，研究里的饱和度一般是指什么？
这段话为什么分到情绪类了，跟我们前面定的标准对得上？
第十四段是谁的说法？标匿名编号就行。
原编码方案先存档，同一批摘录另外做一个按时间线整理的版本。
留住原来的分类，再试一个独立的理论视角，先梳理有哪些框架能用。
前后两次编码差太多，先重新规划一下这套分类方法。
后续每周复核一次新访谈和旧编码的冲突项，整理清单。

在规划城市周末骑行路线。
尽量走绿道，不想穿过主干道。
教我看地形图，先从等高线开始。
题外话，地图里的等高线是怎么画出来的？
你刚才标的这个桥是只能走行人吧？自行车让过吗
这段要爬升多少，会不会超过最初定的限制？
原来那条存着，同样起点终点再给一条绕湖的，回头比较。
沿用相同时间预算另做一条更轻松的路线，先对比几个区域。
总避不开车流，原路线推倒重来，先想几个别的方向。
从周四开始每天查一次沿线天气，周六出发前再给一份更新。

准备一家书店下一期读书会的宣传页。
日期换成周五，标题放大。
我要了解中文排版里的标点规范。
岔开说一句，中文里破折号占几个字宽？
标题放大之后作者名字怎么被挤掉了？
导出印刷版，按刚才的字重来，不要换图。
保留蓝色这张，基于相同文案再做一张手绘风的对比下。
我想从现成素材再发展一条完全不同的视觉方案，先帮我挑几个风格。
这一版怎么改都太挤，先规划一套新的信息层级。
未来四周每周一核对报名人数并自动更新宣传页上的剩余名额。

帮我把每月开支按用途做成汇总表。
餐饮和买菜分开，金额用元。
我现在专门学电子表格的函数用法。
另外请教下，SUMIF 这个函数是什么原理？
餐饮怎么比原账单多三百，是不是把退款当支出了？
一月那列也改成跟二月一样的保留两位。
把按用途的原表留好，复制一份改成按支付渠道汇总。
基于这张表另起一套年度预算方案，先给几个拆分方法让我挑。
分类总是对不上账，从头捋一下还有哪些分类方案可行。
每月一号把上月数据做一次汇总，发现重复单据先列出来。
"""


# Aligned with _SCENARIOS. Short asides, unrelated design work that needs
# planning, and precise one-shot requests leaving a previously active mode.
_EXTRA = """
只讲下负反馈的物理直觉吧，不涉及咱们这个设计。|想做一套超低功耗运放，有哪些拓扑值得试试？|方案敲定，退出规划，就改那一个电容值。
我想额外补一课，阻尼这个词是什么意思？|时钟源这块还能从什么角度创新？多列几条路。|不用一直监测了，只给我导出昨晚那份启动记录。
临时打个岔，史密斯圆图是拿来干嘛的？|帮我想几个宽带低噪放的研究切入点，哪个比较有潜力？|别继续规划，先照选中的第三版画张图就结束。
主任务照旧，单独解释一下什么叫量化误差。|一起构思新型 ADC 的研究方向，先筛一下可行性。|停止循环检查，只确认这一行数据，完事就停。
先不管手头的数据，给我讲讲辛普森悖论。|想做个关于注意力的实验，还没决定怎么设计，先谈方案。|不用再讨论路线了，直接按刚定的格式输出摘要即可。
另外，能用一个生活中的例子解释过拟合吗？|准备搭一个工单自动归类工具，先比较几条实现路径。|不需要长期跟进了，就标这五条。
趁这会儿问个概念，什么叫双盲评审？|准备新写一篇综述，选题没定，先列几种组织角度。|规划到这里，按刚选的结构写完这一段就行。
我想顺带搞懂下字体嵌入的原理，暂时不用管幻灯片。|帮我策划组会展示，还没决定演示形式，先给备选。|结束自动检查，帮我导一份 PDF 就收工。
顺便问问，REST 里面的幂等性是啥意思？|从头设计一个订单查询服务，数据库用哪种还没定。|计划通过了，直接把这处条件改了，别做其他事。
借这个机会讲讲屏幕像素密度的基本概念吧。|做个家庭共享日历，用户流程还没想好，先一起梳理思路。|不用一直检查机型了，最后给我一张小屏截图就结束。
As an aside, what does a build artifact mean in general?|Design a fresh build system from scratch. Compare viable architectures first.|Planning is done. Apply the approved patch once and stop.
不看我的文件，单独举例演示一下什么叫稀疏矩阵。|想做一个数据质量监控平台，需要先拿出不同的技术方案。|结束持续任务，临时帮我处理一次三月份的表。
等下，先单独问个名词，三角互证通俗点怎么说？|想开展一项访谈研究，研究问题还很散，先帮忙理几个方向。|不再做计划了，按我们商量的只改最后一句。
插一句，这种图上的比例尺一般是怎么看的？|我想学长途骑行，先帮我规划几套训练思路。|取消定时任务，查一次今天的天气就行。
临时聊个题外话，衬线字体的衬线指的是什么？|准备新开一个线上读书会，先评估一下定位和玩法。|不用再规划，这次只发给我选好的标题。
另外问个原理，什么叫复式记账？别改表。|要开发个人记账软件，比较一下几种产品形态再说。|不需要定期汇总了，恢复成普通对话，只算一下今天这几笔。
"""

# Unambiguous topic switches, including transitions between modules in a
# related project. No assumption that an entire project is one deliverable.
_SWAPS = """
先把发射机的带外杂散查明白。|接收机的基带滤波器功耗是多少？
确认锁相环的失锁问题。|ADC 的参考电压去耦是不是漏做了？
给片上电源画版图。|看看频率合成器有没有别的优化空间。
量一下射频输入端的最大摆幅。|检查数字计数器的异步复位有没有问题。
评估混频开关的导通损耗。|给我解释一下显卡显存带宽怎么算。
对比两个跨导单元的失真情况。|帮我查芯片上的存储器阵列面积。
把电荷泵的时序图整理成论文插图。|从头独立评审这份采购清单。
讨论图像检测器的推理速度。|教我怎么调机械键盘背光。
帮我修订单页的下拉框。|优惠券的结算逻辑查过没，能正常抵扣吗？
给搜索结果做分页。|写一篇讲露营装备的短文。
演示一次数据导入脚本。|换个话题吧，怎么准备英文自我介绍？
阅读建筑材料的实验文献。|我笔记本外接显示器老是黑屏，帮我排查。
检查回归分析的样本数量。|请翻译这段住宿须知。
在写一个培训报名表。|我想换个职业方向，怎么准备作品集？
先把校内活动的照片选出来。|帮忙写一个批量统计日志行数的 Python 脚本。
用小提琴图展示分组数据。|完全撇开之前的分析，从零独立审查这篇文章。
规划本周菜单。|不要沿用前面讨论的结论，给这个商业方案做一次独立复核。
调整跑步训练强度。|Unrelated question, can you proofread my abstract?
对比几种论文配色。|重新看下这份定价报告，做个不受前文影响的第二意见。
给产品起个中文名。|换件事，请把照片按拍摄日期排序。
"""

_QUIET = """
再查一下。
先放放吧。
刚才那段能说具体点么
好，按第二条来。
继续这部分就行
做到哪一步了
有结果了没？
停，先别跑了。
等我确认再动
按你说的做，不需要再给选择。
看一下为什么没生效。
用中文重新说一遍吧
没看懂你刚才最后那个结论
别再发散了，回到之前的问题。
这步要多久？
不要重复试，只跑一次看看。
正常工作的话别动它。
你用的是原来的设置吗？
这样就算验证过了吗
你是不是漏了一个条件？
能不能把假设讲明白再说？
我说的不是这个意思啊。
不需要重做，在原来的版本上调整。
先说原因，不要直接改。
你怎么证明这两个结果可比？
这里的差异有统计意义吗？
这句话是估算还是真的有数据？
计划模式会怎样处理我刚才说的事？
举一个需要切到侧边对话的提示语。
帮我把“开个分支”这句从说明里去掉。
报告里不要写持续跟踪那部分了。
分支功能和新对话有什么区别？
就在这个对话解释，不用另外开窗口。
你为什么建议我重新制定方案？
如果这次也失败了再考虑新路线。
多轮测试已结束，看下表格里的最终数值。
Give me a short update.
Can you explain the last point?
Try it once. Ask me before each retry.
Don't start a separate version. Fix the existing one.
"""


_PRACTICE = """
先不动这个方案，单独讲下米勒效应。|沿用器件参数再建个无补偿的对照版。|如果关掉反馈，刚才这个结论是不是就不成立了？
另开侧聊讲讲为什么会有热噪声，原来的工作继续。|保留这颗，做个同样级数的差分版放一起比较。|这个输出的抖动为什么比昨天的大？
先岔开一下，噪声温度是个什么概念？|以上一版的管子为基础，平行做一套差分输入的。|刚才那根线提取过寄生吗？
顺便问一句，逐次逼近这几个字怎么理解？|在这组数据上复制一份新的分析，按不同采样窗口对照一下。|另外你检查过码宽和参考电压没有？
不牵涉这个实验，能不能讲下中位数和均值各自的局限？|用这批样本再走一条不剔除极值的分析，原版照留。|这次删掉极值的依据在哪？
主线别停，我想另外弄明白 precision 是啥。|开个分支改用字符特征，数据和划分保持一致。|这里泛化不好的原因你排查了吗？
等你整理的时候我想听个小科普，什么叫共同一作？|分叉出来另写一份更简短的回复。|第三条是不是还没回复到点子上？
解释一下什么叫留白，纯好奇，不用改稿。|同一份讲稿再排一个深色背景版本，白底那份不动。|同一页的两张图能不能对齐？
趁你跑测试，给我讲下反向代理的基本工作原理。|现有 endpoint 不动，再搞一版异步的，咱们比一下。|这个超时阈值是现在配置里读出来的？
在旁边聊下什么是像素比，别动页面。|从这里分个叉，试试把底部按钮换成悬浮入口。|你这个按钮放到右上角会挡日期吗？
Could we unpack the term linker in a side chat?|Fork from here. Try clang on a separate copy with the same options.|Please explain why our last build was skipped.
插个话，正则里的贪婪匹配是什么意思呀|原流程保留，单独试一个多进程版本。|为什么这个字段也被当成了数值？
先别带入这批资料，跟我讲一下开放编码是什么。|拿同一组采访另外整理一套按角色分的版本，留着对照。|你这里合并的两个标签是不是含义不同？
好奇一下，大家说的踏频是什么意思？|沿用前面的途经点再出一条反着骑的方案，原来的不要删。|这段路是双向都能通过吗？
简单说下出血线的定义，纯粹学习。|按刚才定的规格复制一版，试试没有插图的纯文字海报。|是不是少了活动的具体地址？
可以旁边给我单独讲讲什么叫环比吗？|保留原本的月报，另外生成一个基于同样数字的季度版本。|这个月是不是多统计了一天？
"""


def examples():
    rows = []

    def add(history, draft, chat="current", stage="keep", mode=None, side=False):
        rows.append(dict(history=list(history), draft=draft, mode=mode, side=side,
                         chat=chat, stage=stage))

    blocks = [section.splitlines() for section in _SCENARIOS.strip().split("\n\n")]
    extra = [line.split("|") for line in _EXTRA.strip().splitlines()]
    practice = [line.split("|") for line in _PRACTICE.strip().splitlines()]
    assert len(blocks) == len(extra) == len(practice)
    for i, block in enumerate(blocks):
        task, step, lesson, aside, ask, follow, fork, forkplan, replan, loop = block
        history = [task, step]
        add(history, aside, "side")
        add([lesson], aside)  # The question is central when this is a lesson.
        add(history, ask)
        add(history + [ask], follow)
        add(history, fork, "fork")
        add(history, forkplan, "fork", "plan")
        add(history, replan, stage="plan")
        add(history, loop, stage="persistent")
        add(history, loop, mode="persistent")
        if i % 2:
            add(history, aside, side=True)
            add(history, forkplan, "fork", mode="plan")
        else:
            add(history, replan, mode="plan")
        # Change only context, and rotate tasks instead of inventing arbitrary labels.
        distant = blocks[(i + 8) % len(blocks)][:2]
        add(distant, task, "new")
        add(distant, lesson, "new")
        add([task], step)
        definition, design, once = extra[i]
        add(history, definition, "side")
        add(distant, design, "new", "plan")
        add(history, once, stage="normal", mode="plan" if i % 2 == 0 else "persistent")
        add(history, once, mode=None)
        aside2, fork2, follow2 = practice[i]
        add(history, aside2, "side")
        add(history, fork2, "fork")
        add(history, follow2)
        # Make the independent project self-contained; an anaphoric "keep
        # doing this" alone could refer back to the current task.
        if i in (3, 4, 5, 7, 8, 11, 12, 13, 14, 15):
            add(distant, task + " " + loop, "new", "persistent")
        if i in (0, 1, 2, 5, 7, 8, 9, 10, 11):
            add(history, fork2 + " " + loop, "fork", "persistent")

    for line in _SWAPS.strip().splitlines():
        previous, draft = line.split("|")
        add([previous], draft, "new")
    for i, draft in enumerate(_QUIET.strip().splitlines()):
        history = blocks[i % len(blocks)][:2]
        if any(word in draft for word in ("模式", "分支", "侧边", "开窗口")):
            history = ["编写聊天应用的功能介绍。", "列出各个模式的用途。"]
        add(history, draft)

    return rows
