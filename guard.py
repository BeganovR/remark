import json, os, re, subprocess, threading, time
from pathlib import Path
from recall import remember
from paste_keys import resolve
from formatting import format_text, settings, field_tail, join_context

def focused():
    try:
        w=json.loads(subprocess.check_output(['/usr/bin/hyprctl','activewindow','-j'],timeout=.45,stderr=subprocess.DEVNULL))
        if re.fullmatch('0x[0-9a-fA-F]+',w.get('address','')) and w.get('pid',0)>0 and w.get('class'):
            return w
    except (ValueError,TypeError,AttributeError,OSError,subprocess.SubprocessError):
        pass
    return None

def capture():
    w=focused()
    path=Path(os.environ['XDG_RUNTIME_DIR'])/'hyprwhspr'/'remark-target.json'
    try:
        tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps({k:w.get(k,'') for k in ('class','initialClass')} if w else {}))
        tmp.replace(path)
    except OSError:
        return None
    return w

def matches(target):
    w=focused()
    return bool(target and w and all(w.get(k)==target.get(k) for k in ('address','pid','class')))

def offer(text):
    def run():
        try:
            reply=subprocess.run(['notify-send','-a','Remark','-t','0','-A','copy=Скопировать','Не удалось вставить текст','Нажми «Скопировать», затем используй команду вставки в нужном окне'],capture_output=True,timeout=3600)
            if reply.stdout.strip()==b'copy':
                subprocess.run(['wl-copy'],input=text.encode(),check=True,timeout=4)
                subprocess.run(['notify-send','-a','Remark','Текст скопирован'],timeout=3)
        except (OSError,subprocess.SubprocessError):
            print('[Remark] Manual copy failed',flush=True)
    threading.Thread(target=run,daemon=True).start()
    return False

def clipboard_ready(injector, text):
    if os.getenv('REMARK_FAST_PASTE') != '1':
        time.sleep(.15)
        return injector._save_clipboard() == text.encode()
    deadline = time.monotonic() + .15
    while True:
        if injector._save_clipboard() == text.encode():
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(.01)


def paste(injector, text, target):
    start = time.monotonic()
    try:
        return _paste(injector, text, target)
    finally:
        if os.getenv('REMARK_TIMING') == '1':
            print(f'[Remark] paste_ms={(time.monotonic()-start)*1000:.1f}', flush=True)


def _paste(injector, text, target):
    chord = resolve(injector, target) if target else None
    if chord is False:
        return False
    prefs = settings()
    text = format_text(text, (target or {}).get("class"), prefs)
    apps = prefs.get('apps', {})
    if (target and prefs.get('context_apps') and isinstance(apps, dict) and
            apps.get(target.get('class')) != 'literal' and matches(target)):
        text = join_context(text, field_tail(target, prefs['context_apps']))
    if not text.strip():
        return False
    if target:
        remember(text)
    if not chord or not matches(target):
        return offer(text)
    pasted = False
    try:
        saved = injector._save_clipboard()
        if matches(target) and injector._copy_text_to_clipboard(text):
            try:
                if (clipboard_ready(injector, text) and matches(target)
                        and injector._save_clipboard() == text.encode()):
                    pasted = injector._send_shortcut_hyprland(chord, target['address'])
            finally:
                # Upstream restores only when the clipboard still contains our text.
                injector._restore_clipboard(saved, injected=text.encode(), delay=5 if pasted else 0)
    except (OSError, subprocess.SubprocessError, RuntimeError):
        # Never retry a dispatch or disclose the text in diagnostics.
        print('[Remark] Clipboard or dispatch failed', flush=True)
    return pasted or offer(text)
