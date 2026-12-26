"""Portable local microphone and file transcription. No compositor integration required."""
import argparse
import os
import subprocess
import sys
import wave
from pathlib import Path
from formatting import format_text, settings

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
    return format_text(engine.recognize(signal_data, sample_rate=RATE).strip(),
                       'remark-desktop', settings())


def load_model():
    import onnx_asr
    return onnx_asr.load_model(MODEL, quantization='int8')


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
        QPushButton,QPlainTextEdit,QVBoxLayout,QWidget)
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

    class Window(QWidget):
        def __init__(self):
            super().__init__()
            self.setWindowTitle('Remark')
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
            self.copy = QPushButton('Скопировать')
            self.copy.setEnabled(False)
            self.options = QPushButton('Настройки текста')
            box = QVBoxLayout(self)
            for w in (self.source,self.refresh,self.status,self.level,self.record,self.cancel,self.result,self.copy,self.options):
                box.addWidget(w)
            self.buffer = bytearray()
            self.rec = QProcess(self)
            self.rec.readyReadStandardOutput.connect(self.collect)
            self.rec.finished.connect(self.finished)
            self.rec.errorOccurred.connect(self.error)
            self.decode = Decoder(self)
            self.decode.ready.connect(self.display)
            self.decode.finished.connect(lambda: self.record.setEnabled(True))
            self.record.clicked.connect(self.toggle)
            self.cancel.clicked.connect(self.abort)
            self.escape = QShortcut(QKeySequence(Qt.Key.Key_Escape),self)
            self.escape.activated.connect(self.abort)
            self.copy.clicked.connect(lambda: app.clipboard().setText(self.result.toPlainText()))
            self.result.textChanged.connect(lambda: self.copy.setEnabled(bool(self.result.toPlainText())))
            self.options.clicked.connect(lambda: subprocess.Popen([sys.executable,str(Path(__file__).with_name('preferences.py')), '--desktop']))
            self.discard = self.requested = False

        def devices(self):
            selected = self.source.currentData()
            self.source.clear()
            self.source.addItem('Системный микрофон', None)
            for name in sources():
                self.source.addItem(name, name)
            self.source.setCurrentIndex(max(0,self.source.findData(selected)))

        def error(self, code):
            if code == QProcess.ProcessError.FailedToStart:
                self.reset()
                self.status.setText('Не удалось запустить parecord')

        def closeEvent(self, event):
            if self.decode.isRunning():
                event.ignore()
                return
            if self.rec.state() != QProcess.ProcessState.NotRunning:
                self.discard = True
                self.rec.kill()
                self.rec.waitForFinished(1000)
            event.accept()

        def reset(self):
            self.record.setText('Запись')
            self.record.setEnabled(True)
            self.cancel.setEnabled(False)
            self.source.setEnabled(True)
            self.refresh.setEnabled(True)
            self.level.setValue(0)

        def collect(self):
            block = bytes(self.rec.readAllStandardOutput())
            self.buffer.extend(block)
            if len(block) >= 2:
                values = np.frombuffer(block[:len(block)//2*2],dtype='<i2').astype('float32')
                self.level.setValue(min(100,int(np.sqrt(np.mean(values**2))/55)))
            if len(self.buffer) >= LIMIT and not self.requested:
                self.stop()

        def toggle(self):
            if self.rec.state() != QProcess.ProcessState.NotRunning:
                self.stop()
                return
            self.buffer.clear()
            self.discard = self.requested = False
            self.cancel.setEnabled(True)
            self.source.setEnabled(False)
            self.refresh.setEnabled(False)
            self.record.setText('Завершить')
            self.status.setText('Идёт запись')
            args = ['--raw','--format=s16le','--channels=1','--rate=16000','--latency-msec=50']
            if self.source.currentData():
                args.append('--device='+self.source.currentData())
            self.rec.start('parecord',args)

        def stop(self):
            self.requested = True
            self.record.setEnabled(False)
            self.rec.terminate()

        def abort(self):
            if self.cancel.isEnabled():
                self.discard = True
                self.stop()

        def finished(self, *_):
            self.collect()
            self.reset()
            if self.discard or not self.requested or len(self.buffer)<3200:
                self.buffer.clear()
                self.status.setText('Запись отменена' if self.discard else 'Нет сигнала, проверь микрофон')
                return
            self.decode.raw = bytes(self.buffer[:min(LIMIT,len(self.buffer)//2*2)])
            self.buffer.clear()
            self.status.setText('Распознавание')
            self.record.setEnabled(False)
            self.decode.start()

        def display(self, text, ok):
            if text:
                self.result.setPlainText(text)
            self.status.setText('Проверь текст перед копированием' if text else
                                'Нет речи' if ok else 'Проверь установку модели Parakeet')

    app = QApplication([sys.argv[0]])
    win = Window()
    win.show()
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
