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


def main():
    os.umask(0o077)
    path = Path(os.getenv('XDG_CONFIG_HOME') or Path.home()/'.config')/'remark-linux'/'preferences.json'
    data = load(path) if path.exists() else {}
    args = ['zenity','--list','--checklist','--title=Remark','--width=630','--height=400',
            '--column=Вкл','--column=Ключ','--column=Настройка','--hide-column=2',
            '--print-column=2','--separator=|','--ok-label=Сохранить']
    for key, label in OPTIONS.items():
        args.extend(['TRUE' if data.get(key) is True else 'FALSE',key,label])
    result = subprocess.run(args,capture_output=True,text=True)
    if result.returncode == 0:
        save(path, changed(data, result.stdout), data)


if __name__ == '__main__':
    main()
