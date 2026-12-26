import unittest
from unittest.mock import Mock
from early import finish
try:
    import numpy as np
except ImportError:
    np = None


@unittest.skipIf(np is None, 'requires numpy in recognition environment')
class Pause(unittest.TestCase):
    def test_silence_only(self):
        prefix = np.array([.32, .21, 0.])
        s = Mock(audio=prefix, rate=16000, language=None, result='first')
        full = Mock(return_value='full')
        for data, expected in [([.32, .21, 0., 0.], 'first'),
                               ([.32, .21, 0., .03], 'full'),
                               ([.11, .21, 0.], 'full'), ([.32], 'full')]:
            self.assertEqual(finish(s, full, np.array(data), sample_rate=16000), expected)
        self.assertEqual(full.call_count, 3)

    def test_tail(self):
        from early import endpoint
        a = np.r_[.8, np.zeros(150), .003, np.zeros(70)]
        np.testing.assert_array_equal(endpoint(a, 100), a[:177])
        np.testing.assert_array_equal(endpoint(a[:154], 100), a[:154])
