"""Install a local PNG and optional numeric profiles without loading third-party code."""
import json
from pathlib import Path
import shutil
import sys


def install(src, dest):
    image = src / 'background.png'
    data = image.read_bytes()
    if len(data) > 1024*1024 or not data.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('Expected a PNG up to 1 MiB')
    source = src / 'profiles.json'
    frames = []
    if source.exists():
        if source.stat().st_size > 512*1024:
            raise ValueError('Profiles too large')
        frames = json.loads(source.read_text())
        if not isinstance(frames, list) or not 2 <= len(frames) <= 500:
            raise ValueError('Expected 2 to 500 frames')
        for frame in frames:
            if not isinstance(frame, list) or len(frame) != 26 or not all(
                type(x) in (float, int) and 0 <= x <= 80 for x in frame
            ) or max(frame) <= 6:
                raise ValueError('Expected 26 bar heights with a peak above 6')
    shutil.copyfile(image, dest/'background.png')
    (dest/'theme.js').write_text('var custom = true;\nvar profiles = ' + json.dumps(frames) + ';\n')


if __name__ == '__main__':
    install(Path(sys.argv[1]), Path(sys.argv[2]))
