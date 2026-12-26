"""One speculative local decode per pause. No microphone data on disk."""
import threading
from formatting import settings


def quiet(samples):
    import numpy as np
    return not len(samples) or bool(np.max(np.abs(samples)) < .001)


def endpoint(audio, rate):
    import numpy as np
    peaks = np.flatnonzero(np.abs(audio) >= .001)
    if not len(peaks) or not np.isfinite(audio).all():
        return audio
    return audio[:int(peaks[-1]) + 1 + rate//4]


def reusable(prefix, final):
    import numpy as np
    return (len(prefix) <= len(final) and np.array_equal(prefix, final[:len(prefix)])
            and quiet(final[len(prefix):]))


class Session:
    def __init__(self, owner):
        self.done = threading.Event()
        self.owner = owner
        self.preview = settings().get("preview") is True
        self.result = None
        self.audio = None
        self.language = owner._current_language_override
        self.rate = owner.audio_capture.sample_rate
        self.worker = threading.Thread(target=self.run, daemon=True)

    def run(self):
        try:
            self.monitor()
        finally:
            if not self.owner.is_recording:
                self.stop()

    def monitor(self):
        last = 0
        while not self.done.wait(.2) and self.owner.is_recording:
            data = self.owner.audio_capture.get_current_audio_copy()
            if data is None or len(data) < last + self.rate:
                continue
            if len(data) > self.rate * 45:
                return
            if not quiet(data[-self.rate//4:]) or quiet(data[last:]):
                continue
            if self.done.is_set():
                return
            last = len(data)
            self.result = None
            data = endpoint(data, self.rate)
            self.audio = data
            try:
                self.result = self.owner.whisper_manager.transcribe_audio(
                    data, sample_rate=self.rate, language_override=self.language)
                if self.preview and self.result and not self.done.is_set():
                    from actions import recent
                    recent.serve()
                    if not self.done.is_set():
                        recent.preview = self.result[-140:]
            except Exception:
                return

    def stop(self):
        self.done.set()
        if self.preview:
            from actions import recent
            recent.preview = ''
        if getattr(self.owner, "_early", None) is self:
            self.owner._early = None


def start(owner):
    from actions import recent
    recent.clear()
    if (settings().get('early') is True and
            owner.whisper_manager._current_backend_name() == 'onnx-asr'):
        session = Session(owner)
        session.worker.start()
        return session


def finish(session, decode, audio, **kwargs):
    from actions import retain
    retain(audio, kwargs["sample_rate"])
    if session:
        session.stop()
        session.worker.join()
        audio = endpoint(audio, session.rate)
        if (session.result and session.language == kwargs.get('language_override') and
                session.rate == kwargs['sample_rate'] and reusable(session.audio, audio)):
            return session.result
    return decode(audio, **kwargs)
