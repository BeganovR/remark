"""Synthetic benchmark: no desktop or microphone interaction."""
import os
import statistics
import time
from unittest.mock import patch
import guard


class Clipboard:
    def _save_clipboard(self):
        return b'example' if time.monotonic() - self.start >= 0.018 else None


if __name__ == '__main__':
    for enabled in ['0', '1']:
        with patch.dict(os.environ, REMARK_FAST_PASTE=enabled):
            times = []
            clipboard = Clipboard()
            for _ in range(20):
                clipboard.start = time.monotonic()
                if not guard.clipboard_ready(clipboard, 'example'):
                    raise RuntimeError('clipboard timeout')
                times.append(1000 * (time.monotonic() - clipboard.start))
            print(f'fast={enabled} synthetic wait ms: median={statistics.median(times):.1f} p95={sorted(times)[18]:.1f}')
