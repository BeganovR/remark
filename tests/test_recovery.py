import gc
import io
import os
import socket
import weakref
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
import recall
from panel.status_feed import sample
from recall import Recent


class Recovery(unittest.TestCase):
    def test_release_after_copy(self):
        class Text(str):
            pass

        def request(command):
            client = MagicMock()
            client.makefile.return_value = io.BytesIO(command + b'\n')
            return client

        for action in ('expiry', 'clear'):
            with self.subTest(action=action), patch.object(recall, 'recent', Recent()) as recent, \
                    patch('recall.time.monotonic', return_value=0) as clock, \
                    patch('recall.subprocess.run') as copy:
                text = Text('synthetic')
                ref = weakref.ref(text)
                recent.add(text)
                del text
                first = request(b'1')
                clear = request(b'clear')
                last = request(b'1')

                def connections():
                    yield first, None
                    first.sendall.assert_called_once_with(b'ok')
                    if action == 'expiry':
                        clock.return_value = 301
                        yield socket.timeout()
                    else:
                        yield clear, None
                        clear.sendall.assert_called_once_with(b'ok')
                    self.assertFalse(recent.items)
                    gc.collect()
                    self.assertIsNone(ref())
                    yield last, None
                    yield OSError()

                server = MagicMock()
                server.accept.side_effect = connections()
                recall.serve(server)
                last.sendall.assert_called_once_with(b'empty')
                copy.assert_called_once_with(['wl-copy'], input=b'synthetic', check=True, timeout=3)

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

    def test_limit_and_clear(self):
        r = Recent(2)
        for text in ['old', 'middle', 'new']:
            r.add(text)
        self.assertEqual([r.get(i) for i in range(3)], ['new', 'middle', None])
        r.clear()
        self.assertIsNone(r.get())

    def test_socket_pair(self):
        # Exercise the actual byte protocol even where named Unix sockets are forbidden.
        server = MagicMock()
        with patch.object(recall, 'recent', Recent(2)), patch.object(recall.subprocess, 'run') as copy:
            recall.recent.add('first')
            recall.recent.add('second')
            for command, expected in [(b'2', b'ok'), (b'clear', b'ok'), (b'1', b'empty')]:
                client, peer = socket.socketpair()
                with client, peer:
                    client.settimeout(2)
                    server.accept.side_effect = [(peer, None), OSError()]
                    client.sendall(command + b'\n')
                    recall.serve(server)
                    self.assertEqual(client.recv(16), expected)
            copy.assert_called_once_with(['wl-copy'], input=b'first', check=True, timeout=3)

    def test_socket(self):
        import socket
        import threading
        import recall
        with tempfile.TemporaryDirectory() as d, patch.object(recall, 'recent', Recent(2)), \
                patch.object(recall.subprocess, 'run') as copy:
            recall.recent.add('first')
            recall.recent.add('second')
            listener = socket.socket(socket.AF_UNIX)
            try:
                listener.bind(d + '/test')
            except PermissionError:
                listener.close()
                if os.environ.get('REMARK_SANDBOX_TEST') == '1':
                    self.skipTest('Sandbox prohibits named socket bind; socketpair tested separately')
                raise
            listener.listen(1)
            thread = threading.Thread(target=recall.serve, args=(listener,), daemon=True)
            thread.start()
            for command, expected in [(b'2', b'ok'), (b'clear', b'ok'), (b'1', b'empty')]:
                with socket.socket(socket.AF_UNIX) as client:
                    client.settimeout(3)
                    client.connect(d + '/test')
                    client.sendall(command + b'\n')
                    self.assertEqual(client.recv(16), expected)
            copy.assert_called_once_with(['wl-copy'], input=b'first', check=True, timeout=3)
            listener.close()
            thread.join(2)

    @unittest.skipUnless(__import__('sys').platform == 'linux', 'inotify')
    def test_idle_wake(self):
        from panel.status_feed import IdleWatch
        import time
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            watch = IdleWatch(root)
            watch.arm()
            self.assertGreaterEqual(watch.fd, 0)
            tmp = root / 'tmp'
            tmp.write_text('recording')
            tmp.replace(root/'visualizer_state')
            start = time.monotonic()
            watch.wait()
            self.assertLess(time.monotonic() - start, .3)
            self.assertEqual(sample(root)['phase'], 'recording')
            watch.close()
