import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import mac_update


class Download(unittest.TestCase):
    def test_old_or_untrusted(self):
        with tempfile.TemporaryDirectory() as d, patch('mac_update.fetch') as get:
            root = Path(d)
            (root/'VERSION').write_text('2.2.0')
            for version in ('2.2.0','2.1.9'):
                get.return_value = mac_update.BASE+'/tag/v'+version
                self.assertIsNone(mac_update.download(d,root))
            get.return_value = 'https://example.net/tag/v9.0.0'
            with self.assertRaises(ValueError):
                mac_update.download(d,root)
            self.assertEqual(get.call_count,3)
