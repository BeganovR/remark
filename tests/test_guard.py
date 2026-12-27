import unittest
from unittest.mock import MagicMock, patch
import guard


class FocusTest(unittest.TestCase):
    def test_paste(self):
        a = {'address': '0x123', 'pid': 12, 'class': 'test-editor'}
        b = dict(a, address='0x124')
        for seq in ([b], [None], [dict(a, pid=44)], [a,b], [a,a,b], [a,a,a]):
            with self.subTest(seq=seq), patch.object(guard, 'focused', side_effect=seq), \
                    patch.object(guard, 'offer', return_value=False) as offer:
                m = MagicMock()
                m._resolve_paste_chord.return_value = ('ctrl+v', None)
                m._save_clipboard.return_value = b'test'
                m._send_shortcut_hyprland.return_value = True
                ok = guard.paste(m, 'test', a)
                self.assertEqual(ok, seq == [a,a,a])
                self.assertEqual(offer.called, not ok)
                self.assertEqual(m._send_shortcut_hyprland.called, ok)
                self.assertEqual(m._copy_text_to_clipboard.called, len(seq) == 3)

    def test_manual_copy(self):
        for action in (b'copy\n', b''):
            with self.subTest(action=action), patch.object(guard.threading, 'Thread',
                    side_effect=lambda target, daemon: MagicMock(start=target)), \
                    patch.object(guard.subprocess, 'run') as run:
                run.return_value.stdout = action
                guard.offer('test phrase')
                self.assertEqual(run.call_count, 3 if action else 1)
                self.assertNotIn('test phrase', str(run.call_args_list[0]))
                if action:
                    self.assertEqual(run.call_args_list[1].kwargs['input'], b'test phrase')

    @patch.dict('os.environ', REMARK_FAST_PASTE='1')
    def test_readback(self):
        m = MagicMock()
        m._save_clipboard.side_effect = [None, b'hello']
        self.assertTrue(guard.clipboard_ready(m, 'hello'))
        m._save_clipboard.side_effect = None
        m._save_clipboard.return_value = b'something else'
        self.assertFalse(guard.clipboard_ready(m, 'hello'))
