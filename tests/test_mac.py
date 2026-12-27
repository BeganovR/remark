import sys
import unittest
from unittest.mock import Mock, patch


@unittest.skipUnless(sys.platform == 'darwin', 'macOS only')
class Audio(unittest.TestCase):
    def setUp(self):
        try:
            import mac_audio
        except ImportError as exc:
            self.skipTest(str(exc))
        self.mac = mac_audio

    def test_denial_does_not_record(self):
        w = Mock()
        mic = self.mac.Capture(w)
        with patch.object(self.mac,'QCoreApplication') as core:
            app = core.instance.return_value
            app.checkPermission.return_value = self.mac.Qt.PermissionStatus.Denied
            mic.begin()
            app.requestPermission.assert_not_called()
            w.begin_recording.assert_not_called()
            self.assertIsNone(mic.source)

    def test_ready_read_and_close(self):
        w = Mock()
        mic = self.mac.Capture(w)
        mic.source, mic.stream = Mock(),Mock()
        source = mic.source
        mic.stream.readAll.return_value = b'\x08\x00'
        mic.read()
        w.consume.assert_called_once_with(b'\x08\x00')
        mic.end()
        mic.end()
        source.stop.assert_called_once()
        self.assertIsNone(mic.stream)

    def test_abort_disconnected_stream_then_record_again(self):
        import standalone
        mac = self.mac

        class HeadlessWidget:
            def __init_subclass__(cls):
                cls.__init__ = lambda self: None

        with patch('PyQt6.QtWidgets.QWidget', HeadlessWidget), \
                patch('PyQt6.QtWidgets.QApplication'), \
                patch.object(HeadlessWidget, 'show', create=True), \
                patch.dict('os.environ', REMARK_UI_CHECK='0'):
            windows = []
            standalone.desktop(lambda app, win, timer: windows.append(win))
        w = windows[0]
        w.record, w.source, w.refresh, w.cancel = Mock(), Mock(), Mock(), Mock()
        w.overlay, w.level, w.status, w.decode = Mock(), Mock(), Mock(), Mock()
        w.hold = None
        w.buffer = bytearray()
        w.cancel.isEnabled.side_effect = lambda: w.cancel.setEnabled.call_args.args[0]
        mic = w.mic = mac.Capture(w)
        old, new = Mock(), Mock()
        for source in (old, new):
            source.error.return_value = mac.QAudio.Error.NoError
        w.source.currentData.return_value = None
        with patch.object(mac, 'QCoreApplication') as core, \
                patch.object(mac, 'QMediaDevices') as devices, \
                patch.object(mac, 'QAudioSource', side_effect=[old, new]), \
                patch.object(mac, 'QTimer') as timer:
            core.instance.return_value.checkPermission.return_value = mac.Qt.PermissionStatus.Granted
            devices.defaultAudioInput.return_value.isNull.return_value = False
            mic.begin()
            w.consume(b'a' * 3200)
            self.assertTrue(w.cancel.isEnabled())
            mic.state(mac.QAudio.State.StoppedState)
            delayed = timer.singleShot.call_args.args[1]
            stream = old.start.return_value
            stream.readAll.side_effect = RuntimeError('disconnected')
            w.abort()
            stream.readAll.assert_not_called()
            self.assertIsNone(mic.source)
            self.assertIsNone(mic.stream)
            old.stop.assert_called_once()
            old.deleteLater.assert_called_once()
            self.assertEqual(w.buffer, b'')
            w.decode.start.assert_not_called()

            mic.begin()
            fresh = new.start.return_value
            fresh.readAll.side_effect = [b'b' * 3200, b'cc']
            fresh.readyRead.connect.call_args.args[0]()
            delayed()
            self.assertIs(mic.source, new)
            self.assertIs(mic.stream, fresh)
            w.stop()
            self.assertEqual(w.decode.raw, b'b' * 3200 + b'cc')
            w.decode.start.assert_called_once()

    def test_conflict_cancels_pending_capture(self):
        from mac_hold import Hold
        hold = Hold.__new__(Hold)
        hold.lib = Mock()
        hold.win = Mock()
        hold.combo = Mock()
        hold.timer = Mock()
        hold.combo.currentData.return_value = 0
        hold.combo.setCurrentIndex.side_effect = lambda _: hold.change()
        hold.lib.remark_status.return_value = -1
        hold.active = True
        hold.poll()
        self.assertFalse(hold.active)
        hold.win.abort.assert_called_once()
        hold.lib.remark_insert.assert_not_called()
