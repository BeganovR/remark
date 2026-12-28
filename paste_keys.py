"""Resolve single-step clipboard actions from Kitty's merged key map."""
import json
import os
import re
import subprocess

# Use Kitty's own parser to resolve includes, kitty_mod and clear_all_shortcuts.
# Only report direct clipboard shortcuts, never run a configured action here.
KITTY_MAP = '''
from kitty.config import load_config
from kitty.constants import config_dir
from kitty.types import human_repr_of_single_key
import json, os
config = load_config(os.path.join(config_dir, 'kitty.conf'))
keys = []
for trigger, rules in config.keyboard_modes[''].keymap.items():
    if len(rules) != 1:
        continue
    rule = rules[0]
    if rule.rest or rule.options.when_focus_on or rule.options.new_mode:
        continue
    action = rule.definition.split()
    if action == ['paste_from_clipboard'] or (len(action) == 2 and action[0] == 'kitten'
            and os.path.basename(action[1]) == 'smart_paste.py'):
        keys.append(human_repr_of_single_key(trigger, 0))
print(json.dumps(keys))
'''


def kitty_shortcut():
    try:
        keys = json.loads(subprocess.check_output(
            ['/usr/bin/kitty', '+runpy', KITTY_MAP], timeout=.6, stderr=subprocess.DEVNULL))
    except (ValueError, OSError, subprocess.SubprocessError):
        return None
    if not isinstance(keys, list):
        return None
    # Hyprland resolves the base keysym to a physical key, even in a second layout.
    for key in keys:
        if isinstance(key, str) and re.fullmatch(r'(?:(?:ctrl|shift|alt|super)\+)+(?:insert|[a-z0-9]|f(?:[1-9]|1\d|2[0-4]))', key):
            return key
    return None


def resolve(injector, target, matches=None):
    chord, _ = injector._resolve_paste_chord(target)
    if chord is False:
        return False
    kitty = any(str(target.get(name, '')).lower() == 'kitty' for name in ('class','initialClass'))
    if not kitty and isinstance(target.get('pid'), int):
        kitty = os.path.basename(os.path.realpath(f"/proc/{target['pid']}/exe")) == 'kitty'
    if not kitty:
        return chord
    # Preserve explicit application and global overrides over automatic discovery.
    _, rule = injector._get_application_rule(target)
    if isinstance(rule, dict) and isinstance(rule.get('auto_paste'), str) and rule['auto_paste'].strip():
        return chord
    cfg = injector.config_manager
    if cfg and (cfg.get_setting('paste_mode', None) or cfg.get_setting('shift_paste', None) is not None):
        return chord
    if matches is not None and not matches(target):
        return None
    return kitty_shortcut()
