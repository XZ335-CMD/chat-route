"""Read only the confirmed thread, including bounded inherited history."""
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import unicodedata
import time


def normalize(s):
    return re.sub(r'[\s*_\x60\u200b\ufeff]', '', unicodedata.normalize('NFKC', s))


def clean(s):
    s = s.strip()
    if s.startswith('# Files mentioned by the user:'):
        s = s.partition('# My request:')[2].strip()
    if s.startswith(('<', '/', '# AGENTS.md', '# Context from my IDE', '【继续】', '【私密】', '【本地】')):
        return ''
    return s if 0 < len(s) <= 8000 else ''


def collect(root, db, tid, deadline, seen=None, stop=None, offset=None):
    if seen is None:
        seen = set()
    if tid in seen or len(seen) >= 12 or not re.fullmatch(r'[a-f0-9-]{36}',tid):
        raise ValueError('invalid chain')
    seen.add(tid)
    row = db.execute('SELECT rollout_path FROM threads WHERE id=?', (tid,)).fetchone()
    if not row:
        raise ValueError('missing session')
    path = Path(row[0].removeprefix('\\\\?\\')).resolve()
    if not path.is_relative_to((root/'sessions').resolve()) or not path.name.endswith(tid+'.jsonl'):
        raise ValueError('unexpected path')
    messages = []
    with path.open('rb') as f:
        head = json.loads(f.readline(2**21))
        meta = head['payload']
        if head['type'] != 'session_meta' or meta['id'] != tid or meta.get('thread_source','user') != 'user':
            raise ValueError('wrong session')
        base = meta.get('history_base') or {}
        parent = meta.get('forked_from_id') or base.get('thread_id')
        if parent:
            limit = base.get('end_ordinal_exclusive',meta.get('forked_from_ordinal_exclusive'))
            if base and (base.get('thread_id') != parent or meta.get('forked_from_ordinal_exclusive',limit) != limit):
                raise ValueError('inconsistent parent')
            if not isinstance(limit,int) or limit < 0 or head.get('ordinal') != limit:
                raise ValueError('ambiguous boundary')
            messages.extend(collect(root,db,parent,deadline,seen,limit,base.get('end_byte_offset')))
        if offset is not None and (not isinstance(offset,int) or not f.tell() <= offset <= path.stat().st_size):
            raise ValueError('invalid boundary')
        last = head.get('ordinal',0)
        if stop is not None and last >= stop:
            raise ValueError('bad range')
        while True:
            if time.monotonic() > deadline:
                raise TimeoutError()
            if offset is not None and f.tell() == offset:
                break
            line = f.readline(16*1024*1024)
            if not line or not line.endswith(b'\n'):
                if line:
                    raise ValueError('truncated')
                break
            if offset is not None and f.tell() > offset:
                raise ValueError('misaligned boundary')
            # Avoid deserializing tool output, images and model reasoning.
            if stop is None and not any(x in line[:512] for x in (b'UserMessage',b'user_message',b'thread_rolled_back')):
                continue
            if stop is not None:
                num = re.search(rb'"ordinal"\s*:\s*(\d+)',line[:160])
                if not num:
                    raise ValueError('missing ordinal')
                last = int(num.group(1))
                if last >= stop:
                    if offset is not None:
                        raise ValueError('offset mismatch')
                    last = stop-1
                    break
                if not any(x in line[:512] for x in (b'UserMessage',b'user_message',b'thread_rolled_back')):
                    continue
            event = json.loads(line)
            if event.get('type') != 'event_msg':
                continue
            p = event['payload']
            item = p.get('item',{})
            if p.get('type') == 'thread_rolled_back':
                raise ValueError('unsupported rollback')
            if p.get('type') == 'item_completed' and item.get('type') == 'UserMessage':
                text = ''.join(x.get('text','') for x in item['content'] if x.get('type')=='text')
                messages.append((item.get('id'),clean(text)))
        if stop is not None and last != stop-1:
            raise ValueError('incomplete prefix')
    return messages


def select_samples(lines):
    if len(lines) <= 24:
        return lines
    middle = lines[4:-10]
    return lines[:4]+[middle[round(i*(len(middle)-1)/9)] for i in range(10)]+lines[-10:]


def resolve(title, bubbles, sensitive, root=None):
    if not title or not bubbles:
        return
    anchors = []
    for bubble in reversed(bubbles[-4:]):
        anchors.insert(0,normalize(bubble))
        if sum(map(len,anchors))>=6:
            break
    if not all(anchors) or sum(map(len,anchors))<6:
        return
    home = Path(root or os.environ.get('CODEX_HOME') or Path.home()/'.codex')
    db = sqlite3.connect((home/'state_5.sqlite').resolve().as_uri()+'?mode=ro',uri=True,timeout=.12)
    try:
        rows = db.execute("""SELECT id FROM threads WHERE archived=0 AND thread_source='user'
            AND (name=? OR ((name IS NULL OR name='') AND title=?)) LIMIT 2""",(title,title)).fetchall()
        if len(rows)!=1:
            return
        tid = rows[0][0]
        items = collect(home,db,tid,time.monotonic()+1.3)
    finally:
        db.close()
    seen, lines = set(), []
    for mid,s in items:
        if mid and mid in seen:
            continue
        seen.add(mid)
        if s:
            lines.append(s)
    if [normalize(x) for x in lines[-len(anchors):]] != anchors:
        return
    key = os.getenv('OPENAI_API_KEY')
    lines = [t for t in lines if not sensitive.search(t) and not (key and key in t)]
    if not lines:
        return
    past,recent=lines[:-4],lines[-4:]
    fingerprint = hashlib.sha256(json.dumps([tid,past],ensure_ascii=False).encode()).hexdigest()
    excerpts=[x if len(x)<=160 else x[:100]+'…'+x[-59:] for x in select_samples(past)]
    return dict(fingerprint=fingerprint, older=excerpts, recent=recent, count=len(lines))

