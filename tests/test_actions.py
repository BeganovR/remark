import os
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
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

    def test_expiry_between_locks(self):
        audio = np.array([0.25, -0.5], dtype='<f4')
        replay = actions.Replay()
        self.addCleanup(replay.clear)
        with patch('actions._now', return_value=0) as now:
            replay.keep(audio, 16000)
            now.return_value = 59
            lock = replay.lock

            class AdvanceOnReacquire:
                acquisitions = 0

                def __enter__(self):
                    lock.acquire()
                    self.acquisitions += 1
                    if self.acquisitions == 2:
                        now.return_value = 60

                def __exit__(self, *args):
                    lock.release()

            with patch.object(replay, 'lock', AdvanceOnReacquire()):
                sender, receiver = socket.socketpair()
                with receiver:
                    with sender:
                        replay._send_replay(sender)
                    self.assertEqual(receiver.recv(1024), b'')
                    self.assertIsNone(replay.data)

    def test_expiry(self):
        audio = np.array([0.25, -0.5], dtype='<f4')
        for boottime in (True, False):
            for elapsed in (59, 60, 70):
                with self.subTest(boottime=boottime, elapsed=elapsed), patch('actions.time') as clock:
                    clock.monotonic.return_value = 100
                    if boottime:
                        clock.CLOCK_BOOTTIME = 7
                        clock.clock_gettime.side_effect = {7: 1000}.__getitem__
                    else:
                        del clock.CLOCK_BOOTTIME
                    r = actions.Replay()
                    self.addCleanup(r.clear)
                    r.keep(audio, 2)
                    clock.monotonic.return_value += 10 if boottime else elapsed
                    clock.clock_gettime.side_effect = {7: 1000 + elapsed}.__getitem__
                    sender, receiver = socket.socketpair()
                    with receiver:
                        with sender:
                            r._send_replay(sender)
                        with receiver.makefile('rb') as stream:
                            response = stream.read()
                    if elapsed < 60:
                        self.assertEqual(response, (2).to_bytes(4, 'big') + audio.tobytes())
                    else:
                        self.assertEqual(response, b'')
                        self.assertIsNone(r.data)

    def test_oversized_audio(self):
        r = actions.Replay()
        r.keep([1]*61,1)
        self.assertFalse(r.data)

    def test_prefs(self):
        from preferences import changed
        origin = {'vocabulary': {'a':'b'}}
        saved = changed(origin, 'commands|preview\n')
        self.assertTrue(saved['early'])
        self.assertFalse(saved['replay'])
        self.assertEqual(saved['vocabulary'], origin['vocabulary'])
        self.assertFalse(changed(saved, '')['commands'])
        self.assertRaises(ValueError, changed, origin, 'other')
