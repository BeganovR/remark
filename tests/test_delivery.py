import os
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

import guard


class Delivery(unittest.TestCase):
    def setUp(self):
        self.target = {'pid': 53, 'class': 'test', 'address': '0x987'}
        self.injector = Mock()
        self.injector._resolve_paste_chord.return_value = ('ctrl+v', None)
        self.injector._save_clipboard.side_effect = [b'prior', b'Phrase', b'Phrase']
        self.injector._send_shortcut_hyprland.return_value = True
        for name, result in [('focused', self.target), ('offer', False), ('remember', None),
                             ('settings', {'vocabulary': {'term': 'Phrase'}})]:
            mock = patch.object(guard, name, return_value=result)
            self.addCleanup(mock.stop)
            setattr(self, name, mock.start())

    def test_missing_focus(self):
        self.assertFalse(guard.paste(self.injector, 'term', None))
        self.offer.assert_called_once_with('Phrase')
        self.remember.assert_not_called()
        self.injector._save_clipboard.assert_not_called()

    @patch.dict(os.environ, REMARK_FAST_PASTE='0')
    def test_external_copy_during_wait(self):
        self.injector._save_clipboard.side_effect = [b'prior', b'new copy']
        self.assertFalse(guard.paste(self.injector, 'term', self.target))
        self.injector._send_shortcut_hyprland.assert_not_called()
        self.offer.assert_called_once_with('Phrase')

    def test_external_copy_during_focus_check(self):
        for fast in ('0', '1'):
            with self.subTest(fast=fast), patch.dict(os.environ, REMARK_FAST_PASTE=fast):
                self.injector._save_clipboard.side_effect = [b'prior', b'Phrase', b'other']
                self.assertFalse(guard.paste(self.injector, 'term', self.target))
                self.injector._send_shortcut_hyprland.assert_not_called()

    def test_single_attempt(self):
        self.injector._send_shortcut_hyprland.side_effect = subprocess.TimeoutExpired('dispatch', .4)
        self.assertFalse(guard.paste(self.injector, 'term', self.target))
        self.injector._send_shortcut_hyprland.assert_called_once()
        self.offer.assert_called_once_with('Phrase')
        self.injector._restore_clipboard.assert_called_once()

    def test_failed_restore_no_duplicate(self):
        self.injector._restore_clipboard.side_effect = OSError('clipboard')
        self.assertTrue(guard.paste(self.injector, 'term', self.target))
        self.injector._send_shortcut_hyprland.assert_called_once()
        self.offer.assert_not_called()

    def test_disabled_remains_private(self):
        self.injector._resolve_paste_chord.return_value = (False, 'test')
        self.assertFalse(guard.paste(self.injector, 'term', self.target))
        self.remember.assert_not_called()
        self.offer.assert_not_called()


class Draft(unittest.TestCase):
    def test_result_tab_navigation(self):
        try:
            import PyQt6
            import numpy
        except ImportError:
            self.skipTest('requires Qt and NumPy')
        script = '''
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
import standalone

standalone.MAC = False
standalone.sources = lambda: []

def check(app, win, timer):
    win.result.setFocus()
    app.processEvents()
    assert win.result.hasFocus()
    win.result.insertPlainText('альфа')
    assert win.copy.isEnabled()
    QTest.keyClick(win.result, Qt.Key.Key_Tab)
    assert win.result.toPlainText() == 'альфа', repr(win.result.toPlainText())
    assert win.copy.hasFocus()
    QTest.keyClick(win.copy, Qt.Key.Key_Tab, Qt.KeyboardModifier.ShiftModifier)
    assert win.result.hasFocus()
    assert win.result.toPlainText() == 'альфа'
    win.result.clear()
    assert not win.copy.isEnabled()
    QTest.keyClick(win.result, Qt.Key.Key_Tab)
    assert win.options.hasFocus()
    assert win.result.toPlainText() == ''
    timer.singleShot(0, app.quit)

standalone.desktop(check)
'''
        subprocess.run([sys.executable, '-c', script], timeout=15, check=True,
                       env=dict(os.environ, QT_QPA_PLATFORM='offscreen', HF_HUB_OFFLINE='1'))

    def test_editor_preserves_draft(self):
        try:
            import PyQt6
            import numpy
        except ImportError:
            self.skipTest('requires Qt and NumPy')
        script = '''
from unittest.mock import Mock
import standalone

def check(app, win, timer):
    win.display('First', True)
    win.display('Draft', True)
    win.result.undo()
    assert win.result.toPlainText() == 'First'
    win.result.redo()
    assert win.result.toPlainText() == 'Draft'
    win.hold = Mock(active=True)
    win.hold.deliver.return_value = False
    win.display('Dictation', True)
    assert win.result.toPlainText() == 'Draft'
    assert win.recovery.toPlainText() == 'Dictation'
    win.copy_recovery.click()
    assert app.clipboard().text() == 'Dictation'
    assert win.result.toPlainText() == 'Draft'
    win.display('Second', True)
    win.copy_recovery.click()
    assert app.clipboard().text() == 'Second'
    win.dismiss_recovery.click()
    assert win.recovery.toPlainText() == 'Dictation'
    win.hold = None
    win.dismiss_recovery.click()
    assert not win.recovery.toPlainText()
    win.result.insertPlainText('!')
    draft = win.result.toPlainText()
    win.display('Manual', True)
    assert win.result.toPlainText() == draft
    assert win.recovery.toPlainText() == 'Manual'
    timer.singleShot(0, app.quit)
standalone.desktop(check)
'''
        subprocess.run([sys.executable, '-c', script], timeout=15, check=True,
                       env=dict(os.environ, QT_QPA_PLATFORM='offscreen', HF_HUB_OFFLINE='1'))
