import re, os, html, json, sys
SRC=sys.argv[1]; ROOT=os.path.dirname(os.path.abspath(__file__)); E=html.escape
# ---------- parse old index ----------
raw=open(f'{SRC}/index.html',encoding='utf-8',errors='replace').read()
sec=raw[raw.index('<!-- Плитка для текстов песен -->'):raw.index('<!-- Плитка для прозы')]
ALBSLUG={'Ультрафиолетовый альбом':('ultrafiolet',285),'Диорама':('diorama',190),'Песни из шкафа':('pesni-iz-shkafa',335),'Hero Cats':('hero-cats',25)}
albums=[]
for m in re.finditer(r'<h3 class="neon-text">(.*?)</h3>|<p class="album-description black-glow">(.*?)</p>|<p class="song-row black-glow[^"]*"[^>]*>(.*?)</p>',sec,re.S):
    if m.group(1):
        n,y=re.search(r'"([^"]+)"\s*\((\d{4})\)',m.group(1)).groups(); s,h=ALBSLUG[n]
        albums.append(dict(name=n,year=y,slug=s,hue=h,desc='',rows=[]))
    elif m.group(2): albums[-1]['desc']=re.sub(r'\s+',' ',re.sub(r'<br\s*/?>',' ',m.group(2))).strip()
    else:
        inner=m.group(3); t=re.findall(r'<a href="lyrics/([^"]+)\.html"[^>]*>(?:<i[^>]*></i>)?([^<]+)</a>',inner)
        d=re.search(r'<span class="song-description">(.*?)</span>',inner,re.S).group(1).strip()
        albums[-1]['rows'].append((t,d))
def lyr(slug):
    p=f'{SRC}/lyrics/{slug}.html'
    if not os.path.exists(p): return None
    s=open(p,encoding='utf-8',errors='replace').read(); m=re.search(r'<div class="lyrics-text[^"]*">(.*?)</div>',s,re.S)
    t=re.sub(r'<[^>]+>','',re.sub(r'<br\s*/?>','\n',m.group(1))); t=html.unescape(t).replace('\r','').strip()
    return [x.strip() for x in re.split(r'\n\s*\n',t) if x.strip()]
def genres(d,t):
    x=(d+' '+t).lower(); g=[]
    if re.search('рэп|хип-хоп',x): g.append('Хип-хоп')
    if 'романс' in x: g.append('Романс')
    if 'баллад' in x: g.append('Баллада')
    if 'блюз' in x: g.append('Блюз')
    if re.search(r'(?<![а-я])рок|rock|ска-панк|панк|марш',x): g.append('Рок')
    return g or ['Авторская песня']
def cap(s): s=s.strip(); return s[0].upper()+s[1:] if s else s
pages={}; songs=[]
for a in albums:
    for no,(t,d) in enumerate(a['rows'],1):
        slug,title=t[0]; d=cap(d); d=d if d.endswith(('.','!','?')) else d+'.'
        s=dict(slug=slug,title=title,desc=d,album=a,no=no,genres=genres(d,title),lyrics=lyr(slug),mp3=os.path.exists(f'{SRC}/music/{slug}.mp3'),lang='ru',en=None)
        songs.append(s)
        if len(t)>1:
            es,et=t[1]; en=dict(slug=es,title=et,desc=f'English version of “{title}”.',album=a,no=no,genres=s['genres'],lyrics=lyr(es),mp3=os.path.exists(f'{SRC}/music/{es}.mp3'),lang='en',en=None,ru=s)
            s['en']=en

os.makedirs(ROOT+'/data',exist_ok=True)
out={"albums":[{k:a[k] for k in("name","year","slug","hue","desc")} for a in albums],
 "songs":[{"slug":s["slug"],"title":s["title"],"desc":s["desc"],"album":s["album"]["slug"],"no":s["no"],"genres":s["genres"],"lyrics":s["lyrics"],
 "en":({"slug":s["en"]["slug"],"title":s["en"]["title"],"lyrics":s["en"]["lyrics"]} if s["en"] else None)} for s in songs]}
json.dump(out,open(ROOT+'/data/songs.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
pr=[]
for f in sorted(x for x in os.listdir(SRC+'/proza') if x.endswith('.html')):
    t=open(f'{SRC}/proza/{f}',encoding='utf-8',errors='replace').read(); tt=re.search(r'<title>PurrRock - (.*?)\s*\(Рассказ\)',t).group(1)
    tx=html.unescape(re.sub(r'<[^>]+>','',re.sub(r'<br\s*/?>','\n',re.search(r'<div class="lyrics-text[^"]*">(.*?)</div>',t,re.S).group(1)))).replace('\r','').strip()
    pr.append({"file":f,"title":tt,"paragraphs":[x.strip() for x in (re.split(r'\n\s*\n',tx) if '\n\n' in tx else tx.split('\n')) if x.strip()]})
json.dump(pr,open(ROOT+'/data/proza.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('albums',len(albums),'songs',len(songs))
