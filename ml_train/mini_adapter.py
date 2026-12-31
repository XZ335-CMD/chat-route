"""The build appends this offline stdin adapter after the classifier and shared guards."""
import json,sys

def decide(msg):
    p=msg['draft'].strip()
    skip={'status':'skip','text':''}
    if not 4<=len(p)<=1200 or p.startswith(('【继续】','/','<','# AGENTS.md','\x60\x60\x60')) or PROGRESS_ONLY.fullmatch(''.join(p.split())):
        return skip
    if _SENSITIVE.search(p):
        return dict(skip,status='sensitive')
    history=[s[:500] for s in msg.get('history',[])[-4:]
             if isinstance(s,str) and s.strip() and not _SENSITIVE.search(s)
             and not s.startswith(('# AGENTS.md','<','/','【继续】'))]
    r=classify(p,history,msg.get('mode'),bool(msg.get('side')))
    chat,mode=r['chat'],r['mode']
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
