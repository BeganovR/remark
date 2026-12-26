import json
from pathlib import Path
import tempfile
import unittest
import theme


class Theme(unittest.TestCase):
    def test_numeric_only(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d)
            dest = src/'out'
            dest.mkdir()
            (src/'background.png').write_bytes(b'\x89PNG\r\n\x1a\n')
            for invalid in [[], [[9]*25]*2, [[6]*26]*2, [['code']*26]*2]:
                (src/'profiles.json').write_text(json.dumps(invalid))
                with self.assertRaises(ValueError):
                    theme.install(src, dest)
            (src/'profiles.json').write_text(json.dumps([[8]*26]*2))
            theme.install(src, dest)
            self.assertIn('custom = true', (dest/'theme.js').read_text())
