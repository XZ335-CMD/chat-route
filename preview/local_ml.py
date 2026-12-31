"""Dependency-free two-head classifier. Only uses the visible panel and packaged weights."""
import hashlib
import math
import re
import runpy
from pathlib import Path

refine = runpy.run_path(str(Path(__file__).with_name('context_link.py')))['refine']

CHATS = ("current", "side", "fork", "new")
MODES = ("keep", "plan", "persistent", "normal")
VERSION = 2
PATTERNS = {
    "aside": r"补.{0,3}(?:知识|基础|背景)|顺道|趁.{0,7}(?:空|间隙|等待)|岔个题|岔开|题外话|顺便|顺带|插一?句|插个|岔开|跑个题|临时(?:问|插|想|聊|请教|岔|补|支线)|题外|问个|额外问|随口|我好奇|好奇问|好奇一下|by the way|quick (?:question|aside)|btw\b",
    "teach": r"讲讲|懂个|说一下|举个|举例|举一|比喻|直觉|科普|白话|通俗|大白话|人话|补.{0,4}(?:课|背景|概念|基础|知识)|简单例|只讲|只解释|只想弄懂|学一下|小例子|外行|新手|给我讲讲|讲解|讲一下|通俗|in simple|intuiti|toy example",
    "define": r"通俗点|说说.{0,6}(?:原因|含义)|讲下|解释一下|解释下|什么是|是啥|是什么|什么意思|啥意思|原理(?!图)|定义|区别|有何不同|有何差别|通俗|怎么理解|含义|由来|怎么来的|如何理解|全称|为啥叫|什么叫|啥叫|指的是|怎么读|缩写|物理意义|概念|explain|what (?:is|does)|difference|stands? for",
    "ask": r"[?？]|吗|呢|么|为啥|为什么|如何|怎么|能否|是不是|影响|会不会|哪|how |why ",
    "task": r"这次|本次|上次|你刚|你说|你为|我们|这组|那组|这张|这版|这条|这个值|这里|这个结果|当前|这一步|刚刚|实际测|这颗|怎么改|哪一|出了什么|这幅|报错|上面|刚才|本方案|跑出来|为什么没|这份|这套|上轮|原来|刚跑|这轮|之前的|你把|这段|这批|还是不|是不是把|是不是漏|仍然|到底|没算|刚才|怎么又|where did|our |last run|this run|this result|did you",
    "cause": r"这次|怎么会|怎么还|反而|不一致|不对|不应该|错了|是不是|异常|报错|哪里|哪步|超标|失败|不符|变差|这个|到底|怎么选|依据|瓶颈|限制了|算错|写错|漏了|出了|不一样|更差|差这么|太大|超限|为什么要|怎么解决|影响.*吗|还能|这一级|帮我查|哪儿|why did",
    "action": r"重新跑|再跑|修复|改一下|换掉|结果导出|按这个|按原|然后|顺手把|跑一|生成|接着|重算|核对|改完|找出|修好|修一下|请改|改成|给我画|改为|重画|哪一步|怎么调|调整|是否满足|继续做|修正|再测|替换|怎么改|解决|fix |please update|rerun|and then",
    "continue": r"^(?:那|接着|继续|再|还是|先把|按|好|好的|对|不对|行|这个|这次|这里|为什么你|你|刚才|进度|到哪|跑完|回到|返回|这|可以|ok|嗯|重来|不是|用上|resume|continue|keep going)",
    "separate": r"侧边|侧聊|/side\b|旁边单独|单独.{0,5}(?:解释|讲|问|聊|了解)|不打断|别打断|再回|主线照|不占|不影响主|不要在主|side chat|aside",
    "meta": r"(?:怎么|如何|何时|什么时候|要不要|建议我|使用|测试).{0,10}(?:分支|侧边|提醒|新对话|计划模式|持续模式)|(?:分支|侧边|新对话|持续模式|计划模式|/fork|/side).{0,8}(?:怎么用|什么区别|啥意思|是什么|如何|含义|用法|区别在哪|按钮|功能|触发|快捷键)|提示词示例|举例说明.{0,8}模式|测试插件|示例提示词",
    "preserve": r"另存|底稿|原件|再拷|不推翻|旧.{0,5}(?:接着|继续|留|保|仍)|保留|不动|留着|别删|留一|别覆盖|留作|先留|留好|不覆盖|原.{0,9}(?:别动|不改|留|不碰|别改)|别动|不要动|先存|存档|冻结|冻住|别碰|拷贝|复制|不要覆盖|不改动|副本|keep (?:the |this |our )?(?:current|original|old|baseline|existing)|preserve|without (?:changing|touching)",
    "alt": r"另(?:做|存|写|训|做|开|跑|建|拟|画|搞|想|起草).{0,6}(?:版|份|套|个|条|支)|单(?:做|写|开|独试)一|另[一外做开搭起试写建选跑弄走辟推来]|再(?:做|出|画|搞|写|搭|建|弄|跑|开|试|来|备).{0,6}(?:版|份|套|支|条|种|对照|版本)|不同版本|备选|替代|平行|并行.{0,12}(?:做|实现|探索|试|版本|方案|路线|发展|验证)|单独(?:做|开|搭|建|实现)|第二(?:个|版|条|套)|变体|新(?:一版|分支|路线|架构|方案)|换一(?:个|种|条)|开.{0,3}分支|分叉|分个支|fork\b|branch off|alternative|variant|second (?:copy|version)|another (?:approach|version|design)",
    "common": r"同(?:样|一)|共用|沿用|照着|复用|基于|现有|相同|原版|原方案|基线|当前|之前|原来的|不变|原有|对照|基础上|same |existing|baseline",
    "compare": r"比较|对照|对比|两版|两套|两条|哪个好|一起看|各走|并排|比较一下|优劣|compare|side.by.side|both versions",
    "no_alt": r"不(?:用|做|要|必|想|需要|再|开)(?:再|重|开|做|建|建一个|开个|开新|创建|创建新的)?(?:保留|备选|分支|新版本|另|副本|平行)|直接(?:改|替换|在)|留在|就在|原地|只(?:改|看|在|做|调|对比)|覆盖原|放弃原|取消|删掉|不要再|不需要再|放弃之前|改回|in place|no branch",
    "new": r"先放一放|先放下|先不管|先搁|回头再说|暂时放|另外一件|另聊|新对话|新的对话|开新|题外的事|不相关|换个话题|换一个话题|换个主题|无关|另外一件事|另一件事|另起.{0,4}(?:项目|话题|对话)|全新项目|全新的任务|换个项目|先不聊|聊点别的|说点别的|完全独立|另外一个项目|新话题|先不谈|不谈这个|说个别的|换个事|unrelated|new topic|switch topics|new chat",
    "independent": r"(?:别|不要)(?:再)?参考.{0,6}(?:之前|前面|已有)|独立(?:复核|评估|审查|检查|评审|审阅|审核|判断)|重新独立|从零(?:开始)?(?:审|评|复核)|不(?:参考|看|受|要参考|要受|沿用|考虑).{0,8}(?:上文|之前|前面|已有|结论|之前的|历史)|抛开.{0,9}(?:之前|前面|当前|已有|结论)|第二意见|全新视角|fresh eyes|independent review|second opinion",
    "request": r"帮我|请|我想|我要|给我|能帮|写一|写个|做一|做个|设计|生成|规划|推荐|检查|核对|起草|整理|画一|搭一|能不能|draft |build |design |write |help me",
    "transit": r"另外|接下来|换到|转到|回到|重新开始|还想|接着看|再看看|聊一下|再看|换成",
    "couple": r"驱动|接到|耦合|接口|交互|反馈到|影响|受限|瓶颈|一起|联合|造成|导致|算上|传到|传给|整机|全芯片|整条|整套|连上|从.{1,12}到|输入端|输出端|负载|前后级|整体验证",
    "brain": r"创新|新意|有啥思路|有何思路|新想法|发散|有什么思路|新方向|新点子|创意|头脑风暴|集思广益|还有哪些可能|可行的方向|可能的方向|brainstorm|novel ideas",
    "explore": r"先.{0,7}(?:列|聊|想|比|讨论).{0,5}(?:几种|几条|各个)|先.{1,6}几种.{0,12}(?:利弊|优缺点)|没定|未定|没有定|没想好|没确定|待定|没决定|还不确定|没选|未选|还没想|没敲定|还没谱|还未|尚未|拿不准|不确定走|不确定用|先不(?:写|做|动|实现)|先别(?:写|做|动|实现)|先想|先讨论|先比较|先对比|先挑|先列|先梳理|先评估|先设计|先规划|探讨|未确定|哪些路线|怎么选|先给.{0,6}(?:方案|路线)|再决定|再选|选型|先做计划|先出个?计划|制定计划|计划模式|plan first|undecided|before (?:implementation|coding)|haven't decided|not sure",
    "options": r"几(?:种|条|套|个|个可选)|多(?:种|个|条)|各个|可选|路线|技术路径|怎么走|不同.{0,6}(?:思路|方法|方案|选择)|优缺点|利弊|方向|设计空间|候选|思路|探索|可行性|哪些|trade.?offs|options|approaches|alternatives",
    "rethink": r"重新(?:规|思|想|选|看|梳|审|评|考虑|设计|定|找|捋)|换.{0,4}(?:路线|思路|方向|策略)|退一步|反思|重审|复盘|回头看|推倒重来|重新出发|再想想|卡住|走不通|rethink|replan|reassess",
    "stalled": r"没.{0,5}(?:成功|效果|用|好转|变化|进展|改善|提升|改观)|无效|没变|原地踏步|越.{0,4}越差|还[在是]|依旧|失败|不行|不收敛|不稳|没过|没好|不通过|没起色|没区别|降不|下不来|达不到|都不|都没|no (?:improvement|progress)|stuck|failed",
    "many": r"一直没|连续|反复|多轮|多次|几轮|几次|[二三四五六七八九十两2-9\d]+(?:次|个?版本|天|轮|遍)|尝试了|several|rounds|repeated",
    "ready": r"按确定|确定了|已(?:经)?定|定下|已确认|照着|批准|同意|就按|采用|按.{0,8}(?:计划|方案|路线|既定|原定|原来|定好|这版|要求|刚才)|定稿|定好|方案不变|已选|就用|敲定|定了|approved|agreed|confirmed",
    "loop": r"每隔|每(?:个|周|天|晚|分钟|早|小时|日|半|到|[一二三四五六七八九十\d])|定时|定期|周期性|不停|直到|直至|为止|一直.{0,12}(?:到|跑|盯|检查|监|做|守|跟|测)|持续|自动(?:调|迭代|重试|检查|跟|运行|修|改|优|跑|循环)|监控|监测|轮询|盯着|反复|循环|重复(?:执|跑|测试)|逐轮|一轮轮|多轮|重试|无需.{0,5}确认|不用等我|不用.{0,5}确认|无人值守|达标再停|跑到|完成为止|until|every |monitor |periodically|keep (?:working|trying|running)|continually",
    "done": r"已(?:经)?(?:跑|完成|做|结束)|跑完了|上轮|上次|总结|为什么|为何|进度|分析一下|之前|含义|如何|怎样|怎么|区别|是什么|历史|原理|检查一下|输出一下|解释|列出|不需要|先别|先不|还没|是啥|对比一下|吗[？?]?$|summarize|finished|explain",
    "stop": r"^先暂停|暂停|^停止|^停下|终止|关掉|关闭|取消|别再|别继续|回到普通|退出|切回|结束.{0,4}(?:计划|持续|监控|循环)|stop |exit |disable ",
    "approval": r"等我|先问我|逐步确认|我确认|我批准|经我|手动|每步|每轮.{0,7}(?:批准|问|确认|停)|不(?:要|用|必|准)(?:再)?(?:持续|监控|反复|自动|循环|多轮|重试|定时)|wait for|ask me|approval",
    "once": r"只(?:做|需|要|改|跑|测|给|修|看|执行|用|写|打印|检查|整理|分析|输出|解释|处理)|单次|一次性|这一次|这一轮|就一次|一次就|只.*一次|普通模式|直接执行|直接动手|开始执行|开始实现|现在执行|开始改|动手吧|别再规划|就行|即可|one.off|once\b|just (?:one|run|fix)",
}
PATTERNS = {k:re.compile(v, re.I) for k,v in PATTERNS.items()}
# Domain overlap is a feature, never a decision on its own.
TOPICS = {
 "rf":r"衬底|过孔|网表|芯片|电路|电容|电流|电压|射频|带宽|接收机|增益|阻抗|谐振|振荡器|功耗|仿真|混频|晶体管|版图|噪声|电感|滤波|天线|[a-z]*amp\b|lna|rfic|adc|mixer|qhc|vco|buffer|n-path|drc|电源|灵敏度|nf\b|pvt",
 "software":r"技术栈|docker|镜像|容器|仓库|代码|编译|函数|脚本|插件|对话|界面|程序|服务器|前端|后端|缓存|按钮|接口|页面|数据库|软件|网站|网页|小程序|应用|开发|网页|安装包|内存|单测|python|api|sql|ui\b|git|java|react|codex|app\b",
 "paper":r"研究进展|文章|论文|文献|学术|稿件|手稿|摘要|审稿|参考文献|期刊|投稿|实验结果|对照组|显著性|样本|数据分析|统计|研究方法|回归|实验数据|图表|数据集|实验设计|置信区间|抽样|误差|p值|模型训练|论文|paper|dataset|manuscript|abstract",
 "media":r"小红书|公众号|自媒体|运营|短视频|推文|文案|海报|选题|播客|视频号|博客|社交媒体|脚本分镜|广告|封面|newsletter|podcast",
 "life":r"吃什么|晚餐|早饭|食谱|菜谱|做饭|美食|食材|菜单|健身|减脂|减肥|增肌|运动计划|跑步|装修|生日|祝福|婚礼|贺卡|宠物|猫粮|租房|买车|花园|种植|多肉|养花|recipe|dinner|workout",
 "travel":r"游玩|旅行|旅游|攻略|行程|景点|住宿|机票|酒店|出行|自驾|签证|游路线|几日游|周末去哪|[一二两三四五六七八九十\d]天.{0,5}游|itinerary|travel|vacation|trip\b",
 "career":r"求职|面试|简历|找工作|职业规划|跳槽|工作方向|求职信|薪资|工作机会|resume\b|career|interview",
 "humanities":r"哲学|历史|公园|历史|文学|小说|诗词|经济学|讲个故事|音乐|钢琴|吉他|考古|艺术史|poem|novel\b",
 "finance":r"基金|投资|贷款|股票|etf|理财|利率|房贷|定投|社保|公积金|财报|报税|预算|采购|保险",
 "education":r"考试|教学|作业|口语|读博|留学|研究生|申请学校|奖学金|毕业|保研|实习|备考|考研|推荐信|托福|雅思|课程安排|教学大纲",
 "sciences":r"生物|神经元|生态|天文|行星|数学|物理|天体|地质|材料学|细胞|遗传学|心理学|地理|化学|光谱|环境科学|认知|蛋白|气候",
 "machine":r"硬盘|显卡|电脑|黑屏|蓝屏|c盘|清理.{0,8}文件|系统盘|笔记本电脑|路由器|打印机|自行车|刹车|洗衣机|冰箱|空调|汽车|手机维修",
 "business":r"创业|电商|开店|书店|二手|营销|市场调研|客户|开个店|咖啡店|摆摊|品牌|商业模式|开一家",
 "data":r"报表|对账|销售额|财务|账单|发票|库存|订单|透视表|月报|excel|csv",
}
# Two tasks can share generic words such as "报告" or "数据". Use the
# subject of the work alongside lexical overlap, never topic labels alone.
TOPICS.update({
 "housing":r"房东|续租|租约|租金|搬家|押金|出租房|物业|公寓|水电费|看房|租客|装修|租房",
 "devices":r"蓝牙|键盘|耳机|平板|投影仪|打印机|显示器|摄像头|无线网|鼠标|笔记本电脑|手机|耳麦|显示屏",
 "events":r"邀请函|邀请信|聚会|晚会|团建|年会|婚礼|寿宴|庆祝|庆典|聚餐|庆生|主持词|演讲稿|婚宴",
 "ml":r"神经网络|机器学习|卷积|深度学习|分类模型|训练集|交叉验证|预测模型|梯度下降|transformer|pytorch|深度模型|聚类",
 "writing":r"图号|章节|目录页|题注|引文|润色|致谢|初稿|排版|修订稿|参考书目|开题|讲义|答辩|组会|手稿",
 "lab":r"实验记录|实验室|试剂|仪器|样品|观测|采样|测量|探针|数据采集|标定|样本|试验|实验数据",
})
TOPICS = {k:re.compile(v,re.I) for k,v in TOPICS.items()}
BLOCKS = [re.compile(x,re.I) for x in (
  r"bb[\s_-]*(?:amp|放大)|基带放大|\bpga\b|中频放大|跨阻放大|\btia\b",r"lnta|lna|低噪声放大",
  r"(?<![a-z])lo(?![a-z])|本振|驱动|混频|mixer|buffer|class[- ]?f|脉冲|qhc|n-path|电桥",r"adc|模数|采样保持|量化器",
  r"fll|pll|频率锁|锁相|频率合成",r"电源|地回流|地网|接地|地线|数字地|单孔|压降|供电|电迁移|emir",
  r"偏置电路|带隙|参考源|bandgap",r"解调|基带算法|地址识别|同步码|相关器|cnn|(?<![a-z])rtl(?![a-z])|数字逻辑",
  r"登录|用户权限|授权模块|注册页",r"结算|支付|订单|购物车",r"搜索页|推荐系统|检索|搜索引擎",
  r"数据库|sql|存储引擎",r"导航栏|主页|首页|布局|页面样式")]
def _tags(s):
    return {k for k,v in TOPICS.items() if v.search(s)}

def _blocks(s):
    return {i for i,v in enumerate(BLOCKS) if v.search(s)}

def _terms(s):
    pieces = re.findall(r'[a-z][a-z0-9_-]+|[\u3400-\u9fff]+',s)
    return {x for p in pieces for x in ([p] if p[0].isascii() else [p[i:i+2] for i in range(len(p)-1)])}

_LAST = None
def _context(last):
    # At most one derived entry. No draft, raw history or message tokens kept.
    global _LAST
    key = hashlib.blake2b(last.encode('utf8','surrogatepass'),digest_size=16).digest()
    hit = _LAST
    if hit is not None and key == hit[0]:
        return hit[1]
    previous, ongoing = _tags(last), _blocks(last)
    if ongoing: previous.add("tech")
    lesson = bool(re.search(r"学一下|学点|想学|专门学|专门讲|没太听懂|课程里|补课|复习|讲解|先讲|系统学|一起学|定义|科普|基础知识|教我|基础概念|teach me|lesson",last))
    teaching = bool(re.search(r"学[习点]|学一下|专门|自学|课堂|辅导|学习|教材|复习|教学|教我|入门|请从|从头讲|基本定义|听不懂",last))
    value = (previous, ongoing, frozenset(map(hash,_terms(last))), lesson, teaching,
             bool(PATTERNS["stalled"].search(last) and PATTERNS["many"].search(last)),
             bool(PATTERNS["ready"].search(last)),bool(PATTERNS["alt"].search(last)))
    _LAST = key, value
    return value

def features(draft, history, mode=None, side=False):
    raw = draft.lower().strip()
    p = re.sub(r'“[^”]*”|「[^」]*」|"[^"]*"|\x60[^\x60]*\x60', ' ',raw)
    last = ' '.join(history[-4:]).lower()
    focus = re.sub(r"(?:不必|不用|不要|无需|不需要)(?:再|重新|额外)?(?:跑|修改|动手|执行|重做|计算).{0,6}$|(?:问|说|讲|回答)完.{0,6}(?:回|接着|继续).{0,6}$","",p)
    hats = {k for k,v in PATTERNS.items() if v.search(focus if k=="action" else p)}
    previous, ongoing, prior_terms, lesson, teaching, stall, ready, alt = _context(last)
    topic, target = _tags(p),_blocks(p)
    if target: topic.add("tech")
    terms = _terms(p)
    shared = sum(hash(term) in prior_terms for term in terms)
    value = {}
    def flag(name, yes=True):
        if yes: value[name] = 1.0
    for k in hats: flag(k)
    flag("context", bool(last))
    flag("sidepane",side)
    if mode in MODES: flag("m."+mode)
    flag("seen", shared>=2)
    flag("overlap", shared>=2 and shared/max(1,len(terms)) >= .24)
    flag("same", topic & previous)
    flag("bridge", target & ongoing)
    flag("multi", len(target)>1)
    flag("switch", topic and previous and not topic & previous)
    flag("module", target and ongoing and not target & ongoing)
    flag("novel", topic - previous and not shared)
    flag("lesson",lesson)
    term = re.search(r"术语|名词|词汇|提到的|那个理论|什么叫|何谓|什么意思|啥意思|是啥|是什么|含义|指什么|全称|缩写|物理意义|怎么理解|英文|原理(?!图)|概念|定义|直觉|科普|没听过|白话|直白|外行|what (?:is|does)|\bmean\b|explain",p)
    tie = re.search(r"结果|参数|方案|为什么这|这次|这版|数据|这个值|这张|怎么改|报错|这一步|你用|用的|到底|结论|偏差.{0,4}大|指的是哪|哪组|如何选|不符|取值|哪里|选哪|哪个|哪一|对不对|选用|原因|当前|现在的|反而|这份|是否影响|有影响|能不能满足|能.{0,3}改|我这|我们.{0,4}的|怎么选",p)
    explanation = term or "teach" in hats or "define" in hats
    flag("study",teaching)
    flag("meaning",term)
    flag("explain_only",explanation and not tie and "action" not in hats)
    flag("meaning_context",explanation and not tie and teaching)
    flag("application",explanation and tie)
    flag("another_way",re.search(r"不同的?(?:思路|路线|方法|方向|做法)|另外?一[条种个].{0,7}(?:思路|路线|方法|做法|解释|方案|想法|策略)|另有.{0,3}想法|还有个.{0,5}想法|别的想法|备选",p))
    flag("prior_stall",stall)
    flag("prev_ready",ready)
    flag("detached", "aside" in hats and not {"task","cause","action"} & hats)
    flag("side_signal", "separate" in hats and "meta" not in hats)
    flag("aside_why", "aside" in hats and "ask" in hats and not {"task","cause","action"} & hats)
    flag("background", "teach" in hats and "define" in hats)
    flag("scheduled",re.search("每隔|每[一二三四五六七八九十0-9半]+.{0,3}(?:分|时|秒|周|天)|直到|直至|为止|反复.{0,5}(?:跑|测|改|迭代)|自动重试|定期|持续(?:监|执|测|跑|检|跟)|一直.{0,5}到|until|every ",p))
    flag("as_concept", ("define" in hats or "teach" in hats) and not ({"task","action","cause","meta"} & hats))
    flag("tied", re.search("当时|这次|当前|本次|实验结果|原始|原来的|这个|你刚才|刚才的|这里|按照|接着做|直接改|这个数据|那张|原表|结果里|上文|已定",p))
    flag("format",re.search("整理成|做成|改写成|列成|汇总成|转成|改成表|导出|总结|归纳|写进|放进|复述|重新排|贴出来|把.{0,6}(结果|内容|上面|之前)|上面|画成|缩短|说人话",p))
    flag("distinct", target and ongoing and not target & ongoing and not ("couple" in hats and "common" in hats))
    flag("noshare", topic and previous and not topic & previous and not shared)
    flag("short",len(p)<11)
    flag("lengthy",len(p)>75)
    flag("quoted",p!=raw)
    flag("prior_alt",alt)
    # Deliberately small, named interactions for the programmable weights.
    detached = not ({"common","tied","format","aside","separate","preserve","cause","action","overlap","quoted","loop","alt"} & value.keys())
    flag("fresh_target", topic and last and not topic & previous and shared < 2 and detached
         and not explanation and ("request" in hats or "brain" in hats or len(terms)>=10))
    flag("task_link", ("module" in value or "switch" in value) and "couple" in hats
         and ("common" in hats or "task" in hats or len(target)>1))
    flag("linked_step", ("switch" in value or "novel" in value) and "new" not in hats
         and ("quoted" in value or ("loop" in hats and ("ready" in hats or ready))
              or {"task","cause"} <= hats))
    flag("implicit_module", "distinct" in value and not {"overlap","common","multi","task_link","preserve","format","aside"} & value.keys())
    flag("ambiguous_switch", "switch" in value and shared and "ask" in hats
         and not {"request","new","brain","transit","independent","module"} & value.keys())
    flag("alt_on_task","alt" in hats and "task" in hats and "no_alt" not in hats and "request" in hats)
    flag("aside_lesson","aside" in hats and "teach" in hats and not {"study","lesson","action"} & value.keys())
    flag("local_measure", "ask" in hats and re.search(
        r"算进|计入|包含了|算上了|算在|漏掉|包括了|考虑了|扣掉|扣除|用的是|选的是|哪列|哪一列|哪一组|哪次|哪张|哪行|第.{1,3}[行列组张]|有几个|这项|这一栏|口径",p))
    flag("curiosity",not ({"action","format","study","lesson","sidepane","local_measure","tied"} & value.keys())
         and re.search(r"好奇|跑题|扯远|小插曲|小问题|小知识|岔开|顺口|插个话|插一嘴|题外|扫盲|扫个盲|常识|冷知识|长见识|涨知识|老是记混|总是记混|顺嘴",p)
         and ("ask" in hats or explanation))
    flag("parallel_versions", "no_alt" not in hats and re.search(
        r"(?:两|多|几个)(?:个)?(?:版本|方案|稿子|思路|方向|做法|路线).{0,7}(?:都|一起|并行|并排|保留|各自)|(?:各|分别).{0,4}(?:出|做|保留|留|写).{0,4}(?:一版|一套|一份)|并行.{0,5}(?:试|验证|探索)",p))
    flag("active_loop", mode=="persistent" and "loop" in hats and not {"stop","approval"} & hats
         and not re.search(r"别再|不再|结束|只.{0,4}(?:一次|一轮|一步)|转回|改为单次|先停",p))
    flag("bounded_loop", "loop" in hats and not {"stop","approval"} & hats and
         re.search(r"直到|直至|为止|每隔|每(?:一|半|个|[0-9]+|[一二三四五六七八九十两]+).{0,3}(?:钟|分钟|小时|秒|天)|达标.{0,3}停|都.{0,5}再(?:结束|停)",p))
    flag("reassess", "rethink" in hats and ("prior_stall" in value or "stalled" in hats)
         and "format" not in value and "once" not in hats)
    for a,bs in {
        "aside":"define teach cause task action lesson sidepane",
        "define":"task cause lesson teach overlap switch",
        "separate":"meta sidepane", "module":"ask request brain continue couple common alt",
        "switch":"ask brain request teach task", "overlap":"request teach lesson",
        "brain":"bridge same explore", "alt":"preserve common explore no_alt compare options",
        "preserve":"no_alt compare", "options":"explore rethink compare ready",
        "many":"stalled loop", "loop":"done ready approval once stop",
        "prior_stall":"rethink", "m.plan":"once stop ready", "m.persistent":"once stop"}.items():
        if a in value:
            for b in bs.split():
                if b in value: value[a+"+"+b] = 1.4
    # The learned vocabulary contains only repeated fragments of synthetic text.
    clean = '^'+re.sub(r'\s+','',p)+'$'
    units = {'#'+clean[i:i+n] for n in (2,3) for i in range(len(clean)-n+1)}
    scale = min(.36, 2.0/math.sqrt(max(len(units),1)))
    for u in units: value[u]=scale
    value["bias"]=1.0
    return value

_MODEL = None
def weights():
    global _MODEL
    if _MODEL is None:
        m=runpy.run_path(str(Path(__file__).with_name('router_weights.py')))['MODEL']
        if m['version']!=VERSION or m['labels']!=list(CHATS+MODES):
            raise ValueError("Model format mismatch")
        _MODEL={k:tuple(row) for k,row in m['weights'].items()}
    return _MODEL

def logits(x):
    # Fixed width. Keep the 1/1000 units until the end to avoid division
    # and Python loop overhead for every coefficient of every active feature.
    find=weights().get
    a=b=c=d=e=f=g=h=0.
    for name,val in x.items():
        row=find(name)
        if row is not None:
            a+=val*row[0]; b+=val*row[1]; c+=val*row[2]; d+=val*row[3]
            e+=val*row[4]; f+=val*row[5]; g+=val*row[6]; h+=val*row[7]
    return (a/1000,b/1000,c/1000,d/1000,e/1000,f/1000,g/1000,h/1000)

def scores(x):
    z=logits(x)
    def classify(labels,v):
        best=max(v)
        return labels[v.index(best)],1/sum(math.exp(t-best) for t in v)
    return classify(CHATS,z[:4]),classify(MODES,z[4:])

def classify(p,history,mode=None,side=False):
    p=re.sub(r'‘[^’]*’|『[^』]*』', ' ', p)
    x=features(p,history,mode,side)
    (chat,cs),(stage,ms)=scores(x)
    # Reject instructions governing the UI, negative requests and quoted examples.
    deny_chat = re.search(r"(?:不要|不用|别|无需|不想|不必|不需要)(?:再|帮我|给我)?(?:另开|开新|开分支|开侧|切换|创建新|换对话|另起)|直接在这里|保持当前对话|就在这(?:里|个对话)|不分支|别分叉|算了.{0,10}(?:按|继续|回到)|不要提醒|无需提醒|别提醒",p)
    if re.search(r"(?:侧边对话|/side|/fork|分支对话|新对话|持续模式|计划模式).{0,25}(?:用法|按钮|示例|提示词|命令格式|快捷键|怎么开|怎么用|是什么|怎么触发)|(?:例句|示例|提示词|测试|功能介绍).{0,12}(?:/side|/fork|侧边对话|分支对话)|(?:/side.{0,8}/fork|/fork.{0,8}/side)",p,re.I):
        return dict(chat="current",mode="keep",reason="",status="ml")
    threshold=.61
    if chat=='side' and ('aside_why' in x or 'separate' in x): threshold=.49
    if chat=='fork' and ('preserve' in x or 'another_way' in x): threshold=.50
    if chat=='side' and 'explain_only' in x and 'study' not in x: threshold=.43
    allowed = not (deny_chat or 'meta' in x or re.search(r'不(?:用|要|必)切换|不要提醒|无需提醒|不换对话|留在当前|就在这里|就在本对话',p))
    if not allowed or not history or cs < threshold:
        chat='current'
    if chat=="new" and "format" in x and not ({"new","independent","switch"} & x.keys()):
        chat="current"
    if chat=='new' and not {'switch','novel','module','new','independent','transit'} & x.keys():
        if cs<.86 or ('same' in x and 'overlap' in x):
            chat='current'
    if chat=='side' and (side or 'lesson' in x and 'separate' not in x and 'overlap' in x): chat='current'
    if chat=='side' and not {'aside','separate'} & x.keys():
        # A definition can itself be the main task. Do not split off
        # a repeated subject or troubleshooting of a concrete result.
        if ('same' in x and 'overlap' in x and 'teach' not in x
                or 'application' in x and 'cause' in x):
            chat='current'
    if chat=='fork' and 'no_alt' in x: chat='current'
    if re.search(r"先(?:定|做|出|拟)(?:个|一个|一份)?计划|先制定计划",p) and not re.search("不用|不需要|不要|别|示例|先不",p):
        x["explore"]=1.
        stage,ms="plan",1.0
    if "prior_stall" in x and "rethink" in x and "meta" not in x and re.search("重审|重新(?:评估|考虑|规划|思考)|换个思路",p):
        stage,ms="plan",1.0
    if stage=="plan" and re.search("先(?:检查|核对|看看|确认)|做了哪些|改了哪些|有哪些变化",p) and not ({"brain","rethink"} & x.keys()):
        stage="keep"
    if stage=="plan" and not ({"explore","options","brain","rethink","stalled"} & x.keys()):
        stage="keep"
    if stage=="plan" and not ("rethink" in x or "explore" in x) and re.search("突出|改进现有|总结|汇报|归纳|已经有|画一版|写一段|包含哪些|具体是什么|分析结果",p):
        stage="keep"
    if stage=="persistent" and re.search(r"(?:不用|不必|不要|别|无需)(?:再)?(?:一直|继续|盯|守|跟进|持续|定期|反复|多轮)|每轮.{0,5}等我|先.{0,4}确认再|先等我|等我(?:批准|同意|确认)|只.{0,4}(?:总结|分析|汇报)",p):
        stage="keep"
    if (ms < (.48 if "explore" in x and "compare" in x else .58) or stage==mode or (stage=='normal' and mode not in ('plan','persistent'))
            or 'meta' in x or re.search(r'不要提醒|无需提醒|不切换模式',p)):
        stage='keep'
    if stage=='persistent' and ('loop' not in x or ('approval' in x and not re.search('不用等我|无需.{0,6}确认',p))):
        stage='keep'
    clean = re.sub(r'“[^”]*”|「[^」]*」|"[^"]*"|\x60[^\x60]*\x60', ' ', p.lower().strip())
    chat, stage = refine(clean, history, chat, stage, mode, side, allowed)
    reason={'side':'临时补充背景，问完可以回到主线',
            'new':'新目标适合单独讨论','fork':'保留当前方案，另试一条路线'}.get(chat) or {
            'keep':'','plan':'先梳理备选方案和判断标准','persistent':'需要持续执行和检查',
            'normal':'这次只需完成一个步骤'}[stage]
    return dict(chat=chat,mode=stage,reason=reason,status="ml")
