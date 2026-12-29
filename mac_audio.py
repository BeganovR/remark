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
        self.pending = None

    def begin(self):
        app = QCoreApplication.instance()
        status = app.checkPermission(self.permission)
        if status == Qt.PermissionStatus.Undetermined:
            self.window.record.setEnabled(False)
            self.window.cancel.setEnabled(True)
            self.pending = request = object()
            app.requestPermission(self.permission, lambda permission: self.authorized(permission, request))
        else:
            self.pending = None
            self.authorized(self.permission, None)

    def authorized(self, permission, request):
        if request is not self.pending:
            return
        self.pending = None
        w = self.window
        w.cancel.setEnabled(False)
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
        stream = self.stream
        stream.readyRead.connect(lambda: self.read() if self.stream is stream else None)
        source = self.source
        source.stateChanged.connect(lambda state: self.state(source, state))
        if self.source.state() == QAudio.State.StoppedState:
            self.failed()
            return
        w.begin_recording()

    def state(self, source, state):
        if self.source is source and state == QAudio.State.StoppedState:
            QTimer.singleShot(0, lambda: self.interrupted() if self.source is source else None)

    def interrupted(self):
        self.end()
        self.window.finished(interrupted=True)

    def read(self):
        if self.stream and self.source.state() != QAudio.State.StoppedState:
            self.window.consume(bytes(self.stream.readAll()))

    def finish(self):
        if self.source and self.source.state() == QAudio.State.StoppedState:
            self.interrupted()
            return
        if not self.window.discard:
            self.read()
        self.end()
        self.window.finished()

    def end(self):
        if self.pending is not None:
            self.pending = None
            self.window.record.setEnabled(True)
            self.window.cancel.setEnabled(False)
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
