import json
import unittest
from unittest.mock import Mock, patch
import paste_keys
import guard


class KeyMap(unittest.TestCase):
    def setUp(self):
        self.target = {'class':'kitty', 'address':'0x123'}
        self.injector = Mock(config_manager=None)
        self.injector._get_application_rule.return_value = (None, None)
        self.injector._resolve_paste_chord.return_value = ('ctrl+shift+v', None)

    @patch('paste_keys.subprocess.check_output')
    def test_reload_and_layout(self, probe):
        for keys, expected in [(['ctrl+м','ctrl+v'],'ctrl+v'),(['alt+y'],'alt+y'),(['shift+insert'],'shift+insert'),([],None),(['ctrl+v;bad'],None)]:
            probe.return_value = json.dumps(keys)
            self.assertEqual(paste_keys.resolve(self.injector,self.target), expected)

    @patch('paste_keys.kitty_shortcut')
    def test_overrides(self, probe):
        self.injector._get_application_rule.return_value = ('kitty', {'auto_paste':'ctrl+shift+v'})
        self.assertEqual(paste_keys.resolve(self.injector,self.target),'ctrl+shift+v')
        self.injector._resolve_paste_chord.return_value = (False, 'kitty')
        self.assertIs(paste_keys.resolve(self.injector,self.target),False)
        probe.assert_not_called()

    @patch('guard.remember')
    @patch('guard.offer', return_value=False)
    @patch('paste_keys.subprocess.check_output', side_effect=OSError)
    def test_unavailable(self, probe, offer, remember):
        self.assertFalse(guard.paste(self.injector,'text',self.target))
        offer.assert_called_once_with('text')
        self.injector._copy_text_to_clipboard.assert_not_called()
        self.injector._send_shortcut_hyprland.assert_not_called()
