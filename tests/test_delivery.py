import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import guard
import recall


class Delivery(unittest.TestCase):
    @patch.dict(os.environ, REMARK_FAST_PASTE='1')
    @patch('guard.time')
    def test_late_clipboard_offers_manual_copy(self, clock):
        clock.monotonic.return_value = 0
        def read():
            if not self.injector._copy_text_to_clipboard.called:
                return b'prior'
            if clock.monotonic.return_value == 0:
                clock.monotonic.return_value = .149
                return b'other'
            return b'Phrase'

        def sleep(seconds):
            clock.monotonic.return_value = .159

        clock.sleep.side_effect = sleep
        self.injector._save_clipboard.side_effect = read
        result = guard.paste(self.injector, 'Phrase', self.target)
        self.injector._send_shortcut_hyprland.assert_not_called()
        self.assertIs(result, False)
        self.assertEqual(self.injector._save_clipboard.call_count, 2)
        self.offer.assert_called_once_with('Phrase')
        self.injector._restore_clipboard.assert_called_once_with(b'prior', injected=b'Phrase', delay=0)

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

    @unittest.skipUnless(hasattr(recall.socket, 'AF_UNIX'), 'requires Unix sockets')
    def test_recall_start_failure_preserves_delivery_and_allows_retry(self):
        root = self.enterContext(tempfile.TemporaryDirectory(dir='/tmp' if os.name == 'posix' else None))
        (Path(root) / 'hyprwhspr').mkdir()
        self.enterContext(patch.dict(os.environ, XDG_RUNTIME_DIR=root, REMARK_RECALL='1',
                                     REMARK_FAST_PASTE='1'))
        recent = recall.Recent(ttl=.5)
        self.enterContext(patch.object(recall, 'recent', recent))
        self.enterContext(patch.object(recall, 'startup', threading.Lock()))
        self.enterContext(patch.object(recall, 'running', False))
        self.enterContext(patch.object(guard, 'remember', recall.remember))
        servers = []
        workers = []

        def start(worker):
            if worker._target is recall._expire_recent:
                return real_start(worker)
            workers.append(worker)
            servers.append(worker._args[0])
            if len(workers) == 1:
                recall.remember('overlapping')
                raise RuntimeError('cannot start thread')
            real_start(worker)

        real_start = threading.Thread.start
        with patch.object(threading.Thread, 'start', start):
            self.assertTrue(guard.paste(self.injector, 'term', self.target))
            self.injector._send_shortcut_hyprland.assert_called_once()
            self.offer.assert_not_called()
            self.assertFalse(recent.items)
            self.assertEqual(servers[0].fileno(), -1)
            self.assertFalse(recall.startup.locked())

            recall.remember('second')
            self.addCleanup(workers[-1].join, 3)
            self.addCleanup(servers[-1].close)
            with recent.lock:
                self.assertEqual(recent.items[0][1], 'second')
            deadline = time.monotonic() + 3
            while time.monotonic() < deadline:
                with recent.lock:
                    if not recent.items:
                        return
                time.sleep(.05)
            self.fail('recall did not expire idle text')

    def test_missing_focus(self):
        self.assertFalse(guard.paste(self.injector, 'term', None))
        self.offer.assert_called_once_with('Phrase')
        self.remember.assert_called_once_with('Phrase')
        self.injector._save_clipboard.assert_not_called()
        self.injector._copy_text_to_clipboard.assert_not_called()
        self.injector._send_shortcut_hyprland.assert_not_called()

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
standalone.sources = lambda process: None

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
    clipboard = Mock()
    app.clipboard = lambda: clipboard
    results = ('10\\u00a0кг', '20\\u00a0м')
    for text in results:
        win.hold.deliver.reset_mock()
        win.display(text, True)
        win.hold.deliver.assert_called_once_with(text)
    for index in (1, 0, 1):
        win.pending.setCurrentIndex(index)
        clipboard.setText.reset_mock()
        win.copy_recovery.click()
        clipboard.setText.assert_called_once_with(results[index])
        assert win.result.toPlainText() == 'Draft'
    win.dismiss_recovery.click()
    assert win.pending.currentData() == results[0]
    assert win.recovery.toPlainText() == '10 кг'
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

    def test_same_second_recovery(self):
        script = """
from unittest.mock import Mock, patch
import standalone

def check(app, win, timer):
    win.result.insertPlainText('Черновик')
    win.hold = Mock(active=True)
    win.hold.deliver.return_value = False
    with patch('datetime.datetime') as clock:
        clock.now.return_value.strftime.return_value = 'Диктовка 12:00:00'
        for text in ('Альфа', 'Бета', 'Гамма'):
            if text == 'Гамма':
                win.pending.setCurrentIndex(0)
                win.dismiss_recovery.click()
            assert win.hold.active
            win.hold.deliver.reset_mock()
            win.display(text, True)
            win.hold.deliver.assert_called_once_with(text)
            assert win.result.toPlainText() == 'Черновик'
            assert win.result.document().isModified()
            assert win.pending.currentData() == text
            if text != 'Альфа':
                assert win.pending.count() == 2
                assert win.pending.itemText(0) != win.pending.itemText(1)
                for index, expected in enumerate(('Альфа', 'Бета') if text == 'Бета' else ('Бета', 'Гамма')):
                    win.pending.setCurrentIndex(index)
                    assert win.pending.currentData() == expected
                    assert win.recovery.toPlainText() == expected
    win.hold = None
    timer.singleShot(0, app.quit)

standalone.desktop(check)
"""
        subprocess.run([sys.executable, '-c', script], timeout=15, check=True,
                       env=dict(os.environ, QT_QPA_PLATFORM='offscreen', HF_HUB_OFFLINE='1'))
