"""Portable local microphone and file transcription. No compositor integration required."""
import argparse
import os
import subprocess
import sys
import wave
from pathlib import Path
from portable import meter, import_profile, export_profile
from formatting import format_text, settings

MAC = sys.platform == 'darwin'
RATE = 16000
LIMIT = RATE * 2 * 300
MODEL = 'nemo-parakeet-tdt-0.6b-v3'


def read_wave(path):
    with wave.open(str(path), 'rb') as w:
        if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (RATE, 1, 2):
            raise ValueError('Expected 16 kHz mono PCM16')
        if w.getnframes()*2 > LIMIT:
            raise ValueError('Recording exceeds five minutes')
        return w.readframes(w.getnframes())


def recognize(raw, engine):
    import numpy as np
    signal_data = np.frombuffer(raw, dtype='<i2').astype('float32') / 32768
    if not len(signal_data) or not np.any(signal_data):
        return ''
    options = {'technical': True, **settings()}
    return format_text(engine.recognize(signal_data, sample_rate=RATE).strip(),
                       'remark-desktop', options)


def load_model():
    import onnx_asr
    providers = ['CPUExecutionProvider'] if MAC else None
    return onnx_asr.load_model(MODEL, quantization='int8', providers=providers)


def model_cached():
    from huggingface_hub.constants import HF_HUB_CACHE
    snapshots = Path(HF_HUB_CACHE)/'models--istupakov--parakeet-tdt-0.6b-v3-onnx'/'snapshots'
    return complete_snapshot(snapshots)


def complete_snapshot(snapshots):
    files = ('config.json', 'vocab.txt', 'decoder_joint-model.int8.onnx', 'encoder-model.int8.onnx')
    return any(all((folder/name).is_file() for name in files) for folder in snapshots.glob('*'))


def sources():
    try:
        result = subprocess.run(['pactl','list','short','sources'], capture_output=True,
                                text=True, timeout=2, check=True)
        return [row[1] for line in result.stdout.splitlines()
                if len(row := line.split()) > 1 and not row[1].endswith('.monitor')]
    except (OSError, subprocess.SubprocessError):
        return []


def desktop(test=None):
    from PyQt6.QtCore import QProcess, QThread, QTimer, pyqtSignal, Qt
    from PyQt6.QtGui import QKeySequence, QShortcut
    from PyQt6.QtWidgets import (QApplication,QComboBox,QLabel,QProgressBar,
        QPushButton,QPlainTextEdit,QVBoxLayout,QWidget,QMessageBox,
        QDialog,QCheckBox,QDialogButtonBox)
    import numpy as np

    class Decoder(QThread):
        ready = pyqtSignal(str, bool)
        engine = None
        raw = b''

        def run(self):
            try:
                if self.engine is None:
                    self.engine = load_model()
                self.ready.emit(recognize(self.raw, self.engine), True)
            except Exception:
                self.ready.emit('', False)
            finally:
                self.raw = b''

    class Download(QThread):
        done = pyqtSignal(str)

        def run(self):
            try:
                from mac_update import download
                dest = download(self.folder)
                self.done.emit('Загружено: ' + dest.name if dest else 'Установлена актуальная версия')
            except (OSError, ValueError, subprocess.SubprocessError):
                self.done.emit('Проверь сеть, подпись и наличие архива в папке')

    class Window(QWidget):
        def __init__(self):
            super().__init__()
            self.setWindowTitle('Remark')
            self.overlay = meter(self)
            self.hold = None
            self.mic = None
            if MAC:
                from mac_audio import Capture
                self.mic = Capture(self)
            self.resize(490,350)
            self.source = QComboBox()
            self.source.addItem('Системный микрофон', None)
            self.refresh = QPushButton('Обновить микрофоны')
            self.refresh.clicked.connect(self.devices)
            self.devices()
            self.status = QLabel('Нажми «Запись», чтобы начать')
            self.level = QProgressBar()
            self.level.setTextVisible(False)
            self.record = QPushButton('Запись')
            self.cancel = QPushButton('Отмена (Esc)')
            self.cancel.setEnabled(False)
            self.result = QPlainTextEdit()
            self.result.setTabChangesFocus(True)
            self.copy = QPushButton('Скопировать')
            self.copy.setEnabled(False)
            self.options = QPushButton('Настройки текста')
            box = QVBoxLayout(self)
            for w in (self.source,self.refresh,self.status,self.level,self.record,self.cancel,self.result,self.copy,self.options):
                box.addWidget(w)
            if MAC and Path(__file__).with_name('focus.dylib').exists():
                from mac_hold import Hold
                self.hold = Hold(self, box, model_cached)
                self.download = Download(self)
                self.download.done.connect(self.status.setText)
                self.upgrade = QPushButton('Проверить и скачать обновление')
                self.upgrade.clicked.connect(self.check_update)
                self.download.finished.connect(lambda: self.upgrade.setEnabled(True))
                box.addWidget(self.upgrade)
            self.pending = QComboBox()
            self.recovery = QPlainTextEdit()
            self.recovery.setReadOnly(True)
            self.pending.currentIndexChanged.connect(lambda _: self.recovery.setPlainText(self.pending.currentData() or ''))
            self.recovery.setMaximumHeight(110)
            self.copy_recovery = QPushButton('Скопировать новую диктовку')
            self.dismiss_recovery = QPushButton('Закрыть новую диктовку')
            for widget in (self.pending, self.recovery, self.copy_recovery, self.dismiss_recovery):
                box.addWidget(widget)
                widget.hide()
            self.copy_recovery.clicked.connect(lambda: app.clipboard().setText(self.recovery.toPlainText()))
            self.dismiss_recovery.clicked.connect(self.dismiss)
            self.buffer = bytearray()
            self.rec = QProcess(self)
            self.rec.readyReadStandardOutput.connect(self.collect)
            self.rec.finished.connect(self.finished)
            self.rec.errorOccurred.connect(self.error)
            self.install = QProcess(self)
            self.install.finished.connect(self.installed)
            self.install.errorOccurred.connect(lambda _: self.installed(1))
            self.decode = Decoder(self)
            self.decode.ready.connect(self.display)
            self.decode.finished.connect(lambda: self.record.setEnabled(True))
            self.record.clicked.connect(self.toggle)
            self.cancel.clicked.connect(self.abort)
            self.escape = QShortcut(QKeySequence(Qt.Key.Key_Escape),self)
            self.escape.activated.connect(self.abort)
            self.copy.clicked.connect(lambda: app.clipboard().setText(self.result.toPlainText()))
            self.result.textChanged.connect(lambda: self.copy.setEnabled(bool(self.result.toPlainText())))
            self.options.clicked.connect(self.configure)
            self.discard = self.requested = False

        def check_update(self):
            from PyQt6.QtWidgets import QFileDialog
            folder = QFileDialog.getExistingDirectory(self, 'Папка для новой версии')
            if folder:
                self.upgrade.setEnabled(False)
                self.download.folder = folder
                self.download.start()

        def configure(self):
            from preferences import OPTIONS
            from vocabulary import load, save
            path = Path(os.getenv('XDG_CONFIG_HOME') or Path.home()/'.config')/'remark-linux'/'preferences.json'
            try:
                old = load(path) if path.exists() else {}
                dialog = QDialog(self)
                dialog.setWindowTitle('Настройки текста')
                layout = QVBoxLayout(dialog)
                checks = {}
                for key in ('technical','commands','corrections'):
                    box = QCheckBox(OPTIONS[key])
                    box.setChecked(old.get(key, key == 'technical') is True)
                    checks[key] = box
                    layout.addWidget(box)
                from PyQt6.QtWidgets import QFileDialog
                from vocabulary import write
                def transfer(receive):
                    try:
                        choose = QFileDialog.getOpenFileName if receive else QFileDialog.getSaveFileName
                        name, _ = choose(dialog, 'Профиль Remark', '', 'JSON (*.json)')
                        if not name:
                            return
                        if receive:
                            merged = import_profile(old, load(Path(name)))
                            if QMessageBox.question(dialog, 'Импорт', 'Применить параметры текста и объединить словари?') == QMessageBox.StandardButton.Yes:
                                save(path, merged, old)
                                dialog.reject()
                        else:
                            write(Path(name), export_profile(dict(old, **{k:b.isChecked() for k,b in checks.items()})))
                    except (ValueError, OSError):
                        QMessageBox.warning(dialog, 'Профиль', 'Проверь формат, конфликты словаря или выбери новое имя файла')
                for receive, title in enumerate(('Экспорт настроек текста и словаря', 'Импорт профиля')):
                    button = QPushButton(title)
                    button.clicked.connect(lambda _, r=receive: transfer(r))
                    layout.addWidget(button)
                def send():
                    from PyQt6.QtWidgets import QInputDialog
                    from vocabulary import send_file
                    peer, ok = QInputDialog.getText(dialog, 'CDMS', 'На какое устройство отправить словарь и настройки текста?')
                    if ok and peer:
                        try:
                            profile = export_profile(dict(old, **{k:b.isChecked() for k,b in checks.items()}))
                            send_file(profile, peer, 'remark-profile.json')
                            QMessageBox.information(dialog, 'CDMS', 'Профиль отправлен')
                        except (OSError, ValueError, subprocess.SubprocessError):
                            QMessageBox.warning(dialog, 'CDMS', 'Проверь CDMS, имя устройства и права на приём файлов')
                button = QPushButton('Отправить профиль через CDMS')
                button.clicked.connect(send)
                layout.addWidget(button)
                flags = QDialogButtonBox.StandardButton
                buttons = QDialogButtonBox(flags.Save | flags.Cancel)
                buttons.accepted.connect(dialog.accept)
                buttons.rejected.connect(dialog.reject)
                layout.addWidget(buttons)
                if dialog.exec():
                    save(path, dict(old, **{k:b.isChecked() for k,b in checks.items()}), old)
            except (OSError,ValueError):
                self.status.setText('Не удалось сохранить настройки, проверь файл или открой окно заново')

        def prepare(self):
            if QMessageBox.question(self, 'Remark Desktop',
                    'Загрузить Parakeet с Hugging Face (около 640 МиБ)? Записи останутся на этом Mac') != QMessageBox.StandardButton.Yes:
                self.status.setText('Для распознавания нужна модель Parakeet')
                return
            self.status.setText('Загрузка Parakeet…')
            self.record.setEnabled(False)
            from PyQt6.QtCore import QProcessEnvironment
            env = QProcessEnvironment.systemEnvironment()
            env.remove('HF_HUB_OFFLINE')
            env.insert('HF_HUB_DISABLE_XET', '1')
            env.insert('PYINSTALLER_RESET_ENVIRONMENT', '1')
            self.install.setProcessEnvironment(env)
            args = [] if getattr(sys,'frozen',False) else [__file__]
            self.install.start(sys.executable, args+['--download-model'])

        def installed(self, code, *_):
            self.record.setEnabled(True)
            self.status.setText('Модель загружена' if not code else 'Загрузка не удалась, проверь сеть и повтори')

        def devices(self):
            selected = self.source.currentData()
            self.source.clear()
            self.source.addItem('Системный микрофон', None)
            if MAC:
                from mac_audio import inputs
                for ident, label in inputs():
                    self.source.addItem(label, ident)
            else:
                for name in sources():
                    self.source.addItem(name, name)
            self.source.setCurrentIndex(max(0,self.source.findData(selected)))

        def error(self, code):
            if code == QProcess.ProcessError.FailedToStart:
                self.reset()
                self.status.setText('Не удалось запустить parecord')

        def closeEvent(self, event):
            if self.hold and self.download.isRunning():
                event.ignore()
                return
            if self.mic:
                self.mic.end()
            if self.install.state() != QProcess.ProcessState.NotRunning:
                self.install.kill()
                self.install.waitForFinished(2000)
            if self.decode.isRunning():
                event.ignore()
                return
            if self.rec.state() != QProcess.ProcessState.NotRunning:
                self.discard = True
                self.rec.kill()
                self.rec.waitForFinished(1000)
            event.accept()

        def reset(self):
            self.overlay.finish()
            self.record.setText('Запись')
            self.record.setEnabled(True)
            self.cancel.setEnabled(False)
            self.source.setEnabled(True)
            self.refresh.setEnabled(True)
            self.level.setValue(0)

        def collect(self):
            block = bytes(self.rec.readAllStandardOutput())
            self.consume(block)

        def consume(self, block):
            self.buffer.extend(block)
            if len(block) >= 2:
                values = np.frombuffer(block[:len(block)//2*2],dtype='<i2').astype('float32')
                self.overlay.feed(values)
                self.level.setValue(min(100,int(np.sqrt(np.mean(values**2))/55)))
            if len(self.buffer) >= LIMIT and not self.requested:
                self.stop()

        def toggle(self):
            if self.rec.state() != QProcess.ProcessState.NotRunning:
                self.stop()
                return
            if self.mic:
                if self.mic.source:
                    self.stop()
                elif not model_cached():
                    self.prepare()
                else:
                    self.mic.begin()
                return
            self.begin_recording()
            args = ['--raw','--format=s16le','--channels=1','--rate=16000','--latency-msec=50']
            if self.source.currentData():
                args.append('--device='+self.source.currentData())
            self.rec.start('parecord',args)

        def begin_recording(self):
            self.overlay.start()
            self.buffer.clear()
            self.discard = self.requested = False
            self.cancel.setEnabled(True)
            self.source.setEnabled(False)
            self.refresh.setEnabled(False)
            self.record.setText('Завершить')
            self.status.setText('Идёт запись')

        def stop(self):
            self.requested = True
            self.record.setEnabled(False)
            if self.mic:
                if not self.discard:
                    self.mic.read()
                self.mic.end()
                self.finished()
            else:
                self.rec.terminate()

        def abort(self):
            if self.cancel.isEnabled():
                self.discard = True
                self.stop()

        def finished(self, *_):
            if not self.mic:
                self.collect()
            self.reset()
            if self.discard or not self.requested or len(self.buffer)<3200:
                if self.hold:
                    self.hold.clear()
                self.buffer.clear()
                self.status.setText('Запись отменена' if self.discard else 'Нет сигнала, проверь микрофон')
                return
            self.decode.raw = bytes(self.buffer[:min(LIMIT,len(self.buffer)//2*2)])
            self.buffer.clear()
            self.status.setText('Распознавание')
            self.record.setEnabled(False)
            self.decode.start()

        def dismiss(self):
            self.pending.removeItem(self.pending.currentIndex())
            if self.pending.count():
                self.recovery.setPlainText(self.pending.currentData())
                return
            self.recovery.clear()
            for widget in (self.pending, self.recovery, self.copy_recovery, self.dismiss_recovery):
                widget.hide()
            self.status.setText('Черновик не изменён')

        def recover(self, text):
            from datetime import datetime
            self.pending.addItem(datetime.now().strftime('Диктовка %H:%M:%S'), text)
            self.pending.setCurrentIndex(self.pending.count()-1)
            for widget in (self.pending, self.recovery, self.copy_recovery, self.dismiss_recovery):
                widget.show()
            self.status.setText('Новая диктовка ниже. Черновик не изменён')

        def display(self, text, ok):
            if self.hold and self.hold.active:
                if self.hold.deliver(text):
                    self.status.setText('Текст вставлен')
                    return
                self.showNormal()
                self.raise_()
                if text:
                    self.recover(text)
                    self.status.setText('Не удалось вставить. Скопируй новую диктовку и нажми ⌘V')
                    return
            if text and self.result.document().isModified() and self.result.toPlainText():
                self.recover(text)
                return
            if text:
                # Make a replacement reversible with the editor's Undo action.
                self.result.selectAll()
                self.result.insertPlainText(text)
                self.result.document().setModified(False)
            self.status.setText('Проверь текст перед копированием' if text else
                                'Нет речи' if ok else 'Проверь установку модели Parakeet')

    app = QApplication([sys.argv[0]])
    win = Window()
    win.show()
    if os.getenv('REMARK_UI_CHECK') == '1':
        assert not MAC or win.hold is not None
        win.overlay.start()
        QTimer.singleShot(400, app.quit)
    if test:
        test(app, win, QTimer)
    return app.exec()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--wav',type=Path)
    parser.add_argument('--download-model',action='store_true')
    args = parser.parse_args()
    if args.download_model:
        load_model()
    else:
        os.environ['HF_HUB_OFFLINE'] = '1'
        if args.wav:
            print(recognize(read_wave(args.wav),load_model()))
        else:
            sys.exit(desktop())
