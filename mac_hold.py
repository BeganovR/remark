"""Opt-in hold-to-talk; no event taps and no simulated keystrokes."""
import ctypes
from pathlib import Path
from PyQt6.QtCore import QTimer, QCoreApplication, Qt
from PyQt6.QtWidgets import QComboBox


class Hold:
    def __init__(self, window, layout, cached):
        self.cached = cached
        self.win = window
        self.active = self.down = False
        self.lib = ctypes.CDLL(str(Path(__file__).with_name('focus.dylib')))
        self.lib.remark_insert.argtypes = [ctypes.c_char_p]
        self.lib.remark_status.argtypes = [ctypes.c_uint16]
        self.lib.remark_capture.restype = self.lib.remark_clear.restype = None
        self.combo = QComboBox()
        for name, code in [('Фоновая запись выключена',0),('Удерживать правый Option',61),('Удерживать F8',100)]:
            self.combo.addItem(name,code)
        layout.addWidget(self.combo)
        self.timer = QTimer(window)
        self.timer.timeout.connect(self.poll)
        self.combo.currentIndexChanged.connect(self.change)

    def change(self):
        self.timer.stop()
        self.down = True  # require a release before arming
        if self.active:
            self.clear()
            self.win.abort()
        if self.combo.currentData():
            self.timer.start(40)

    def clear(self):
        self.active = False
        self.lib.remark_clear()

    def poll(self):
        w = self.win
        status = self.lib.remark_status(self.combo.currentData())
        if status < 0:
            self.combo.setCurrentIndex(0)
            w.status.setText('Правый Option занят Remark, выбери F8' if status == -1 else
                             'Разреши мониторинг ввода в настройках macOS и выбери клавишу заново')
            return
        if self.down == bool(status):
            return
        self.down = bool(status)
        if not self.down:
            if self.active and w.mic.source:
                w.stop()
            return
        if self.active or w.mic.source or not w.record.isEnabled() or w.isActiveWindow():
            return
        if QCoreApplication.instance().checkPermission(w.mic.permission) != Qt.PermissionStatus.Granted:
            w.status.setText('Сначала нажми «Запись» в Remark и разреши микрофон')
            return
        if not self.cached():
            w.status.setText('Сначала загрузи модель кнопкой «Запись»')
            return
        self.lib.remark_capture()
        self.active = True
        w.mic.begin()
        if not w.mic.source:
            self.clear()

    def deliver(self, text):
        try:
            return bool(text and '\x00' not in text and self.lib.remark_insert(text.encode()))
        finally:
            self.clear()
