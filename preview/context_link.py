"""Resolve task references in the most recent panel turns. No stored input."""
import re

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


def refine(p, history, chat, stage, mode, side, allowed):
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
    if not history or not allowed or not p.strip():
        return chat, stage

    pivot = has(r'换[个一件]{0,2}(话题|主题|事)|另[一外].{0,3}(项目|件事)|无关的|不相关|先[放搁]|放下之前|先别管|不参考|独立[审评]|新对话|从零开始')
    aside = has(r'顺便|插一?[句嘴]|顺带|题外|临时|好奇|岔开|补.{0,5}(基础|课|背景|知识|概念)|只讲|单独讲|不打断|不影响|单纯想|科普|侧边|旁边|小白|问[个一]|趁|空[隙档]|抽空|额外|扫[个一]?盲|跑题|随便讲|btw\b|/side\b|side chat')
    if pivot or has(r'侧边|/side\b|side chat|不打断主线|单独讲|再回主线'):
        return chat, stage
    recent = [s.lower() for s in history[-4:]]
    # Distinguish learning the subject from processing a document that just
    # mentions it. Two consecutive teaching turns can imply a lesson even
    # when a newly introduced term has no lexical overlap with the history.
    if chat in ('current', 'side') and not side and has(
            r'原理(?!图)|什么|怎么理解|解释|举例|例子|演示|讲讲|直觉|补个概念'):
        studying = [bool(re.search(
            r'教我|我.{0,6}(?:自学|练习|想学|学一下)|从零学|先学|只学|还没学|想弄懂|重点弄懂|从头讲|复习|入门|专门学|讲得.{0,4}懂|我.{0,4}弄清楚|先不要讲', s))
            for s in recent[-2:]]
        if all(studying) and (len(studying)>1 or _subjects(p) & _subjects(recent[-1])):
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
            and has('不要改|不改动|保留原|别动原')
            and not has(r'(别|不[想必用要]?|无需|不要再|不需要).{0,6}(副本|复制|拷贝|分支)')):
        return 'fork', stage

    work = has(r'设计|制作|起草|帮我写|写一|整理一|搭建|推荐|开发|生成|做[一套个]|寻找|规划|创新|独立|排查|调研|优化|检查一下|评估一下')
    concept = has(r'定义|是什么|什么意思|什么是|什么叫|啥意思|含义|原理(?!图)|怎么理解|全称|区别|解释一下')
    if chat == 'current' and not work and not concept:
        return chat, stage

    terms = _subjects(p)
    matches = [terms & _subjects(s) for s in reversed(recent)]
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
