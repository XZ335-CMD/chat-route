"""Resolve task references in the most recent panel turns. No stored input."""
import re
import hashlib

# Exclude conversational glue. Keep identifiers whole and do not form
# character pairs across word, punctuation or message boundaries.
_GLUE = re.compile(r'为什么|怎么|什么|多少|解释|区别|原理|意思|帮我|给我|一下|一个|可以|能否|能不能|我们|这个|那个|现在|还有|这些|需要|是否|已经|之前|刚才|继续|请问|如果|这次|应该|然后|这样|有没有|是不是|如何|感觉|知道|觉得|比较|问题|结果|数据|方案|进行|或者|分别|情况|好像|还是|我的|你的|我想|我要|了吗|出来|的话')


def _subjects(text):
    words = set()
    for w in re.findall('[a-z][a-z0-9_-]+|[一-鿿]+', _GLUE.sub(' ', text)):
        if w.isascii():
            words.add(w)
        else:
            words.update(w[i:i+2] for i in range(len(w)-1))
    return words


# Keep only a digest and per-turn hashed terms for the most recent window.
# The draft and the matched text are local to a single classification.
_previous_panel = None


def _overlap(p, history):
    global _previous_panel
    h = [s.lower() for s in history[-4:]]
    key = tuple(hashlib.blake2b(s.encode('utf8','surrogatepass'),digest_size=16).digest() for s in h)
    cached = _previous_panel
    if cached is None or cached[0] != key:
        cached = key, tuple(frozenset(map(hash, _subjects(s))) for s in reversed(h))
        _previous_panel = cached
    words = _subjects(p)
    matches = [{w for w in words if hash(w) in prior} for prior in cached[1]]
    return h, words, matches, set().union(*matches[:2])


def _continuity(p, chat, stage, mode, side, links):
    """Protect an active task without removing explicit alternatives or modes."""
    def has(pattern):
        return re.search(pattern, p)

    if has(r'(?:别|不[用要必]|无需|不需要)(?:再|给我|向我)?提醒'):
        return 'current', 'keep'
    # Technical periods and retrospective reports are not schedules.
    if stage == 'persistent' and not has(r'直到|直至|为止|每隔|定时(?!器)|定期|反复|轮询|多轮|循环|一直.{0,8}[跑盯做试检查]|自动.{0,4}[跑调跟检重修循]|持续[跑做执跟观检监优]|每.{0,5}[天周日时分晚秒钟].{0,10}[发跑测做查验看更试跟抓]|无人值守|不用等我|until|every '):
        if has(r'周期|占空比|每个|每一|频率|持续时间|持续多久|持续性|持续了|会不会|是否'):
            stage = 'keep'
    if (stage == 'persistent' and has(r'每.{0,4}(分钟|秒|小时|天|轮).{0,8}多少')
            and not has('持续|直到|定时|定期|每隔|监控|自动|轮询|提醒|报告|通知')):
        stage = 'keep'
    if (stage == 'keep' and mode != 'persistent'
            and has(r'^(?:请|帮我|请帮我)?(?:开启|切换到|切到|进入|打开)持续模式(?:$|[!！。?？]|[，,]\s*(?:可以吗|监控|检查|每|直到|持续|跟踪|反复|定时))')
            and not has('切回|不切换|不换模式|取消|算了|关闭|示例|翻译|改写')):
        stage = 'persistent'
    if (stage == 'plan' and has(r'有人.{0,4}做过|有没有.{0,20}(类似|相同|先例)|类似.{0,6}(工作|研究)|创新点.{0,6}(是什么|在哪)|[垂水][直平]方向|怎么写|如何写|为什么|怎么会')
            and not has('先比较|重新|几种|几条|没定|规划|计划模式|选型|新方向|头脑风暴')):
        stage = 'keep'
    if (stage == 'keep' and mode != 'plan' and has(r'(给我|请|帮我).{0,4}(出|做|写|拟|定|列).{0,6}计划.{0,14}(接下来|步骤|顺序|先做|路线)')
            and not has('不要|不必|不用|别|无需|示例|提醒|模式|总结|已经|任务计划|定时')):
        stage = 'plan'
    if links is None:
        return chat, stage

    pivot = has(r'换[个一件]{0,2}(话题|主题|事)|另[一外].{0,3}(项目|件事)|无关的|不相关|先[放搁]|放下之前|先别管|不参考|独立[审评]|新对话|从零开始')
    aside = has(r'顺便|插一?[句嘴]|顺带|题外|临时|好奇|岔开|补.{0,5}(基础|课|背景|知识|概念)|只讲|单独讲|不打断|不影响|单纯想|科普|侧边|旁边|小白|问[个一]|趁|空[隙档]|抽空|额外|扫[个一]?盲|跑题|随便讲|btw\b|/side\b|side chat')
    if pivot or has(r'侧边|/side\b|side chat|不打断主线|单独讲|再回主线'):
        return chat, stage
    recent, terms, matches, _ = links
    # Distinguish learning the subject from processing a document that just
    # mentions it. Two consecutive teaching turns can imply a lesson even
    # when a newly introduced term has no lexical overlap with the history.
    if chat in ('current', 'side') and not side and has(
            r'原理(?!图)|什么|怎么理解|解释|举例|例子|演示|讲讲|直觉|补个概念'):
        studying = [bool(re.search(
            r'教我|我.{0,6}(?:自学|练习|想学|学一下)|从零学|先学|只学|还没学|想弄懂|重点弄懂|从头讲|复习|入门|专门学|讲得.{0,4}懂|我.{0,4}弄清楚|先不要讲', s))
            for s in recent[-2:]]
        if all(studying) and (len(studying)>1 or matches[0]):
            return 'current', stage
        example = has('举.{0,4}例|例子|打比方|演示一下|只讲直觉|用.{1,10}讲讲|好奇.{0,10}怎么.{0,6}解释')
        if (example and not any(studying) and not has('这[个组份张页条批段次]|我们|刚才|本次|改成|你说|继续|复现|操作|数据|执行')
                and re.search('校对|排版|整理|填表|登记|核对|标注|索引|格式|文件|批注', ' '.join(recent[-2:]))):
            return 'side', stage
    if aside:
        return chat, stage
    if chat == 'fork':
        # An edit with a protected section need not be a parallel version.
        if (has('不改|不要动|别动|不动|不碰|不修改|不变|分别是') and not
                has('另|备选|副本|分支|分叉|并行|平行|复制|保留|再|拷|两条|先存|第二版|fork|branch|版本|对照版')):
            chat = 'current'
        return chat, stage
    if (chat == 'current' and has('副本|复制一份') and has('试一下|试试|试验|对照|比较')
            and has('不要改|不改动|保留原|别动原|先不.{0,3}改|先不.{0,3}动')
            and not has(r'(别|不[想必用要]?|无需|不要再|不需要).{0,6}(副本|复制|拷贝|分支)')):
        return 'fork', stage

    work = has(r'设计|制作|起草|帮我写|写一|整理一|搭建|推荐|开发|生成|做[一套个]|寻找|规划|创新|独立|排查|调研|优化|检查一下|评估一下')
    concept = has(r'定义|是什么|什么意思|什么是|什么叫|啥意思|含义|原理(?!图)|怎么理解|全称|区别|解释一下')
    if chat == 'current' and not work and not concept:
        return chat, stage

    near = matches[0]
    shared = set().union(*matches)
    # A subject in the last turn carries more evidence than a passing
    # mention further back. A changed named target can share a whole template.
    anchored = len(near)>=2 or any(w.isascii() for w in near)
    repeated = any((w.isascii() or len(terms)<=6) and sum(w in row for row in matches)>1 for w in shared)
    direct = has(r'这[批次条台版张组页段种套项幅轮份]|那[份次组张条页]|刚才|刚刚|上[面次轮]|前面|你说|你刚|之前的|按.{0,5}结果|这样|这[是有]|以.{1,16}为准')
    reuse = has(r'(这[份组批张段套项页]|刚才的|上面的|现有的?)(数据|结果|参数|样本|图|表|代码|文本|记录|材料|结论|测量|文献|报告|草稿|误差|读数|实验|指标)')
    linked = has(r'沿用|同样|按原|重算|重新连|重新测|再测|对照图|也[把加做用改算盖]|加上|算上|计入|级联|合起来|纳入|在.{0,6}基础上|代入|接入|接上|下游')
    follow = has(r'^(那[么你我还再是要有也在能对到篇种]|那如果|所以|然后|照着|继续|接下来|还是|为啥会|为什么会|是不是|相当于|也就是|意思是|按这|我自己|我现在可以)|会不会|不应该|有问题吗|够用吗|有优势吗|不对[啊吧]?')
    if chat == 'side':
        lesson = re.search(r'学习|学一下|教我|讲解|从头讲|专门|课程|复习|入门|什么意思|是什么|定义|啥意思',recent[-1])
        if (direct or linked or follow or repeated or len(near)>=2 or
                has('对[吧吗]') or
                has('这个|我们|怎么操作|下一步|我应该|核对|这儿') or
                lesson and concept and (near or has('概念|定义|术语|也|还有'))):
            chat = 'current'
    elif chat == 'new':
        if not side and not work and not shared and has(r'^一般(来说|情况下)?|^通常|^什么是'):
            chat = 'side'
        elif (reuse or linked and (shared or not work or direct)
                or direct and (shared or not work)
                or follow and (shared or not work)
                or anchored and not work and (len(terms)<18 or has(r'^这个|^我们这'))
                or has(r'^这个.{0,14}(为啥|有什么|什么意思)|^这[次种]|^那篇|^我自己|^你的.{1,10}里|^我现在可以|这个结果|这会不会|^按这')
                or shared and has('原来|对应|同样|算出来|测出来|扫出来')):
            chat = 'current'
    elif not (direct or linked or follow or shared):
        # Require a standalone deliverable or a detached definition.
        if (work and not has('标题|引用|示例|原文|例句|提示词|下面|上文|留在|这里|补充|结尾|开头|放到|加到|翻译|改写|切换|建议|别再')
                and has('^(?:帮我|给我|请|我想|我要).{0,7}(?:设计|起草|制作|开发|策划).{0,4}[一份个套]') and len(terms)>=6):
            chat = 'new'
        elif (concept and not side and not work and has(r'^[a-z][a-z0-9_-]{1,15}[一-鿿]{2,8}(是什么意思|的定义是什么)[?？。]?$')
                and not re.search('学|讲解|定义|什么|原理|含义',recent[-1])):
            chat = 'side'
    return chat, stage

# Complement the two models using the role of a request in the active task.
# A side question needs a short explanation. A separate task has its own output.
_UI = r'快捷键|菜单|工具栏|按钮|右键|选中|选不中|选不到|选中不到|点不开|点不了|双击|鼠标|界面|面板|选项卡|弹窗|窗口(?:位置|大小|菜单|标题)|显示名|加.{0,4}文字|显示.{0,8}(?:名字|名称|标签)|设置.{0,6}(?:显示|加速|字体|字号|颜色|背景)'
_CLEAN = r'系统盘|[cdef]盘|磁盘空间|硬盘空间|临时文件|缓存目录|临时目录|占空间'
_ASIDE = r'打岔|插一?[句嘴]|岔开|临时问|补个概念|补个背景|额外问|顺便问|顺带问|问个(?:常识|基础|小问题)|涨点知识|小白问题|小知识|只想(?:懂|弄懂|了解)|私下讲|好奇|趁.{0,5}等|不牵扯|不用(?:写|放)进|不用填在|你忙你的|无关紧要|突然想起|忽然想起'
_FOCUS = r'刚才|本次|这[次组台页条项份批版张套里一步段几种轮儿家]|你[刚说用]|之前|前面|上[次面轮]|我们|当前的|按原|^还是|沿用|接着|接下来|刚跑|这个[数值]|接入|计入|核对|算[进上]|有影响吗|哪一步|漏了|是否满足'
_ASK = r'[?？]|为[啥什]|什么|为啥|含义|怎么|如何|原理(?!图)|讲[一讲个下]|解释|例子|比方|弄懂|概念|区别|定义|干嘛|算不算|啥意思|单位'
_NEGATE = r'(?:不要|不用|不必|别|无需|不需要|不要再)'
_LEARNING = r'教我|我在学|练习|从零学|学习|只学|我想学|专门[学讲]|复习|入门|补课|想.{0,3}弄懂|从头讲|重点弄懂|没太听懂|这节课|讲解|一起读|专门讨论'


def _execution(p, stage, mode):
    """Require a forward action plus either a choice or a repeat condition."""
    if stage != 'keep' or re.search(r'不切换|不换模式|不要.{0,4}模式|示例|提示词|翻译|汇报|总结|已经.{0,5}(?:跑完|完成)|按计划|是否需要|怎么用', p):
        return stage
    if mode in ('persistent', 'plan') and not re.search('不[想要用]|不用|别|不切|无需',p) and re.search(r'(?:回到|恢复|切回|转回|用)普通模式|把(?:计划|持续)模式(?:关|退)', p):
        return 'normal'
    if mode != 'plan' and not re.search(r'先别规划|不.{0,4}(计划|选择|比较|规划)|已经定|就按|先执行|为什么|是怎么|进度',p):
        undecided = re.search(r'没(?:有)?(?:拍板|想好|定|确定|决定|选好|选定|敲定|头绪|把握)|未定|尚未|待定|选哪|怎么选|拿不准|还没数|重[新审].{0,4}(?:规划|路线)|处[在于].{0,8}探索阶段',p)
        choose = re.search(r'先.{0,8}(?:权衡|比较|列|分别|评估|讨论|考虑|梳理|给|研究)|利弊.{0,5}列|再动手|再决定|再选|再写|路线|切入点|哪个.{0,5}合适|探索阶段',p)
        if (undecided and choose or re.search(r'(?:是.{3,60}还是.{3,60}还是|多种|几种).{0,16}(?:其他.{0,5}方法|让我权衡|让我选|再做决定)',p)
                or (p.count('还是')>=2 and re.search('实现|选[择哪]|更好|路线|方案|方法',p) and re.search('选哪|更好|哪种|哪条|哪一|更合适',p))):
            return 'plan'
    if mode != 'plan' and not re.search('已有结论|先别|不需要计划|已经选|已确定|就按|只(?:看|算|改|核对)|实际测|实验结果|最终结果|跑出来|已经做|测出来|统计|哪次|上一次|为什么',p):
        # A choice between uncommitted alternatives can be implicit.
        routes = re.search(r'(?:几|这|那|两|多|各)(?:个|种|些|条|套|个候选){0,2}(?:做法|思路|方法|设计|选项|路径|方案|路线|策略|方向)|(?:哪个|哪条|哪种)(?:方案|路径|路线|方法)', p)
        criteria = re.search(r'最适合|更适合|优先|兼顾|权衡|取舍|划算|最[低高省稳小]|更合适|怎么选|先试哪|值得先|该走哪|哪.+可行',p)
        choosing = re.search(r'哪个|哪一个|哪[种个条套项]|怎么选|优先考虑|让我选|拿不准|选出|推荐',p)
        divergent = re.search('要么|或者|也可以|另一个方向|另一条路|还有一条|不一定要',p)
        if (routes and criteria and choosing and re.search('比较|对比|比[，起来一]|同时|兼顾|怎么选|优先|可行|权衡|推荐|值得|取舍|更适合|更合适|先试',p)
                or divergent and re.search('别的(?:路|方法|途径|思路)|其他(?:路|方法|办法|思路)|还有什么(?:路|办法|方式|方法)|先想想|重新考虑|再想想|还可以怎么|怎么选',p)):
            return 'plan'
    if mode != 'persistent' and not re.search(r'(?:不[必要用]|别|先不|无需|停止|取消|暂停).{0,5}(?:持续|跑|监|盯|自动|循环|重复|每|反复|重试)|每.{0,3}(?:问我|确认|批准)|(?<!不用)(?<!无需)等我|问我|只[做需看跑]|能不能|怎么|为什么|[?？]', p):
        repeat = re.search(r'每.{0,5}(?:分钟|小时|晚|天|批)|逐轮|隔.{1,4}分钟|整晚|一直|一轮一轮|逐个|逐份|循环|反复|自动|无人值守|不用等我',p)
        goal = re.search(r'直到|直至|为止|再停|再回来|再喊我|就停|就能停|到.{0,6}(?:结束|收工|月底)|[都全].{0,10}(?:完成|合格|通过|达标|结束)|连续.{0,6}次|明早',p)
        if repeat and goal and re.search(r'盯|跑|测|查|观察|核一|跟|处理|校验|回放|更新|调整|重试|调节|修正|比对|监控|看一眼|自己训',p):
            return 'persistent'
    return stage


def _choice(p, recent):
    """A pending trade-off can span turns. Don't reopen recorded decisions."""
    if not re.search(r'还是|哪|取舍|得失|代价|折中|拿个主意|放开想|怎么[做走搭]|挑个', p):
        return False
    if (re.search('已经选|按原|不[用要]|先别|只[看改需]|为什么|算出来|实验结果|哪次|实际测|怎么用|哪[个里]错', p)
            or re.search('摘[出录]|照[抄着]|按记录|复述|逐字|只想确认|对照原文|已经[选定]|已经决定|只要整理', recent[-100:])):
        return False
    options = re.search('、|还是|或者|除了.{2,18}还|不同.{0,8}得失|都说得通|另[一外]|放开想', p)
    decision = re.search('拿个主意|值得试哪|怎么搭配|挑个|得失|折中|其他改法|准备难度|哪.{0,10}更.{0,16}合适|还能怎么', p)
    if options and decision:
        return True
    # Ask for a decision, not just the measurement of one alternative.
    if re.search('取舍|还是.{1,16}更合适|先.{0,4}哪些.{0,5}后|怎么[走做][？?。]?$', p):
        return bool(re.search('得把.{1,24}一起|得平衡|得兼顾|得弄清|必须兼顾|需要权衡|都[得要]考虑|值得考虑|都在抢|预算只[够能]|只能选|还没[定选]|尚未决定',recent[-160:]))
    return False


def _route(p, history, chat, stage, mode, side, allowed):
    links = _overlap(p, history) if history and allowed and p.strip() else None
    chat, stage = _continuity(p, chat, stage, mode, side, links)
    def has(pattern):
        return re.search(pattern, p)

    if not p.strip() or has(r'例句|示例|用法|翻译|改写|怎么.{0,5}(?:分支|模式|侧边)|什么时候.{0,6}(?:分支|模式|侧边)') or ('提示词' in p and not has('在哪|哪里设置')):
        return chat, stage
    stage = _execution(p, stage, mode)
    if stage=='plan' and re.search('按这个思路|按这个方案|那你就按|继续验证|先复现|按刚才|按原来|沿用原|已经确认|同样的参数|先用原|继续优化|先照着',p) and not re.search('放弃|没定|先讨论|先比较|换个思路|退一步|重新规划|重审|选哪|方案不行|没效果|重新思考',p):
        stage='keep'
    if links is None or has(r'不切换对话|留在这里|不要切换|就在主线|不要分支|不要新对话'):
        return chat, stage
    h, words, matches, overlap = links
    recent = ' '.join(h[-2:])
    ask = has(_ASK)
    focus = has(_FOCUS)
    chat, stage = _objective(p,chat,stage)
    if (stage == 'keep' and mode != 'plan' and chat in ('current','new')
            and _choice(p, recent) and not has('新对话|独立|换个话题|另一个项目')):
        stage = 'plan'
        if overlap or has('各有|组合|折中'):
            chat = 'current'
    if (has(r'另开新对话|换个完全不同的话题|放下.{0,6}讨论.{0,8}独立|独立(?:评委|复核|审查)|先别管.{1,14}[，。].{0,15}项目')
            and not has(r'不要|不用|不必|别开|不想|无需|不需要|不能|不适合|(?:新对话|独立审查).{0,6}怎么')):
        return 'new', stage
    if not has(_NEGATE+r'.{0,5}(?:分叉|分支|另[开做写]|复制|保留)|直接[在改]|原地|只[改调]'):
        keep = has(r'保留|留着|不动|别覆盖|存着|照旧|不改动|照搬|沿用|原来.{0,3}还要|以现在为起点')
        parallel = has(r'并行.{0,6}(?:方案|尝试|分支|试)|同时试.{0,10}(?:另|条|版|对照|路线|替代|沿用)|独立实验|另做|分出去|再[走起].{0,4}[份条个]|另[起建写]|分出一个|再开个思路|另开一|拷一套|单独.{0,6}版')
        if (keep and (parallel or has('同时试') and has('沿用|原来|各自|两条')) or has(r'从.{0,6}分叉.{0,5}(?:试|另|做)|分出去.{0,10}(?:版本|一份)|从现有.{0,8}再分出')):
            return 'fork', stage
    if chat == 'fork':
        if has(r'不改.{0,10}前提下|不改.{0,10}情况下|单独(?:查|排查|看|检查)|原始值|如果.{0,15}(?:就|直接)(?:更新|替换|改回)') and not has(r'保留.{0,8}版|另一|副本|分叉|分支|并行|另做'):
            chat = 'current'
        return chat, stage

    if not side and ask and not has(r'(?:不要|不用|不必|别|不想|无需|不需要).{0,6}(?:开|侧边|分流)|在这里|继续在|怎么开|什么区别.{0,5}模式'):
        if has(r'(?:在|用|开|到|放到)(?:个|一个)?(?:侧边对话|侧聊|/side\b)|在边上讲'):
            return 'side', stage
        # A conversational aside can still be the next step of a diagnosis
        # or lesson. Require both a shared subject and an active goal.
        if (len(overlap) >= 2 or any(w.isascii() for w in overlap)) and not has('题外|不打断|无关|单独讲|再回主线'):
            lesson = re.search(_LEARNING + r'|这堂课|下一节|这节|只讲|这一讲', recent)
            diagnosis = re.search(r'定位到|原因是|确定是|看不到|找不到|无法|故障|失灵|排查|不能用|没有显示', recent)
            if (lesson and (matches[0] or has('怎么|如何|哪里|在哪'))
                    or diagnosis and has('怎么|如何|在哪|哪里|怎样|能不能关')):
                return 'current', stage
        if (has(_ASIDE) and not (focus or has(r'算错|不是也|去年|对照组|不一致|算在|算不算在|哪[个行列]|不对|怎么办|做完|改成|改一下|改为|怎么改|是不是|怎么处理|怎么操作|为什么没|仍然|还没|要不要|到底用|主线.{0,5}问|如何选|应不应该|重跑|再跑'))
                and not re.search(_LEARNING,recent)):
            return 'side', stage

    chat = _detached(p,recent,chat,stage,side,words,overlap)
    if chat=='side' and (has(_ASIDE) or has('举个|补一课|临时(?!目录|文件|缓存)|题外|科普|插一句|顺带|单独讲|基础|打比方|多问|顺便')):
        return chat, stage
    if stage == 'normal' or has(r'我[们的]?.{0,6}(?:重算|复用)|^按这|^所以|那你|怎么还|还是没|也[画加做]'):
        return chat, stage

    # A different tool operation can be a short interruption. An existing
    # setup or troubleshooting thread should keep it on the main track.
    if len(p)<=68 and ask and not focus and stage=='keep' and not has('怎么操作|^.{0,12}意思'):
        if (not any(matches) and not re.search(_LEARNING + r'|命令行|文件夹|文档格式|字体|操作步骤|表格|软件|工具栏|浏览器', recent)
                and has('(?:软件|浏览器|终端|表格|编辑器)[里中内][^，。？！,]{0,10}(?:用什么键|怎么|怎样|如何)')
                and not has('实现|开发|设计|代码|修改|程序|为什么|怎么做|怎么写')):
            return ('current' if side else 'side'), stage
        tool = has(_UI) or has(r'(?:怎么|如何).{0,16}(?:显示|加.{0,3}文字|设置快捷)|(?:在哪|哪里).{0,4}(?:点|设置|打开)')
        if (tool and has('怎么|如何|怎样|在哪|哪里|快捷键|选不中|选不到|点不开')
                and not re.search(_UI+r'|怎么设置|怎么操作|要显示|怎么改|选不了|在调试|设计界面|开发.{0,6}软件|报错|鼠标|失灵', h[-1])):
            if not has(r'怎么写|实现|代码|开发|设计|修复|解决|功能需求|修改|原理|仿真结果|为什么没|能不能|用哪个|这[个里]|如何改|我的.{0,4}程序'):
                return ('current' if side else 'side'), stage

    if not focus and not side and stage=='keep' and not re.search(_LEARNING,recent):
        if (has(r'^一般来说|^通常情况下|^从原理上|^一般而言') and ask
                and not has(r'可以用|要不要|应该|怎么选|用哪|这里|原因是|怎么办|怎么改|怎么处理|如何处理|如何做|为什么这|重跑|报错|出了什么')):
            if not (overlap):
                return 'side', stage
        if (len(p)<26 and has(r'^[a-z][a-z0-9_-]+(?: [a-z][a-z0-9_-]+)?\s*(?:怎么用|如何使用|怎么安装)[？?。]?$')
                and not any(matches) and not re.search('学|教我|教程|怎么用|培训|插件|安装|工具|软件',recent)):
            return 'new', stage
    if has(_CLEAN) and re.search(_CLEAN,recent):
        return 'current', stage
    if (has(r'清理|腾.{0,5}空间|删除.{0,6}缓存') and has(_CLEAN)
            and not focus and not re.search(_CLEAN+r'|删文件|释放空间|清理|整理文件',recent)):
        return 'new', stage
    if has(r'明确要求|写入|主线|旁边|试一下|这[次批张页]|刚才的|上面的|这份数据|这组|按原'):
        return chat, stage

    if chat in ('new','side'):
        # Reusing a named method, a concrete operation, or the same artifact.
        if ((len(overlap)>=2 and has('接错|接反|再仿|改到|你说|换到|拆解|这个|下载|列出来|单独检查'))
                or (any(w.isascii() and len(w)>=5 for w in overlap)
                    and has('方法|里面|中的|该怎么|怎么做|怎么设计|怎么使用|能否|可以吗'))
                or has('^没关系[，,]|^[0-9]+[.][0-9]+.{0,6}(特点|贡献|问题)|^[^，。]{0,12}版本的.{0,9}(组成|部分|功耗)')
                or has('画出来|画上|都画|全画') and re.search('画|示意图|绘制|图表|矢量图',recent)):
            return 'current', stage
    if (chat == 'current' and not focus and stage in ('keep','plan')
            and not has('这个|那个|上面|下方|保留|引用|根据|前面|需要|继续|报告里|术语|参数|我刚|按这|下面|文中|对比一下|你说的')
            and not overlap and len(words)>=4):
        deliver = has(r'写一[封份个套]|起草|设计一[套块个]|编写|开发一个|我要做|我想[做学办]|我计划办|我想看看新|我最近想学|我想申请')
        destination = has(r'邮件|工具|模块|申请书|申请信|演讲稿|合同|网站|程序|数据库|调研报告|简历|公众号|短视频|社团|邀请函|商业计划|活动|海报|脚本|课程|小程序|通知书|投稿信|课程表|介绍信')
        if deliver and destination and not re.search('我在学|从头学|写一|模块|第.{1,2}步|读取|输入|输出|编写|已有功能|开发|接口|软件|代码|编程|编写|写作|撰写|起草|文案|投稿|申请|课程',recent):
            return 'new', stage
    return chat, stage


# Infer the requested output rather than the topic alone. Use positive
# evidence for a second version: a preserved baseline AND another product.
def _objective(p, chat, stage):
    def has(pattern):
        return re.search(pattern,p)

    anchor = has(r'刚才|上次|这一版|那你|^所以|我们|这个|这[组篇张些次里项台图些版批种条]|你的|我刚|之前|现有|实际|按[照这]|原来|同样|接下来|^继续|你说|前面|上述|还是没')
    alternative = has(r'另[做写存跑建辟起开]|单[开做]|再搭一|并行(?:试|验证|走|开)|再(?:做|跑|排|设计|出|试|开|写|画).{0,6}[套版份条]|第二[条套版]|一个.{1,10}另一个|替代方案|分[支叉]|分出去|备选|副本|复制一份|平行版本|fork|another version')
    both = has(r'(?:两[个份张套版条]|各自|两个.{1,6}都).{0,6}(?:都[要能用留]|同时|各自|并列|一起交|都交|分别(?:交|出|做)|并行|都保留)|两路.{0,5}一起')
    baseline = has(r'照旧|照用|留给|留着|保留|当参照|作为?基准|不动|别覆盖|不覆盖|留一份|先存|照搬|沿用同|留作对照|原版.{0,3}不改')
    comparison = has(r'再[用拿按].{0,16}(?:一[份套版]|试|出|跑)|同一.{0,12}(?:再|做成|改成|出来|但)|拉一份|从原.{0,6}再|同时试|另[一外].{0,6}(?:套|版|路线|尝试|方案)|对照版')
    if baseline and (alternative or comparison or both) and not has(
            r'不.{0,3}(?:分支|另|复制)|不需要保留|只[改调看]|直接覆盖|别再|放弃|不用.{0,4}版|保留.{0,8}(?:长宽比|间距|布局|格式)'):
        return 'fork',stage
    if chat=='fork' and not (alternative or both or comparison):
        # Preserving a constraint or examining two existing versions does
        # not create another version. Questions about a circuit copy also
        # differ from instructions to make a copy.
        if has(r'只改|继续|之前|不改|不变|的前提|的情况|保留.{0,12}(?:功能|性能|增益|特性|格式|优势|优点|特点|核心|接口|输入|做|对照组)|保留了|保留.{0,6}[吗吧]|版本[吗吧]|确认一下|复制[支电路]|检查一下|现在这|那你|那就|按.{0,6}(?:方案|思路)|先保留|你把|已经|现在对这|新旧|名称|这次|的规定|更新|优化|复用|帮我确认|[吗吧][？?。]?$'):
            chat='current'
    if (stage=='keep' and chat=='current' and has('选一[个条种套]|挑一[个条种套]')
            and has('风险|成本|预算|时间|期限|约束|取舍|优先级') and has('方案|路线|策略')
            and not has('已经|按原|就选|先不|别|无需|不用|选完|选好')):
        stage='plan'
    if chat=='fork':
        return chat,stage
    if chat=='new' and anchor and has('现在这个|这篇.{0,12}我们|现在总|这些.{0,6}是什么|这个.{0,10}(?:线|值|参数|口)|^按.{0,7}重新|^那你.{0,10}更新|这次.{0,8}复用'):
        chat='current'
    # A short observation usually supplies evidence, not a new assignment.
    if chat=='new' and len(p)<45 and not has(r'先放|换话题|另一个|需要|任务|帮我|开新|新话题|另外|怎么|如何|重新开始|设计|排查|换个|独立|分析|优化|推荐|制作|计划|[?？]|写一|做一|想做|想要|我想|我要'):
        if has(r'好像|似乎|感觉|反而|但是|应该|当然|也没|不会|没变|看起来|变[小大高低]|了吧|不变|减少|怎么还|有限吧|变[成为]|确实|^这|^那|^嗯|^好[，,。]|^对[，,。]'):
            chat='current'
    if chat=='side' and not has(_ASIDE) and has(
            r'已[经有]|路径|差异|这[些一]|哪里错|哪[个一组]|刚才|这会|会造成|对.{1,8}有影响|^v\d+|^[0-9.]+.{0,6}那个|还有什么.{0,4}(?:办法|方法)|做完|文件|原理图|先找|这个数'):
        chat='current'
    return chat,stage


def _detached(p, recent, chat, stage, side, subject, shared):
    """Check independent outputs and brief explanations against recent work."""
    def has(pattern):
        return re.search(pattern,p)
    if has(r'^(?:那|所以|按|继续|还是|再|你把|接下来|为啥会|为什么会|这[样是]|啥意思)|这[次里一组份张套两批个种篇些]|基于|原来|引用|上[次轮面述]|咱们|我们|之前|已有|刚才|现有|不需要|主线回答|别切换|实际|同样|改成|重写|沿用|再跑|保持|现阶段|你说|在此|留在|用上|先不|示例|我刚|补[上齐]|结果里|加到'):
        return chat
    # A product written for another audience, or a new implementation, is
    # distinct from a question. Generic verbs are weak evidence of overlap.
    separate = not shared or (len(shared)==1 and len(subject)>11 and
                                not next(iter(shared)).isascii())
    if separate and len(subject)>=6 and has(
            r'^(?:请|帮我|麻烦|我想|我要|给我|先|给|想|为|打算|用|写|拟|做|设计|开发|编写|实现|起草|制作|安排|能不能帮我)'):
        artifact = has(r'(写|拟|出|做|起草|撰写|制作|编写).{0,9}(一|个|份|段|篇|封|张|套|道)|设计一|开发一|实现一|办一|安排一趟')
        concrete = has(r'短文|讲解词|解说词|小说|文章|海报|演讲稿|课件|试题|选择题|问卷|议程|通知|启事|须知|邀请函|邀请信|合同|清单|日程|简历|策划|宣传|邮件|信件|行程|旅行|旅游|插件|程序|函数|模块|工具|系统|数据库|软件|网站|网页|装置|课程|预算表|计划书|招聘|文案|剧本|报名|培训|小程序|活动|清单|营业|流程图|小工具|编辑器|处理器|纠错器|日历|路线图|操作手册|指南')
        if artifact and concrete and not has(r'怎么|怎么做|是什么|有什么|理论|能不能用|对照|解释一下|优化|附上|最后|加上|之间|有误|参数|为什么|接入|补充|同一|原文|改写|插入|结尾|开头|结束语|标题|放到|追加|图中|发给|写进|问题在哪'):
            making = re.search('第.{1,2}步|读取|已有功能|起草|写稿|写作|改稿|编写|文案|讲解|讨论|设计|开发|函数|输入|输出|调试|做一|实现|接口|编程|代码|课程|整理成|搭建|列出|发布',recent)
            if (not making or not shared and has('^(给|为).{1,14}(?:写|拟|编写|起草|设计|制定)')):
                return 'new'
    if stage!='keep' or side or not has(_ASK+r'|哪|吗|怎么回事') or re.search(_LEARNING,recent):
        return chat
    if (len(p)<=75 and not shared and not re.search('路径|菜单|怎么找|导出|怎么看|选中|显示设置|查看结果|安装|文件位置|打开|配置',recent)
            and not has('直接|帮我|请你|在哪个文件|算出来|哪个值|原因|为什么|怎么改|不能|不对|项目|我的|刚刚|当前')):
        # Navigation is a brief aside if the ongoing task is not navigation.
        locate = has(r'(?:怎么找|在哪找|哪里找|怎么查|如何找|在哪打开|哪里打开|在哪设置|哪里设置|哪里可以).{0,30}(?:\bpath\b|路径|按钮|配置项|面板|菜单|开关|选项|入口|工具栏|窗口|快捷键|日志文件|设置)')
        browse = has(r'(?:怎么|哪里|在哪|如何)(?:才能|能|可以)?(?:看|显示|查看|选中|导出|找到).{0,8}(?:所有|全部|隐藏|剩余|完整|全部的)') and has('只有|只能|看不到|只显示|只能看到|看不全|面板|列表|界面|窗口|选项卡')
        if locate or browse:
            return 'side'
    background = has(r'打个?比方|用.{0,8}白话|举.{0,8}例子|通俗|用.{0,8}演示|说.{0,8}例子|生活.{0,5}例子|用.{0,8}说明白|解释一下|直觉|想弄明白|临时|突然想到|科普一下|最简单的例子|不太懂')
    if separate and background and not has(r'修改|为什么没|怎么做|解决|排查|报错|为什么要|哪个|该不该|试试|再算|有没有|会不会|对吗|这个|当前|步骤|操作|哪里出|怎么用|误差|结果|对比|影响吗'):
        if has('区别|原理|意思|概念|为什么|是怎么|是什么|解释|怎么就|一回事|什么叫|什么是|怎么理解|怎么来的|举.{0,8}例子|讲清楚|到底|什么含义'):
            return 'side'
    if (len(p)<=60 and separate and not has('怎么操作|^.{0,20}意思|[a-z0-9_-]怎么设置[?？。]?$') and has(r'(?:在|^)[a-z][a-z0-9 +.-]{1,22}(?:的|里|上|中|内|下|怎么|如何)|哪里设置|在哪设置|怎么在|怎么设置') and has('怎么|如何|哪里|在哪')):
        if has(r'在哪.{0,4}设置|哪里设置|怎么设置|怎么.{0,14}(显示|生成|标注|保留|选中|打开|导出|添加|保存|隐藏|选取)|保留.{0,8}(选择|选中)|如何设置|怎么操作') and not re.search(r'怎么.{0,4}(?:设置|导出|保留)|在哪里|快捷键|菜单|显示.{0,4}(?:名称|标签)|要怎么做|设置.{0,8}(?:选项|位置)',recent):
            return 'side'
    return chat


# Replay the visible window in order. Nothing about a proposed branch survives
# the request, even when the worker serves several panels in succession.
_BASE = re.compile(
    r'(?:原[来先有]?的?|旧|当[前下]|现[有在]|这|第一个?|主|基[线准]|初|上[一个次])[一套份个张条]*'
    r'(?:[版稿图样]|方案|设计|路线|流程|模型|方法|结果|实现|结构|文件|代码|主线|基线|参数组|实验组|数据集|课件|文档|[a-z][\w.-]{0,9})'
    r'[^，。！？]{0,12}(?:留|保|不动|别[改动]|不要[改动]|不[改变碰]|不覆盖|冻结|照[常旧用]|继续|照用|不删|照发|不替换|还[得要用]|仍然|先存|不受影响|锁定|定稿|作[为对]|封存)'
    r'|(?:保留|留[好着下]|冻结|保住|别[动改]|别覆盖|不要[改动]|不覆盖|不改动|先存|不影响|锁定|封存|照用|沿用)[好住下]?'
    r'(?:这|上一?|当[前下]|现[有在]|原[来先有]?的?|旧|最初|第[一1]|已有|基[线准])(?:一?[个份套条张]?)(?:[版稿图样]|方案|路线|模型|流程|设计|结果|实现|结构|代码|文件|基线|主线|实验组|做法)'
    r'|(?:保留|留着|冻结|不碰|不动|照旧|别动|别覆盖)(?:原件|底稿|基线|主线|基准|母版)|留作(?:对照|基准|基线)|作为(?:对照组?|基线|基准)'
    r'|照常(?:用|上|发|运行|交付)[^，。]{0,6}(?:[，。！]|$)|照常[，。！]?$|定稿|继续把.{1,14}版.{0,5}(?:送|交|发)|keep (?:the )?(?:original|baseline|current version)')
_VARIANT = re.compile(
    r'另(?:外)?(?:再)?[做试写建画起搞跑搭出走拟开发弄存]|另[一个条种套份版]{1,3}(?:路线|方案|设计|方法|方向|思路|分支|版本|做法|实现|模型|结构|架构|路径|实验|稿子|文案)|另一版|备选[稿版]|对照版|平行版'
    r'|(?:新|第[二2]|再[做试跑出写搭搞画排弄建来]一|单独[做写跑]一)[版套稿]|分[叉支]|副本|另存为|变体|分头试|并行.{0,8}(?:试|做|两|另|方案|路线)'
    r'|(?:换|试)(?:一[个条种]|个|条|种)(?:新|不同|别的)?(?:路线|思路|架构|方法|方向|做法|方案|结构)|(?:另一|第二|备选|新)[条个]?(?:路线|方案|思路|版本)|alternative version|another (?:version|approach)')
_DUAL = re.compile(
    r'(?:两[个份套张条种]?|二[个份套])(?:版|稿|成品|版本|方案|路线|思路|实现|设计|文件|模型|图|样稿|套|份).{0,14}(?:都[要保留用得交]|一起[看交]|并[行排]|分别[交出]|同时|各自|投票|再选|放在一起|做对照)'
    r'|(?:并行|同时|分别|各自|保留|都要|留着|想看|要看|需要|想要|做出|给我|交付).{0,6}两[个份条套张种]?(?:版|稿|成品|路线|方案|版本|实现|样稿)|一[份版条套].{1,18}另一[份版条套]')
_RESET = re.compile(
    r'仅供存档|存档用|存作备份|用于备份|仅作备份|只(?:是|为)?存.{0,6}副本|只对比|只比较|对比已有|现有两版|已经有了|不用另做|只保留一|只是备份|只[是为做存留]*备份|只[是为做存留]*归档|备份用|只读副本|作为备份|只是副本|放弃|作废|取消|算了|不用[了啦]|先搁|先放[下着一]|不考虑|不再需要|(?<!先)别[再做弄]|退回|换个话题|另[一外]个项目|回到(?:主线|原|上)|先不管|重新开始|原地|直接(?:在|覆盖|改|替换)|合并回|(?:只|仅)[做改](?:原|一[份版]|当前|这版)|就改原|只留一|留在[这当]|就地'
    r'|(?:不[要用必做留想再]|不需要|无需|别|不)(?:再|另|开|保留|做|创建|切换|留)?(?:开分支|分[叉支]|另|副本|备选|新[版稿]|第二|两[套份版]|保留|留着|并行|原[稿版])'
    r'|(?:已[经在]?|正在|刚刚?|现在在|进入|切[到入]|目前在).{0,10}(?:分支|副本|另存|开好|开始|改好|搞定|做[好完了]|完[成工]|跑[完上]|在跑|都[有齐]|提交|交付|生成|创建|建好|写好)'
    r'|(?:分支|副本|两版|第二版|新[稿版]).{0,8}(?:已|都有|做好|建好|开好|完成|跑完|出来了|在做|在跑)|在(?:这[个条]|当前|新开[的]?|新)[^，。]{0,3}分支|已[经有].{0,5}两[版套份]|都(?:有了|完成了|做好了)|进度如何|到哪一步|跑完了吗'
    r'|提示词|例句|举例说明|示例|翻译|测试插件|怎么[开用]分支|git\b|worktree\b|/fork\b|【继续】')
_START = re.compile(
    r'^(?:好的?|行|嗯|可以|确认|对|ok|没问题|同意|收到)?[，,。 ]*(?:那|就|现在|请|你|先|接下来|直接|帮我)*'
    r'(?:(?:照着?|按|用|采纳|采用|选|走|从|做|试|跑|上|执行|落地|落实)(?:你|刚|所|上|前|这个|这[种条套份版个一两]|那个|那[个套条种份]|新|另|后|第|方案|备选|替代|最后|[a-z0-9])'
    r'|这么[做改跑办]|这样[做改跑办]|开始|动手|开[始工干跑搞]|执行|实施|动工|做起来|做吧|试试|去做|搞起来|照办|可以[做跑开]|go ahead|do it)')
_BLOCK = re.compile(
    r'[?？]|怎么回事|怎么办|为什么|是否|能不能|值不值|想问|要不要|行不行|如何|什么意思|有没有|了吗|[吗呢][。！]?$|进度|结果呢|区别|总结|回顾|示例|引用|翻译|解释|举例|演示|备份|恢复|归档|导出|只读|核对|评价|汇报|只[看问分析]|检查一下|先[别不]|暂不|不动手|不要执行|不执行|不[想用要]做|先等|等一等|继续优化|继续修改|还是按原|照旧|按原[版稿]|更新原|主线|在这里|题外|顺便|新对话|侧边|另一个项目|换个话题|不提醒|别换对话|不换对话|当前对话|就在这|原对话|不另开|不分支|接着完善|改回|撤销|把原|只用原|按原来|不要动手')
_PLAN_OPEN = re.compile(r'未定|待定|还没[定选]|尚未[决确选]|拿不准|没想好|还要选|先比较|都值得评估|再决定|得推敲|需要权衡|还想评估|几[个种条套].{0,5}(?:选项|路线|方案|思路)')
_QUOTED = re.compile(r'“[^”]*”|‘[^’]*’|「[^」]*」|『[^』]*』|"[^"]*"|\x60[^\x60]*\x60')


# Distinguish keeping a deliverable alive from preserving a single setting.
_ONGOING = re.compile(
    r'仍[会在要].{0,8}(?:用|写|维护|改|继续|交付)|还[要会得在能].{0,8}(?:用|投|谈|改|写|继续|细化|推进|维护|跟进|保留|开发)|接着[改做跑]|继续[改写做讲修排用走发练维护开布跑推跟细适收训]|照[常旧跑用样]|还[有需]继续'
    r'|保留.{0,14}(?:稿|底|原|继续|以后|用)|留着.{0,14}(?:用|做|结果|改|继续)|(?:[别不]动|不要动).{0,14}[稿版]|(?:原|旧|现有|这|主线).{0,12}(?:不能停|继续|别动|还得|不影响|不变)')
_LINEAGE = re.compile(r'沿用|复用|照着|同[个一]|以.{1,12}为|基于|在.{1,12}基础|[从拿用借取].{0,8}(?:它|[这那原旧现老上同]|已有)|起点|派生|底[稿子]|从.{1,12}(?:出发|拉|分|改|再|另|单独|岔|试)|复制|主线|照搬')
_MAKE_ALT = re.compile(
    r'(?:另[外一]?|独立|单独|同时|再|并[行排]|平行)(?:.{0,8})(?:[做试写画建跑走搞推发出排拟搭开改养录]|探索|发展|实现|维护|迭代|版本|一[版套份条张])'
    r'|(?:分|岔|拆|拉)[出开]|派生|分出来|衍生|替代|试另|换一[种条]|独立的|单独[做写试改]|新.{0,4}(?:版本|路线|分支|训练线)')
_PARALLEL = re.compile(
    r'(?:两[个套条版份边本场路种张方]|双方|二者|两个方向|彼此).{0,12}(?:都[要得留继维用保更]|分开|同步|各[自走]|同时|并行|分别|独立|往下)'
    r'|(?:后续|后面|以后|往后|将来|以后要|两边).{0,6}(?:各自|分开|分别|单独|同步)'
    r'|(?:同步|并行|独立|各自|同时|分开|单独|长期)(?:维护|开发|演进|推进|迭代|更新|跟踪|对照|准备|保留|发版|交付|进行|探索|优化|验证|分开|并行)')
_SETTLED = re.compile(
    r'分过来了|已经.{0,15}分过来|这[个里](?:窗口|对话|里)?就是|已开好|[两都].{0,12}(?:贴过了|都[算写做发跑]过|比过了)|结果.{0,8}(?:都贴|已有)|[只仅].{0,6}对比表|汇总现有|回到原来的'
    r'|[分各]开(?:[导输存打放排寄发]|交付文件)|分别(?:导出|保存|打印|交付文件)|格式不同|内容.{0,6}一致|同一(?:张|幅|份).{0,18}(?:两份|两[种个]格式)|不同格式'
    r'|(?:已经|已|早就|昨天|上周|之前).{0,12}(?:拆[开成分]|分[开出成]|分叉|合回|在.{0,4}改|开[了好]|完成|改完|做好|跑完|写完|做出来|选定|在用|都有)'
    r'|现在就在|一直在[做改调写]|这里就是|当前就在|已在|[这该]个(?:聊天|对话)里|当[前下]分支|现成[的稿图]|备份.{0,10}(?:回滚|还原)|防止改错|只是恢复|不再分|不[再用]留|只[在用改]原|改主意.{0,7}不|不写两|只[有留做]一[版份套个]|不再看|不用再分|淘汰掉|就改原|[只就]在原|直接把.{1,12}改成')
_PART = re.compile(
    r'^(?:好[的了]?|可以了?|行|确认|就这么定|[那就请你先]|现在|直接|接下来|麻烦|帮我|给我|[，, ]){0,9}'
    r'(?:[把从拿用按照给写排画搭做改跑试列算加弄]|处理|开始|动手|生成|实现|这[件一]步|落实|执行|操作|实施|准备|整理|安排|测试|验证|提交|[上下]一[项步])')
_ACT = re.compile(r'改|做|试|写|跑|画|调|算|换|排|列|搭|弄|接[入上]|加[到上]|接着|落到|开始|动手|执行|处理|实现|生成|验证|测试|比较|评估|规划|交给你|理清|压到|落实|用第|准备|整理|安排')
_OPEN_THREAD = re.compile(r'(?:单[独另]?|另[外起]?|分[出开]|新)(?:开|起|建|拉|放到|放在|到)?(?:一?[个条份])?(?:新)?(?:对话|会话|聊天|线程)|开(?:个|一个)?新对话')
_DEPENDENT = re.compile(r'这个|刚[刚才]|沿用|接着|继续|把这|用这|从这|上面|基于|现有|之前的|这[个条套份项张批篇段版轮]|前面|同[一样]|你[说提]的|带[着上].{0,8}(?:上下文|历史|背景)|前面说的')


# A branch can be a separate discussion that still depends on earlier work.
# Keep the original goal distinct from a new topic with no shared starting point.
_SPLIT_OFF = re.compile(
    r'分出去|分出来|岔出去|接出去|从.{1,18}(?:分[出岔叉]|另[开起]|单[独另]?[开拉]|再[开走]|开[一另]条|派生)|另[外]?(?:接|走)一条'
    r'|(?:另[外]?开|另起|单开|新开|再开|重开|单独[开拉]|分成).{0,13}(?:讨论|话题|地方|对话|聊天|一路|一条|路线|思路|研究|项目|一场)'
    r'|(?:单独|分开|另行|独立|分头)(?:聊|谈|讨论|展开|推进|往下|维护|发展|深挖|研究)|并行发展|分两处|单聊|分头推进|分别续写|各有自己|单独拉|专门开')
_RETURN_LATER = re.compile(r'之后|回头|等[会下]|回来|待会|留个断点|还[得要会].{0,6}(?:回来|继续|接着)|[两各].{0,8}(?:都|分别|分开|继续)|后面.{0,10}(?:接着|继续)|先停在')
_CANCEL_SPLIT = re.compile(r'别[再开分]|不要|不[想需要用必再]|取消|不另|还在这个|不分|先搁|已经(?:在|分|另|开)|上次[就已]|已经.{0,8}分[开出]|这里就是|只在|只要|不切|不建议|只[为是].{0,8}备份|暂缓|回滚|原地|放弃|如何|怎么|意思|示例|提示词|翻译|用法|测试插件|新话题|无关|已经[切换]')
_FIRST_STEP = re.compile(r'^(?:好的?|可以|行|那[就你]?|请|先|你|给我|从|把|我们|咱们|就|帮我|按|来|开始|麻烦|直接|用|这[一步个])|你先|你来|先[做试写跑画看算拿定给列出排改取选把]|第[一二三123]个[。！]?$')


def _carry_to_thread(p, history):
    if not (_OPEN_THREAD.search(p) or _SPLIT_OFF.search(p) and not _CANCEL_SPLIT.search(p)) or not _DEPENDENT.search(p):
        return False
    if re.search(r'无关|全新|新话题|新项目|另外一件|不[要用带需]|无需|不继承|从零|不相关|清空|忘掉|不参考|另一个项目|不同话题|独立审|侧边|怎么|能不能|可以吗|[?？]|示例|提示词|别[开换]|不切|命令', p):
        return False
    # Moving a named piece of existing work to its own thread preserves context.
    return bool(re.search(r'思路|方案|方向|路线|分支|基础|项目|写作|稿|报告|进展|工作|论文|结果|数据|设计|继续|接着|沿用|基于|上下文|深入|展开|单独[做写聊]|讨论|分析|研究|实现|开发',p)
                or _subjects(p) & _subjects(' '.join(history[-2:]).lower()))


def _pending_variant(p, history, stage):
    """Look for a still-pending split followed by approval or its first step."""
    if len(p)>110 or _BLOCK.search(p) or _RESET.search(p):
        return None
    approve = _START.search(p)
    other = _VARIANT.search(p)
    step = len(p)<=40 and _FIRST_STEP.search(p)
    if not (approve or step or _ACT.search(p) and (other or _PART.search(p))):
        return None
    # Don't let an unrelated new project or a routine review consume a split.
    if re.search('怎么|为什么|先看看|给我看一下现在|检查当前|看看现在|看一下当前|看看.{0,4}结果|反馈|发给我看看|对比已有|对比现有|都做完|新的项目|帮我查|给我找|需要多久|多久|现在到|重跑原|只做原', p):
        return None
    base = variant = parallel = related = active = False
    phase = 'keep'
    for raw in history[-4:]:
        t = _QUOTED.sub(' ',raw.lower().strip())
        # Some requests explicitly leave the original discussion for later.
        separate = bool(_SPLIT_OFF.search(t) and not _CANCEL_SPLIT.search(t)
                        and (_LINEAGE.search(t) or _DEPENDENT.search(t) or _RETURN_LATER.search(t)
                             or base or related or active or _VARIANT.search(t)))
        if not t or (not separate and _RESET.search(t)) or _SETTLED.search(t):
            base = variant = parallel = related = active = False
            phase = 'keep'
            continue
        direct = _VARIANT.search(t)
        create = _MAKE_ALT.search(t)
        together = _PARALLEL.search(t)
        source = _LINEAGE.search(t)
        if not (create or direct or together or separate) and (
                re.search(r'^(?:请|现在|另外|顺便|你先|先|给我|帮我|我要|我想){1,3}(?:起草|写一|做一|查一下|解释|搜索|整理一|看一下|清理|设计一|解决)',t)
                or (variant or parallel) and _START.search(t) and not re.search('先别|暂时|尚未|等我|如果|假如|[?？]|还没|先不|选项|顺序来选',t)):
            base = variant = parallel = related = active = False
            phase = 'keep'
            continue
        parallel |= separate
        base |= bool(_BASE.search(t))
        related |= bool(source)
        ongoing = _ONGOING.search(t)
        parallel |= bool(_DUAL.search(t) or re.search('(?:另开|新开|想开|另起|打算开|分出|准备开)(?:一?[个条])?分支|从.{1,12}分叉',t))
        # Ongoing work alone is not sufficient. Require lineage or a second
        # future deliverable in addition to an action on a distinct target.
        if ongoing and not re.search('只是|只想|备份|存档|不再|先别|还要不要',t):
            active = True
        if (active and create and (source or related) and re.search('另|独立|单独|同时|派生|再.{0,6}一[份条套版]|不同的', t)):
            parallel = True
        if together and (source or create or direct or variant or base or related):
            parallel = True
        if create and (related or base) and (source or ongoing or together or re.search('另|再.{0,4}一[份条套版]|单独|同时',t)):
            variant = True
            if source and (together or re.search('独立|派生|岔出|分出|拉出',t)):
                parallel = True
        if direct:
            variant = True
        if base and re.search('(?:还想|还要|再想|我想|考虑).{0,18}(?:试|不同|完全|评估|探索|换成|替代)',t):
            variant = True
        if variant or parallel:
            if _PLAN_OPEN.search(t) or re.search('未选|没定|方案拆解|先梳理.{0,8}(?:方案|候选|取舍)|重审.{0,12}路线',t):
                phase = 'plan'
            if re.search('已经选|选定|确定用|就选|已经定|已经确认|按定好的|不再讨论|定好了|都定了',t):
                phase = 'keep'
            if (re.search('每轮|重跑|反复|重复|循环|每隔|重排|迭代|重测|自动',t) and
                    re.search('直到|最多.{0,4}[轮次]|达标|就停|为止|全部通过|不用等我',t)
                    and not re.search('每轮等我确认|先问我|只跑一次|不用再|不用自动',t)):
                phase = 'persistent'
    if not (approve or _ACT.search(p) and (other or _PART.search(p)) or step and parallel):
        return None
    if not (parallel or base and (variant or other) or variant and _BASE.search(p)):
        return None
    if stage!='keep' or re.search('选定|定了|确定了|方案[一二三a-z]|直接实现|按定好的|不用[比选]|不[用要]规划|只做一次|只跑一[次轮]', p):
        return stage
    return phase


def refine(p, history, chat, stage, mode, side, allowed):
    """Explicit restrictions have final say, independently for chat and mode."""
    if re.search(r'(?:(?:要不要|该不该|是否应该|有没有必要|应该|适合|建议我|如果).{0,16}(?:开分支|新对话|分支对话|侧边对话|持续模式|计划模式).{0,10}(?:好处|区别|吗|[?？])|(?:开分支|新对话|侧边对话|持续模式|计划模式).{0,5}(?:好处|坏处|作用|什么意思|怎么用))',p):
        return 'current', 'keep'
    if re.search(r'(?:别|不[要用必]|不需要|无需)(?:再|给我|向我|再给我)?(?:弹窗|提醒)|(?:关掉|关闭|暂停)(?:提示|提醒)',p):
        return 'current', 'keep'
    chat, stage = _route(p, history, chat, stage, mode, side, allowed)
    if allowed and history and not side and chat in ('current','new') and _carry_to_thread(p, history):
        chat = 'fork'
    if (history and not side and (chat == 'current' or chat == 'new' and re.search('这[个份套批]改动|刚才|照这|按这',p))
            and (allowed or re.search(_NEGATE + '切换(?:执行)?模式', p))):
        choice = _pending_variant(p, history, stage)
        if choice is not None:
            chat, stage = 'fork', choice
    if re.search(r'(?:不|别|不必|不要|不用|不需要|无需|不想)(?:再|建议我|帮我|给我)?(?:开|开新|另开|创建|建|切换|切换到|换|换个)?(?:新对话|对话|分支|分叉|侧边对话)|保持当前对话',p):
        chat = 'current'
    elif chat == 'fork' and re.search(_NEGATE+r'(?:再)?(?:另[做开写]|复制|建副本|留副本|出第二版)',p):
        chat = 'current'
    elif (history and not side and not re.search(_NEGATE+r'.{0,6}(?:聊|侧边|换对话|开新|分支)|示例|怎么用|如何使用|提示词|在这里|当前对话',p)):
        if re.search(r'^(?:请|帮我|请帮我)?(?:在|用|开|到|打开)(?:个|一个)?侧边对话(?:里|中)?(?:解释|讲|说|帮我|聊|回答)',p):
            chat = 'side'
        elif re.search(r'^(?:请|帮我|请帮我)?(?:在|用|开|打开)(?:个|一个)?新对话(?:里|中)?(?:给我|解释|讲|帮我|聊|分析|讨论)',p):
            chat = 'new'
    if (chat == 'fork' and re.search('对比|比较|核对|分析',p)
            and re.search('先别改|先不改|不要动|先别动|先不动|只看|不修改',p)
            and not re.search('另|再做|副本|复制|保留.{0,8}版|试一版|分支|分叉',p)):
        chat = 'current'
    if (chat == 'new' and stage == 'plan' and re.search('重新规划|重审|退一步|退回来',p)
            and re.search('不行|卡住|失败|没.{0,4}(?:进展|改善|用|效果)|走不通|来不及',p)
            and not re.search('另一个|独立|新项目|新对话|先放|换个话题',p)):
        chat = 'current'
    if stage=='persistent' and re.search('每天.{0,6}(?:不超|别超|最多|不低于|不高于|不超过|限制在)',p) and not re.search('每天.{0,8}(检查|监测|提醒|更新|报告)',p):
        stage='keep'
    if stage == 'normal' and re.search(_NEGATE+r'(?:再|切到|切回|用|转回|改成)?普通模式',p):
        stage = 'keep'
    if stage == 'plan' and re.search('换[一个]个?.{0,4}方向再[量测]|垂直方向|水平方向|相反方向',p) and not re.search('路线|备选|重新规划',p):
        stage='keep'
    if (stage == mode or re.search(r'(?:不|别|不要|不必|不用|不需要|无需)(?:再)?(?:换|切换|改变|切换到)(?:执行)?模式|保持当前模式|要不要改成|是不是应该改成',p)):
        stage = 'keep'
    return chat, stage
