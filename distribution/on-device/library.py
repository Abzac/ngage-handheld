"""Offline TF-1 game library for the RG35XXSP Apps menu."""
import ctypes
import json
import os
from pathlib import Path
import select
import struct
import time
from concurrent.futures import ThreadPoolExecutor
import hashlib
import subprocess
import sys
from functools import lru_cache

from PIL import Image, ImageDraw

SETUP = Path(__file__).resolve().parent
ROOT = Path('/mnt/mmc/N-Gage')
LIBRARY = ROOT.parent / 'Roms/N-Gage'
sys.path[:0]=[str(SETUP/'ui'),str(SETUP),str(ROOT/'settings')]
from gamefiles import archive_game, backup_game, latest_backup, restore_game, removed_games, restore_archived
from control import activity_lock, game_active, atomic_write, config_value, update_values
import menu as platform_menu
from menu import Screen, font, input_device, sdl2

BUTTONS = {304:'A', 305:'B', 306:'Y', 307:'X', 310:'SELECT', 311:'START', 312:'M'}
EVENT = struct.Struct('@llHHi')
NAV = {'left':-1, 'right':1, 'up':-3, 'down':3}
PREFS = ROOT / 'settings/library.json'
SETTINGS = ('language','frame','platform','setup','import','tile','trash')
FRAMES = (None,'Classic','Neutral','QD-Copper','QD-Silver')

def current_frame():
    state=ROOT/'appearance/session.cfg'
    if config_value(state,'input_overlay_enable')=='false':
        return None
    preset=config_value(state,'input_overlay')
    return Path(preset).stem if preset else 'QD-Silver'

def apply_frame(frame):
    values={'input_overlay_enable':'true' if frame else 'false'}
    if frame:
        preset=ROOT/'appearance/frames'/(frame+'.cfg')
        if not preset.is_file() or not preset.with_suffix('.png').is_file():
            raise FileNotFoundError(preset)
        values['input_overlay']=str(preset)
    update_values(ROOT/'appearance/session.cfg',values)


sys.path.insert(0,str(ROOT/'library'))
from library_scan import cover_path, discover, title as game_title

def cards():
    return discover(LIBRARY)


THUMBS = SETUP/'.thumbnails'
workers = ThreadPoolExecutor(max_workers=1)
checks = ThreadPoolExecutor(max_workers=1)

@lru_cache(maxsize=128)
def cover_task(path,size,stamp,length):
    return workers.submit(load_cover,path,size,stamp,length)

def load_cover(path,size,stamp,length):
    key=hashlib.sha256(f'{path}:{stamp}:{length}:{size}'.encode()).hexdigest()
    cached=THUMBS/(key+'.png')
    try:
        with Image.open(cached) as source:return source.convert('RGBA')
    except (OSError,ValueError):pass
    try:
        with Image.open(path) as source:
            image=source.convert('RGBA')
        image.thumbnail(size,getattr(Image,'Resampling',Image).LANCZOS)
    except (OSError,ValueError):return None
    try:
        THUMBS.mkdir(exist_ok=True)
        temp=cached.with_suffix(f'.{os.getpid()}.tmp')
        image.save(temp,format='PNG');os.replace(temp,cached)
    except OSError:pass
    return image

def request_cover(path,size):
    try:info=path.stat()
    except OSError:return None
    return cover_task(path,size,info.st_mtime_ns,info.st_size)

def tile_state():
    manager=ROOT/'Menu/manage.py'
    if manager.is_file():
        result=subprocess.run([sys.executable,'-B',str(manager),'state'],capture_output=True,text=True)
        if result.returncode==0 and result.stdout.strip() in ('installed','absent'):return result.stdout.strip()
    return 'unavailable'


class Library:
    def __init__(self):
        try:
            self.prefs = json.loads(PREFS.read_text(encoding='utf8'))
        except (FileNotFoundError, ValueError):
            self.prefs = {}
        self.tile_check=checks.submit(tile_state)
        self.index = 0
        self.page = 'games'
        self.row = 0
        self.notice = ''
        self.refresh()

    def refresh(self):
        old = self.card
        self.games = cards()
        self.artwork = {game:cover_path(game) for game in self.games}
        self.index = self.games.index(old) if old in self.games else min(self.index, max(0,len(self.games)-1))


    @property
    def card(self):
        games = getattr(self,'games',[])
        return games[self.index] if games else None

    @property
    def grid(self):
        return self.prefs.get('view','grid') == 'grid'

    def lang(self,en,ru):
        return ru if self.prefs.get('language')=='ru' else en

    def save(self):
        atomic_write(PREFS,json.dumps(self.prefs,ensure_ascii=False))

    def engine(self):
        return self.prefs.get('cores',{}).get(self.card.name,self.prefs.get('cores',{}).get(game_title(self.card)+'.mmc','eka2l1')) if self.card else 'eka2l1'

    def handle(self,key):
        if self.page=='games' and key in (*NAV,'SELECT','START','M'):self.scroll_card=None
        if self.notice:
            if key in ('A','B','M'): self.notice=''
            return
        if self.page=='trash':
            if key in ('B','M'):
                self.page='settings';self.row=SETTINGS.index('trash')
            elif self.removed and key in ('up','down'):
                self.row=(self.row+(1 if key=='down' else -1))%len(self.removed)
            elif self.removed and key=='A':
                self.archived=self.removed[self.row]
                self.page='confirm_return';self.row=0
            return
        if self.page=='confirm_return':
            if key in ('up','down'):self.row=1-self.row
            if key in ('B','M','A'):
                restore=key=='A' and self.row==1
                self.page='trash';self.row=0
                if restore:
                    with activity_lock(ROOT):
                        if game_active():raise ValueError(self.lang('Close the running game first.','Сначала закройте игру.'))
                        restore_archived(self.archived,LIBRARY)
                        self.refresh()
                        self.removed=removed_games(LIBRARY)
            return
        if self.page in ('manage','confirm_game','confirm_backup','confirm_restore'):
            if key in ('B','M'):
                self.page='games' if self.page=='manage' else 'manage'
                self.row=0
            elif key in ('up','down'):
                count=4 if self.page=='manage' else 2
                self.row=(self.row+(1 if key=='down' else -1))%count
            elif key=='A':
                if self.row==0:
                    self.page='games' if self.page=='manage' else 'manage'
                elif self.page=='manage':
                    self.page=('confirm_backup','confirm_restore','confirm_game')[self.row-1]
                    if self.page=='confirm_restore':
                        self.snapshot=latest_backup(self.card,ROOT)
                        if not self.snapshot:
                            self.notice=self.lang('No backup for this game yet.','Для этой игры пока нет копий.')
                            self.page='manage'
                    self.row=0
                else:
                    action=self.page
                    self.page='games'
                    self.row=0
                    with activity_lock(ROOT):
                        if game_active(): raise ValueError(self.lang('Close the running game first.','Сначала закройте игру.'))
                        if action=='confirm_backup':
                            saved=backup_game(self.card,ROOT)
                            self.notice=(self.lang('Backup saved.','Копия сохранена.') if saved else
                                         self.lang('No saves found.','Сохранений пока нет.'))
                        elif action=='confirm_restore':
                            restore_game(self.card,ROOT,self.snapshot)
                            self.notice=self.lang('Backup restored.','Копия восстановлена.')
                        else:
                            archive_game(self.card,LIBRARY)
                            self.refresh()
            return
        if self.page=='core':
            if key in ('up','down','left','right'): self.row=1-self.row
            if key=='A':
                self.prefs.setdefault('cores',{})[self.card.name]=('ngvm','eka2l1')[self.row]
                self.save()
            if key in ('A','B','M'): self.page='games'
            return
        if self.page=='frames':
            if key in ('up','down'):
                self.row=(self.row+(1 if key=='down' else -1))%len(FRAMES)
            elif key in ('A','B','M','START'):
                if key=='A':apply_frame(FRAMES[self.row])
                self.page='settings';self.row=SETTINGS.index('frame')
            return
        if self.page=='settings':
            if key in ('B','M','START'): self.page='games'
            elif key in ('up','down'): self.row=(self.row+(1 if key=='down' else -1))%len(SETTINGS)
            elif key=='A':
                item=SETTINGS[self.row]
                if item=='language':
                    self.prefs['language']=self.lang('ru','en')
                    self.save()
                elif item=='frame':
                    self.selected_frame=current_frame()
                    self.row=FRAMES.index(self.selected_frame) if self.selected_frame in FRAMES else FRAMES.index('QD-Silver')
                    self.page='frames'
                elif item=='trash':
                    self.removed=removed_games(LIBRARY)
                    self.page='trash';self.row=0
                elif item=='tile':
                    if not self.tile_state:return
                    if self.tile_state=='unavailable':
                        self.notice=self.lang('Tile unavailable for this system menu.','Для этой оболочки плитка недоступна.')
                    else:return 'original' if self.tile_state=='installed' else 'enable'
                else:return item
            return
        if key in ('START','M'):
            self.tile_state=self.tile_check.result() if self.tile_check.done() else None
            self.page='settings'
            self.row=0
        elif key=='SELECT':
            self.prefs['view']='list' if self.grid else 'grid'
            self.save()
        elif key=='B': return 'exit'
        elif self.card:
            if key=='A': return 'play'
            if key=='Y':
                self.page='core'
                self.row=int(self.engine()=='eka2l1')
            elif key=='X':
                self.page='manage'
                self.row=0
            elif key in NAV:
                step=NAV[key] if self.grid else (-1 if key in ('left','up') else 1)
                self.index=max(0,min(self.index+step,len(self.games)-1))

    def render(self):
        self.pending=[]
        self.next_scroll=None
        if self.page=='settings' and self.tile_check.done():self.tile_state=self.tile_check.result()
        image=Image.new('RGBA',(640,480),'#101a23')
        draw=ImageDraw.Draw(image)
        def label(x,y,text,size=20,width=590,color='#e9f2ee'):
            face=font(size)
            shortened=text
            while shortened and draw.textlength(shortened,font=face)>width:
                shortened=shortened.rstrip('…')[:-1]+'…' if len(shortened)>1 else ''
            draw.text((x,y),shortened,font=face,fill=color)
        def box(x,y,w,h,active):
            draw.rounded_rectangle((x,y,x+w,y+h),radius=8,fill='#224248' if active else '#172933',
                                   outline='#83e8bc' if active else '#304651',width=2)
        def art(card,x,y,w,h):
            task=request_cover(self.artwork[card],(w,h))
            if task and not task.done():self.pending.append(task)
            pic=task.result() if task and task.done() else None
            if pic:
                image.alpha_composite(pic,(x+(w-pic.width)//2,y+(h-pic.height)//2))
            else:
                label(x+8,y+h//3,game_title(card)[:2].upper(),29,w-12,'#8bd9c2')
        l=self.lang
        label(18,9,'N-Gage Menu',29)
        if self.page=='frames':
            label(20,65,l('Screen frame','Рамка экрана'),25)
            for i,frame in enumerate(FRAMES):
                y=117+i*51
                box(16,y,244,44,i==self.row)
                name=(frame or '').replace('-',' ') or l('No frame','Без рамки')
                label(29,y+7,name,20,180)
                if frame==self.selected_frame:label(223,y+7,'✓',20,30,'#83e8bc')
            frame=FRAMES[self.row]
            x,y,w,h=280,123,340,255
            draw.rectangle((x,y,x+w-1,y+h-1),fill='#050608')
            draw.rectangle((x+77,y+17,x+w-78,y+h-18),fill='#24424a')
            if frame:
                task=request_cover(ROOT/'appearance/frames'/(frame+'.png'),(w,h))
                if task and task.done():
                    preview=task.result()
                    if preview:image.alpha_composite(preview,(x+(w-preview.width)//2,y+(h-preview.height)//2))
                elif task:self.pending.append(task)
            label(18,431,l('↑ ↓  Preview     A  Apply     B  Back','↑ ↓  Просмотр     A  Применить     B  Назад'),18)
        elif self.page=='games':
            label(460,17,f'{self.index+1 if self.card else 0} / {len(self.games)}',18,150)
            if self.grid:
                first=self.index//6*6
                for j,card in enumerate(self.games[first:first+6]):
                    x,y=16+(j%3)*204,59+(j//3)*153
                    box(x,y,198,147,card==self.card)
                    art(card,x+5,y+5,188,109)
                    label(x+7,y+116,game_title(card),17,185)
            else:
                first=self.index//8*8
                for j,card in enumerate(self.games[first:first+8]):
                    y=61+j*42
                    box(16,y,339,38,card==self.card)
                    face=font(19)
                    full_width=int(draw.textlength(game_title(card),font=face))
                    if card==self.card and full_width>321:
                        now=time.monotonic()
                        if getattr(self,'scroll_card',None)!=card:
                            self.scroll_card=card;self.scroll_start=now
                        elapsed=now-self.scroll_start
                        distance=full_width-321+3
                        cycle=2.4+distance/34
                        phase=elapsed%cycle
                        offset=min(distance,max(0,int((phase-1.3)*34)))
                        strip=Image.new('RGBA',(321,31))
                        ImageDraw.Draw(strip).text((-offset,0),game_title(card),font=face,fill='#e9f2ee')
                        image.alpha_composite(strip,(25,y+5))
                        self.next_scroll=now+(.12 if phase>=1.3 else 1.3-phase)
                    else:label(25,y+5,game_title(card),19,321)
                if self.card:
                    art(self.card,367,62,254,252)
                    lines=['']
                    for word in game_title(self.card).split():
                        if lines[-1] and draw.textlength(lines[-1]+' '+word,font=font(18))>250:lines.append('')
                        lines[-1]=(lines[-1]+' '+word).strip()
                    for i,line in enumerate(lines[:3]):label(369,318+i*23,line,18,251)
            if self.card and self.grid:
                label(18,367,game_title(self.card),21,603)
            elif not self.card:
                label(20,178,l('Copy each game card into its own folder on TF-1:', 'Скопируйте каждую игровую карту в свою папку на TF-1:'),18)
                label(20,209,'Roms/N-Gage/<game>/E/System/Apps/',19)
                label(20,244,l('Reopen the library after copying.', 'После копирования заново откройте библиотеку.'),18)
            label(18,412,l('A  Play     Y  Core     X  Manage     B  Exit','A  Играть     Y  Ядро     X  Действия     B  Выход'),17)
            label(18,442,l('Select  Change view      Start  Settings','Select  Вид библиотеки      Start  Настройки'),17)
        elif self.page in ('trash','confirm_return'):
            label(20,65,l('Removed games','Убранные игры'),25)
            if self.page=='confirm_return':
                label(20,108,game_title(self.archived),21)
                label(20,148,l('Return this game to the shelf?','Вернуть игру на полку?'),18)
                for i,text in enumerate((l('Cancel','Отмена'),l('Return game','Вернуть игру'))):
                    box(18,192+i*52,600,46,i==self.row)
                    label(31,198+i*52,text)
            elif not self.removed:
                label(20,135,l('No games here.','Здесь пока нет игр.'),20)
            else:
                first=self.row//6*6
                for j,game in enumerate(self.removed[first:first+6]):
                    box(18,116+j*48,600,42,first+j==self.row)
                    label(31,121+j*48,game_title(game),19)
            label(18,431,l('↑ ↓  Choose     A  Select     B  Back','↑ ↓  Выбор     A  Выбрать     B  Назад'),18)
        else:
            title={'settings':l('Settings','Настройки'),'core':l('Game core','Ядро игры'),
                   'manage':l('Manage game','Действия с игрой'),
                   'confirm_game':l('Remove this game from the library?','Убрать игру из библиотеки?'),
                   'confirm_backup':l('Back up saves for this game?','Сделать копию сохранений?'),
                   'confirm_restore':l('Restore the latest backup?','Восстановить последнюю копию?')}[self.page]
            label(20,76,title,25)
            if self.page!='settings':label(20,112,game_title(self.card),18)
            rows={'settings':[l('Language   English','Язык   Русский'),l('Screen frame','Рамка экрана'),l('N-Gage Settings','Настройки N-Gage'),
                              l('Initial N-Gage setup','Начальная настройка N-Gage'),
                              l('Import games from SD card','Импорт игр с карты'),
                              (l('Remove N-Gage tile','Убрать плитку N-Gage') if getattr(self,'tile_state','')=='installed' else
                               l('Install N-Gage tile','Установить плитку N-Gage') if getattr(self,'tile_state','')=='absent' else l('Checking tile…','Проверка плитки…') if getattr(self,'tile_state',None) is None else l('N-Gage tile unavailable','Плитка N-Gage недоступна')),
                              l('Removed games','Убранные игры')],
                  'core':['NGVM','EKA2L1'],'manage':[l('Cancel','Отмена'),l('Back up saves','Сделать копию сохранений'),l('Restore latest backup','Восстановить последнюю копию'),l('Take game off shelf','Убрать игру с полки')],
                  'confirm_game':[l('Cancel','Отмена'),l('Take off shelf','Убрать с полки')],
                  'confirm_restore':[l('Cancel','Отмена'),l('Restore backup','Восстановить копию')],
                  'confirm_backup':[l('Cancel','Отмена'),l('Create backup','Создать копию')]}[self.page]
            for i,name in enumerate(rows):
                y=115+43*i if self.page=='settings' else 162+52*i
                box(18,y,600,40 if self.page=='settings' else 46,i==self.row)
                label(31,y+7,name)
            if self.page=='confirm_game':
                label(20,328,l('Game files move to Removed. Your saves stay.','Файлы игры перейдут в Removed. Прогресс останется.'),18)
            if self.page=='confirm_backup':
                label(20,328,l('Includes saves from both cores.','Сохранения обоих ядер попадут в копию.'),18)
                label(20,358,'saves_RA/Roms/N-Gage/Backups/Library',18)
            if self.page=='confirm_restore':
                label(20,328,self.snapshot.name,18)
                label(20,358,l('Current saves are kept as a separate backup.','Текущие сохранения останутся отдельной копией.'),18)
            label(18,431,l('↑ ↓  Choose     A  Select     B  Back','↑ ↓  Выбор     A  Выбрать     B  Назад'),18)
        if self.notice:
            box(12,187,614,95,True)
            label(24,206,self.notice,17)
            label(24,246,'A / B   OK',16)
        return image


class AdvancedMenu(platform_menu.Menu):
    def rows(self):
        rows=super().rows()
        return [r for r in rows if r[0] not in ('play','install','tile')] if self.page=='main' else rows

    def paint(self,screen):
        ru=platform_menu.RUSSIAN
        def lang(en,ru_text):return ru_text if ru else en
        image=Image.new('RGBA',(640,480),'#101a23')
        draw=ImageDraw.Draw(image)
        ink='#e9f2ee'
        accent='#83e8bc'
        muted='#a5b8b9'
        def text(x,y,value,size=20,color=ink,width=592):
            face=font(size)
            if draw.textlength(value,font=face)>width:
                while value and draw.textlength(value+'…',font=face)>width:value=value[:-1]
                value+='…'
            draw.text((x,y),value,font=face,fill=color)
        def row(x,y,width,label,active,status='',enabled=True):
            draw.rounded_rectangle((x,y,x+width,y+44),radius=8,
                fill='#224248' if active else '#172933',outline=accent if active else '#304651',width=2)
            space=draw.textlength(status,font=font(18))
            text(x+13,y+8,label,20,ink if enabled else muted,width-32-space)
            if status:draw.text((x+width-14,y+10),status,anchor='rt',font=font(18),fill=accent if enabled else muted)
        text(18,9,'N-Gage Menu',29)
        scope=platform_menu.tr(self.scope_label(self.kind))
        titles={'main':lang('N-Gage Settings','Настройки N-Gage'),'ngvm':lang('NGVM settings','Настройки NGVM'),
                'games':lang('Game saves','Сохранения игр'),'volumes':lang('Game saves','Сохранения игр'),
                'disk':scope,'copies':lang('Backups','Резервные копии'),'scaling':platform_menu.tr('Screen scaling')}
        detail=self.page in ('volumes','disk','copies','scaling')
        text(20,54 if detail else 76,titles[self.page],25)
        if self.page=='scaling':text(20,92,self.scaling_detail(),17,muted)
        elif detail:text(20,92,self.catalog.get(self.game,self.game or ''),17,muted)
        rows=self.rows()
        index=self.selected(rows)
        first=max(0,index-5)
        if len(rows)>6:text(495,17,f'{index+1} / {len(rows)}',18,muted,120)
        for j,(_,name,status,enabled) in enumerate(rows[first:first+6]):
            row(18,125+48*j,600,platform_menu.tr(name),first+j==index,platform_menu.tr(status),enabled)
        if not rows:text(31,143,lang('No backups yet.','Пока нет копий.') if self.page=='copies' else lang('No saved games yet.','Пока нет сохранений.'),20,muted)
        current=rows[index][0] if rows else None
        footer=lang('↑ ↓  Choose     A  Select     B  Back','↑ ↓  Выбор     A  Выбрать     B  Назад')
        if current=='softness' or self.page=='scaling':footer=lang('← →  Adjust     B  Back','← →  Изменить     B  Назад')
        text(18,431,footer,18)
        if self.confirm is not None or self.notice or self.worker:
            image.alpha_composite(Image.new('RGBA',image.size,(0,0,0,165)))
            draw.rounded_rectangle((16,104,624,388),radius=8,outline=accent,fill='#172933',width=2)
            if self.worker:
                heading=lang('Rebuilding Fast Boot snapshot','Пересборка снимка Fast Boot')
                body=lang('Starting Symbian without a game card.','Запускается Symbian без игровой карты.')
                text(34,322,f'{int(time.monotonic()-self.started)} '+lang('s elapsed','с прошло'),18,accent)
            elif self.notice:
                heading=titles[self.page];body=platform_menu.tr(self.notice)
                text(34,322,'A / B   OK',18,accent)
            else:
                heading=(lang('Rebuild Fast Boot snapshot?','Пересобрать снимок Fast Boot?') if self.confirm=='rebuild'
                         else lang('Back up game saves?','Создать копию сохранений?') if self.confirm=='backup'
                         else lang('Reset selected data?','Сбросить выбранные данные?') if self.confirm=='reset'
                         else lang('Restore this backup?','Восстановить эту копию?'))
                body=(lang('Takes about 24 seconds. Game saves are kept.','Около 24 секунд. Игровые сохранения останутся на месте.') if self.confirm=='rebuild'
                      else self.catalog.get(self.game,self.game or '')+' · '+scope+'. '+lang('Current progress will be backed up.','Текущий прогресс сохранится в резервной копии.'))
                row(32,283,274,lang('Cancel','Отмена'),not self.yes)
                row(331,283,274,lang('Confirm','Подтвердить'),self.yes)
                text(34,344,lang('← →  Choose     A  Confirm     B  Back','← →  Выбор     A  Подтвердить     B  Назад'),17,muted)
            text(34,123,heading,24)
            lines=['']
            for word in body.split():
                if lines[-1] and draw.textlength(lines[-1]+' '+word,font=font(18))>566:lines.append('')
                lines[-1]=(lines[-1]+' '+word).strip()
            for j,line in enumerate(lines[:4]):text(34,174+j*25,line,18,ink,567)
        screen.paint(image)


def advanced(screen,fd):
    import ctypes
    platform_menu.RUSSIAN=os.environ.get('NGAGE_LANGUAGE')=='ru'
    platform_menu.BG='#101a23';platform_menu.FG='#e9f2ee'
    platform_menu.BLUE='#83e8bc';platform_menu.FOCUS='#224248'
    menu=AdvancedMenu()
    event=struct.Struct('@llHHi');sdl_event=sdl2.SDL_Event()
    held={};dirty=True;last_second=-1
    while menu.running:

        while sdl2.SDL_PollEvent(ctypes.byref(sdl_event)):
            if sdl_event.type==sdl2.SDL_QUIT and not menu.worker:return
            if sdl_event.type==sdl2.SDL_WINDOWEVENT:dirty=True
        if menu.worker:
            menu.tick()
            second=int(time.monotonic())
            if second!=last_second or not menu.worker:dirty=True;last_second=second
        if dirty:menu.paint(screen);dirty=False
        ready,_,_=select.select([fd],[],[],.08)
        commands=[]
        if ready:
            for _,_,kind,code,value in event.iter_unpack(os.read(fd,event.size*64)):
                if kind==1 and value==1 and code in (304,305,312):
                    commands.append({304:'A',305:'B',312:'M'}[code])
                elif kind==3 and code in (16,17):
                    if value==0:held.pop(code,None)
                    else:
                        key=('left' if value<0 else 'right') if code==16 else ('up' if value<0 else 'down')
                        if code not in held or held[code][0]!=key:
                            commands.append(key);held[code]=(key,time.monotonic()+.44)
        now=time.monotonic()
        for code,(key,deadline) in list(held.items()):
            if now>=deadline:
                commands.append(key);held[code]=(key,now+.14)
        for key in commands:
            try:menu.handle(key)
            except (OSError,ValueError,subprocess.SubprocessError) as err:
                print(repr(err),file=sys.stderr);menu.notice=str(err)
            dirty=True


def loading_screen(message):
    image = Image.new('RGBA', (480, 480), 'black')
    cx, cy = image.width // 2, image.height // 2
    diameter = 336
    ring = Image.new('RGB', (diameter * 2, diameter * 2), 'black')
    border = ImageDraw.Draw(ring)
    bounds = (2, 2, ring.width - 3, ring.height - 3)
    border.ellipse(bounds, outline='#45484a', width=6)
    border.arc(bounds, 246, 294, fill='#db5855', width=7)
    image.paste(ring.resize((diameter, diameter), getattr(Image, 'Resampling', Image).LANCZOS),
                (cx - diameter // 2, cy - diameter // 2))

    draw = ImageDraw.Draw(image)
    face = font(38)
    left, top, right, bottom = draw.textbbox((0, 0), message, font=face)
    text_height = bottom - top
    try:
        with Image.open(SETUP/'loading-mark.png') as mark:
            gap = 27
            group_top = cy - (mark.height + gap + text_height) // 2
            image.paste(mark, (cx - mark.width // 2, group_top), mark)
            text_top = group_top + mark.height + gap
    except OSError:
        text_top = cy - text_height // 2
    draw.text((cx - (left + right) // 2 + 3, text_top - top + 2), message, font=face, fill='#e9e9e8')
    return image


def present_loading(screen, message):
    image = loading_screen(message)
    # Fit a square to the panel's shorter side, including portrait and ultrawide
    # displays. Only this last screen uses the square part of the menu texture.
    area = sdl2.SDL_Rect(0, 0, image.width, image.height)
    if sdl2.SDL_UpdateTexture(screen.texture, ctypes.byref(area),
                              ctypes.c_char_p(image.tobytes()), image.width * 4) < 0:
        raise RuntimeError(sdl2.SDL_GetError())
    sdl2.SDL_RenderSetLogicalSize(screen.renderer, image.width, image.height)
    sdl2.SDL_SetRenderDrawColor(screen.renderer, 0, 0, 0, 255)
    # Stock OS can show an older page when SDL hands the screen to RetroArch.
    for _ in range(3):
        sdl2.SDL_RenderClear(screen.renderer)
        sdl2.SDL_RenderCopy(screen.renderer, screen.texture, ctypes.byref(area), None)
        sdl2.SDL_RenderPresent(screen.renderer)


def read_action(model):
    screen=Screen()
    fd=input_device()
    try:
        screen.paint(model.render())
        while True:
            sdl2.SDL_PumpEvents()
            if not select.select([fd],[],[],.04 if model.pending else .15)[0]:
                if (model.next_scroll and time.monotonic()>=model.next_scroll) or any(task.done() for task in model.pending) or (model.page=='settings' and model.tile_state is None and model.tile_check.done()):
                    screen.paint(model.render())
                continue
            for _,_,kind,code,value in EVENT.iter_unpack(os.read(fd,EVENT.size*64)):
                key=None
                if kind==1 and value==1:key=BUTTONS.get(code)
                if kind==3 and code in (16,17) and value in (-1,1):
                    key=(('left','right') if code==16 else ('up','down'))[int(value>0)]
                if key:
                    try:
                        action=model.handle(key)
                    except (ValueError,OSError,subprocess.SubprocessError) as exc:
                        model.notice=str(exc)
                    else:
                        if action in ('platform','setup','import','enable','original'):
                            os.environ['NGAGE_LANGUAGE']=model.lang('en','ru')
                            if action=='platform':advanced(screen,fd)
                            else:
                                import wizard
                                wizard.main(action,screen,fd)
                                if action in ('enable','original'):model.tile_check=checks.submit(tile_state);model.tile_state=None
                                if action in ('setup','import'):model.refresh()
                        elif action:
                            if action == 'play':
                                present_loading(screen, model.lang('Loading…', 'Загрузка…'))
                            return action
                    screen.paint(model.render())
    finally:
        os.close(fd)
        screen.close()


def main():
    model=Library()
    while True:
        action=read_action(model)
        if action=='exit':return
        args=[ROOT/'settings/ports.py',model.card,model.engine()]
        env=dict(os.environ,NGAGE_LANGUAGE=model.lang('en','ru'))
        result=subprocess.run([sys.executable,'-B',*args],env=env)
        model.refresh()
        if result.returncode:
            model.notice=model.lang('Launch failed. See the logs in N-Gage/logs.',
                                    'Ошибка запуска. Журнал в N-Gage/logs.')


if __name__=='__main__':main()
