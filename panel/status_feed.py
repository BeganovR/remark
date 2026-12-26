"""Read the native OSD protocol without claiming its PID or reading transcripts."""
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import time


def read(path):
    try:
        return path.read_text().strip()
    except (OSError, UnicodeError):
        return ''


def sample(path):
    state = read(path / 'visualizer_state')
    if state not in ('recording', 'processing'):
        state = 'recording' if read(path / 'recording_status').lower() == 'true' else 'idle'
    if state == 'idle':
        try:
            if 0 <= time.time() - (path / '.mic_zero_volume').stat().st_mtime < 5:
                state = 'mic_error'
        except OSError:
            pass
    level = 0.
    bars = []
    if state == "recording":
        feed = path / "mic_osd_level_feed"
        try:
            if time.time() - feed.stat().st_mtime < 0.5:
                values = [float(x) for x in read(feed).split()]
                if values and all(map(math.isfinite, values)):
                    level = min(1., max(0., values[0]))
                    samples = values[1:]
                    if len(samples) >= 13 and level > .006:
                        # Each bucket carries raw RMS; the first value has 10x display gain.
                        for i in range(13):
                            group = samples[i*len(samples)//13:(i+1)*len(samples)//13]
                            bars.append(round(min(1., 10 * math.sqrt(sum(x*x for x in group)/len(group))), 5))
        except (ValueError, OSError):
            pass
    return {"phase": state, "level": round(level, 6), "bars": bars}


def run(path, simulated=False):
    previous = None
    seen = set()
    for i in range(145) if simulated else iter(int, 1):
        if simulated:
            phase = 'recording' if 7 <= i < 86 else 'processing' if 86 <= i < 118 else 'idle'
            (path / 'visualizer_state').write_text(phase)
            (path / 'recording_status').write_text('true' if phase == 'recording' else 'false')
            rms = 0.0 if i < 29 or i >= 68 else min(0.70, (i - 29) * 0.025)
            (path / 'mic_osd_level_feed').write_text(' '.join([f'{rms:.6f}', *(f'{rms*(.055+.045*math.sin(j*.5+i*.35)):.6f}' for j in range(32))]))
        frame = sample(path)
        seen.add(frame['phase'])
        if frame != previous:
            print(json.dumps(frame), flush=True)
            previous = frame
        time.sleep(1/30)
    assert seen == {'recording', 'processing', 'idle'}


if __name__ == '__main__':
    if sys.argv[1:] == ['--simulate']:
        with tempfile.TemporaryDirectory(prefix='remark-status-') as temp:
            run(Path(temp), True)
    elif not sys.argv[1:]:
        run(Path(os.environ['XDG_RUNTIME_DIR']) / 'hyprwhspr')
    else:
        raise SystemExit('usage: status_feed.py [--simulate]')
