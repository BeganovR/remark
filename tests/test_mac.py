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
