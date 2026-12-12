"""First-run screen shared by the TF-1 Apps entry and Settings."""
from contextlib import ExitStack
from pathlib import Path
import os
import select
import struct
import sys
import subprocess
import traceback

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here/'ui'))
from PIL import Image,ImageDraw
from menu import Screen,input_device,font,sdl2
from installer import initial_setup, import_games, KIT, RUNTIME


class GamepadError(RuntimeError):
    """The wizard can no longer read button presses."""

def main(action=None,screen=None,fd=None):
    action=action or (sys.argv[1] if len(sys.argv)>1 else 'setup')
    if action not in ('setup','first','import','enable','original'):raise SystemExit(2)
    with ExitStack() as cleanup:
        if screen is None:
            screen = Screen()
            cleanup.callback(screen.close)
        if fd is None:
            fd = input_device()
            cleanup.callback(os.close, fd)
        return run_wizard(action, screen, fd)


def run_wizard(action: str, screen: Screen, fd: int):
    russian=os.environ.get('NGAGE_LANGUAGE')=='ru'
    def t(en,ru): return ru if russian else en
    event=struct.Struct('@llHHi')
    def draw(title,body,footer):
        image=Image.new('RGBA',(640,480),'#101a23')
        pen=ImageDraw.Draw(image)
        pen.text((24,22),os.environ.get('NGAGE_APP_NAME','N-Gage Settings'),font=font(30),fill='white')
        pen.rounded_rectangle((16,93,624,154),radius=8,outline='#83e8bc',fill='#224248',width=2)
        pen.text((30,104),title,font=font(25),fill='white')
        lines=[]
        face=font(20)
        for paragraph in body.splitlines():
            line=''
            for word in paragraph.split():
                candidate=(line+' '+word).strip()
                if line and pen.textlength(candidate,font=face)>584:
                    lines.append(line);line=word
                else:line=candidate
            lines.append(line)
        for i,line in enumerate(lines[:9]):pen.text((25,167+i*28),line,font=face,fill='#c5d5df')
        pen.text((24,432),footer,font=font(18),fill='#83e8bc')
        screen.paint(image)
        sdl2.SDL_PumpEvents()
    def button():
        while True:
            sdl2.SDL_PumpEvents()
            try:
                if not select.select([fd], [], [], .15)[0]:
                    continue
                data = os.read(fd, event.size * 64)
            except BlockingIOError:
                continue
            except (OSError, ValueError) as exc:
                raise GamepadError(f'Cannot read gamepad: {exc}') from exc
            if not data:
                raise GamepadError('Gamepad disconnected.')
            for _,_,kind,key,value in event.iter_unpack(data):
                if kind==1 and value==1 and key in (304,305,312):
                    return key

    back=t('A / B  Back','A / B  Назад')
    source=t('On the card: N-Gage/Setup/Games','На карте: N-Gage/Setup/Games')
    def import_screen():
        draw(t('Import games from SD card','Импорт игр с карты'),
             source+'\n'+t('Put a folder with E/System/Apps, a card ZIP or an MMC there for each game. New games appear in Roms/N-Gage.',
                              'Для каждой игры положите туда папку с E/System/Apps, ZIP карты или MMC. Новые игры появятся в Roms/N-Gage.'),
             t('A  Scan and import      B  Back','A  Найти и добавить      B  Назад'))
        if button()!=304:return
        found,added,kept,errors=import_games(lambda name:draw(t('Importing games','Импорт игр'),name,''))
        body=t(f'Found {found}. Added {added}. Already present or archived: {kept}.',
               f'Найдено: {found}. Добавлено: {added}. Уже есть или в корзине: {kept}.')
        if not added:body+='\n'+t('To add another game, copy it here and run Import games again:','Для добавления скопируйте игру сюда и повторите импорт:')+'\n'+source
        if errors:body+='\n'+t(f'Skipped with errors: {errors}. See N-Gage/Setup/import-errors.txt',f'Ошибок: {errors}. См. N-Gage/Setup/import-errors.txt')
        draw(t('Import results','Результат импорта'),body,back);button()
    try:
        if action=='import':return import_screen()
        if action in ('enable','original'):
            import subprocess
            enabling=action=='enable'
            title=(t('Install N-Gage tile','Установить плитку N-Gage') if enabling else t('Remove N-Gage tile','Убрать плитку N-Gage'))
            draw(title,t('Changes the RetroArch platform list after you exit Apps. Games and saves stay on the card. N-Gage Menu remains available in Apps.',
                         'Список платформ RetroArch изменится после выхода из Apps. Игры и сохранения останутся на карте. N-Gage Menu останется в Apps.'),
                 t('A  Confirm      B  Cancel','A  Подтвердить      B  Отмена'))
            if button()!=304:return
            cmd=[sys.executable,'-B',str(KIT/'manage.py')]
            result=subprocess.run(cmd+[action],capture_output=True,text=True)
            if result.returncode:raise ValueError((result.stderr or result.stdout).strip())
            state=subprocess.check_output(cmd+['state'],text=True).strip()
            if state!=('installed' if enabling else 'absent'):raise ValueError(state)
            draw(title,t('Done. Exit Apps to see the change.','Готово. Выйдите из Apps, чтобы увидеть изменение.'),back);button();return
        draw(t('Initial N-Gage setup','Начальная настройка N-Gage'),
             t('Set up the two emulators and the game library. Existing cores, games and saves are kept. Both emulators need Nokia phone firmware. On a new card put sym.rom here:',
               'Подготовить два эмулятора и библиотеку игр. Установленные ядра, игры и сохранения останутся. Для запуска ОС телефона нужна прошивка sym.rom. На новой карте положите её сюда:')+'\nN-Gage/sym.rom',
             t('A  Run setup      B  Later','A  Настроить      B  Позже'))
        if button()!=304:
            if action=='first' and (RUNTIME/'.ngvm-test').is_file():(here/'.setup-prompt-seen').touch()
            return
        draw(t('Preparing N-Gage','Настройка N-Gage'),t('Checking firmware, cores and folders…','Проверяем прошивку, ядра и папки…'),'')
        found,installed=initial_setup()
        (here/'.setup-prompt-seen').touch()
        body=t(f'Games in your library: {installed}. Import candidates: {found}.',f'Игр в библиотеке: {installed}. Для импорта найдено: {found}.')
        body+='\n'+t('Copy each game card into Roms/N-Gage/<game>/E/ and reopen the library.',
                      'Скопируйте каждую карту в Roms/N-Gage/<игра>/E/ и заново откройте библиотеку.')
        if found:body+='\n'+source
        draw(t('Setup complete','Настройка завершена'),body,t('A  Review import      B  Library','A  Перейти к импорту      B  Библиотека') if found else back)
        if button()==304 and found:import_screen()
    except GamepadError:
        raise
    except Exception as exc:
        (here/'setup-error.txt').write_text(traceback.format_exc(),encoding='utf8')
        draw(t('Action stopped','Действие остановлено'),str(exc),back);button()
if __name__=='__main__':main()
