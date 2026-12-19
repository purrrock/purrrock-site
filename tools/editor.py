"""Редактор песен PurrRock: правит data/songs.json, копирует обложки и mp3, собирает сайт.
Запуск: python editor.py  (или editor.cmd). Нужен только Python 3.8+ (tkinter входит в состав)."""
import json, os, re, sys, shutil, filecmp, subprocess, threading, queue, traceback
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

TOOLS = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(TOOLS, 'data', 'songs.json')
SETTINGS = os.path.join(TOOLS, 'editor_settings.json')
COVERS = os.path.join(TOOLS, 'images', 'covers')
GENRES = ['Рок', 'Хип-хоп', 'Романс', 'Баллада', 'Блюз', 'Авторская песня']
TR = dict(zip('абвгдеёжзийклмнопрстуфхцчшщъыьэюя',
              ['a','b','v','g','d','e','e','zh','z','i','y','k','l','m','n','o','p','r','s','t','u','f','kh','ts','ch','sh','shch','','y','','e','yu','ya']))


# ---------- чистая логика (без окон) ----------
def slugify(t):
    s = ''.join(TR.get(c, c) for c in t.lower())
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')

def yt_id(v):
    v = (v or '').strip()
    if not v: return ''
    m = re.search(r'(?:v=|youtu\.be/|embed/|shorts/)([\w-]{11})', v) or re.fullmatch(r'([\w-]{11})', v)
    return m.group(1) if m else None

def parse_lyrics(t):
    t = t.replace('\r', '').strip()
    if not t: return None
    return ['\n'.join(l.rstrip() for l in st.strip('\n').split('\n')) for st in re.split(r'\n\s*\n', t) if st.strip()]

def lyrics_text(l): return '\n\n'.join(l or [])

def copy_site(src, dst):
    """Копирует src в dst, не удаляя ничего; .git и music пропускает. Возвращает число изменённых файлов."""
    n = 0
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in ('.git', 'music')]
        rel = os.path.relpath(root, src); td = dst if rel == '.' else os.path.join(dst, rel)
        os.makedirs(td, exist_ok=True)
        for f in files:
            s, t = os.path.join(root, f), os.path.join(td, f)
            if not os.path.exists(t) or not filecmp.cmp(s, t, shallow=False):
                shutil.copyfile(s, t); n += 1
    return n

def python_exe():
    exe = sys.executable
    if os.path.basename(exe).lower() == 'pythonw.exe':
        alt = os.path.join(os.path.dirname(exe), 'python.exe')
        if os.path.exists(alt): return alt
    return exe


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('PurrRock — редактор песен'); self.geometry('1200x900'); self.minsize(1020, 720)
        self.q = queue.Queue(); self.busy = False; self.cur = None; self.cur_album = None; self.loading = False; self.slug_touched = False
        self.settings = {'repo': 'D:\\purrrock.github.io' if os.path.isdir('D:\\purrrock.github.io') else '',
                         'build': os.path.normpath(os.path.join(TOOLS, '..', 'build'))}
        try: self.settings.update(json.load(open(SETTINGS, encoding='utf-8')))
        except Exception: pass
        self.load_data(); self.build_ui(); self.refresh_albums(); self.refresh_list()
        if self.view: self.select_song(self.view[0])
        self.saved_snap = self.snapshot()
        self.protocol('WM_DELETE_WINDOW', self.on_close); self.after(100, self.poll)

    # ---------- данные ----------
    def load_data(self):
        try: d = json.load(open(DATA, encoding='utf-8'))
        except Exception as e:
            messagebox.showerror('Ошибка', f'Не удалось прочитать {DATA}\n{e}'); raise SystemExit(1)
        self.albums = d['albums']; self.songs = d['songs']

    def serialize(self):
        order = {a['slug']: i for i, a in enumerate(self.albums)}
        strip = lambda o: {k: v for k, v in o.items() if not k.startswith('_')}
        songs = []
        for s in sorted(self.songs, key=lambda s: (order.get(s['album'], 99), s.get('no', 0))):
            x = strip(s)
            if x.get('en'): x['en'] = strip(x['en'])
            songs.append(x)
        return {'albums': [strip(a) for a in self.albums], 'songs': songs}

    def snapshot(self): return json.dumps(self.serialize(), ensure_ascii=False, sort_keys=True)

    def save_file(self):
        if not self.apply_current() or not self.apply_album(): return False
        os.makedirs(os.path.dirname(DATA), exist_ok=True)
        if os.path.exists(DATA): shutil.copyfile(DATA, DATA + '.bak')
        json.dump(self.serialize(), open(DATA, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        self.saved_snap = self.snapshot(); self.log(f'Сохранено: {DATA} (копия предыдущей версии: songs.json.bak)')
        return True

    def save_settings(self):
        self.settings['repo'] = self.v_repo.get().strip(); self.settings['build'] = self.v_build.get().strip()
        try: json.dump(self.settings, open(SETTINGS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        except Exception: pass

    # ---------- интерфейс ----------
    def build_ui(self):
        pw = ttk.PanedWindow(self, orient='horizontal')
        left = ttk.Frame(pw, width=300); pw.add(left, weight=0); right = ttk.Frame(pw); pw.add(right, weight=1)
        self.v_search = tk.StringVar(); self.v_search.trace_add('write', lambda *a: self.refresh_list())
        ttk.Label(left, text='Поиск по названию:').pack(anchor='w'); ttk.Entry(left, textvariable=self.v_search).pack(fill='x')
        lf = ttk.Frame(left); lf.pack(fill='both', expand=True, pady=4)
        self.lb = tk.Listbox(lf, exportselection=False, width=38); sb = ttk.Scrollbar(lf, command=self.lb.yview); self.lb.config(yscrollcommand=sb.set)
        self.lb.pack(side='left', fill='both', expand=True); sb.pack(side='right', fill='y'); self.lb.bind('<<ListboxSelect>>', self.on_select)
        bf = ttk.Frame(left); bf.pack(fill='x')
        ttk.Button(bf, text='+ Новая песня', command=self.new_song).pack(side='left'); ttk.Button(bf, text='Удалить песню', command=self.del_song).pack(side='right')

        nb = ttk.Notebook(right); nb.pack(fill='both', expand=True)
        self.tab_song = ttk.Frame(nb, padding=8); self.tab_en = ttk.Frame(nb, padding=8); self.tab_alb = ttk.Frame(nb, padding=8)
        nb.add(self.tab_song, text='Песня'); nb.add(self.tab_en, text='Английская версия'); nb.add(self.tab_alb, text='Альбомы')
        self.build_song_tab(); self.build_en_tab(); self.build_album_tab()

        pf = ttk.LabelFrame(self, text='Каталоги и сборка', padding=6); pf.columnconfigure(1, weight=1)
        self.v_repo = tk.StringVar(value=self.settings['repo']); self.v_build = tk.StringVar(value=self.settings['build'])
        for r, (lab, var) in enumerate((('Репозиторий сайта (там папка music):', self.v_repo), ('Папка для сборки (временная):', self.v_build))):
            ttk.Label(pf, text=lab).grid(row=r, column=0, sticky='w'); ttk.Entry(pf, textvariable=var).grid(row=r, column=1, sticky='ew', padx=6)
            ttk.Button(pf, text='Обзор…', command=lambda v=var: self.pick_dir(v)).grid(row=r, column=2)
        ttk.Label(pf, text='Папка tools (данные, обложки, генератор): ' + TOOLS, foreground='#666').grid(row=2, column=0, columnspan=3, sticky='w', pady=(4, 0))
        bf = ttk.Frame(pf); bf.grid(row=3, column=0, columnspan=3, sticky='w', pady=(6, 0))
        self.v_copy = tk.BooleanVar(value=True)
        ttk.Button(bf, text='Сохранить', command=self.save_file).pack(side='left')
        self.btn_build = ttk.Button(bf, text='Сохранить и собрать сайт', command=self.start_build); self.btn_build.pack(side='left', padx=8)
        ttk.Checkbutton(bf, text='после сборки скопировать в репозиторий', variable=self.v_copy).pack(side='left')
        ttk.Button(bf, text='Открыть репозиторий', command=self.open_repo).pack(side='left', padx=8)
        lg = ttk.Frame(self)
        self.txt_log = tk.Text(lg, height=8, state='disabled', background='#101018', foreground='#d8d8e8', wrap='word')
        s2 = ttk.Scrollbar(lg, command=self.txt_log.yview); self.txt_log.config(yscrollcommand=s2.set); self.txt_log.pack(side='left', fill='both', expand=True); s2.pack(side='right', fill='y')
        lg.pack(side='bottom', fill='x', padx=8, pady=(0, 8)); pf.pack(side='bottom', fill='x', padx=8, pady=4); pw.pack(fill='both', expand=True, padx=8, pady=(8, 4))

    def field(self, f, r, label, w, **kw):
        ttk.Label(f, text=label).grid(row=r, column=0, sticky='nw', pady=3, padx=(0, 8)); w.grid(row=r, column=1, sticky='ew', pady=3, **kw)

    def build_song_tab(self):
        f = self.tab_song; f.columnconfigure(1, weight=1); f.rowconfigure(10, weight=1)
        self.v_title = tk.StringVar(); self.v_slug = tk.StringVar(); self.v_unlock = tk.BooleanVar(); self.v_album = tk.StringVar()
        self.v_no = tk.StringVar(); self.v_desc = tk.StringVar(); self.v_other = tk.StringVar(); self.v_yt = tk.StringVar(); self.v_ytd = tk.StringVar()
        self.v_cover = tk.StringVar(); self.v_mp3 = tk.StringVar(); self.v_lyr_by = tk.StringVar(); self.v_mus_by = tk.StringVar(); self.g_vars = {g: tk.BooleanVar() for g in GENRES}
        self.v_title.trace_add('write', self.on_title)
        self.field(f, 0, 'Название:', ttk.Entry(f, textvariable=self.v_title))
        sf = ttk.Frame(f); sf.columnconfigure(0, weight=1); self.e_slug = ttk.Entry(sf, textvariable=self.v_slug); self.e_slug.grid(row=0, column=0, sticky='ew')
        self.e_slug.bind('<Key>', lambda e: setattr(self, 'slug_touched', True)); self.e_slug.bind('<FocusOut>', lambda e: self.refresh_status())
        self.c_unlock = ttk.Checkbutton(sf, text='изменить адрес (сменится URL!)', variable=self.v_unlock, command=self.update_slug_state); self.c_unlock.grid(row=0, column=1, padx=6)
        self.field(f, 1, 'Адрес (латиница):', sf)
        af = ttk.Frame(f); self.cb_album = ttk.Combobox(af, textvariable=self.v_album, state='readonly', width=34); self.cb_album.pack(side='left')
        ttk.Label(af, text='   № в альбоме:').pack(side='left'); ttk.Spinbox(af, from_=1, to=99, width=5, textvariable=self.v_no).pack(side='left')
        self.field(f, 2, 'Альбом:', af)
        self.field(f, 3, 'Описание:', ttk.Entry(f, textvariable=self.v_desc))
        au = ttk.Frame(f); ttk.Label(au, text='текста:').pack(side='left'); ttk.Entry(au, textvariable=self.v_lyr_by, width=24).pack(side='left', padx=(4, 14))
        ttk.Label(au, text='музыки:').pack(side='left'); ttk.Entry(au, textvariable=self.v_mus_by, width=24).pack(side='left', padx=4)
        ttk.Label(au, text='(необязательно)', foreground='#666').pack(side='left', padx=6)
        self.field(f, 4, 'Авторы:', au)
        gf = ttk.Frame(f); g1 = ttk.Frame(gf); g1.pack(anchor='w'); g2 = ttk.Frame(gf); g2.pack(anchor='w', pady=(3, 0))
        for g in GENRES: ttk.Checkbutton(g1, text=g, variable=self.g_vars[g]).pack(side='left', padx=(0, 8))
        ttk.Label(g2, text='другое (через запятую):').pack(side='left'); ttk.Entry(g2, textvariable=self.v_other, width=30).pack(side='left', padx=6)
        self.field(f, 5, 'Жанры:', gf)
        cf = ttk.Frame(f); ttk.Label(cf, textvariable=self.v_cover, width=44).pack(side='left')
        ttk.Button(cf, text='Выбрать файл…', command=self.pick_song_cover).pack(side='left'); ttk.Button(cf, text='Убрать', command=self.clear_song_cover).pack(side='left', padx=6)
        self.field(f, 6, 'Обложка:', cf)
        mf = ttk.Frame(f); ttk.Label(mf, textvariable=self.v_mp3, width=44).pack(side='left'); ttk.Button(mf, text='Выбрать mp3…', command=lambda: self.pick_mp3(False)).pack(side='left')
        self.field(f, 7, 'Музыка (mp3):', mf)
        yf = ttk.Frame(f); ttk.Entry(yf, textvariable=self.v_yt, width=34).pack(side='left'); ttk.Label(yf, text='   дата (ГГГГ-ММ-ДД):').pack(side='left'); ttk.Entry(yf, textvariable=self.v_ytd, width=12).pack(side='left')
        self.field(f, 8, 'Клип YouTube:', yf)
        ttk.Label(f, text='Текст песни (строфы разделяйте пустой строкой; пусто = «Скоро»):').grid(row=9, column=0, columnspan=2, sticky='w', pady=(8, 2))
        tf = ttk.Frame(f); tf.grid(row=10, column=0, columnspan=2, sticky='nsew'); self.t_lyr = tk.Text(tf, wrap='word', undo=True, font=('TkDefaultFont', 11))
        s = ttk.Scrollbar(tf, command=self.t_lyr.yview); self.t_lyr.config(yscrollcommand=s.set); self.t_lyr.pack(side='left', fill='both', expand=True); s.pack(side='right', fill='y')

    def build_en_tab(self):
        f = self.tab_en; f.columnconfigure(1, weight=1); f.rowconfigure(6, weight=1)
        self.v_has_en = tk.BooleanVar(); self.v_en_title = tk.StringVar(); self.v_en_slug = tk.StringVar(); self.v_en_yt = tk.StringVar(); self.v_en_ytd = tk.StringVar(); self.v_en_mp3 = tk.StringVar(); self.v_en_lyr_by = tk.StringVar()
        ttk.Checkbutton(f, text='У песни есть английская версия', variable=self.v_has_en, command=self.on_has_en).grid(row=0, column=0, columnspan=2, sticky='w', pady=(0, 6))
        self.field(f, 1, 'Название (EN):', ttk.Entry(f, textvariable=self.v_en_title)); self.field(f, 2, 'Адрес (латиница):', ttk.Entry(f, textvariable=self.v_en_slug))
        mf = ttk.Frame(f); ttk.Label(mf, textvariable=self.v_en_mp3, width=44).pack(side='left'); ttk.Button(mf, text='Выбрать mp3…', command=lambda: self.pick_mp3(True)).pack(side='left')
        self.field(f, 3, 'Музыка (mp3):', mf)
        yf = ttk.Frame(f); ttk.Entry(yf, textvariable=self.v_en_yt, width=34).pack(side='left'); ttk.Label(yf, text='   дата (ГГГГ-ММ-ДД):').pack(side='left'); ttk.Entry(yf, textvariable=self.v_en_ytd, width=12).pack(side='left')
        self.field(f, 4, 'Клип YouTube:', yf)
        self.field(f, 5, 'Автор текста / перевода (если отличается от русского):', ttk.Entry(f, textvariable=self.v_en_lyr_by))
        tf = ttk.Frame(f); tf.grid(row=6, column=0, columnspan=2, sticky='nsew', pady=(8, 0)); self.t_en = tk.Text(tf, wrap='word', undo=True, font=('TkDefaultFont', 11))
        s = ttk.Scrollbar(tf, command=self.t_en.yview); self.t_en.config(yscrollcommand=s.set); self.t_en.pack(side='left', fill='both', expand=True); s.pack(side='right', fill='y')

    def build_album_tab(self):
        f = self.tab_alb; f.columnconfigure(1, weight=1)
        lf = ttk.Frame(f); lf.grid(row=0, column=0, sticky='n', padx=(0, 14))
        self.lb_alb = tk.Listbox(lf, exportselection=False, width=30, height=12); self.lb_alb.pack(); self.lb_alb.bind('<<ListboxSelect>>', self.on_album_select)
        ttk.Button(lf, text='+ Новый альбом', command=self.new_album).pack(fill='x', pady=(6, 0)); ttk.Button(lf, text='Удалить альбом', command=self.del_album).pack(fill='x', pady=2)
        rf = ttk.Frame(f); rf.grid(row=0, column=1, sticky='nsew'); rf.columnconfigure(1, weight=1)
        self.a_name = tk.StringVar(); self.a_year = tk.StringVar(); self.a_slug = tk.StringVar(); self.a_hue = tk.StringVar(); self.a_desc = tk.StringVar(); self.a_cover = tk.StringVar()
        ttk.Label(rf, text='Порядок альбомов в списке слева совпадает с порядком на сайте. Выберите альбом, измените поля и нажмите «Применить».', foreground='#666', wraplength=520, justify='left').grid(row=0, column=0, columnspan=2, sticky='w', pady=(0, 8))
        self.e_aslug = ttk.Entry(rf, textvariable=self.a_slug)
        rows = (('Название:', ttk.Entry(rf, textvariable=self.a_name)), ('Год:', ttk.Entry(rf, textvariable=self.a_year, width=8)), ('Адрес (латиница):', self.e_aslug),
                ('Оттенок плитки (0-360):', ttk.Spinbox(rf, from_=0, to=360, width=6, textvariable=self.a_hue)), ('Описание:', ttk.Entry(rf, textvariable=self.a_desc)))
        for r, (lab, w) in enumerate(rows, start=1):
            ttk.Label(rf, text=lab).grid(row=r, column=0, sticky='w', pady=3, padx=(0, 10)); w.grid(row=r, column=1, sticky='w' if r in (2, 4) else 'ew', pady=3)
        ttk.Label(rf, text='Обложка:').grid(row=6, column=0, sticky='nw', pady=(8, 3), padx=(0, 10))
        cf = ttk.Frame(rf); cf.grid(row=6, column=1, sticky='w', pady=(8, 3)); ttk.Label(cf, textvariable=self.a_cover).pack(anchor='w')
        bf = ttk.Frame(cf); bf.pack(anchor='w', pady=4); ttk.Button(bf, text='Выбрать / заменить картинку…', command=self.pick_album_cover).pack(side='left'); ttk.Button(bf, text='Убрать', command=self.clear_album_cover).pack(side='left', padx=6)
        ttk.Label(cf, text='Лучше квадрат от 1200x1200 (JPG, PNG или WebP). Без картинки показывается цветная плитка.', foreground='#666', wraplength=420, justify='left').pack(anchor='w')
        ttk.Button(rf, text='Применить изменения альбома', command=self.apply_album).grid(row=7, column=1, sticky='w', pady=12)

    # ---------- журнал, диалоги ----------
    def log(self, text):
        self.txt_log.config(state='normal'); self.txt_log.insert('end', text + '\n'); self.txt_log.see('end'); self.txt_log.config(state='disabled')

    def pick_dir(self, var):
        d = filedialog.askdirectory(initialdir=var.get() or None)
        if d: var.set(os.path.normpath(d)); self.save_settings()

    def open_repo(self):
        p = self.v_repo.get().strip()
        if not os.path.isdir(p): return messagebox.showinfo('Репозиторий', 'Сначала укажите каталог репозитория.')
        try: os.startfile(p)
        except AttributeError: subprocess.Popen(['xdg-open', p])

    # ---------- список песен ----------
    def album_of(self, slug): return next((a for a in self.albums if a['slug'] == slug), None)

    def refresh_list(self):
        q = self.v_search.get().strip().lower(); order = {a['slug']: i for i, a in enumerate(self.albums)}
        self.view = [s for s in sorted(self.songs, key=lambda s: (order.get(s['album'], 99), s.get('no', 0))) if q in (s.get('title') or '').lower() or q in (s.get('en') or {}).get('title', '').lower()]
        self.lb.delete(0, 'end')
        for s in self.view:
            a = self.album_of(s['album']); self.lb.insert('end', f"{(a['name'] if a else '?')[:16]} · {s.get('no', 0)}. {s.get('title') or '(без названия)'}")
        if self.cur in self.view: self.lb.selection_set(self.view.index(self.cur)); self.lb.see(self.view.index(self.cur))

    def on_select(self, e):
        sel = self.lb.curselection()
        if not sel: return
        s = self.view[sel[0]]
        if s is self.cur: return
        if not self.apply_current():
            if self.cur in self.view: self.lb.selection_clear(0, 'end'); self.lb.selection_set(self.view.index(self.cur))
            return
        self.cur = s; self.populate(s); self.refresh_list()

    def select_song(self, s): self.cur = s; self.populate(s); self.refresh_list()

    def new_song(self):
        if not self.apply_current(): return
        alb = self.album_by_label.get(self.v_album.get()) or self.albums[0]
        n = max([x.get('no', 0) for x in self.songs if x['album'] == alb['slug']] + [0]) + 1
        s = {'slug': '', 'title': '', 'desc': '', 'album': alb['slug'], 'no': n, 'genres': [], 'lyrics': None, 'en': None, '_new': True}
        self.songs.append(s); self.v_search.set(''); self.select_song(s)

    def del_song(self):
        s = self.cur
        if not s: return
        if not messagebox.askyesno('Удалить песню', f"Удалить «{s.get('title') or 'без названия'}» из каталога?\n(Файлы mp3 и обложек останутся на диске.)"): return
        self.songs.remove(s); self.cur = None; self.refresh_list()
        if self.view: self.select_song(self.view[0])

    # ---------- форма: данные -> поля ----------
    def update_slug_state(self):
        s = self.cur; ok = bool(s and (s.get('_new') or self.v_unlock.get()))
        self.e_slug.config(state='normal' if ok else 'disabled'); self.c_unlock.config(state='disabled' if (s and s.get('_new')) else 'normal')

    def populate(self, s):
        self.loading = True; self.slug_touched = bool(s.get('slug')); self.v_unlock.set(False)
        self.v_title.set(s.get('title', '')); self.v_slug.set(s.get('slug', '')); self.v_no.set(str(s.get('no', 1))); self.v_desc.set(s.get('desc', ''))
        self.cb_album.config(values=list(self.album_by_label)); a = self.album_of(s['album']); self.v_album.set(self.label(a) if a else '')
        gs = s.get('genres') or []
        for g in GENRES: self.g_vars[g].set(g in gs)
        self.v_other.set(', '.join(g for g in gs if g not in GENRES)); self.v_yt.set(s.get('youtube', '')); self.v_ytd.set(s.get('youtube_date', '')); self.v_lyr_by.set(s.get('lyrics_by', '')); self.v_mus_by.set(s.get('music_by', ''))
        self.t_lyr.delete('1.0', 'end'); self.t_lyr.insert('1.0', lyrics_text(s.get('lyrics')))
        en = s.get('en'); self.v_has_en.set(bool(en)); en = en or {}
        self.v_en_title.set(en.get('title', '')); self.v_en_slug.set(en.get('slug', '')); self.v_en_yt.set(en.get('youtube', '')); self.v_en_ytd.set(en.get('youtube_date', '')); self.v_en_lyr_by.set(en.get('lyrics_by', ''))
        self.t_en.delete('1.0', 'end'); self.t_en.insert('1.0', lyrics_text(en.get('lyrics')))
        self.loading = False; self.update_slug_state(); self.refresh_status()

    def refresh_status(self):
        s = self.cur
        if not s: return
        self.v_cover.set(f"images/covers/{s['cover']}.*" if s.get('cover') else 'нет (будет обложка альбома или плитка)')
        repo = self.v_repo.get().strip()
        def st(slug):
            if not slug: return 'сначала укажите адрес'
            return f'✓ music/{slug}.mp3 есть' if os.path.exists(os.path.join(repo, 'music', slug + '.mp3')) else f'файла music/{slug}.mp3 нет'
        self.v_mp3.set(st(self.v_slug.get().strip())); self.v_en_mp3.set(st(self.v_en_slug.get().strip()))

    def on_title(self, *a):
        if self.loading or not self.cur: return
        if self.cur.get('_new') and not self.slug_touched: self.v_slug.set(slugify(self.v_title.get()))

    def on_has_en(self):
        if self.v_has_en.get() and not self.v_en_slug.get().strip() and self.v_slug.get().strip(): self.v_en_slug.set(self.v_slug.get().strip() + '_en')

    # ---------- форма: поля -> данные ----------
    def all_slugs(self, skip):
        r = set()
        for x in self.songs:
            if x is not skip: r.add(x['slug']); r |= {x['en']['slug']} if x.get('en') else set()
        return r

    def apply_current(self):
        s = self.cur
        if s is None: return True
        title = self.v_title.get().strip(); slug = self.v_slug.get().strip() if (s.get('_new') or self.v_unlock.get()) else s['slug']
        def bad(msg): messagebox.showwarning('Проверьте поля', msg); return False
        if not title: return bad('Заполните название песни (или удалите песню).')
        if not re.fullmatch(r'[a-z0-9_-]+', slug): return bad('Адрес должен состоять из латинских букв, цифр, «-» и «_».')
        used = self.all_slugs(s)
        if slug in used: return bad(f'Адрес «{slug}» уже занят другой песней.')
        try: no = int(self.v_no.get()); assert no >= 1
        except Exception: return bad('Номер в альбоме должен быть целым числом от 1.')
        alb = self.album_by_label.get(self.v_album.get())
        if not alb: return bad('Выберите альбом.')
        yt = yt_id(self.v_yt.get()); yd = self.v_ytd.get().strip()
        if yt is None: return bad('Не удалось распознать ссылку на YouTube (нужна ссылка или 11-значный ID).')
        if yd and not re.fullmatch(r'\d{4}-\d{2}-\d{2}', yd): return bad('Дата клипа должна быть в формате ГГГГ-ММ-ДД.')
        en = None
        if self.v_has_en.get():
            es = self.v_en_slug.get().strip(); et = self.v_en_title.get().strip(); eyt = yt_id(self.v_en_yt.get()); eyd = self.v_en_ytd.get().strip()
            if not et: return bad('Заполните английское название или снимите галочку про английскую версию.')
            if not re.fullmatch(r'[a-z0-9_-]+', es): return bad('Английский адрес: только латиница, цифры, «-» и «_».')
            if es == slug or es in used: return bad(f'Английский адрес «{es}» уже занят.')
            if eyt is None: return bad('Не удалось распознать ссылку на YouTube у английской версии.')
            if eyd and not re.fullmatch(r'\d{4}-\d{2}-\d{2}', eyd): return bad('Дата английского клипа: формат ГГГГ-ММ-ДД.')
            en = dict(s.get('en') or {}); en.update(slug=es, title=et, lyrics=parse_lyrics(self.t_en.get('1.0', 'end')))
            for k, v in (('youtube', eyt), ('youtube_date', eyd), ('lyrics_by', self.v_en_lyr_by.get().strip())):
                if v: en[k] = v
                else: en.pop(k, None)
        genres = [g for g in GENRES if self.g_vars[g].get()] + [x.strip() for x in self.v_other.get().split(',') if x.strip()]
        s.update(title=title, slug=slug, album=alb['slug'], no=no, desc=self.v_desc.get().strip(), genres=genres or ['Авторская песня'],
                 lyrics=parse_lyrics(self.t_lyr.get('1.0', 'end')), en=en); s.pop('_new', None)
        for k, v in (('youtube', yt), ('youtube_date', yd), ('lyrics_by', self.v_lyr_by.get().strip()), ('music_by', self.v_mus_by.get().strip())):
            if v: s[k] = v
            else: s.pop(k, None)
        self.update_slug_state(); self.refresh_list()
        return True

    # ---------- файлы: обложки и mp3 ----------
    def put_cover(self, name):
        p = filedialog.askopenfilename(title='Выберите картинку обложки', filetypes=[('Картинки', '*.jpg *.jpeg *.png *.webp')])
        if not p: return False
        os.makedirs(COVERS, exist_ok=True)
        for ext in ('jpg', 'jpeg', 'png', 'webp'):
            old = os.path.join(COVERS, f'{name}.{ext}')
            if os.path.exists(old): os.remove(old)
        shutil.copyfile(p, os.path.join(COVERS, name + os.path.splitext(p)[1].lower())); self.log(f'Обложка скопирована в images/covers/{name}{os.path.splitext(p)[1].lower()}'); return True

    def pick_song_cover(self):
        if not self.apply_current() or not self.cur: return
        if self.put_cover(self.cur['slug']): self.cur['cover'] = self.cur['slug']; self.refresh_status()

    def clear_song_cover(self):
        if self.cur: self.cur.pop('cover', None); self.refresh_status()

    def pick_mp3(self, en):
        if not self.apply_current() or not self.cur: return
        slug = (self.cur.get('en') or {}).get('slug') if en else self.cur['slug']
        if not slug: return messagebox.showinfo('mp3', 'Сначала включите английскую версию и заполните её поля.' if en else 'Сначала заполните адрес.')
        repo = self.v_repo.get().strip()
        if not os.path.isdir(repo): return messagebox.showinfo('mp3', 'Укажите каталог репозитория внизу окна.')
        p = filedialog.askopenfilename(title='Выберите mp3', filetypes=[('MP3', '*.mp3')])
        if not p: return
        dst = os.path.join(repo, 'music', slug + '.mp3'); os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.exists(dst) and not messagebox.askyesno('mp3', f'music/{slug}.mp3 уже есть. Заменить?'): return
        shutil.copyfile(p, dst); self.log(f'mp3 скопирован: {dst}'); self.refresh_status()

    # ---------- альбомы ----------
    def label(self, a): return f"{a['name']} ({a['year']})"

    def refresh_albums(self):
        self.album_by_label = {self.label(a): a for a in self.albums}; self.cb_album.config(values=list(self.album_by_label))
        self.lb_alb.delete(0, 'end')
        for a in self.albums: self.lb_alb.insert('end', self.label(a))
        if self.cur_album in self.albums: self.lb_alb.selection_set(self.albums.index(self.cur_album))
        elif self.albums and not self.cur_album: self.cur_album = self.albums[0]; self.lb_alb.selection_set(0); self.fill_album()

    def fill_album(self):
        a = self.cur_album
        if not a: return
        self.a_name.set(a['name']); self.a_year.set(a['year']); self.a_slug.set(a['slug']); self.a_hue.set(str(a.get('hue', 200))); self.a_desc.set(a.get('desc', ''))
        self.a_cover.set(('текущая: images/covers/' + a['cover'] + '.*') if a.get('cover') else 'сейчас: нет (цветная плитка)'); self.e_aslug.config(state='normal' if a.get('_new') else 'disabled')

    def on_album_select(self, e):
        sel = self.lb_alb.curselection()
        if not sel or self.albums[sel[0]] is self.cur_album: return
        if not self.apply_album(): self.lb_alb.selection_clear(0, 'end'); self.lb_alb.selection_set(self.albums.index(self.cur_album)); return
        self.cur_album = self.albums[sel[0]]; self.fill_album()

    def apply_album(self):
        a = self.cur_album
        if not a: return True
        name, year, slug = self.a_name.get().strip(), self.a_year.get().strip(), self.a_slug.get().strip()
        bad = lambda m: (messagebox.showwarning('Проверьте поля альбома', m), False)[1]
        if not name: return bad('Заполните название альбома.')
        if not re.fullmatch(r'\d{4}', year): return bad('Год: четыре цифры.')
        if not re.fullmatch(r'[a-z0-9-]+', slug): return bad('Адрес альбома: латиница, цифры и «-».')
        if any(x is not a and x['slug'] == slug for x in self.albums): return bad('Такой адрес альбома уже есть.')
        try: hue = int(self.a_hue.get()); assert 0 <= hue <= 360
        except Exception: return bad('Оттенок: число от 0 до 360.')
        a.update(name=name, year=year, slug=slug, hue=hue, desc=self.a_desc.get().strip()); a.pop('_new', None)
        sel = self.lb_alb.curselection(); self.refresh_albums(); self.refresh_list(); return True

    def new_album(self):
        if not self.apply_album(): return
        a = {'name': 'Новый альбом', 'year': __import__('datetime').date.today().strftime('%Y'), 'slug': 'novyy-albom', 'hue': 200, 'desc': '', '_new': True}
        n = 2
        while any(x['slug'] == a['slug'] for x in self.albums): a['slug'] = f'novyy-albom-{n}'; n += 1
        self.albums.insert(0, a); self.cur_album = a; self.refresh_albums(); self.lb_alb.selection_clear(0, 'end'); self.lb_alb.selection_set(0); self.fill_album()

    def del_album(self):
        a = self.cur_album
        if not a: return
        if any(s['album'] == a['slug'] for s in self.songs): return messagebox.showinfo('Альбом', 'В альбоме есть песни. Сначала перенесите или удалите их.')
        if not messagebox.askyesno('Удалить альбом', f"Удалить альбом «{a['name']}»?"): return
        self.albums.remove(a); self.cur_album = None; self.refresh_albums(); self.refresh_list()

    def pick_album_cover(self):
        if not self.apply_album() or not self.cur_album: return
        if self.put_cover(self.cur_album['slug']): self.cur_album['cover'] = self.cur_album['slug']; self.fill_album()

    def clear_album_cover(self):
        if self.cur_album: self.cur_album.pop('cover', None); self.fill_album()

    # ---------- сборка ----------
    def start_build(self):
        if self.busy: return
        repo, out = self.v_repo.get().strip(), self.v_build.get().strip()
        if not os.path.isdir(os.path.join(repo, 'music')): return messagebox.showwarning('Каталоги', 'Укажите каталог репозитория: в нём должна быть папка music.')
        if not out or os.path.normcase(os.path.abspath(out)) == os.path.normcase(os.path.abspath(repo)):
            return messagebox.showwarning('Каталоги', 'Папка сборки должна быть отдельной временной папкой, не репозиторием.')
        if not self.save_file(): return
        self.save_settings(); self.busy = True; self.btn_build.config(state='disabled')
        threading.Thread(target=self.job, args=(repo, out, self.v_copy.get()), daemon=True).start()

    def run(self, cmd, env):
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, cwd=TOOLS, creationflags=0x08000000 if os.name == 'nt' else 0)
        for line in iter(p.stdout.readline, b''): self.q.put(('log', line.decode('utf-8', 'replace').rstrip()))
        return p.wait()

    def job(self, repo, out, copy):
        put = lambda t: self.q.put(('log', t)); py = python_exe()
        env = dict(os.environ, PYTHONUTF8='1', PYTHONIOENCODING='utf-8', MUSIC_DIR=os.path.join(repo, 'music'), OUT=out)
        try:
            if self.run([py, '-c', 'import PIL'], env) != 0:
                put('Устанавливаю Pillow (нужна для картинок)…')
                if self.run([py, '-m', 'pip', 'install', 'pillow'], env) != 0: return put('ОШИБКА: не удалось установить Pillow.')
            put('=== Сборка сайта ===')
            if self.run([py, os.path.join(TOOLS, 'build.py')], env) != 0: return put('ОШИБКА СБОРКИ. Копирование не выполнялось.')
            put('=== Проверка ==='); self.run([py, os.path.join(TOOLS, 'check.py'), out, os.path.join(repo, 'music')], env)
            if not os.path.exists(os.path.join(out, 'index.html')): return put('ОШИБКА: сборка не создала index.html.')
            if copy:
                put('=== Копирование в репозиторий ==='); put(f'Изменено файлов: {copy_site(out, repo)}')
                put('=== git status ===')
                try: self.run(['git', '-C', repo, 'status', '--short'], env)
                except FileNotFoundError: put('(git не найден в PATH, пропускаю)')
                put('Готово. Теперь в репозитории: git add -A, git commit, git push.')
            else: put(f'Готово. Сайт собран в {out}')
        except FileNotFoundError as e: put(f'Не найден запуск: {e}')
        except Exception: put(traceback.format_exc())
        finally: self.q.put(('done', ''))

    def poll(self):
        try:
            while True:
                k, t = self.q.get_nowait()
                if k == 'log': self.log(t)
                else: self.busy = False; self.btn_build.config(state='normal'); self.refresh_status()
        except queue.Empty: pass
        self.after(100, self.poll)

    def on_close(self):
        self.save_settings()
        try: self.apply_current(); self.apply_album()
        except Exception: pass
        if self.snapshot() != self.saved_snap:
            r = messagebox.askyesnocancel('Выход', 'Есть несохранённые изменения. Сохранить?')
            if r is None: return
            if r and not self.save_file(): return
        self.destroy()


def main():
    try: App().mainloop()
    except SystemExit: pass
    except Exception:
        try: messagebox.showerror('Ошибка', traceback.format_exc())
        except Exception: print(traceback.format_exc())

if __name__ == '__main__': main()
