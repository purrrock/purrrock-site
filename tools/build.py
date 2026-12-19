import re, os, html, json, shutil
from PIL import Image
ROOT=os.path.dirname(os.path.abspath(__file__)); B=ROOT; MUSIC=os.environ.get('MUSIC_DIR',ROOT+'/../music'); OUT=os.environ.get('OUT',ROOT+'/../site-build')
BASE='https://purrrock.github.io'; TODAY='2026-12-18'; EMAIL='purrrock@gmail.com'
E=html.escape
if os.path.exists(OUT): shutil.rmtree(OUT)
for d in ('assets/fonts','assets/css','assets/js','img'): os.makedirs(f'{OUT}/{d}')
for f in os.listdir(f'{B}/fonts'): shutil.copy(f'{B}/fonts/{f}',f'{OUT}/assets/fonts/{f}')
shutil.copy(f'{B}/site.css',f'{OUT}/assets/css/site.css'); shutil.copy(f'{B}/site.js',f'{OUT}/assets/js/site.js')
def write(path,txt):
    p=OUT+path
    if p.endswith('/'): p+='index.html'
    os.makedirs(os.path.dirname(p),exist_ok=True); open(p,'w',encoding='utf-8',newline='\n').write(txt)

# ---------- images ----------
def mk(name,widths=(1200,800,480)):
    im=Image.open(f'{ROOT}/images/{name}.jpg').convert('RGB')
    for w in widths:
        r=im.resize((w,round(im.height*w/im.width)),Image.LANCZOS); r.save(f'{OUT}/img/{name}-{w}.webp','WEBP',quality=80,method=6)
    return im.size
IMG={}
for n in ('about','sing','thanks','purrmidi','purrgo'): IMG[n]=mk(n)
shutil.copy(f'{ROOT}/images/og-image.jpg',f'{OUT}/img/og-image.jpg')
def img(n,alt,sizes='(max-width:700px) 100vw, 560px',eager=False):
    w,h=IMG[n]; ss=', '.join(f'/img/{n}-{x}.webp {x}w' for x in (480,800,1200))
    return f'<img src="/img/{n}-800.webp" srcset="{ss}" sizes="{sizes}" width="{w}" height="{h}" alt="{E(alt)}" {"fetchpriority=high" if eager else "loading=lazy"} decoding="async">'

# ---------- load data ----------
D=json.load(open(f'{ROOT}/data/songs.json',encoding='utf-8'))
albums=[dict(a) for a in D['albums']]; AB={a['slug']:a for a in albums}
def cap(s): return s
pages={}; songs=[]
for r in D['songs']:
    a=AB[r['album']]; s=dict(slug=r['slug'],title=r['title'],desc=r['desc'],album=a,no=r['no'],genres=r['genres'],lyrics=r['lyrics'],mp3=os.path.exists(f'{MUSIC}/{r["slug"]}.mp3'),lang='ru',en=None,cover=r.get('cover'),youtube=r.get('youtube'),yt_date=r.get('youtube_date'),lyrics_by=r.get('lyrics_by'),music_by=r.get('music_by')); songs.append(s)
    if r['en']:
        e=r['en']; s['en']=dict(slug=e['slug'],title=e['title'],desc=f'English version of “{r["title"]}”.',album=a,no=r['no'],genres=r['genres'],lyrics=e['lyrics'],mp3=os.path.exists(f'{MUSIC}/{e["slug"]}.mp3'),lang='en',en=None,ru=s,cover=r.get('cover'),youtube=e.get('youtube'),yt_date=e.get('youtube_date'),lyrics_by=e.get('lyrics_by'),music_by=e.get('music_by'))
for s in songs:
    for x in [s]+([s['en']] if s['en'] else []):
        if x['lyrics']: pages[x['slug']]=x
COV={}
def find_cov(n):
    for ext in ('jpg','jpeg','png','webp'):
        p=f'{ROOT}/images/covers/{n}.{ext}'
        if os.path.exists(p): return p
for n in sorted({o.get('cover') for o in albums+songs if o.get('cover')}):
    p=find_cov(n); assert p, f'Нет файла обложки "{n}" в tools/images/covers/'
    im=Image.open(p).convert('RGB'); W,H=im.size; ws=[w for w in (480,800,1200) if w<=W] or [W]
    os.makedirs(f'{OUT}/img/covers',exist_ok=True)
    for w in ws: im.resize((w,round(H*w/W)),Image.LANCZOS).save(f'{OUT}/img/covers/{n}-{w}.webp','WEBP',quality=82,method=6)
    th=im.copy(); th.thumbnail((1200,630)); cv=Image.new('RGB',(1200,630),(13,11,20)); cv.paste(th,((1200-th.width)//2,(630-th.height)//2)); cv.save(f'{OUT}/img/covers/og-{n}.jpg',quality=85)
    COV[n]=(W,H,ws)
def ogp(o):
    n=o.get('cover') or (o.get('album') or {}).get('cover'); return f'/img/covers/og-{n}.jpg' if n else '/img/og-image.jpg'
def sp(x): return f"/lyrics/{x['slug']}.html"
def published(a): return [s for s in songs if s['album'] is a and s['lyrics']]

# ---------- site chrome ----------
T={'ru':dict(songs='Песни',albums='Альбомы',perf='Исполнителям',about='О группе',listen='Слушать',skip='К содержимому',foot='Независимый проект, который живёт благодаря слушателям.',authors='Авторы'),
   'en':dict(songs='Songs',albums='Albums',perf='For performers',about='About',listen='Listen',skip='Skip to content',foot='An independent project supported by its listeners.',authors='Authors')}
SOC=[('Яндекс Музыка','https://music.yandex.com/artist/23873743'),('Spotify','https://open.spotify.com/artist/3oxWS8AC7x4Jl6mYJKr8pE'),('VK Музыка','https://vk.com/purrrock'),('YouTube','https://www.youtube.com/@PurrRock/videos'),('SoundCloud','https://soundcloud.com/purrrock'),('Instagram','https://www.instagram.com/purrrock/')]
BAND_ID=BASE+'/#band'
def ld(o): return '<script type="application/ld+json">'+json.dumps(o,ensure_ascii=False).replace('</','<\\/')+'</script>'
def crumbs(items):
    lis=''.join(f'<li><a href="{u}">{E(n)}</a></li>' if u else f'<li aria-current="page">{E(n)}</li>' for n,u in items)
    return f'<nav class="crumbs wrap" aria-label="breadcrumb"><ol>{lis}</ol></nav>'
def bc_ld(items): return {"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":i,"name":n,"item":BASE+(u or '')} for i,(n,u) in enumerate(items,1)]}
def page(path,title,desc,body,lang='ru',og='/img/og-image.jpg',graph=None,alts=None,noindex=False,cur=''):
    t=T[lang]; url=BASE+path
    al=''.join(f'<link rel="alternate" hreflang="{l}" href="{BASE}{p}">' for l,p in (alts or {}).items())
    nav=''.join(f'<a href="{u}"{" aria-current=page" if k==cur else ""}>{t[k]}</a>' for k,u in (('songs','/songs/'),('albums','/#albums'),('perf','/sing/'),('about','/about/')))
    soc=''.join(f'<li><a href="{u}" rel="noopener" target="_blank">{n}</a></li>' for n,u in SOC)
    j=ld({"@context":"https://schema.org","@graph":graph}) if graph else ''
    return f'''<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{url}">
{'<meta name="robots" content="noindex,follow">' if noindex else '<meta name="robots" content="index,follow,max-image-preview:large">'}
{al}
<meta name="theme-color" content="#0d0b14">
<meta property="og:type" content="website"><meta property="og:site_name" content="PurrRock">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{BASE}{og}"><meta property="og:locale" content="{'ru_RU' if lang=='ru' else 'en_US'}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.ico" sizes="any"><link rel="icon" type="image/png" sizes="32x32" href="/favicon-32x32.png"><link rel="apple-touch-icon" href="/apple-touch-icon.png"><link rel="manifest" href="/site.webmanifest">
<link rel="preload" href="/assets/fonts/inter-cyrillic-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/css/site.css">
{j}
</head>
<body>
<a class="skip" href="#main">{t['skip']}</a>
<header class="site-header"><div class="wrap"><a class="logo" href="/">PurrRock</a><nav class="nav" aria-label="main">{nav}<a class="btn" href="/songs/">{t['listen']}</a></nav></div></header>
<main id="main">
{body}
</main>
<footer class="site-footer"><div class="wrap"><div><a class="logo" href="/">PurrRock</a><small>{t['foot']}</small><small>© 2024–2026 PurrRock · <a href="mailto:{EMAIL}">{EMAIL}</a></small></div><ul>{soc}<li><a href="https://boosty.to/2kota" rel="noopener" target="_blank">Boosty</a></li></ul></div></footer>
<script src="/assets/js/site.js" defer></script>
</body>
</html>'''
def tile(a): return f'<div class="cover" style="--h:{a["hue"]}"><small>{a["year"]}</small>{E(a["name"])}</div>'
def coverimg(n,alt,sizes='(max-width:700px) 300px, 280px'):
    W,H,ws=COV[n]; ss=', '.join(f'/img/covers/{n}-{w}.webp {w}w' for w in ws); src=f'/img/covers/{n}-{ws[min(1,len(ws)-1)]}.webp'
    return f'<div class="coverimg"><img src="{src}" srcset="{ss}" sizes="{sizes}" width="{W}" height="{H}" alt="{E(alt)}" loading="lazy" decoding="async"></div>'
def cover(a): return coverimg(a['cover'],'Обложка альбома «'+a['name']+'»') if a.get('cover') else tile(a)
def cover_for(x,a): return coverimg(x['cover'],'Обложка: «'+x['title']+'»') if x.get('cover') else cover(a)
ICON='<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path class="i-play" d="M4 2l10 6-10 6z"/><path class="i-pause" d="M3 2h4v12H3zM9 2h4v12H9z"/></svg>'
def playbtn(s): return f'<button class="play" type="button" data-src="/music/{s["slug"]}.mp3" data-t="{E(s["title"])}" aria-label="Слушать: {E(s["title"])}">{ICON}</button>' if s['mp3'] else '<span class="play-sp"></span>'
BAND_LD={"@type":"MusicGroup","@id":BAND_ID,"name":"PurrRock","url":BASE+"/","image":BASE+"/img/og-image.jpg","description":"PurrRock — виртуальная рок-группа двух котов, Ниппеля и Пупса. Авторские песни: рок, хип-хоп, романс, баллады.","genre":["Рок","Хип-хоп","Романс","Баллады"],"sameAs":[u for n,u in SOC],"album":[{"@type":"MusicAlbum","name":a['name'],"url":f"{BASE}/albums/{a['slug']}/","datePublished":a['year']} for a in albums]}

# ---------- home ----------
newest=albums[0]; fresh=published(newest)[:6]
def song_li(s,show_album=False):
    g='|'.join(s['genres']); en=f' <a href="{sp(s["en"])}" lang="en">EN</a>' if s['en'] and s['en']['lyrics'] else ''
    tg=''.join(f'<span class="tag">{x}</span>' for x in s['genres'])+('<span class="tag pink">Аудио</span>' if s['mp3'] else '')
    ttl=f'<a href="{sp(s)}">{E(s["title"])}</a>' if s['lyrics'] else f'<span>{E(s["title"])}</span>'
    if not s['lyrics']: tg='<span class="tag">Скоро</span>'
    return f'<li data-g="{g}" data-en="{1 if en else 0}">{playbtn(s)}<span class="t">{ttl}<span class="m">{"<span class=alb>"+E(s["album"]["name"])+"</span> · " if show_album else ""}{E(s["desc"])}</span></span><span>{tg}{en}</span></li>'
home=f'''<div class="wrap"><div class="hero"><div><p class="eyebrow">Виртуальная рок-группа двух котов</p><h1>PurrRock: песни, которые ищут свой голос</h1>
<p class="lead">Авторские песни — рок, хип-хоп, романс и баллады — о людях и их историях, рассказанные глазами котов. Слушайте, читайте тексты и берите песни в свой репертуар.</p>
<div class="actions"><a class="btn" href="/songs/">Слушать песни</a><a class="btn o" href="/sing/">Спеть нашу песню</a></div>
<p class="muted" style="margin-top:24px;font-size:15px">4 альбома · тексты на русском и английском · открыто для каверов</p></div>
<div class="frame">{img('about','Коты Ниппель и Пупс — виртуальная рок-группа PurrRock',eager=True)}</div></div></div>
<section id="albums"><div class="wrap"><h2>Альбомы</h2><p class="lead" style="margin-bottom:28px">Истории в шести струнах и одном мурчании.</p><div class="grid">'''
for a in albums: home+=f'<a class="card" href="/albums/{a["slug"]}/">{cover(a)}<span class="year">{a["year"]}</span><h3>{E(a["name"])}</h3><p>{E(a["desc"])}</p></a>'
home+=f'''</div></div></section>
<section><div class="wrap"><h2>Новое: «{E(newest["name"])}»</h2><p class="lead" style="margin-bottom:20px">{E(newest["desc"])}</p><ul class="songs">{''.join(song_li(s) for s in fresh)}</ul><p style="margin-top:24px"><a class="btn o" href="/songs/">Все песни</a></p></div></section>
<section><div class="wrap"><h2>Слушайте везде</h2><div class="grid">{''.join(f'<a class="card" href="{u}" rel="noopener" target="_blank"><h3>{n}</h3><p>Страница PurrRock</p></a>' for n,u in SOC)}</div></div></section>
<section><div class="wrap"><div class="hero"><div class="frame">{img('sing','Приглашение исполнять песни PurrRock')}</div><div><h2>Хотите исполнить нашу песню?</h2><p class="lead">Песня живёт по-настоящему только тогда, когда её поют. Мы пишем о людях — дайте нашим песням свой голос.</p><p>Вокалистам и блогерам можно петь песни свободно, с указанием авторов. Нужен минус или аккорды — напишите, пришлём, если они сохранились. Хотите выпустить песню официально — обсудим права.</p><div class="actions"><a class="btn" href="/sing/">Как это работает</a><a class="btn o" href="mailto:{EMAIL}">Написать авторам</a></div></div></div></div></section>
<section><div class="wrap"><h2>Наши проекты</h2><div class="grid wide"><a class="card" href="/purrmidi/">{img('purrmidi','Логотип PurrMIDI',sizes='400px')}<h3 style="margin-top:16px">PurrMIDI</h3><p>MIDI-синтезатор на STM32: подключаете USB MIDI-клавиатуру, звук создаёт сам прибор. Шесть звуковых движков, SoundFont, открытый код.</p></a><a class="card" href="/purrgo/">{img('purrgo','Логотип PurrGO',sizes='400px')}<h3 style="margin-top:16px">PurrGO</h3><p>GNSS-навигатор от котов: офлайн-карты, E-Ink экран, запись треков. Эмулятор можно попробовать в браузере.</p></a></div></div></section>
<section id="support"><div class="wrap"><div class="hero"><div><h2>Спасибо, что вы с нами</h2><p class="lead">Творчество PurrRock — независимый проект, который существует благодаря поддержке слушателей. Каждый вклад помогает нам создавать новые песни.</p><div class="actions"><a class="btn" href="https://boosty.to/2kota" rel="noopener" target="_blank">Boosty</a><a class="btn o" href="https://boosty.to/2kota/donate" rel="noopener" target="_blank">Разовый донат</a></div></div><div class="frame">{img('thanks','Поддержать проект PurrRock')}</div></div></div></section>'''
write('/',page('/','PurrRock — виртуальная рок-группа котов: песни и тексты','Виртуальная группа PurrRock: авторские песни (рок, хип-хоп, романс, баллады) с текстами и аудио. Слушайте, читайте тексты и берите песни в репертуар — исполнять можно с указанием авторов.',home,graph=[{"@type":"WebSite","@id":BASE+"/#site","url":BASE+"/","name":"PurrRock","inLanguage":"ru","publisher":{"@id":BAND_ID}},BAND_LD],alts={'ru':'/','x-default':'/'}))

# ---------- catalog ----------
allg=[g for g in ['Рок','Хип-хоп','Романс','Баллада','Блюз','Авторская песня'] if any(g in s['genres'] for s in songs)]
chips='<button class="chip" data-f="all" aria-pressed="true">Все</button>'+''.join(f'<button class="chip" data-f="{g}" aria-pressed="false">{g}</button>' for g in allg)+'<button class="chip" data-f="en" aria-pressed="false">Есть перевод (EN)</button>'
cb=crumbs([('Главная','/'),('Песни',None)])
body=cb+f'<section style="padding-top:28px"><div class="wrap"><h1>Каталог песен PurrRock</h1><p class="lead" style="margin-bottom:28px">Все песни группы с текстами и аудио: {len(songs)} в каталоге. Любую можно взять в репертуар — достаточно указать авторов.</p><div class="chips" role="group" aria-label="Фильтр по жанру">{chips}</div><ul class="songs">{"".join(song_li(s,True) for s in songs)}</ul></div></section>'
cat_ld=[{"@type":"CollectionPage","@id":BASE+"/songs/#page","name":"Каталог песен PurrRock","url":BASE+"/songs/","isPartOf":{"@id":BASE+"/#site"},"about":{"@id":BAND_ID},"mainEntity":{"@type":"ItemList","itemListElement":[{"@type":"ListItem","position":i,"url":BASE+sp(s),"name":s['title']} for i,s in enumerate([s for s in songs if s['lyrics']],1)]}},bc_ld([('Главная','/'),('Песни','/songs/')])]
write('/songs/',page('/songs/','Песни PurrRock: каталог с текстами и аудио','Каталог песен виртуальной группы PurrRock: тексты, аудио, жанры и альбомы. Русские песни и английские версии. Песни можно исполнять с указанием авторов.',body,graph=cat_ld,cur='songs'))

# ---------- albums ----------
for a in albums:
    tr=[s for s in songs if s['album'] is a]
    lis=''.join(f'<li><span class="num">{s["no"]}</span>{playbtn(s)}<span class="t">'+(f'<a href="{sp(s)}">{E(s["title"])}</a>' if s['lyrics'] else f'<span>{E(s["title"])}</span>')+f'<span class="m">{E(s["desc"])}</span></span>'+('<span class="tag pink">Аудио</span>' if s['mp3'] else '' if s['lyrics'] else '<span class="tag">Скоро</span>')+'</li>' for s in tr)
    p=f'/albums/{a["slug"]}/'; cb=crumbs([('Главная','/'),('Альбомы','/#albums'),(a['name'],None)])
    body=cb+f'<section style="padding-top:28px"><div class="wrap"><div class="song-head">{cover(a)}<div><p class="eyebrow">Альбом · {a["year"]}</p><h1>{E(a["name"])}</h1><p class="lead">{E(a["desc"])}</p><p class="muted">Исполнитель: <a href="/about/">PurrRock</a> · песен: {len(tr)}</p></div></div><h2 style="margin-top:40px">Список песен</h2><ul class="songs">{lis}</ul></div></section>'
    g=[{"@type":"MusicAlbum","@id":BASE+p+"#album","name":a['name'],"url":BASE+p,"datePublished":a['year'],"description":a['desc'],"byArtist":{"@id":BAND_ID},"numTracks":len(tr),**({"image":BASE+ogp(a)} if a.get("cover") else {}),"track":[{"@type":"MusicRecording","name":s['title'],"position":s['no'],**({"url":BASE+sp(s)} if s['lyrics'] else {})} for s in tr]},bc_ld([('Главная','/'),('Альбомы','/#albums'),(a['name'],p)])]
    write(p,page(p,f'«{a["name"]}» ({a["year"]}) — альбом PurrRock',f'«{a["name"]}» ({a["year"]}) — альбом группы PurrRock. {a["desc"]} Все песни с текстами и аудио.',body,graph=g,cur='albums',og=ogp(a)))

# ---------- songs ----------
def tr(lang,ru,en): return ru if lang=='ru' else en
def ytparse(v):
    if not v: return None
    m=re.search(r'(?:v=|youtu\.be/|embed/|shorts/)([\w-]{11})',v) or re.fullmatch(r'([\w-]{11})',v.strip()); return m.group(1) if m else None
def persons(v): return [{"@type":"Person","name":n.strip()} for n in re.split(r'[;,]',v) if n.strip()] if v else []
def credits(lb,mb,l):
    p=([f'{tr(l,"Текст","Lyrics")}: {E(lb)}'] if lb else [])+([f'{tr(l,"Музыка","Music")}: {E(mb)}'] if mb else [])
    return f'<p class="credits">{" · ".join(p)}</p>' if p else ''
def yt_block(i,x,l):
    u=f'https://www.youtube.com/watch?v={i}'; t=E(x['title'])
    return f'''<h2 style="margin-top:40px">{tr(l,"Клип","Video")}</h2><a class="yt" href="{u}" data-id="{i}" data-t="{t}" rel="noopener" target="_blank"><img src="https://i.ytimg.com/vi/{i}/hqdefault.jpg" alt="{tr(l,"Клип на песню","Video for")} «{t}»" width="480" height="360" loading="lazy"><span class="yt-btn" aria-hidden="true"><svg width="28" height="28" viewBox="0 0 16 16"><path d="M4 2l10 6-10 6z" fill="currentColor"/></svg></span></a><p class="muted" style="margin-top:10px"><a href="{u}" rel="noopener" target="_blank">{tr(l,"Открыть на YouTube","Open on YouTube")}</a></p>'''
for slug,x in pages.items():
    a=x['album']; l=x['lang']; path=sp(x); ru=x['ru'] if l=='en' else x
    pair=(x['en'] if l=='ru' else x['ru']); pair=pair if pair and pair['lyrics'] else None
    alts={l:path,'x-default':sp(ru)}
    if pair: alts[pair['lang']]=sp(pair)
    gs=', '.join(x['genres'])
    if l=='ru':
        title=f'«{x["title"]}» — текст песни | PurrRock'
        desc=f'Песня «{x["title"]}» группы PurrRock из альбома «{a["name"]}» ({a["year"]}). {x["desc"]} Читайте текст, слушайте онлайн и берите песню в репертуар.'
    else:
        title=f'“{x["title"]}” — lyrics | PurrRock'
        desc=f'Lyrics of “{x["title"]}”, the English version of “{ru["title"]}” by PurrRock (album “{a["name"]}”, {a["year"]}). Read the lyrics, listen online and sing it.'
    stan=''.join('<p>'+'<br>\n'.join(E(y.strip()) for y in st.split('\n'))+'</p>' for st in x['lyrics'])
    audio=(f'<audio controls preload="none" src="/music/{slug}.mp3"></audio>' if x['mp3'] else f'<p class="muted">{tr(l,"Аудио этой песни появится позже.","Audio for this song is coming later.")}</p>')
    langsw=f'<p class="lang muted">{tr(l,"Язык текста","Language")}: '+(f'<strong>{"RU" if l=="ru" else "EN"}</strong>'+(f' · <a href="{sp(pair)}" hreflang="{pair["lang"]}" lang="{pair["lang"]}">{"English version" if l=="ru" else "Русская версия"}</a>' if pair else ''))+'</p>'
    lb=x.get('lyrics_by') or ru.get('lyrics_by'); mb=x.get('music_by') or ru.get('music_by'); cred=credits(lb,mb,l)
    pic=cover_for(x,a); ytid=ytparse(x.get('youtube')); ytb=yt_block(ytid,x,l) if ytid else ''
    pub=[s for s in songs if s['album'] is a and s['lyrics']]; i=pub.index(ru); pv=pub[i-1] if i>0 else None; nx=pub[i+1] if i<len(pub)-1 else None
    def tgt(s): return sp(s['en']) if l=='en' and s['en'] and s['en']['lyrics'] else sp(s)
    def ttl(s): return s['en']['title'] if l=='en' and s['en'] and s['en']['lyrics'] else s['title']
    pn='<div class="pn">'+(f'<a href="{tgt(pv)}">← {E(ttl(pv))}</a>' if pv else '<span></span>')+(f'<a href="{tgt(nx)}">{E(ttl(nx))} →</a>' if nx else '<span></span>')+'</div>'
    cb=crumbs([(tr(l,'Главная','Home'),'/'),(tr(l,'Песни','Songs'),'/songs/'),(a['name'],f'/albums/{a["slug"]}/'),(x['title'],None)])
    body=cb+f'''<section style="padding-top:20px"><div class="wrap"><div class="song-head">{pic}<div><p class="eyebrow">{tr(l,"Песня","Song")} · <a href="/albums/{a["slug"]}/">{E(a["name"])}</a> · {a["year"]}</p><h1>{E(x["title"])}</h1><p class="lead">{E(x["desc"]) if l=="ru" else E(desc.split("). ")[0]+").")}</p><p>{"".join(f'<span class="tag">{g}</span>' for g in x["genres"])}</p>{cred}{audio}{langsw}</div></div>
{ytb}<h2 style="margin-top:40px">{tr(l,"Текст","Lyrics")}</h2><div class="lyrics" lang="{l}">{stan}</div>
<div class="note" style="margin-top:32px"><h2 style="font-size:24px">{tr(l,"Хотите исполнить эту песню?","Want to perform this song?")}</h2><p>{tr(l,"Петь песни PurrRock можно свободно — с указанием авторов. Нужен минус или аккорды? Напишите нам.","You are welcome to sing PurrRock songs — just credit the authors. Need a backing track or chords? Write to us.")}</p><a class="btn" href="mailto:{EMAIL}?subject={E(x["title"])}">{tr(l,"Написать авторам","Contact the authors")}</a> <a class="btn o" href="/sing/">{tr(l,"Подробнее","Details")}</a></div>{pn}</div></section>'''
    rec={"@type":"MusicRecording","@id":BASE+path+"#song","name":x['title'],"url":BASE+path,"inLanguage":l,"description":desc,"genre":x['genres'],"byArtist":{"@id":BAND_ID},"inAlbum":{"@type":"MusicAlbum","name":a['name'],"url":f"{BASE}/albums/{a['slug']}/"},"datePublished":a['year'],"lyrics":{"@type":"CreativeWork","inLanguage":l,"text":"\n\n".join(x['lyrics'])}}
    if ogp(x)!='/img/og-image.jpg': rec["image"]=BASE+ogp(x)
    comp={**({'lyricist':persons(lb)} if persons(lb) else {}),**({'composer':persons(mb)} if persons(mb) else {})}
    if comp: rec['recordingOf']={"@type":"MusicComposition","name":ru['title'],**comp}
    vid=[{"@type":"VideoObject","name":x['title']+(' — клип' if l=='ru' else ' — video'),"description":desc,"thumbnailUrl":f"https://i.ytimg.com/vi/{ytid}/hqdefault.jpg","uploadDate":x['yt_date'],"embedUrl":f"https://www.youtube.com/embed/{ytid}","contentUrl":f"https://www.youtube.com/watch?v={ytid}"}] if ytid and x.get('yt_date') else []
    if x['mp3']: rec["audio"]={"@type":"AudioObject","name":x['title'],"contentUrl":f"{BASE}/music/{slug}.mp3","encodingFormat":"audio/mpeg"}
    if pair: rec["translationOfWork" if l=='en' else "workTranslation"]={"@id":BASE+sp(pair)+"#song"}
    write(path,page(path,title,desc,body,lang=l,graph=[rec]+vid+[bc_ld([(tr(l,'Главная','Home'),'/'),(tr(l,'Песни','Songs'),'/songs/'),(a['name'],f'/albums/{a["slug"]}/'),(x['title'],path)])],alts=alts,cur='songs',og=ogp(x)))

# ---------- sing ----------
cb=crumbs([('Главная','/'),('Исполнителям',None)])
body=cb+f'''<section style="padding-top:28px"><div class="wrap prose"><h1>Исполнителям: как спеть песни PurrRock</h1><p class="lead">Мы верим, что песня живёт по-настоящему только тогда, когда её поют. PurrRock — это коты, но мы пишем о людях. Если вам приглянулась песня, мы будем счастливы, если вы дадите ей свой голос.</p>
<h2>Вокалистам и блогерам</h2><p>Петь наши песни можно свободно — с указанием авторов. Выберите песню в <a href="/songs/">каталоге</a>, прочитайте текст и послушайте оригинал.</p>
<h2>Нужен минус или аккорды?</h2><p>Напишите нам на <a href="mailto:{EMAIL}">{EMAIL}</a> — мы пришлём материалы, если они сохранились.</p>
<h2>Профессионалам и лейблам</h2><p>Если хотите выпустить песню официально, например на стримингах, давайте обсудим права: мы открыты к диалогу.</p>
<h2>Условия просто</h2><p>Деньги не главное, главное — чтобы музыка звучала. А от доната на корм котам мы тоже не откажемся: <a href="https://boosty.to/2kota" rel="noopener" target="_blank">Boosty</a>.</p>
<div class="actions"><a class="btn" href="mailto:{EMAIL}">Написать авторам</a><a class="btn o" href="/songs/">Выбрать песню</a></div></div></section>'''
write('/sing/',page('/sing/','Исполнителям: как спеть песни PurrRock','Песни PurrRock можно петь свободно, с указанием авторов. Нужен минус или аккорды — напишите. Хотите выпустить песню на стримингах — обсудим права.',body,graph=[{"@type":"WebPage","@id":BASE+"/sing/#page","url":BASE+"/sing/","name":"Исполнителям","about":{"@id":BAND_ID}},bc_ld([('Главная','/'),('Исполнителям','/sing/')])],cur='perf'))

# ---------- about ----------
faq=[('Кто такие PurrRock?','PurrRock — виртуальная рок-группа двух котов, Ниппеля (Nibble) и Пупса (Pips). Группа исполняет авторские песни: рок, хип-хоп, романс и баллады.'),
('Можно ли исполнять песни PurrRock?','Да. Петь песни можно свободно, с указанием авторов. Для официального выпуска на стримингах нужно обсудить права — напишите на '+EMAIL+'.'),
('Где слушать PurrRock?','На сайте у каждой песни есть плеер, а также на Яндекс Музыке, Spotify, VK Музыке, YouTube и SoundCloud.'),
('Какие у группы альбомы?','«Hero Cats» (2024), «Песни из шкафа» (2025), «Диорама» (2025) и «Ультрафиолетовый альбом» (2026, в процессе создания).')]
cb=crumbs([('Главная','/'),('О группе',None)])
body=cb+f'''<section style="padding-top:28px"><div class="wrap"><div class="hero"><div><h1>О группе PurrRock</h1><p class="lead">Истории в шести струнах и одном мурчании. Виртуальная рок-банда из двух котов играет всё, что мурчит в душе.</p></div><div class="frame">{img('about','Ниппель и Пупс — коты группы PurrRock')}</div></div>
<div class="grid wide" style="margin-top:40px"><div class="card"><h3>Ниппель (Nibble)</h3><p>Серебристый Нибелунг с зелёными глазами. Серьёзный, мудрый и рассудительный ветеран сцены.</p></div><div class="card"><h3>Пупс (Pips)</h3><p>Кот окраса такседо с жёлтыми глазами. Шустрый, весёлый, шаловливый и полный энергии.</p></div></div>
<div class="prose"><h2>Альбомы</h2><ul>{''.join(f'<li><a href="/albums/{a["slug"]}/">{E(a["name"])}</a> ({a["year"]}) — {E(a["desc"])}</li>' for a in albums)}</ul><h2>Частые вопросы</h2>{''.join(f'<details><summary>{E(q)}</summary><p>{E(a)}</p></details>' for q,a in faq)}<h2>Контакты</h2><p>Почта: <a href="mailto:{EMAIL}">{EMAIL}</a>. Поддержать проект: <a href="https://boosty.to/2kota" rel="noopener" target="_blank">Boosty</a>.</p></div></div></section>'''
write('/about/',page('/about/','О группе PurrRock: коты Ниппель и Пупс, альбомы, вопросы','PurrRock — виртуальная рок-группа двух котов: Ниппель и Пупс. Альбомы, авторы, где слушать, можно ли исполнять песни — ответы на частые вопросы.',body,og='/img/og-image.jpg',graph=[BAND_LD,{"@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in faq]},bc_ld([('Главная','/'),('О группе','/about/')])],cur='about'))

# ---------- 404, lite, proza ----------
write('/404.html',page('/404.html','Страница не найдена — PurrRock','Такой страницы нет. Вернитесь на главную или откройте каталог песен PurrRock.',f'<section><div class="wrap prose" style="text-align:center"><h1>404</h1><p class="lead" style="margin:0 auto 24px">Кажется, эта страница потерялась в космическом тумане…</p><div class="actions" style="justify-content:center"><a class="btn" href="/">На главную</a><a class="btn o" href="/songs/">Каталог песен</a></div></div></section>',noindex=True))
write('/lite.html','<!doctype html><html lang="ru"><head><meta charset="utf-8"><title>PurrRock — каталог песен</title><meta name="robots" content="noindex,follow"><link rel="canonical" href="https://purrrock.github.io/songs/"><meta http-equiv="refresh" content="0; url=/songs/"></head><body><p>Страница переехала: <a href="/songs/">каталог песен PurrRock</a>.</p></body></html>')
for p in json.load(open(f'{ROOT}/data/proza.json',encoding='utf-8')):
    tt=p['title']; ps=''.join(f'<p>{E(x)}</p>' for x in p['paragraphs']); f=p['file']
    write(f'/proza/{f}',page(f'/proza/{f}',f'{tt} — рассказ | PurrRock',f'Рассказ «{tt}» из цикла рассказов PurrRock.',f'<section><div class="wrap prose"><p class="eyebrow">Рассказ</p><h1>{E(tt)}</h1>{ps}</div></section>',noindex=True))

# ---------- sitemap, robots, llms, manifest, copy ----------
urls=['/','/songs/','/about/','/sing/']+[f'/albums/{a["slug"]}/' for a in albums]+[sp(x) for x in pages.values()]
write('/sitemap.xml','<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+''.join(f'<url><loc>{BASE}{u}</loc><lastmod>{TODAY}</lastmod></url>\n' for u in urls)+'</urlset>\n')
bots=['GPTBot','OAI-SearchBot','ChatGPT-User','ClaudeBot','Claude-SearchBot','PerplexityBot','Google-Extended','YandexAdditional','Applebot-Extended','CCBot']
write('/robots.txt','User-agent: *\nAllow: /\n\n'+''.join(f'User-agent: {b}\nAllow: /\n\n' for b in bots)+f'Sitemap: {BASE}/sitemap.xml\n')
ll=f'# PurrRock\n\n> PurrRock — виртуальная рок-группа двух котов (Ниппель и Пупс). Авторские песни: рок, хип-хоп, романс, баллады. Песни можно исполнять с указанием авторов. Основной автор — Vasil Litvin, часть текстов — Мария Протасова.\n\n## Разделы\n- [Каталог песен]({BASE}/songs/): все песни с текстами и аудио\n- [Исполнителям]({BASE}/sing/): как спеть песни, минусы, аккорды, права\n- [О группе]({BASE}/about/): участники, альбомы, частые вопросы\n\n## Альбомы\n'+''.join(f'- [{a["name"]} ({a["year"]})]({BASE}/albums/{a["slug"]}/): {a["desc"]}\n' for a in albums)+'\n## Песни\n'+''.join(f'- [{x["title"]}]({BASE}{sp(x)}) — {x["album"]["name"]}'+(' (EN)' if x['lang']=='en' else '')+'\n' for x in pages.values())+'\n## Контакты\n'+f'- Почта: {EMAIL}\n'+''.join(f'- {n}: {u}\n' for n,u in SOC)
write('/llms.txt',ll)
write('/site.webmanifest',json.dumps({"name":"PurrRock","short_name":"PurrRock","start_url":"/","display":"standalone","background_color":"#0d0b14","theme_color":"#0d0b14","description":"PurrRock — виртуальная рок-группа котов. Песни, тексты и музыка.","lang":"ru","icons":[{"src":"/android-chrome-192x192.png","sizes":"192x192","type":"image/png"},{"src":"/android-chrome-512x512.png","sizes":"512x512","type":"image/png"}]},ensure_ascii=False,indent=2))
for f in ['.nojekyll','favicon.ico','favicon-16x16.png','favicon-32x32.png','apple-touch-icon.png','android-chrome-192x192.png','android-chrome-512x512.png','googlea2ae34dc62832f88.html','yandex_f09513a04c100980.html']: shutil.copy(f'{ROOT}/static/{f}',f'{OUT}/{f}')
print('pages',len(pages),'songs',len(songs),'urls',len(urls))
