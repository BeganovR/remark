import unittest
from portable import export_profile, import_profile


class Profile(unittest.TestCase):
    def test_roundtrip(self):
        data = {'commands': True, 'vocabulary': {'код':'Code'}}
        profile = export_profile(dict(data, history=['secret'], model='secret', replay=True, token='secret'))
        self.assertNotIn('secret', str(profile))
        self.assertEqual(import_profile({'replay': False}, profile), dict(data, replay=False))

    def test_reject(self):
        original = {'vocabulary': {'Код': 'A'}}
        for extra in ({'options': {'replay':True}}, {'version':True}, {'unknown':0},
                      {'vocabulary': {'код':'B'}}, {'options':{'commands':1}}):
            with self.assertRaises(ValueError):
                import_profile(original, dict(export_profile({}), **extra))
