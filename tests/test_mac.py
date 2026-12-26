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
