"""Проверка собранного сайта: ссылки, JSON-LD, уникальность title/description, один h1, теги.
Запуск: python3 check.py ПАПКА_САЙТА [ПАПКА_С_MUSIC]"""
import os,re,sys,glob,json
from html.parser import HTMLParser
OUT=sys.argv[1]; MUSIC=sys.argv[2] if len(sys.argv)>2 else OUT+'/music'
SKIP=('lite.html','yandex_','google')
VOID={'meta','link','img','br','hr','input','source','area','base','col','embed','wbr'}
class P(HTMLParser):
    def __init__(s): super().__init__(); s.st=[]; s.err=[]
    def handle_starttag(s,t,a):
        if t not in VOID: s.st.append(t)
    def handle_endtag(s,t):
        if t in VOID: return
        if not s.st or s.st[-1]!=t: s.err.append(t)
        else: s.st.pop()
bad=[];T={};D={};errs=[];ldn=0
for p in glob.glob(OUT+'/**/*.html',recursive=True):
    if os.path.basename(p).startswith(SKIP): continue
    s=open(p,encoding='utf-8').read(); q=P(); q.feed(s)
    if q.err or q.st: errs.append((p,q.err[:3],q.st[:3]))
    if s.count('<h1')!=1: errs.append((p,'h1 != 1'))
    for h in re.findall(r'(?:href|src)="(/[^"#?]*)',s):
        if h in('/purrmidi/','/purrgo/'): continue
        if h.startswith('/music/'):
            if not os.path.exists(MUSIC+h[6:]): bad.append((p,h))
            continue
        t=OUT+h+('index.html' if h.endswith('/') else '')
        if not os.path.exists(t): bad.append((p,h))
    for j in re.findall(r'<script type="application/ld\+json">(.*?)</script>',s,re.S): json.loads(j.replace('<\\/','</')); ldn+=1
    T.setdefault(re.search(r'<title>(.*?)</title>',s).group(1),[]).append(p); D.setdefault(re.search(r'name="description" content="(.*?)"',s).group(1),[]).append(p)
print('битые ссылки:',bad or 'нет'); print('ошибки разметки:',errs or 'нет'); print('JSON-LD блоков:',ldn)
print('дубли title:',[v for v in T.values() if len(v)>1] or 'нет'); print('дубли description:',[v for v in D.values() if len(v)>1] or 'нет')
print('длиннее 70 знаков title:',[t for t in T if len(t)>70] or 'нет')
