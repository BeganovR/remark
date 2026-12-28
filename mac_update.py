"""Download a newer Mac archive only. Never unpack or execute downloaded code."""
from pathlib import Path
import hashlib
import errno
import os
import re
import subprocess
import tempfile

BASE = 'https://github.com/Mentigen/remark/releases'


def version(text):
    if not re.fullmatch(r'(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}', text):
        raise ValueError('Invalid release')
    return tuple(map(int, text.split('.')))


def fetch(url, output):
    return subprocess.check_output(['/usr/bin/curl','-q','-fsSL','--proto','=https','--proto-redir','=https',
        '--max-time','120','--max-filesize','200000000','-o',str(output),'-w','%{url_effective}',url],
        timeout=125, text=True)


def download(folder, root=None):
    root = root or Path(__file__).parent
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        d = Path(temp)
        link = fetch(BASE+'/latest',d/'page')
        new = link.removeprefix(BASE+'/tag/v')
        if link == new:
            raise ValueError('Invalid release location')
        if version(new) <= version((root/'VERSION').read_text().strip()):
            return None
        name = f'Remark-Desktop-{new}-macOS-arm64.zip'
        dest = Path(folder)/name
        if os.path.lexists(dest):
            raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), str(dest))
        for item in ('SHA256SUMS','SHA256SUMS.sig'):
            fetch(f'{BASE}/download/v{new}/{item}', d/item)
        with (d/'SHA256SUMS').open('rb') as signed:
            subprocess.run(['/usr/bin/ssh-keygen','-Y','verify','-I','release','-f',str(root/'allowed_signers'),
                '-n','remark-linux-'+new,'-s',str(d/'SHA256SUMS.sig')],stdin=signed,check=True,timeout=10)
        fetch(f'{BASE}/download/v{new}/{name}', d/name)
        with (d/name).open('rb') as archive:
            digest = hashlib.file_digest(archive,'sha256').hexdigest()
        if f'{digest}  {name}' not in (d/'SHA256SUMS').read_text().splitlines():
            raise ValueError('Unexpected archive')
        dest.hardlink_to(d/name)
        return dest
