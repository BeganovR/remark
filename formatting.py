"""Local, literal vocabulary and per-window formatting, off by default."""
import json
import os
from pathlib import Path
import re


def settings():
    root = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')
    try:
        data = json.loads((root/'remark-linux'/'preferences.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def format_text(text, app, options):
    apps = options.get('apps')
    mode = apps.get(app) if isinstance(apps, dict) else None
    if mode == 'literal':
        return text
    vocab = options.get('vocabulary')
    if isinstance(vocab, dict):
        terms = {k.lower(): v for k, v in vocab.items()
                 if k and isinstance(v, str) and v and not any(ord(c) < 32 for c in v)}
        if terms:
            keys = sorted(terms, key=len, reverse=True)
            pattern = r'(?<!\w)(?:' + '|'.join(map(re.escape, keys)) + r')(?!\w)'
            text = re.sub(pattern, lambda m: terms.get(m[0].lower(), m[0]), text, flags=re.I)
    if mode not in ('chat', 'prose') or not text.strip():
        return text
    body = text.rstrip()
    suffix = text[len(body):]
    if mode == 'chat':
        body = re.sub(r'(?<=[а-яё])\.$', '', body)
    else:
        body = re.sub(r'(?i)\b(думаю|считаю|знаю|уверен|уверена) +что\b', r'\1, что', body)
        body = re.sub(r'(?<=[а-яё]) +но +', ', но ', body)
        if body[0].islower():
            body = body[0].upper() + body[1:]
        if body[-1].isalnum():
            body += '?' if re.match(r'(?i)^(когда|где|почему|зачем|кто|сколько)\b', body) else '.'
    return body + suffix
