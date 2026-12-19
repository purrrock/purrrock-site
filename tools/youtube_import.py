"""Подтягивает клипы с YouTube-канала PurrRock и записывает их в data/songs.json.
Запуск (нужен интернет):   python3 youtube_import.py            # только показать, что найдено
                           python3 youtube_import.py --apply    # записать в songs.json
Лента канала отдаёт 15 последних видео. Если клипов больше, добавьте остальные в songs.json вручную
(поля "youtube" и "youtube_date") или запустите с --feed-file файл.xml (ленту можно сохранить из плейлиста).
Название видео должно содержать название песни (русское или английское), регистр и знаки не важны."""
import json, re, sys, os, urllib.request
import xml.etree.ElementTree as ET
ROOT=os.path.dirname(os.path.abspath(__file__)); DATA=ROOT+'/data/songs.json'
FEED='https://www.youtube.com/feeds/videos.xml?channel_id=UCFb9xI6ZAXxDlicR2odwWVQ'
args=sys.argv[1:]; apply='--apply' in args; force='--force' in args
if '--feed-file' in args: xml=open(args[args.index('--feed-file')+1],'rb').read()
else: xml=urllib.request.urlopen(urllib.request.Request(FEED,headers={'User-Agent':'Mozilla/5.0'}),timeout=30).read()
ns={'a':'http://www.w3.org/2005/Atom','yt':'http://www.youtube.com/xml/schemas/2015'}
vids=[(e.findtext('a:title',namespaces=ns),e.findtext('yt:videoId',namespaces=ns),e.findtext('a:published',namespaces=ns)[:10]) for e in ET.fromstring(xml).findall('a:entry',ns)]
norm=lambda t: re.sub(r'[\W_]+','',t.lower())
d=json.load(open(DATA,encoding='utf-8')); matched=set(); changed=0
for title,vid,date in vids:
    nt=norm(title); cands=[]
    for s in d['songs']:
        if norm(s['title']) and norm(s['title']) in nt: cands.append((len(norm(s['title'])),s,s))
        if s.get('en') and norm(s['en']['title']) in nt: cands.append((len(norm(s['en']['title'])),s,s['en']))
    if not cands: print('НЕ НАЙДЕНА песня для видео:',title,vid); continue
    cands.sort(key=lambda c:-c[0]); best=[c for c in cands if c[0]==cands[0][0]]
    if len(best)>1: print('НЕОДНОЗНАЧНО:',title,vid,[c[1]['slug'] for c in best]); continue
    _,song,target=best[0]
    if target.get('youtube') and not force: print('уже есть, пропуск:',target['slug'],'<-',title); continue
    target['youtube']=vid; target['youtube_date']=date; changed+=1; print('привязано:',title,'->',target['slug'],vid,date)
print('итого привязано:',changed,'из',len(vids))
if apply and changed: json.dump(d,open(DATA,'w',encoding='utf-8'),ensure_ascii=False,indent=1); print('songs.json обновлён, пересоберите сайт')
elif changed: print('(это пробный запуск, добавьте --apply чтобы записать)')
