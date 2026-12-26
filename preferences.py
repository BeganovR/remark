"""Local preferences editor. The engine reloads options for each dictation."""
import os
from pathlib import Path
import subprocess
from vocabulary import load, save

OPTIONS = {
    'early': 'Распознавать во время пауз',
    'preview': 'Предпросмотр над панелью (включает раннее распознавание)',
    'replay': 'Повторное распознавание: хранить запись в памяти до минуты',
    'commands': 'Голосовые команды',
    'corrections': 'Исправлять оговорки',
    'technical': 'Технические термины',
}


def changed(data, keys):
    selected = set(filter(None, keys.strip().split('|')))
    if selected - OPTIONS.keys():
        raise ValueError('Unexpected option')
    if 'preview' in selected:
        selected.add('early')
    return dict(data, **{key: key in selected for key in OPTIONS})


def main(desktop=False):
    os.umask(0o077)
    path = Path(os.getenv('XDG_CONFIG_HOME') or Path.home()/'.config')/'remark-linux'/'preferences.json'
    data = load(path) if path.exists() else {}
    args = ['zenity','--list','--checklist','--title=Remark','--width=630','--height=400',
            '--column=Вкл','--column=Ключ','--column=Настройка','--hide-column=2',
            '--print-column=2','--separator=|','--ok-label=Сохранить']
    for key, label in OPTIONS.items():
        if desktop and key in ("early", "preview", "replay"):
            continue
        args.extend(['TRUE' if data.get(key) is True else 'FALSE',key,label])
    result = subprocess.run(args,capture_output=True,text=True)
    if result.returncode == 0:
        updated = changed(data, result.stdout)
        if desktop:
            updated = dict(data, **{k: updated[k] for k in ('technical','corrections','commands')})
        save(path, updated, data)


if __name__ == '__main__':
    import sys
    main("--desktop" in sys.argv)
