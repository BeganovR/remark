import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from panel.status_feed import sample
from recall import Recent


class Recovery(unittest.TestCase):
    def test_expiry(self):
        with patch('recall.time.monotonic', return_value=0) as clock:
            r = Recent()
            r.add('one')
            r.add('two')
            self.assertEqual(r.get(), 'two')
            self.assertIsNone(r.get(1))
            clock.return_value = 301
            self.assertIsNone(r.get())

    def test_mic_reconnect_and_stale_feed(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            error = root / '.mic_zero_volume'
            error.touch()
            self.assertEqual(sample(root)['phase'], 'mic_error')
            os.utime(error, (1, 1))
            self.assertEqual(sample(root)['phase'], 'idle')
            (root/'recording_status').write_text('true')
            feed = root/'mic_osd_level_feed'
            feed.write_text('0.4 ' + '0.05 '*26)
            self.assertEqual(len(sample(root)['bars']), 13)
            os.utime(feed, (1, 1))
            self.assertEqual(sample(root)['level'], 0)
