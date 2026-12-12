"""Gamepad-operated N-Gage settings for Applications / Apps on the SP."""
import ctypes
import json
from datetime import datetime
import os
from pathlib import Path
import select
import struct
import subprocess
import sys
import time

from PIL import Image,ImageDraw,ImageFont
import sdl2
from control import ROOT,GAMES,activity_lock,game_active,options,set_option,set_shader,set_softness,visual
from control import atomic_write
import display_scale
import save_layout
import gamefiles

BG='#0b1018'
FG='#f3f5f8'
MUTED='#b0bfca'
BLUE='#70ceff'
LINE='#263849'
FOCUS='#16364c'
FONT='/mnt/vendor/bin/default.ttf'
WIZARD=Path(os.environ.get('NGAGE_SETUP_DIR','/mnt/mmc/N-Gage/Setup'))/'wizard.py'
TILE_CONTROL=Path('/mnt/mmc/N-Gage/Menu/manage.py')
RUSSIAN = os.environ.get('NGAGE_LANGUAGE', 'en').strip().lower().replace('-', '_').split('_')[0] == 'ru'
ENGLISH={
    'Установить / добавить игры':'Install / Add games', 'Запустить игру':'Play a game',
    'Настройки NGVM':'NGVM options','Сохранения игр':'Game saves',
    'Создать резервную копию':'Back up saves','Создать копию сохранений?':'Back up game saves?',
    'Копия сохранена.':'Backup saved.','Сохранений пока нет.':'No saves found.',
    'Хранилище сохранений':'Save storage','Общие сохранения (C:)':'Shared phone saves (C:)',
    'Изменения карты NGVM (E:)':'NGVM card changes (E:)', 'Профиль MMC в EKA2L1':'EKA2L1 MMC profile',
    'Диск C: телефона':'Phone drive C','Изменения карты E:':'Card E changes',
    'Профиль игры':'Game profile','Сбросить изменения E:':'Reset card E changes',
    'Сбросить профиль':'Reset game profile','Быстрый старт и частота процессора NGVM.':'Fast boot and NGVM CPU speed.',
    'Диски C и E этой игры в NGVM.':'This game’s C and E drives in NGVM.',
    'Диски C, D и E этой игры в EKA2L1.':'This game’s C, D and E drives in EKA2L1.',
    'Чистая карта при следующем запуске.':'Use the original card at next launch.',
    'Все версии карты этой игры в EKA2L1.':'Includes all card revisions for this game in EKA2L1.',
    'Сбросить выбранные данные?':'Reset the selected saves?',
    'Настройки N-Gage':'N-Gage Settings','Для всех игр N-Gage':'For all N-Gage games',
    'Быстрый старт':'Fast boot','Динамические MIPS':'Dynamic MIPS',
    'Сглаживание':'Smoothing','Мягкость краёв':'Edge softness',
    'Пересобрать снимок Fast Boot':'Rebuild Fast Boot snapshot','Диск C: игры':'Game saves (drive C)',
    'Оболочка приставки':'System Menu','Оболочка с N-Gage':'N-Gage Menu','Штатная оболочка':'Stock Menu',
    'Вкл.':'On','Выкл.':'Off','Выбери игру':'Select a game','Диск C:':'Drive C',
    'Сбросить диск C:':'Reset drive C','Восстановить из копии':'Restore a backup',
    'Резервные копии':'Backups','Перед сбросом':'Before reset','До замены':'Before restore',
    'Загружать готовый снимок Symbian перед вставкой карты.':'Load the Symbian snapshot before inserting the card.',
    'Автоматически 12–48 MIPS. При отключении — 42 MIPS.':'Automatic range: 12–48 MIPS. Off: 42 MIPS.',
    'Сглаживать края пикселей при увеличении.':'Smooth pixel edges when scaling the game.',
    'Меняй стрелками влево и вправо, шаг 5 %.':'Press Left or Right to adjust in steps of 5%.',
    'Заново подготовить Symbian для быстрого старта.':'Prepare a fresh Symbian snapshot for fast boot.',
    'Сброс и восстановление прогресса отдельной игры.':'Reset or restore progress for one game.',
    'Выбор меню, которое открывается при включении SP.':'Choose the menu that opens when the SP starts.',
    'Включить или восстановить плитку рядом с PORTS.':'Show games in the N-Gage tile, next to PORTS.',
    'Вернуть исходное меню приставки.':'Remove the N-Gage tile.',
    'Текущее сохранение попадёт в резервные копии.':'Your current save will be backed up.',
    'Выбери сохранение по дате и времени.':'Select a save by its date and time.',
    'У игры пока нет файла сохранения.':'There is no save for this game yet.',
    'Резервных копий пока нет.':'No backups yet.',
    '← →  Мягкость':'← →  Softness','A  Переключить':'A  Toggle','A  Выбрать':'A  Select',
    'B  Выход':'B  Exit','B  Назад':'B  Back','Пересборка снимка Fast Boot':'Rebuilding Fast Boot snapshot',
    'Загрузка Symbian без игровой карты…':'Starting Symbian without a game card…',
    'Пересобрать снимок Fast Boot?':'Rebuild the Fast Boot snapshot?',
    'Начать игру с чистым диском?':'Start this game with a clean drive?',
    'Восстановить эту копию?':'Restore this backup?',
    'Около 24 секунд. Сохранения игр останутся на месте.':'About 24 seconds. Your game saves are kept.',
    'Текущий прогресс сохранится в резервной копии.':'Your current progress will be backed up.',
    'Отмена':'Cancel','Пересобрать':'Rebuild','Подтвердить':'Confirm',
    'Сначала закрой игру.':'Close the game first.',
    'Диск сброшен. Сохранение лежит в копиях.':'Drive reset. Your save is in Backups.',
    'Копия восстановлена.':'Backup restored.',
    'Снимок Fast Boot готов. Игровые сохранения на месте.':'Fast Boot snapshot ready. Your game saves are safe.',
    'Сбой пересборки. Подробности в warm-boot/rebuild.log.':'Snapshot failed. See warm-boot/rebuild.log.',
    'Выбрана оболочка с плиткой N-Gage.':'N-Gage Menu is selected.',
    'Выбрана штатная оболочка.':'Stock Menu is selected.',
    'Плитка N-Gage включена. Она появится при выходе из настроек.':'N-Gage Menu enabled. Exit Settings to open it.',
    'Выбрана штатная оболочка. Переключение при выходе.':'Stock Menu selected. Exit Settings to open it.',
    'Изменился скрипт запуска. Нужна сверка версии.':'The startup script changed. Check firmware compatibility.',
    'Новая версия оболочки. Нужна адаптация плитки.':'The new firmware needs a compatible N-Gage tile.',
    'Новая версия оболочки. Плитку нужно адаптировать к ней.':'The new firmware needs a compatible N-Gage tile.',
    'Выбран другой стиль системного меню.':'Another system menu style is active.',
    'Эта плитка подходит для стиля MU1.':'The N-Gage tile requires the MU1 menu style.',
    'Запущена штатная оболочка после ошибки.':'Stock Menu was selected after a launch error.',
    'Не удалось прочитать настройки оболочки.':'Unable to read menu settings.',
    'На карте отсутствует установленный эмулятор N-Gage.':'The N-Gage emulator is missing from the card.',
    'Файлы комплекта повреждены. Восстанови N-Gage/Menu из архива.':'Restore the N-Gage/Menu folder from the recovery archive.',
    'Это комплект для другой версии оболочки.':'This package is for a different menu version.',
    'У системной темы уже есть своя иконка ngage.png.':'The system theme already has its own ngage.png icon.',
    'Недопустимая настройка': 'Invalid setting',
    'Недопустимая мягкость': 'Invalid edge softness',
    'Не удалось проверить работающие игры': 'Could not check for running games',
    'Сначала закрой игру N-Gage': 'Close the N-Gage game first',
    'Сначала закрой игру': 'Close the game first',
    'У этой игры уже чистый диск': 'This game drive is already clean',
    'Копия не найдена': 'Backup not found',
    'Изменился штатный скрипт запуска. Нужна сверка версии.': 'The stock startup script has changed. Check its version.',
    'Версия N-Gage Settings изменилась. Нужна сверка приложения.': 'N-Gage Settings has changed. Check the installed version.',
    'Изменилась версия оболочки или скрипта запуска. Нужна сверка версии.': 'The menu or startup script has changed. Check firmware compatibility.',
    'Другой файл по пути ': 'Unexpected file at ',
    'Файл изменился во время записи. Повтори операцию.': 'The file changed during the update. Try again.',
}

ENGLISH.update({'Масштаб изображения':'Screen scaling','Выбор масштаба':'Scale control',
                'Автоматически':'Automatic','Вручную':'Manual','Автоматический режим':'Auto mode',
                'Пиксель в пиксель':'Pixel Perfect','Вписать рамку':'Fit Frame','Увеличение':'Magnification',
                'По размеру экрана':'Fit to screen','Экран':'Display','Игра':'Game','← →  Изменить':'← →  Adjust'})
RUSSIAN_LABELS = {value: key for key, value in ENGLISH.items()}

def tr(text):
    if RUSSIAN:
        if text.startswith('Unexpected file at '):
            return 'Другой файл по пути ' + text[len('Unexpected file at '):]
        return RUSSIAN_LABELS.get(text, text)
    if text.startswith('Другой файл по пути '):
        return 'Unexpected file at ' + text[len('Другой файл по пути '):]
    return ENGLISH.get(text, text)

fonts={}
def font(size):
    if size not in fonts:fonts[size]=ImageFont.truetype(FONT,size)
    return fonts[size]

class Screen:
    def __init__(self):
        if sdl2.SDL_Init(sdl2.SDL_INIT_VIDEO)<0:raise RuntimeError(sdl2.SDL_GetError())
        self.window=sdl2.SDL_CreateWindow(b'N-Gage Settings',0,0,640,480,
                                         sdl2.SDL_WINDOW_FULLSCREEN_DESKTOP|sdl2.SDL_WINDOW_SHOWN)
        if not self.window:raise RuntimeError(sdl2.SDL_GetError())
        self.renderer=sdl2.SDL_CreateRenderer(self.window,-1,sdl2.SDL_RENDERER_ACCELERATED)
        if not self.renderer:self.renderer=sdl2.SDL_CreateRenderer(self.window,-1,sdl2.SDL_RENDERER_SOFTWARE)
        if not self.renderer:raise RuntimeError(sdl2.SDL_GetError())
        sdl2.SDL_RenderSetLogicalSize(self.renderer,640,480)
        self.texture=sdl2.SDL_CreateTexture(self.renderer,sdl2.SDL_PIXELFORMAT_RGBA32,
                                           sdl2.SDL_TEXTUREACCESS_STREAMING,640,480)
        if not self.texture:raise RuntimeError(sdl2.SDL_GetError())
    def paint(self,im):
        data=im.tobytes()
        if sdl2.SDL_UpdateTexture(self.texture,None,ctypes.c_char_p(data),640*4)<0:
            raise RuntimeError(sdl2.SDL_GetError())
        sdl2.SDL_RenderClear(self.renderer)
        sdl2.SDL_RenderCopy(self.renderer,self.texture,None,None)
        sdl2.SDL_RenderPresent(self.renderer)
    def close(self):
        sdl2.SDL_DestroyTexture(self.texture)
        sdl2.SDL_DestroyRenderer(self.renderer)
        sdl2.SDL_DestroyWindow(self.window)
        sdl2.SDL_Quit()

def val(on):return 'Вкл.' if on else 'Выкл.'
def backup_label(path):
    name=path.name[5:] if path.name.startswith('save-') else path.name
    try:dt=datetime.strptime(name[:15],'%Y%m%d-%H%M%S')
    except ValueError:return path.name
    return dt.strftime('%d.%m.%Y   %H:%M:%S')

class Menu:
    def __init__(self):
        self.page='main';self.cursor={};self.game=None
        self.kind='C';self.catalog={}
        self.confirm=None;self.yes=False;self.notice=''
        self.worker=None;self.guard=None;self.started=0;self.running=True
        self.tile_status=''
    def tile_action(self,action):
        p=subprocess.run([sys.executable,str(TILE_CONTROL),action],capture_output=True,text=True)
        message=(p.stdout if p.returncode==0 else p.stderr).strip()
        return message or 'Не удалось прочитать настройки оболочки.'
    def rows(self):
        if self.page=='main':
            on,strength=visual()
            setup = WIZARD
            install = [('install','Initial N-Gage setup','›',True)] if setup.is_file() else []
            return [('play','Play a game','›',True)] + install + [('shader','Сглаживание',val(on),True),
                    ('softness','Мягкость краёв',f'{strength} %',on),
                    ('scaling','Screen scaling','›',True),
                    ('ngvm','Настройки NGVM','›',True),
                    ('games','Сохранения игр','›',True),
                    ('tile','Оболочка приставки','›',TILE_CONTROL.is_file())]
        if self.page=='scaling':
            auto=self.scaling['selection']=='auto'
            rows=[('selection','Scale control','Automatic' if auto else 'Manual',True)]
            if auto:
                rows.append(('automatic','Auto mode','Fit Frame' if self.scaling['automatic']=='fit' else 'Pixel Perfect',True))
            else:
                limit=display_scale.manual_limit(*self.screen_size)
                value=min(self.scaling['manual'],limit)
                rows.append(('manual','Magnification',f'{value:g}×' if limit>=1 else 'Fit to screen',limit>=1))
            return rows
        if self.page=='play':
            sys.path.insert(0,str(ROOT/'library'))
            from library_scan import discover,title
            return [(str(card),title(card),'',True) for card in discover(ROOT.parent/'Roms/N-Gage')]
        if self.page=='ngvm':
            p=options()
            return [('fastboot','Быстрый старт',val(p['fastboot']),True),
                    ('dynamic_mips','Динамические MIPS',val(p['dynamic_mips']),True),
                    ('rebuild','Пересобрать снимок Fast Boot','›',True)]
        if self.page=='tile':
            return [('enable','Оболочка с N-Gage','',True),('stock','Штатная оболочка','',True)]
        if self.page=='games':
            return [(g,n,'›',True) for g,n in self.catalog.items()]
        if self.page=='volumes':
            paths,folder=gamefiles.title_paths(self.game,ROOT)
            backups=gamefiles.game_backups(folder)
            rows=[('backup','Создать резервную копию','',gamefiles.has_saves(paths)),
                  ('backups','Восстановить из копии',str(len(backups)),bool(backups))]
            for kind in ('C','E','Profile'):
                if save_layout.has_data(ROOT,self.game,kind) or save_layout.copies(ROOT,self.game,kind):
                    rows.append((kind,self.scope_label(kind),'›',True))
            return rows
        if self.page=='copies' and self.kind=='Library':
            _,folder=gamefiles.title_paths(self.game,ROOT)
            return [(p,backup_label(p),'',True) for p in gamefiles.game_backups(folder)]
        copies=save_layout.copies(ROOT,self.game,self.kind)
        if self.page=='disk':
            reset={'C':'Сбросить диск C:','E':'Сбросить изменения E:','Profile':'Сбросить профиль'}[self.kind]
            return [('reset',reset,'›',save_layout.has_data(ROOT,self.game,self.kind)),
                    ('copies','Восстановить из копии',str(len(copies)),bool(copies))]
        return [(p,backup_label(p),'Перед сбросом' if '-reset' in p.name else 'До замены',True) for p in copies]
    @staticmethod
    def scope_label(kind):
        return {'C':'Общие сохранения (C:)','E':'Изменения карты NGVM (E:)',
                'Profile':'Профиль MMC в EKA2L1','Library':'Сохранения игр'}[kind]
    def selected(self,rows):
        return min(self.cursor.get(self.page,0),max(0,len(rows)-1))
    def scaling_detail(self):
        width,height=self.screen_size
        mode=self.scaling['automatic'] if self.scaling['selection']=='auto' else 'manual'
        cfg=display_scale.video_settings(width,height,mode,self.scaling['manual'])
        return (f"{tr('Display')} {width}×{height}   ·   {tr('Game')} "
                f"{cfg['custom_viewport_width']}×{cfg['custom_viewport_height']}")
    def adjust_scale(self,item,key):
        old=self.scaling[item]
        if item=='manual':
            if key=='A':return
            limit=display_scale.manual_limit(*self.screen_size)
            new=max(1,min(limit,min(old,limit)+(0.5 if key=='right' else -0.5)))
        else:
            choices=('auto','manual') if item=='selection' else ('integer','fit')
            if key=='A':
                new=choices[1] if old==choices[0] else choices[0]
            else:
                new=choices[1] if key=='right' else choices[0]
        if new!=old:
            updated={**self.scaling,item:new}
            atomic_write(ROOT/'settings/scaling.json',json.dumps(updated)+'\n')
            self.scaling=updated
    def question(self,action):
        self.confirm=action;self.yes=False
    def answer(self):
        action=self.confirm
        self.confirm=None
        if not self.yes:return
        if action=='rebuild':
            self.guard=activity_lock()
            try:
                if game_active():raise ValueError('Сначала закрой игру.')
                with (ROOT/'warm-boot/rebuild.log').open('w') as out:
                    self.worker=subprocess.Popen([sys.executable,'-u',str(ROOT/'warm-boot/rebuild.py')],
                                                 stdout=out,stderr=out)
            except BaseException:
                self.guard.close();self.guard=None;raise
            self.started=time.monotonic()
        else:
            with activity_lock():
                if game_active(): raise ValueError('Сначала закрой игру.')
                if self.kind=='Library':
                    paths,folder=gamefiles.title_paths(self.game,ROOT)
                    if action=='backup':
                        saved=gamefiles.backup_saves(paths,folder)
                        self.notice='Копия сохранена.' if saved else 'Сохранений пока нет.'
                    else:
                        gamefiles.restore_saves(paths,folder,action)
                        self.notice='Копия восстановлена.'
                    self.page='volumes'
                    return
                save_layout.change(ROOT,self.game,self.kind,None if action=='reset' else action)
            self.page='disk'
            self.notice='Диск сброшен. Сохранение лежит в копиях.' if action=='reset' else 'Копия восстановлена.'
    def handle(self,key):
        if self.worker:return
        if self.notice:
            if key in ('A','B','M'):self.notice=''
            return
        if self.confirm is not None:
            if key in ('left','right'):self.yes=key=='right'
            if key in ('B','M'):self.confirm=None
            if key=='A':self.answer()
            return
        if key in ('B','M'):
            if self.page=='main':self.running=False
            else:self.page={'copies':'volumes' if self.kind=='Library' else 'disk','disk':'volumes',
                            'play':'main','volumes':'games','games':'main','tile':'main','ngvm':'main','scaling':'main'}[self.page]
            return
        rows=self.rows()
        if not rows:return
        index=self.selected(rows)
        if key in ('up','down'):
            self.cursor[self.page]=max(0,min(len(rows)-1,index+(1 if key=='down' else -1)))
            return
        item,_,_,active=rows[index]
        if not active:return
        if self.page=='scaling':
            if key in ('A','left','right'):self.adjust_scale(item,key)
            return
        if self.page=='play' and key=='A':
            self.play_card=item
            self.running=False
            return
        if self.page in ('main','ngvm'):
            if item=='play' and key=='A':
                self.page='play'
                return
            if item in ('fastboot','dynamic_mips','shader') and key in ('A','left','right'):
                current=visual()[0] if item=='shader' else options()[item]
                value=not current if key=='A' else key=='right'
                if value!=current:
                    if item=='shader':set_shader(value)
                    else:set_option(item,value)
            elif item=='softness' and key in ('left','right'):
                old=visual()[1]
                new=max(0,min(100,old+(-5 if key=='left' else 5)))
                if old!=new:set_softness(new)
            elif item=='install' and key=='A':
                self.running=False
                self.open_installer=True
            elif item=='rebuild' and key=='A':self.question('rebuild')
            elif item=='scaling' and key=='A':
                self.screen_size=display_scale.display_size()
                self.scaling=display_scale.preferences(ROOT/'settings/scaling.json')
                self.page='scaling'
            elif item=='ngvm' and key=='A':self.page='ngvm'
            elif item=='games' and key=='A':
                self.catalog=gamefiles.saved_games(ROOT,GAMES)
                self.page='games';self.cursor['games']=0
            elif item=='tile' and key=='A':
                self.tile_status=self.tile_action('status');self.page='tile'
        elif key=='A':
            if self.page=='tile':
                self.notice=self.tile_action(item);self.tile_status=self.tile_action('status')
            elif self.page=='games':
                self.game=item;self.kind='Library'
                self.page='volumes';self.cursor[self.page]=0
            elif self.page=='volumes':
                if item in ('backup','backups'):
                    self.kind='Library'
                    if item=='backup':self.question('backup')
                    else:self.page='copies';self.cursor['copies']=0
                else:
                    self.kind=item;self.page='disk';self.cursor['disk']=0
            elif self.page=='disk' and item=='copies':
                self.page='copies';self.cursor['copies']=0
            else:self.question(item)
    def tick(self):
        if self.worker is None or self.worker.poll() is None:return
        ok=self.worker.returncode==0
        self.worker=None;self.guard.close();self.guard=None
        self.notice='Снимок Fast Boot готов. Игровые сохранения на месте.' if ok else 'Сбой пересборки. Подробности в warm-boot/rebuild.log.'
    def paint(self,screen):
        im=Image.new('RGBA',(640,480),BG);d=ImageDraw.Draw(im)
        def label(x,y,s,size=21,color=FG):d.text((x,y),tr(s),font=font(size),fill=color,anchor='lm')
        def right(x,y,s,size=21,color=FG):d.text((x,y),tr(s),font=font(size),fill=color,anchor='rm')
        scope=self.scope_label(self.kind)
        title={'play':'Play a game','main':'Настройки N-Gage','ngvm':'Настройки NGVM','games':'Сохранения игр',
               'volumes':'Хранилище сохранений','disk':scope,'scaling':'Screen scaling',
               'copies':'Резервные копии','tile':'Оболочка приставки'}[self.page]
        label(24,34,title,31)
        if self.page=='main':label(25,75,'Для всех игр N-Gage',19,MUTED)
        elif self.page=='ngvm':label(25,75,'NGVM',19,MUTED)
        elif self.page=='scaling':label(25,75,self.scaling_detail(),19,MUTED)
        elif self.page=='tile':label(25,75,self.tile_status,18,MUTED)
        elif self.page in ('games','play'):label(25,75,'Выбери игру',19,MUTED)
        else:label(25,75,self.catalog.get(self.game,self.game),20,MUTED)
        rows=self.rows()
        index=self.selected(rows);first=max(0,index-5)
        if len(rows)>6:right(614,35,f'{index+1} / {len(rows)}',18,MUTED)
        for j,(_,name,status,enabled) in enumerate(rows[first:first+6]):
            y=101+j*45
            if j+first==index:
                d.rounded_rectangle((16,y,624,y+40),radius=7,fill=FOCUS,outline=BLUE,width=2)
            label(29,y+20,name,21,FG if enabled else '#778492')
            right(609,y+20,status,20,BLUE if enabled else '#778492')
        hints={'fastboot':'Загружать готовый снимок Symbian перед вставкой карты.',
               'dynamic_mips':'Автоматически 12–48 MIPS. При отключении — 42 MIPS.',
               'shader':'Сглаживать края пикселей при увеличении.',
               'softness':'Меняй стрелками влево и вправо, шаг 5 %.',
               'rebuild':'Заново подготовить Symbian для быстрого старта.',
               'games':'Сброс и восстановление прогресса отдельной игры.',
               'tile':'Выбор меню, которое открывается при включении SP.',
               'enable':'Включить или восстановить плитку рядом с PORTS.',
               'stock':'Вернуть исходное меню приставки.',
               'reset':'Текущее сохранение попадёт в резервные копии.',
               'copies':'Выбери сохранение по дате и времени.'}
        item=rows[index][0] if rows else ''
        hint=hints.get(item,'')
        hint={'ngvm':'Быстрый старт и частота процессора NGVM.','NGVM':'Диски C и E этой игры в NGVM.',
              'EKA2L1':'Диски C, D и E этой игры в EKA2L1.','E':'Чистая карта при следующем запуске.'}.get(item,hint)
        if self.page=='disk' and item=='reset' and self.kind=='Profile':hint='Все версии карты этой игры в EKA2L1.'
        if self.page=='disk' and item=='reset' and not rows[index][3]:hint='У игры пока нет файла сохранения.'
        if self.page=='disk' and item=='copies' and not rows[index][3]:hint='Резервных копий пока нет.'
        if hint:label(24,395,hint,18,MUTED)
        d.line((18,428,622,428),fill=LINE)
        if self.page=='scaling':label(24,452,'← →  Adjust',18)
        elif item=='softness':label(24,452,'← →  Мягкость',18)
        elif self.page in ('main','ngvm') and item in ('fastboot','dynamic_mips','shader'):label(24,452,'A  Переключить',18)
        else:label(24,452,'A  Выбрать',18)
        right(615,452,'B  Выход' if self.page=='main' else 'B  Назад',18)
        if self.confirm is not None or self.notice or self.worker:
            im.alpha_composite(Image.new('RGBA',im.size,(0,0,0,170)))
            d.rounded_rectangle((24,146,616,341),radius=13,fill='#142231',outline='#53849c',width=2)
            if self.worker:
                label(48,189,'Пересборка снимка Fast Boot',26)
                label(48,244,'Загрузка Symbian без игровой карты…',20,MUTED)
                seconds=int(time.monotonic()-self.started)
                label(48,299,f'Прошло {seconds} с' if RUSSIAN else f'Elapsed: {seconds} s',19,BLUE)
            elif self.notice:
                label(48,193,'Настройки N-Gage',25)
                # Wrap longer status text at word boundaries on the physical LCD.
                lines=['']
                for word in tr(self.notice).split():
                    if lines[-1] and d.textlength(lines[-1]+' '+word,font=font(19))>535:lines.append('')
                    lines[-1]=(lines[-1]+' '+word).strip()
                for i,line in enumerate(lines[:3]):label(48,235+26*i,line,19)
                label(48,311,'A  OK',17,BLUE)
            else:
                what={'rebuild':'Пересобрать снимок Fast Boot?','backup':'Создать копию сохранений?',
                      'reset':'Сбросить выбранные данные?'}.get(self.confirm,'Восстановить эту копию?')
                detail='Около 24 секунд. Сохранения игр останутся на месте.' if self.confirm=='rebuild' else self.catalog.get(self.game,self.game)
                label(48,184,what,26);label(48,229,detail,19,MUTED)
                if self.confirm!='rebuild':label(48,255,'Текущий прогресс сохранится в резервной копии.',17,MUTED)
                for i,word in enumerate(('Отмена','Пересобрать' if self.confirm=='rebuild' else 'Подтвердить')):
                    x=48+i*272
                    d.rounded_rectangle((x,280,x+244,323),radius=6,fill=FOCUS if i==int(self.yes) else BG,
                                        outline=BLUE if i==int(self.yes) else LINE,width=2)
                    label(x+14,301,word,20)
        screen.paint(im)

def input_device():
    for p in sorted(Path('/sys/class/input').glob('event*')):
        try:name=(p/'device/name').read_text().strip()
        except OSError:continue
        if name=='ANBERNIC-keys':return os.open('/dev/input/'+p.name,os.O_RDONLY|os.O_NONBLOCK)
    raise RuntimeError('ANBERNIC gamepad not found')

def run():
    screen=Screen();fd=input_device();menu=Menu()
    event=struct.Struct('@llHHi');sdl_event=sdl2.SDL_Event()
    held={};dirty=True;last_second=-1
    try:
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
    finally:
        os.close(fd);screen.close()
    if getattr(menu,'play_card',None):
        os.execv(sys.executable,[sys.executable,'-B',str(ROOT/'settings/ports.py'),menu.play_card])
    if getattr(menu,'open_installer',False):
        subprocess.run([sys.executable,'-B',str(WIZARD)],check=True)

if __name__=='__main__':
    display=ROOT/'settings/game_display.py'
    if sys.argv[1:]!=['--lcd-ready'] and display.is_file():
        os.execv(sys.executable,[sys.executable,str(display),sys.executable,'-u',__file__,'--lcd-ready'])
    run()
