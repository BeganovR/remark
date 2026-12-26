"""Transfer vocabulary only, never application settings or history."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


def load(path):
    if path.stat().st_size > 1048576:
        raise ValueError('File exceeds 1 MiB')
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError('Expected an object')
    return data


def validate(data):
    if not isinstance(data, dict) or len(data) > 2000:
        raise ValueError('Invalid vocabulary')
    for key, value in data.items():
        for item in (key, value):
            if not isinstance(item, str) or not item.strip() or len(item) > 256 or not item.isprintable():
                raise ValueError('Invalid term')
    return data


def merge(current, incoming):
    known = {key.lower(): value for key, value in validate(current).items()}
    result = dict(current)
    for key, value in validate(incoming).items():
        if key.lower() in known:
            if known[key.lower()] != value:
                raise ValueError('Conflict: review vocabulary before importing')
        else:
            known[key.lower()] = value
            result[key] = value
    return validate(result)


def write(path, data):
    with path.open('x', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def send(words, peer):
    if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_.-]*', peer):
        raise ValueError('Expected a paired device alias')
    with tempfile.TemporaryDirectory() as d:
        path = Path(d)/'remark-vocabulary.json'
        write(path, validate(words))
        subprocess.run(['cdms', 'cp', str(path), peer + ':' + path.name], check=True)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--send', metavar='PEER')
    group.add_argument('--merge', type=Path)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    path = Path(os.getenv('XDG_CONFIG_HOME') or Path.home()/'.config')/'remark-linux'/'preferences.json'
    data = load(path) if path.exists() else {}
    words = validate(data.get('vocabulary', {}))
    if args.send:
        print(f'{len(words)} terms for {args.send}')
        if args.apply and words:
            send(words, args.send)
        return
    result = merge(words, load(args.merge))
    print(f'{len(result)-len(words)} new terms')
    if args.apply and result != words:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as d:
            tmp = Path(d)/'preferences.json'
            write(tmp, dict(data, vocabulary=result))
            load(tmp)
            if path.exists():
                backup = path.with_suffix('.json.bak')
                write(backup, data)
            tmp.replace(path)


if __name__ == '__main__':
    main()
