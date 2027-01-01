"""The build appends this offline stdin adapter after the classifier and shared guards."""
import json,sys

# Optional, local-only last answer. Verify a unique panel and matching user turn.
def previous_answer(title, history, home=None):
    import sqlite3,os,pathlib,unicodedata
    root=pathlib.Path(home or os.environ.get('CODEX_HOME') or pathlib.Path.home()/'.codex').resolve()
    if not title or not history or len(title)>300 or _SENSITIVE.search(title):
        return ''
    norm=lambda x:re.sub(r'[\s*_\x60\u200b\ufeff]','',unicodedata.normalize('NFKC',x))
    last=norm(history[-1])
    if not last or len(last)>490:
        return ''
    db=sqlite3.connect((root/'state_5.sqlite').as_uri()+'?mode=ro',uri=True,timeout=.025)
    try:
        rows=db.execute("""SELECT id,rollout_path FROM threads WHERE archived=0 AND thread_source='user'
            AND (name=? OR ((name IS NULL OR name='') AND title=?)) LIMIT 2""",(title,title)).fetchall()
    finally:
        db.close()
    if len(rows)!=1:return ''
    tid,path=rows[0]
    path=pathlib.Path(path.removeprefix('\\\\?\\')).resolve()
    if not path.is_relative_to(root/'sessions') or not path.name.endswith(tid+'.jsonl'):return ''
    with path.open('rb') as f:
        if json.loads(f.readline(131072))['payload']['id']!=tid:return ''
        start=max(0,f.seek(0,2)-524288)
        f.seek(start)
        if start:f.readline(524288)
        raw=f.read(524289)
    if len(raw)>524288 or not raw.endswith(b'\n'):return ''
    users=[]
    answer=''
    for line in reversed(raw.splitlines()):
        prefix=line[:550]
        if b'"event_msg"' not in prefix:continue
        if not any(t in prefix for t in (b'UserMessage',b'user_message',b'task_complete',b'turn_aborted',b'thread_rolled_back',b'task_started')):continue
        payload=json.loads(line)['payload']
        kind=payload.get('type')
        if kind in ('thread_rolled_back','turn_aborted'):return ''
        if kind=='task_started' and not answer:return ''
        if kind=='task_complete' and not answer:
            answer=payload.get('last_agent_message') or ''
            if not answer:return ''
        item=payload.get('item') or {}
        if kind=='item_completed' and item.get('type')=='UserMessage':
            text=''.join(c.get('text','') for c in item['content'] if c.get('type')=='text')
        elif kind=='user_message':text=payload.get('message','')
        else:continue
        if not answer:return ''
        text=norm(text)
        if users and text==users[-1]:continue
        if text!=norm(history[-1-len(users)]):return ''
        users.append(text)
        if sum(map(len,users))>=8 and (len(users)>=2 or len(history)==1):
            return answer
        if len(users)>=len(history):return ''
    return ''

def reply_route(p,h,c,answer):
    """Use a proposal only when the draft accepts it, never as a new command."""
    if not isinstance(answer,str) or not answer or len(answer)>24000 or _SENSITIVE.search(answer):
        return c
    p=p.lower().strip()
    if not h or re.search('不(?:想|用|要|必|需要)分支|别开|不切换|不需要另|不另开|不要开|不建新|就在这里|不要提醒|保持当前对话|先别|暂不|只读|举例|提示词|怎么开',p):
        return c
    # A long instruction may name both a base and a distinct new version.
    # Require a topical connection to the answer and a directive, not a question.
    if (re.search('基于|基础上|沿用|从.{1,18}(?:出发|另|派生)',p)
            and re.search('(?:单独|另[外]?).{0,5}(?:做|建|写|搭|画|出|跑|开发).{0,5}(?:版|副本|分支|版本)',p)
            and not re.search('不[用要]|别|无需|不要再|不需要|如何|能不能|要不要|是否|如果|[?？]',p.split('，')[0])
            and not re.search('(?:不[要用]|不必|不需要|别|无需)(?:再)?(?:另|单独)|备份|直接覆盖|原地|不换对话|不分叉',p)
            and len(_subjects(p)&_subjects(answer.lower()))>=2):
        return 'fork'
    if len(p)>110 or re.search('分支|新对话|侧边|不要提醒|不切换|原地|只改|别[动做]|先别|暂不|先不|不做|取消|不用|放弃|算了|别开|不要|按原|改原|主线|原来那|切回|前者|先等|备份|先看一下情况|只看|不另|直接改|解释一下|进度|结果呢|翻译|例句|提示词',p):
        return c
    a=_QUOTED.sub(' ',re.sub(r'\x60\x60\x60.*?(?:\x60\x60\x60|\Z)',' ',answer,flags=re.S)[-1300:]).lower()
    if not a.strip():return c
    if re.search(r'[?？]|为什么|怎么|多少|是否|哪[个里]|吗$|呢$|什么意思',p):
        if c in ('side','new') and not re.search(_ASIDE+'|另一个|题外|单独|无关|插个|好奇|补个',p):
            words=_subjects(p)&_subjects(a)
            if re.search('你说|你提|刚才|这[个组条份种步篇]|上面|这里|所以|那[个种]|具体|为什么|怎么会|是不是|有啥区别',p) and (len(words)>=2 or any(w.isascii() and len(w)>2 for w in words)):
                return 'current'
        return c
    options=re.split(r'(?:另一个(?:办法|选项|方案|选择|做法)是|二是|第二(?:种|条|个|套)(?:办法|做法|方案|选项|选择)?[，、：:是]|方案[二b][、：:是]|[\n；;。]\s*(?:2|b)[.、：:)])',a)
    if len(options)>1:
        if len(options)!=2:return c
        if re.search('第二|后者|后面那个|后一个|方案[二b]|选b',p):
            a='建议'+options[1]
        elif re.search('第一|前者|前面那个|前一个|方案[一a]|选a',p):
            a='建议'+options[0]
        else:return c
    if re.search('排除|不选|否决|暂缓|放弃|不考虑|已撤回|不走|暂且不|不是建议|不采用|不主张',a):
        return c
    assent=re.search('^(?:好[的啊了]?|嗯|行|可以|同意|没问题|确定|就|对|确认|嗯|那就|按你|照你|照这|按这|先|开始|动手|试试|用你|听你|选|走|采纳|按刚才|就这样|后者|第二)',p)
    if not assent and not re.search('按你|按这|照你|照这|那就|就按|就这么|同意|可以|试试|开始|动手|执行|先[把做跑试写画]|跑一下|做一下|那你|第二|后者|备选|方案[二b]|新[版稿]|就用|做吧|试一下|那条|按刚才|就选|从这|出一版|开工|落实|往下|那先|继续做',p):
        return c
    if re.search('顺便|题外|改回|只需|仍用|还是用|继续优化|不需要|只要|不想|只在|先核对|只[问分析]|不[用想必再]|不采用|保留一个|先汇报|先比较已有',p):
        return c
    a=a.replace('要不要','是否愿意').replace('不改原','保留原').replace('不覆盖原','保留原')
    proposal=re.search('建议|可以|要不要|下一步|接下来|不妨|如果|愿意|我会|我能|打算|可选|另一|分别|准备|考虑|还没|等你|想试|倾向|推荐',a)
    base=re.search('保留|留[着下作]|不[改动碰覆盖]|别动|不影响|冻结|原[版稿件]|原.{0,9}继续|照[常旧]|基线|基准|作为对照|两[套版条份]|主线|现有.{0,7}不变',a)
    alt=re.search('另[开做写画起走建试存跑搭]|单独[开做写跑建拉试]|另[一外].{0,12}(?:[版条套份]|试|做|开)|副本|分[叉支]|平行|并行|第二[版条套份]|对照版|派生|从.{1,14}再[走做写跑搭]|再[做出写跑试建画].{0,6}一[版套条份]|备选[版稿]|独立.{0,6}(?:实现|试|路线|版本)|两[条套版].{0,8}(?:分别|同时|各自)',a)
    negative=re.search('不用|无需|不必|不要|不建议|没必要|不需要|不再|不适合|不能|别再|没有必要',a)
    settled=re.search('已经.{0,12}(?:分[出叉支]|建好|开好|另[做开]|跑完|完成|做好)|两[版套份].{0,8}(?:已|都有|完成|做好|跑完)|当前分支|在这个分支|仅作备份|只是备份|只做备份|回滚用|覆盖原|直接改原|原地修改|只[是做]对比|现成的两|只[是为]导出|同一份.{0,9}格式|git |命令行|提示词',a)
    if re.search('别(?:再)?(?:开|分|另|建|做)|不建议|不推荐|不支持|不合适|不可取|不值得|不赞成|不应(?:该)?|不宜|不必这样|不要这样|不这样|没必要|暂不|先不(?:开|分|另|做)|无需这样',a):
        return c
    if settled or negative and re.search('(?:不[用要必再]|无需|没必要|不建议|不需要|不适合|不能|别再|没有必要).{0,6}(?:另|分支|分叉|副本|保留|再做|并行|单独)',a):
        return c
    if len(options)==1 and re.search('两种选择|两个选择|二选一|方案a|方案一|第一种|前者.+后者',a) and not re.search('两[个版种套]|都[要做试]',p):
        return c
    # An invitation may be expressed as a question or an imperative.
    split=re.search('另开|另起|另从|另外.{0,22}(?:分出|开一|开个)|分出去|分出一|分叉|开.{0,7}分支|新分支|独立.{0,8}(?:版本|路线|方案|设计|写作)|开一条|单独.{0,6}(?:讨论|[线版])|派生|平行',a)
    continuing=base or re.search('继续|留在|主线|原线|接着|照原|仍然|照常|这边|各自|分别|两边|并行|两条|不动|还在|同时',a)
    inherited=re.search('沿用|继承|从|带到|带上|基于|现有|原来|起点|复用|独立|单独|另[开起]|分支',a)
    if re.search('已经.{0,14}(?:另开|分出|另起|分叉)|分支.{0,6}(?:已|建好|完成)|不分支|不另|没有.{0,8}分支|不打算|不必分|无需分|不需要分|不要分|同一个版本|不新开|只修改|不再另|撤销|取消|只是对比|只是比较|之前.{0,6}分支|只在原',a):
        return c
    if assent and split and continuing and inherited and (proposal or re.search('吗|如何|怎么样|想不想|你看|要试|是否|[?？]|建议|不妨|另开|另起|分出去',a)):
        return 'fork'
    if proposal and alt and (base or re.search('从.{1,15}(?:分叉|另开|分出)|开.{0,4}分支|基于.{1,12}另',a)):
        return 'fork'
    return c



def decide(msg):
    p=msg['draft'].strip()
    skip={'status':'skip','text':''}
    if not 4<=len(p)<=1200 or p.startswith(('【继续】','/','<','# AGENTS.md','\x60\x60\x60')) or PROGRESS_ONLY.fullmatch(''.join(p.split())):
        return skip
    if _SENSITIVE.search(p):
        return dict(skip,status='sensitive')
    history=local_history(msg.get('history',[]), _SENSITIVE)
    r=classify(p,history,msg.get('mode'),bool(msg.get('side')))
    chat,mode=r['chat'],r['mode']
    if history and not msg.get('side') and chat!='fork' and (len(p)<=110 or re.search('另|单独',p)):
        try:
            reply=msg.get('assistant')
            if reply is None and msg.get('title'):
                try:
                    reply=previous_answer(msg['title'],history)
                except Exception:
                    reply=None
            result=reply_route(p,history,chat,reply)
            if result!=chat:
                chat=result
                r['reason']='承接上一轮建议，保留原方案并另试一条路线' if chat=='fork' else ''
        except (ValueError,OSError,KeyError,TypeError,IndexError,AttributeError):
            pass
    if chat=='side' and blocks_side(p):chat='current'
    if chat=='side' and mode=='persistent' and not re.search(LOOP+r'|持续模式|定期|持续执行|周期性|persistent mode',p,re.I):
        mode='keep'
        r['reason']='临时补充背景，主线可继续'
    text=''
    if chat!='current' or mode!='keep':
        text=TITLES.get(chat,'当前对话')
        if mode!='keep':text+='  +  '+MODE_NAMES[mode]
        text+='\n'+(r['reason'] or '本地规则')
    return dict(status='mini',text=text)

def handle(line):
    try:
        return json.dumps(decide(json.loads(line)))
    except Exception:
        return '{"status":"mini_error","text":""}'

if __name__=='__main__':
    for line in sys.stdin.buffer:
        print(handle(line),flush=True)
        del line
