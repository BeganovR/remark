"""Preview an edit to a Wayland primary selection. Never synthesize keystrokes."""
import argparse
import http.client
import json
import re
import subprocess
import sys


def clean(text):
    text = re.sub(r'(?iu)\b(\w+)(?:[ \t]+\1\b)+', r'\1', text)
    return re.sub(r'[ \t]+([.,!?])', r'\1', text)


def generate(text, model, instruction):
    if not re.fullmatch(r'[\w.:/-]+', model) or 'cloud' in model.lower():
        raise ValueError('Choose an installed offline model')
    conn = http.client.HTTPConnection('127.0.0.1', 11434, timeout=60)
    try:
        body = json.dumps({'model': model, 'stream': False, 'prompt': text,
                           'system': instruction + ' Return edited text only.'})
        conn.request('POST', '/api/generate', body, {'Content-Type': 'application/json'})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError('Local model unavailable')
        data = json.loads(response.read(1048576))
        value = data.get('response') if isinstance(data, dict) else None
        if not isinstance(value, str) or not value.strip():
            raise ValueError('Empty response')
        return value
    finally:
        conn.close()


def preview(text, result):
    from PyQt6.QtWidgets import QApplication, QDialog, QVBoxLayout, QPlainTextEdit, QDialogButtonBox
    app = QApplication.instance() or QApplication([])
    dialog = QDialog()
    dialog.setWindowTitle('Remark: сравнить и скопировать')
    layout = QVBoxLayout(dialog)
    source = QPlainTextEdit(text)
    source.setReadOnly(True)
    layout.addWidget(source)
    draft = QPlainTextEdit(result)
    layout.addWidget(draft)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
    buttons.addButton('Скопировать', QDialogButtonBox.ButtonRole.AcceptRole)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    dialog.resize(640, 480)
    if dialog.exec():
        subprocess.run(['wl-copy'], input=draft.toPlainText().encode(), check=True, timeout=4)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model')
    parser.add_argument('--translate', metavar='LANGUAGE')
    parser.add_argument('--instruction', default='Remove filler words and repetitions, preserve meaning and language.')
    args = parser.parse_args()
    if args.translate:
        if not args.model:
            parser.error('--translate requires an installed offline --model')
        args.instruction = 'Translate the selection into ' + args.translate
    try:
        raw = subprocess.check_output(['wl-paste', '--primary', '--no-newline', '--type', 'text'], timeout=3)
        if not raw.strip() or len(raw) > 32768:
            raise ValueError('Select 1 to 32768 bytes of text')
        text = raw.decode()
        result = generate(text, args.model, args.instruction) if args.model else clean(text)
        preview(text, result)
    except (ValueError, OSError, subprocess.SubprocessError, http.client.HTTPException):
        sys.exit('Check the text selection and optional local model')


if __name__ == '__main__':
    main()
