"""Shared, explicitly exported preferences and local audio indicator."""
from vocabulary import merge, validate

KEYS = ('technical', 'commands', 'corrections')


def export_profile(config):
    flags = {k: config[k] for k in KEYS if type(config.get(k)) is bool}
    return {'version': 1, 'options': flags, 'vocabulary': validate(config.get('vocabulary', {}))}


def import_profile(config, profile):
    if (set(profile) != {'version', 'options', 'vocabulary'} or type(profile['version']) is not int
            or profile['version'] != 1 or not isinstance(profile['options'], dict)
            or any(k not in KEYS or type(v) is not bool for k,v in profile['options'].items())):
        raise ValueError('Unsupported profile')
    words = merge(config.get('vocabulary', {}), profile['vocabulary'])
    return {**config, **profile['options'], 'vocabulary': words}


def meter(parent):
    from PyQt6.QtWidgets import QWidget
    from PyQt6.QtCore import QTimer, Qt, QRectF
    from PyQt6.QtGui import QPainter, QColor
    import numpy as np

    class Meter(QWidget):
        def __init__(self):
            super().__init__(parent, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
                             Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus |
                             Qt.WindowType.WindowTransparentForInput)
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
            self.resize(216,44)
            self.bars = np.zeros(26)
            self.timer = QTimer(self)
            self.timer.timeout.connect(self.tick)

        def start(self):
            self.bars.fill(0)
            bounds = parent.screen().availableGeometry()
            self.move(bounds.center().x()-108,bounds.bottom()-136)
            self.show()
            self.timer.start(33)

        def finish(self):
            self.timer.stop()
            self.hide()

        def feed(self, values):
            if values.size >= 26:
                rms = np.sqrt(np.mean(values[-(values.size//26)*26:].reshape(26,-1)**2,axis=1))
                self.bars = np.maximum(self.bars, np.clip((rms-65)/2900,0,1)**.6)

        def tick(self):
            self.bars *= .87
            self.update()

        def paintEvent(self, event):
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(48,48,48,245))
            p.drawRoundedRect(self.rect(),16,16)
            for i,level in enumerate(self.bars):
                h = 3+25*level
                p.setBrush(QColor(150+int(37*level),150+int(50*level),150+int(105*level)))
                p.drawRoundedRect(QRectF(13+i*7.45,22-h/2,3.5,h),1.75,1.75)
    return Meter()
