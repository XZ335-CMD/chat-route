"""Routing policy template. Use build_mini.py for fitted coefficients."""
import re,hashlib
from base64 import b85decode
C=('current','side','fork','new')
W=b85decode(b'')
T=0
# Last entries are cross-domain topics. The first ones are distinct
# components that can legitimately be combined in the same design.
domains="""lna|低噪放|lnta
混频|驱动|mixer|本振|电桥|qhc|lo\\b|buffer|class.f
基带|放大器|bb.?amp|tia|pga
adc|模数|采样
锁相|pll|fll|vco|时钟|振荡|频率
供电|电源|压降|接地|地网|地线
信号|天线|通信|射频|接收机|电路|电容|电感|增益|滤波|阻抗|仿真|噪声|功耗|芯片|版图
脚本|代码|编译|插件|程序|仓库|部署|前端|后端|网站|页面|工具|框架|插件|接口|服务|登录|数据库|功能|软件|api|python|git|sql|app
论文|投稿|期刊|文章|研究|文献|样本|实验|统计|摘要|报告|学术|排版|稿件|组会|参考|图表|测量|综述|材料学|能源
数据集|模型|机器学习|算法|训练|神经网络|分类器
小红书|运营|视频|公众号|文案|播客|推文|账号|自媒体
简历|面试|求职|招聘|实习|薪资
旅行|攻略|行程|景点|酒店|旅游|自驾|机票|天游|比赛|美食|出游|租车
烤箱|做饭|食谱|菜单|菜谱|晚餐|减脂|健身|训练计划|跑步|饮食
租房|房东|物业|家里|续租|装修|花园|阳台|家具|水管|厨房|搬家|婚礼|生日|聚餐|贺卡|我家
硬盘|电脑|摄像|路由器|蓝牙|手机|键盘|鼠标|平板|耳机|打印机|电动车|自行车|刹车|电器|冰箱|洗衣机|机器人|显示器
数学|物理|化学|生物|生态|天文|心理|气候|细胞|基因|光谱
音乐|哲学|历史|小说|短篇|诗词|文学|钢琴|吉他|摄影|相机|画展|艺术|诗歌|散文|读书|电影|展览|演出
课件|教育|考试|课程|教学|申请|奖学金|考研|留学|毕业|大学|备考|语言
股票|理财|贷款|基金|保险|投资|财务|报销|账单|创业|预算|商业|商店|书店|社区|二手|调查|食堂|餐厅|采购|订单|支付|开店""".splitlines()
def tags(text):
    return {i for i,k in enumerate(domains) if re.search(k,text)}
def terms(p):
    return {w for t in re.findall('[a-z][a-z0-9_-]+|[一-鿿]+',p)
            for w in ([t] if t.isascii() else [t[i:i+2] for i in range(len(t)-1)])}

# Retain derived features for just the most recent panel, never its text.
_last=None
def features(p,h):
    global _last
    def q(k):return bool(re.search(k,p))
    key=hashlib.blake2b(h.encode('utf8','surrogatepass'),digest_size=16).digest()
    snap=_last
    if not snap or snap[0]!=key:
        snap=_last=key,tags(h),set(map(hash,terms(h)))
    a,b=tags(p),snap[1]
    s=terms(p)
    n=sum(hash(w) in snap[2] for w in s)
    link=q('接上|耦合|接口|影响|受限|联合|一起|造成|算上|导致|会不会|系统|整机|负载|前后级')
    new=q('换个?话题|新对话|聊点别的|换个主题|另起.{0,4}(?:项目|话题|对话)|不相关|先放一放|先放下|不谈|先搁|无关(?!紧要)|不聊|另一个项目|另外一件|全新|重新开始|独立.{0,3}(?:审|评|判断|复核)|不参考|抛开|从零|第二意见|new chat|unrelated')
    aside=q('顺便|顺带|顺口|插一?句|插个|顺道|插一嘴|空[档隙当]|抽空|小白问题|小知识|单纯想|无关紧要|随便讲|不影响主|你忙|quick aside|问个|提个|补.{0,4}(?:基础|背景|课)|临时|好奇|题外|岔|跑题|扯远|小插曲|小问题|趁|btw|by the way')
    teach=q('科普|基础|讲讲|解释|讲一|通俗|简单例|举个|直觉|白话|入门|扫盲|只讲|外行|补课|比喻|想弄懂|单独听|单独问|记混|扫个盲|新手|explain')
    term=q('原理(?!图)|定义|区别|有何不同|什么意思|什么叫|什么是|是什么|是啥|含义|概念|全称|缩写|怎么理解|叫做|为啥叫|怎么来|啥意思|what is')
    off=q('侧边|在边上|旁边单独|私下讲|单独.{0,5}(?:讲|问|聊|解释)|别打断|不打断|不占|再回主线|在旁边|主线照|side chat')
    ref=q('我们|这[个组次条张里批版份几步项套台段幅轮颗]|那个|上[次面轮]|刚才|刚刚|之前|当前|本次|原来|你[说刚前]|咱|现在的|这一步|前面|实际|这轮|这次|这[一两]|对应|本方案|这件|当前')
    check=q('算进|算上|计入|有几个|用的是|口径|哪[个组一列步张里次]|包含|扣掉|计不计|漏|算在|包括|是否满足|核实|错了|报错|反而|不符|怎么改|超标|失败|错误码|怎么又|为何没|为什么没|怎么调|是不是|为什么要|怎么选|还差|对不对|没算')
    act=q('继续|改成|改为|继续|修复|调整|跑一|重跑|重算|再跑|重新跑|修好|改一下|核对|替换|更新|修正|再测|解决|重画|换掉')
    ask=q('怎么|什么|吗|呢|啥|为啥|为什么|如何|多少|能否|[?？]')
    request=q('帮我|给我|我想|请|我要|做[个一]|写[个一]|设计|生成|规划|推荐|起草|整理|搭[一建]|能不能|找几|想做|准备|一份|打算')
    start=q('^(那|接着|还是|继续|为什么你|用上|先把|按|好|接下来|可以|这个|你|嗯|刚|再|这|对|不对|先看|回到|照)')
    keep=q('保留|留着|留好|另存|拷|不动|别动|别改|不改|别碰|不碰|别覆盖|不覆盖|副本|冻|留作|原件|底稿|存档|留一|不推翻|不影响原|别删|别丢|照旧|原.{0,4}继续|先存|为底|复制|分出去|分叉|preserve|keep (?:this|the)')
    alt=q('另[一外做开写跑试搭建拟画走起选存想弄搞训辟出]|单[做开]|分出|同时试|再[开起]|分两路|分出去|parallel version|再.{0,3}[做出写画搞建搭弄试来开].{0,5}[套个版条种份]|第二[版种套个条]|不同版本|并行|平行|备选|替代|单独.{0,3}[做开写搭建弄试]|新版|新架构|新方案|新路线|开.{0,3}分支|分叉|分个支|换[个一]|副本|fork|alternative')
    same=q('相同|沿用|照着|照搬|继承|同[样一]|基于|共用|现有|复用|不变|基线|原[有版方]|对照|原来|比较|对比|两[版份套]|并排|同一|各自')
    pair=q('两(?:个)?(?:版本|方案|思路|稿|路线).{0,8}(?:都|一起|各|留|并)|分别.{0,5}[写做出]|一边.{0,8}一边')
    deny=q('不[必要用想].{0,5}(?:分支|另|新版本|保留|备选|副本)|直接[在改替]|原地|只[改看调]|覆盖原|放弃|取消|改回|算了')
    lesson=bool(re.search('学[一下习点]|专门|教我|从头讲|复习|基础知识|自学|学习|课[堂程]|定义|教材|科普|讲解|没听懂|讲明白|入门',h))
    shared=bool(a&b)
    change=bool(a and b and not shared)
    block=bool(a&set(range(6)) and b&set(range(6)) and not a&b&set(range(6)))
    fresh=bool(a-b and n<2)
    explore=q('创新|新意|新方向|方向|思路|选型|没定|未定|没想|没决定|没确定|先比较|路线|可行|有啥办法')
    transform=q('汇总|排成|表格|总结|改写|做成|画成|导出|上面|把.{0,7}结果|改成|整理成|按.{0,5}格式')
    return [1,new,off,aside,term,teach,ask,act,request,start,link,ref,check,keep,alt,same,pair,deny,lesson,
            n>0,n>1,n>=2 and n*4>=len(s),shared,change,block,fresh,explore,transform,
            aside and ask,aside and check,aside and ref,aside and teach,aside and term,
            (term or teach) and lesson,(term or teach) and not (ref or check or act),
            act and ref,keep and alt,alt and same,keep and same,alt and explore,
            block and link,change and ref,fresh and request,fresh and check,change and (term or teach),
            not n and request,not n and not ref and not start and len(s)>9,explore and shared]

def classify(p,history,mode=None,side=False):
    p=re.sub(r'“[^”]*”|「[^」]*」|‘[^’]*’|『[^』]*』|"[^"]*"|\x60[^\x60]*\x60',' ',p.lower().strip())
    h=' '.join(history[-4:]).lower().strip()
    def q(k):return bool(re.search(k,p))
    c='current'
    m='keep'
    if q('^(?:/|【继续】|【本地】|【私密】)|别提醒|不[用要]提醒|无需提醒|提示词|/fork.{0,8}/side|/side.{0,8}/fork|(?:怎么|如何|何时|使用|测试).{0,8}(?:侧边|分支|新对话|提醒)|(?:侧边|分支|新对话|持续模式|计划模式).{0,7}(?:是什么|区别|含义|怎么|按钮|示例|用法|触发|快捷键)'):
        return dict(chat=c,mode=m,reason='',status='ml')
    x=features(p,h)
    allowed=False
    if h and not q('不[要用想必].{0,4}(?:另开|开新|分支|开侧|切换|换对话)|别.{0,3}(?:分支|开新|切换)|不分支|就[在用]这|当前对话|留在|不换对话|不需要.{0,4}(?:分支|侧边|换对话)|不另开|不用.{0,5}侧边|主线回答|就在主线|不想另|别分叉'):
        allowed=True
        z=[sum(W[3*i+j]-128 for i,v in enumerate(x) if v)-T for j in range(3)]
        aside=x[2] or x[3] or q('单独听|科普|借.{0,4}机会|[弄听]懂|讲个基础|小例子|打比方|涨点知识|补个概念')
        explain=x[4] or x[5] or x[6] or q('想弄懂|讲个|讲两句|补个|涨点|讲清')
        if aside and explain and not x[7]:z[0]+=105
        if x[2]:z[0]+=150
        if not (explain or x[2]) or not x[2] and not q('单纯|不牵扯|不涉及') and q('顺便看|这次|这一级|这张|你说的|具体到|哪儿|怎么处理|这几|这组|如何改|昨天|检查一下|是不是|算进去|算在|加入|前面那个|我们现在|还剩|这样分|用哪|算上|这个结果|怎么改|你用的|哪个值|这儿的'):z[0]=-1
        if x[13] and (x[14] or x[15] or q('另|拷|分叉|副本|复制|分出去|底稿')):z[1]+=145
        if x[14] and (x[15] or q('旁边|照搬|分叉|开.{0,3}分支')):z[1]+=80
        if not x[1] and (x[12] or x[11] or x[18] and x[5] or x[7] or aside or x[21] and x[22] or q('普通模式|计划模式|不用再|跟进|按原|之前|再想|合并|对齐|只有|别接着|哪个|照旧|怎么会|原来|已[经定]|先别|这几|刚才|只[给需做改]|格式|一句|那组|这段|我说|对应|算进|同一个|直到|每隔|每小时|自动|一直')):
            z[2]=-1
        if x[24] and not (x[15] or aside or x[21] or x[22] and not x[14] or q('算进|上次|哪个值|这个数|算上|计入')):z[2]+=80
        if x[25] and not (x[18] and x[5] or x[7] or x[19] or x[9] or aside or x[10] or x[13] or x[14] or q('前面|普通模式|跟进|不用再|这几|对齐|这次|这件|我们|刚才|算进|什么模式|切回|别再|每隔|直到|我说')):
            z[2]+=55
        if side or not x[2] and (x[12] and (not x[4] or x[11] and not aside) or x[18] and (not x[23] or not x[3]) or x[21] and x[22] and not aside or x[20] and not (x[4] or x[5] or q('好奇|为什么|补个|临时|题外|岔|聊|公式|顺带涨|为啥'))):z[0]=-1
        if x[17] or (aside and not x[14]) or (x[7] and x[21] and not x[15]) or not (x[13] or x[14] or x[16]):z[1]=-1
        if not x[1] and (x[27] and not x[25] or (x[11] and x[12]) or (x[10] and x[15])):z[2]=-1
        if x[16]:z[1]+=60
        if x[1]:z[2]+=110
        elif q('^(那|你|按|还是|再|继续|顺手)|对应|你说|上面|这[一根张版次组]|前面|原始|是不是|会不会|对一下|后端.{0,6}前端|一起看|咱们|我们这|刚才|[计算]入|算进|上轮|对齐|别自动') and not (x[24] and not x[22] and not x[10] and not x[21]):z[2]=-1
        if not aside and not any(x[i] for i in (19,11,9,7,12,10,13,14,27,22)) and q('想请|我想|我要|给我|帮我写|想做|做个|打算|准备|帮我做|找几篇') and len(p)>=14 and not q('这|那|原|当前|上次|之前|已有|结果|刚才|怎么|为什么|先|同|上面|出错|还是|[继续]做|接下来|上轮|直到|盯|自动|每隔'):
            z[2]+=90
        if not x[1] and (x[18] and (x[5] or x[4]) or x[10] and x[11] and x[9]):z[2]=-1
        if x[21] and x[22] and x[1] and (side or x[18] or x[4]) and not x[2]:z[2]=-1
        if max(z)>0:c=C[z.index(max(z))+1]
    stop=q('取消|暂停|停止|切回|关掉|退出|关闭|恢复|普通模式|不用再(?!问|.{0,4}问我)|只.{0,3}(?:一次|一轮|一步)|别再|结束.{0,5}模式')
    loop=q('每隔|每[天周晚日半小分]|每批|整晚|连续.{0,6}(?:检查|查看|看一下|跟踪)|[每隔].{1,5}(?:秒|分钟|小时|刻钟)|定时|定期|周期|直到|直至|为止|持续|一直.{0,8}[到盯跟跑做守测]|自动.{0,3}[跑调跟检重修循]|按时检查|反复|达标再停|通过再停|监控|轮询|盯着|无人值守|一轮轮|循环|多轮|不用等我|until|every ')
    no=q('不[用必要].{0,4}(?:监[测控]|持续|一直|定期|自动|反复|多轮|再跑)|别自动|别再|不许|只.{0,8}一次|只重试|先问我|(?<!不用)(?<!无需)等我[确批同]|每轮.{0,8}(?:问|停|确认)|先别|只[做需跑测改看给整查分]|总结|汇报|为什么|上次|怎么|区别|已经?(?:做完|跑完|完成|结束)|跑完了|什么意思')
    plan=q('创新|新意|新方向|没[有]?定|新思路|重新想|几.{0,7}(?:利弊|出路|思路|做法|方案|新方向)|回头想|哪条合适|各.{0,7}利弊|没头绪|先提几|先比较|先评估|先研究|重新选|未定|还不确定|没想好|没决定|没确定|没选|没谱|拿不准|先.{0,7}(?:列|想|比|对比|讨论|评估|梳理|权衡|规划|研究|选).{0,8}(?:方案|路|几|多|选择|方向|办法|思路|利弊|选|合适)|选型|先不[做写]|先别[动做]|再决定|再选|重[新审].{0,3}(?:规划|评估|考虑|选择|思考|路)|换个思路|退一步|走不通|计划模式|几[种条套个].{0,10}(?:安排|选|策略|利弊|设计|形式|办法)|先出几|先想.{0,5}[种条套]|先.{0,6}计划|先比较|头脑风暴|brainstorm')
    if mode in ('plan','persistent') and not q('重新规划|退一步|重新考虑|重新评估') and (stop or q('直接执行|只做这|做完就停|就做这|就这一次|不再规划')):m='normal'
    elif plan and not (x[9] and x[11] and x[20] and x[22] and not q('重新|没|未定|几种|计划|创新')) and not q('不[用要].{0,3}计划|总结|汇报|改写|不用.{0,8}选|别再规划|已经定'):m='plan'
    elif loop and not no:m='persistent'
    if m==mode or q('不切换模式|不[要用]切换|不用换模式|不换模式|不[要用].{0,3}模式'):m='keep'
    c,m=refine(p,history,c,m,mode,side,allowed)
    if allowed and not side and RW:
        c=_relation(p,history,c,m)
    why={'side':'临时补充背景','fork':'保留原方案，另试一条路线','new':'新目标可单独讨论','plan':'先比较几条路线','persistent':'要持续执行和检查','normal':'回到单次执行'}
    return dict(chat=c,mode=m,reason=why.get(c,why.get(m,'')),status='ml')


# Two quantized linear heads. The first scores a pending parallel task.
# The second scores an ordinary question about the current task.
RW = bytes.fromhex('4c8e98888c83837b8873718d8e8b848a857f7b91897b7e757f788281827a7e7d68827b826b79887d837e8f7b7e7d84817b80807d7b7e898e96918989808b9481686a817b')
_ROLE = (
 '另外 另起 另开 单开 另做 再开 再做 另写 单独 独立 分出去 拎出来 派生 分叉 另一 岔出',
 '保留 照旧 还要 还得 还在 接着 留着 照常 继续 本来 仍然 还会',
 '并行 分别 各自 同时 分头 都要 分开 两套 两条 两边 这边 那边 各有',
 '沿用 基于 从 复用 同一 拿它 借用 用这 这份 你说 刚才 上面 基础 起点 底稿',
 '新 另 改成 换成 再试 试试 如果 替代 还想 想试',
 '路线 方向 方案 版本 实验 模型 思路 方法 做法 组 设计 结构',
 '对照 对比 比较 验证 更好 区别 影响 分析',
 '我想 我还 想要 打算 可不可以 试一 能不能 要不 准备 希望',
 '完成 已经 做完 现成 上次 之前 刚做 正在 一直在 都有',
 '取消 不用 放弃 不再 改回 只要 只看 只做 直接 备份 现有的 原地 先不 还是',
 '以后 今后 维护 后面 回来 后续 回头 长期 接下来 迭代',
 '讨论 单聊 聊 话题 专门 研究 发展 探索')
_ROLE = tuple(tuple(s.split()) for s in _ROLE)
_role_cache = None

def _relation_features(p,history):
    global _role_cache
    h,words,matches,near=_overlap(p,history)
    key=_previous_panel[0]
    if _role_cache is None or _role_cache[0]!=key:
        masks=[]
        for raw in h:
            t=_QUOTED.sub(' ',raw)
            masks.append(sum(1<<i for i,group in enumerate(_ROLE) if any(w in t for w in group)))
        _role_cache=key,tuple(masks)
    masks=_role_cache[1]
    present=[any(m>>i&1 for m in masks) for i in range(len(_ROLE))]
    split,stay,dual,source,alt,target,compare,want,done,stop,future,topic=present
    refs=bool(_DEPENDENT.search(p) or re.search('刚|这|那|你说|同样|按|上次|之前|还是|继续|所以|目前|这里|前面',p))
    shared=set().union(*matches)
    return [True,*present,split and source,stay and alt,dual and source,
            split and future,alt and compare and target,want and target and compare,
            any(m&17 and m&8 for m in masks),any(m&7 for m in masks[:-1]),
            bool(masks[-1]&768),refs,bool(shared),len(near)>=2,
            any(w.isascii() for w in shared),bool(matches[0]),
            len(shared)*4>=max(1,len(words)),len(p)<14,
            bool(re.search('为什么|怎么会|是不是|会不会|有没有|不对|好像|为啥|对吗|难道|影响',p)),
            bool(re.search('什么是|是什么意思|举个|怎么用|如何使用|定义|概念|科普|原理',p)),
            bool(re.search('顺便|插一句|题外|好奇|临时|单独|新话题|另一个',p)),
            bool(re.search('能不能|是否|怎么|多少|怎样|哪|为什么|如何|吗|呢|[?？]',p)),
            bool(re.search('跑|试|做|实现|开始|先|动手|执行|验证|设计|换|搭|给我|写|改',p))]

def _relation(p,h,c,m):
    if len(h)<2 or len(p)>100 or re.search('先不说|插个问题|另一个话题|新话题|新对话|切换话题|别提醒|不要提醒|侧边|不用切换|留在这里|不要另|不要分支|先别开',p):
        return c
    commit=re.search(r'决定了|定了|就按|就走|就照|那就|就用|第[一二三123]个|按你说|选[前后]者|从这|就从|先按|先做|先给我|动手',p)
    if re.search(r'^(?:请|另外|顺便|先|你|帮我|给我){1,4}(?:起草|写一|做一|查一下|解释|搜索|整理一|看一下|清理|设计一|解决)',h[-1]):
        return c
    question=c in ('new','side') and not commit
    if question:
        if (not re.search(_ASK+'|吗|呢',p) or re.search(_ASIDE+'|新对话|无关|单独|侧边|独立|另一个|帮我写|设计一|推荐|如何安装|怎么用',p)):
            return c
    elif (c!='current' and not commit or _RESET.search(p) or re.search(r'[?？]|进度|继续优化|结果呢|汇报|总结|备份|只看|先别|不动手|为什么|不要[做跑]|不分|不切|是否|不用|别再|算了|先不|怎么|原地|不提醒|不要开|别开|只改|副本|取消|原方案|先等|示例|翻译|检查一下|侧边|不另|切回|回到|什么|好了吗|已[经在]',p)
          or not (commit or _START.search(p) or _ACT.search(p) or re.search('那就|按你|照你|可以了|第.个|往下|就用|先把',p))):
        return c
    x=_relation_features(p,h)
    offset=len(x) if question else 0
    score=sum(RW[offset+i]-128 for i,v in enumerate(x) if v)
    if question:
        return 'current' if (score>=32 or score>=24 and re.search('这[篇段张组个种批]',p)) and any(x[22:28]) else c
    if any(re.search('只维护一个|只留一|还是只|只用原|不再分|只有一套|仍用原|只是备份|只是另存|直接在原|就地改|已[经在].{0,6}分[支开]',t) for t in h):
        return c
    if not (x[1] or x[3] or x[5] and x[7] and x[6]):
        return c
    for raw in reversed(h[-4:]):
        t=_QUOTED.sub(' ',raw.lower())
        if _SETTLED.search(t) or _RESET.search(t) or re.search('算了|不用再|不另|已在|直接覆盖|这条分支|不分支|取消|别开|不用分|继续在|就改原|只做一|只改原|不想另|不要另',t):
            return c
        if _START.search(t) and not re.search('[?？]|先别|还没|如果|再做|讨论|另',t):
            return c
    return 'fork' if score>=(10 if commit else 24) else c
