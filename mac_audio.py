"""Core Audio via Qt. Request access only on an explicit record action."""
from PyQt6.QtCore import QCoreApplication, QMicrophonePermission, Qt, QTimer
from PyQt6.QtMultimedia import QAudio, QAudioFormat, QAudioSource, QMediaDevices


def inputs():
    return [(bytes(d.id()), d.description()) for d in QMediaDevices.audioInputs()]


class Capture:
    def __init__(self, window):
        self.window = window
        self.source = self.stream = None
        self.permission = QMicrophonePermission()

    def begin(self):
        app = QCoreApplication.instance()
        status = app.checkPermission(self.permission)
        if status == Qt.PermissionStatus.Undetermined:
            self.window.record.setEnabled(False)
            app.requestPermission(self.permission, self.authorized)
        else:
            self.authorized(self.permission)

    def authorized(self, permission):
        w = self.window
        w.record.setEnabled(True)
        if QCoreApplication.instance().checkPermission(permission) != Qt.PermissionStatus.Granted:
            w.status.setText('Разреши доступ: Настройки системы → Конфиденциальность → Микрофон')
            return
        selected = w.source.currentData()
        device = QMediaDevices.defaultAudioInput() if not selected else next(
            (d for d in QMediaDevices.audioInputs() if bytes(d.id()) == selected), None)
        fmt = QAudioFormat()
        fmt.setChannelCount(1)
        fmt.setSampleRate(16000)
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        if not device or device.isNull() or not device.isFormatSupported(fmt):
            w.status.setText('Выбери доступный микрофон с поддержкой 16 кГц')
            return
        self.source = QAudioSource(device, fmt, w)
        self.stream = self.source.start()
        if not self.stream or self.source.error() != QAudio.Error.NoError:
            self.failed()
            return
        self.stream.readyRead.connect(self.read)
        self.source.stateChanged.connect(self.state)
        w.begin_recording()

    def state(self, state):
        if self.source and state == QAudio.State.StoppedState:
            device = self.source
            QTimer.singleShot(0, lambda: self.failed() if self.source is device else None)

    def read(self):
        if self.stream:
            self.window.consume(bytes(self.stream.readAll()))

    def end(self):
        source, self.source = self.source, None
        if source:
            self.stream = None
            source.stop()
            source.deleteLater()

    def failed(self):
        self.end()
        self.window.buffer.clear()
        if self.window.hold:
            self.window.hold.clear()
        self.window.reset()
        self.window.status.setText('Нет доступа к микрофону или устройство отключено')
