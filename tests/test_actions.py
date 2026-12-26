import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import actions


class Actions(unittest.TestCase):
    def test_fifo(self):
        with tempfile.TemporaryDirectory() as d, patch.object(actions, 'runtime', return_value=Path(d)):
            path = Path(d)/'recording_control'
            os.mkfifo(path)
            fd = os.open(path,os.O_NONBLOCK|os.O_RDONLY)
            try:
                self.assertTrue(actions.cancel())
                self.assertEqual(os.read(fd,32), b'cancel\n')
            finally:
                os.close(fd)

    def test_expiry(self):
        r = actions.Replay()
        with patch('actions.time.monotonic',return_value=0) as t:
            r.keep([1,2],1)
            self.assertTrue(r.data)
            t.return_value=61
            r.expire()
            self.assertFalse(r.data)
            r.keep([1]*61,1)
            self.assertFalse(r.data)
            r.clear()

    def test_prefs(self):
        from preferences import changed
        origin = {'vocabulary': {'a':'b'}}
        saved = changed(origin, 'commands|preview\n')
        self.assertTrue(saved['early'])
        self.assertFalse(saved['replay'])
        self.assertEqual(saved['vocabulary'], origin['vocabulary'])
        self.assertFalse(changed(saved, '')['commands'])
        self.assertRaises(ValueError, changed, origin, 'other')
