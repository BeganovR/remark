import tempfile
import unittest
import wave
from pathlib import Path
from standalone import read_wave


class Audio(unittest.TestCase):
    def test_wave_format(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'phrase.wav'
            for rate in (8000,16000):
                with wave.open(str(p),'wb') as w:
                    w.setparams((1,2,rate,0,'NONE',''))
                    w.writeframes(b'\x08\x00'*80)
                if rate==16000:
                    self.assertEqual(len(read_wave(p)),160)
                else:
                    self.assertRaises(ValueError,read_wave,p)

    def test_partial_download_not_ready(self):
        from standalone import complete_snapshot
        with tempfile.TemporaryDirectory() as d:
            snapshots = Path(d)
            rev = snapshots/'one'
            rev.mkdir()
            for name in ('config.json', 'vocab.txt', 'decoder_joint-model.int8.onnx'):
                (rev/name).touch()
            self.assertFalse(complete_snapshot(snapshots))
            (rev/'encoder-model.int8.onnx').touch()
            self.assertTrue(complete_snapshot(snapshots))
