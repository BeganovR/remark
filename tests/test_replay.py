import gc
import os
import socket
import subprocess
import sys
import tempfile
import unittest
import weakref
from unittest.mock import Mock, patch


class ReplayTimerTest(unittest.TestCase):
    def test_finish_when_timer_start_fails(self):
        import numpy as np
        import actions
        from early import finish

        audio = np.ones(160, dtype=np.float32)
        decode = Mock(return_value="пример")
        replay = actions.Replay()
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, XDG_RUNTIME_DIR=directory), \
                patch("formatting.settings", return_value={"replay": True}), \
                patch.object(actions, "recent", replay), patch.object(replay, "serve"), \
                patch("threading.Timer.start", side_effect=RuntimeError("cannot start thread")) as start:
            result = finish(None, decode, audio, sample_rate=16000)

        start.assert_called_once()
        self.assertIsNone(replay.data)
        self.assertIsNone(replay.timer)
        decode.assert_called_once_with(audio, sample_rate=16000)
        self.assertEqual(result, decode.return_value)


def request(command):
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(3)
        client.connect('hyprwhspr/remark-replay.sock')
        client.sendall(command)
        with client.makefile('rb') as response:
            return response.read()


@unittest.skipUnless(hasattr(socket, 'AF_UNIX'), 'requires Unix sockets')
class ReplayTest(unittest.TestCase):
    def test_release_packet_before_dialog(self):
        import numpy as np
        import actions

        audio = np.linspace(-1, 1, 60 * 16000, dtype='<f4')
        engine = Mock()
        engine.recognize.return_value = 'пример'

        def cancel_dialog(command, *, input):
            self.assertEqual(command[0], 'zenity')
            self.assertEqual(input, 'пример'.encode())
            locals_at_dialog = sys._getframe(1).f_locals
            self.assertNotIn(4 + audio.nbytes, [
                len(value) for value in locals_at_dialog.values() if isinstance(value, bytes)
            ])
            return subprocess.CompletedProcess(command, 1)

        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, XDG_RUNTIME_DIR=directory), \
                patch.dict(sys.modules, onnx_asr=Mock(load_model=Mock(return_value=engine))), \
                patch.object(subprocess, 'run', cancel_dialog):
            actions.runtime().mkdir()
            server = actions.Replay()
            server.serve()
            try:
                server.keep(audio, 16000)
                actions.replay('test')
                engine.recognize.assert_called_once()
                samples, = engine.recognize.call_args.args
                np.testing.assert_array_equal(samples, audio)
                self.assertEqual(engine.recognize.call_args.kwargs, {'sample_rate': 16000})
            finally:
                server.timer.cancel()

    def test_release_after_replay(self):
        subprocess.run([sys.executable, __file__], check=True, timeout=12)


def check_release():
    import numpy as np
    from actions import Replay

    check = unittest.TestCase()
    with tempfile.TemporaryDirectory() as directory:
        os.environ['XDG_RUNTIME_DIR'] = directory
        os.chdir(directory)
        os.mkdir("hyprwhspr")
        replay = Replay()
        replay.serve()
        replay.preview = 'пример'
        check.assertEqual(request(b'preview'), replay.preview.encode())
        audio = np.array([0.25, -0.5], dtype='<f4')
        replay.keep(audio, 16000, seconds=1)
        retained = weakref.ref(replay.data[1])
        expected = (16000).to_bytes(4, 'big') + audio.tobytes()
        check.assertEqual(request(b'replay'), expected)
        check.assertEqual(request(b'replay'), expected)
        replay.timer.join(4)
        check.assertFalse(replay.timer.is_alive())
        check.assertIsNone(replay.data)
        gc.collect()
        check.assertIsNone(retained())


if __name__ == '__main__':
    sys.path.insert(0, os.getcwd())
    check_release()
