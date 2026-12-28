import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import mac_update


class Download(unittest.TestCase):
    def test_old_or_untrusted(self):
        with tempfile.TemporaryDirectory() as d, patch('mac_update.fetch') as get:
            root = Path(d)
            (root/'VERSION').write_text('2.2.0')
            for version in ('2.2.0','2.1.9'):
                get.return_value = mac_update.BASE+'/tag/v'+version
                self.assertIsNone(mac_update.download(d,root))
            get.return_value = 'https://example.net/tag/v9.0.0'
            with self.assertRaises(ValueError):
                mac_update.download(d,root)
            self.assertEqual(get.call_count,3)

    def test_archive_collision(self):
        name = 'Remark-Desktop-2.2.2-macOS-arm64.zip'
        for case in ('file', 'broken_link', 'race', 'free'):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                (root/'VERSION').write_text('2.2.1')
                dest = root/name
                if case == 'file':
                    dest.write_bytes(b'original')
                elif case == 'broken_link':
                    dest.symlink_to('missing')

                def fetch(url, output):
                    if url == mac_update.BASE+'/latest':
                        return mac_update.BASE+'/tag/v2.2.2'
                    if output.name == 'SHA256SUMS':
                        digest = mac_update.hashlib.sha256(b'archive').hexdigest()
                        output.write_text(f'{digest}  {name}\n')
                    elif output.name == name:
                        if case == 'race':
                            dest.write_bytes(b'original')
                        output.write_bytes(b'archive')
                    else:
                        output.write_bytes(b'signature')

                with patch('mac_update.fetch', side_effect=fetch) as get, patch('mac_update.subprocess.run') as run:
                    if case == 'free':
                        self.assertEqual(mac_update.download(folder, root), dest)
                        self.assertEqual(dest.read_bytes(), b'archive')
                    else:
                        with self.assertRaises(FileExistsError) as error:
                            mac_update.download(folder, root)
                        self.assertEqual(Path(error.exception.filename2 or error.exception.filename), dest)
                        if case == 'broken_link':
                            self.assertEqual(dest.readlink(), Path('missing'))
                        else:
                            self.assertEqual(dest.read_bytes(), b'original')

                    if case in ('file', 'broken_link'):
                        self.assertEqual(get.call_count, 1)
                        run.assert_not_called()
                    else:
                        self.assertEqual(get.call_count, 4)
                        run.assert_called_once()
                        self.assertEqual(run.call_args.args[0][:3], ['/usr/bin/ssh-keygen', '-Y', 'verify'])

    def test_verify_before_archive_download(self):
        name = 'Remark-Desktop-2.2.2-macOS-arm64.zip'
        namespace = 'remark-linux-2.2.2'
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/'VERSION').write_text('2.2.1')
            key = root/'test_key'
            subprocess.run(['/usr/bin/ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(key)], check=True)
            (root/'allowed_signers').write_text('release ' + key.with_suffix('.pub').read_text())
            digest = mac_update.hashlib.sha256(b'archive').hexdigest()
            sums = f'{digest}  {name}\n'.encode()
            signature = subprocess.check_output(
                ['/usr/bin/ssh-keygen', '-Y', 'sign', '-f', str(key), '-n', namespace], input=sums)
            run = subprocess.run

            def verify(*args, **kwargs):
                result = run(*args, **kwargs)
                events.append('verified')
                return result

            def fetch(url, output):
                events.append(url.rsplit('/', 1)[-1])
                if url == mac_update.BASE+'/latest':
                    return mac_update.BASE+'/tag/v2.2.2'
                output.write_bytes(files[output.name])

            metadata = ['latest', 'SHA256SUMS', 'SHA256SUMS.sig']
            for case in ('invalid', 'valid', 'mismatch'):
                events = []
                files = {
                    'SHA256SUMS': sums,
                    'SHA256SUMS.sig': b'invalid' if case == 'invalid' else signature,
                    name: b'changed' if case == 'mismatch' else b'archive',
                }
                dest = root/name
                with self.subTest(case=case), patch('mac_update.fetch', fetch), patch('mac_update.subprocess.run', verify):
                    if case == 'valid':
                        self.assertEqual(mac_update.download(folder, root), dest)
                        self.assertEqual(dest.read_bytes(), b'archive')
                        dest.unlink()
                    else:
                        error = subprocess.CalledProcessError if case == 'invalid' else ValueError
                        with self.assertRaises(error):
                            mac_update.download(folder, root)
                        self.assertFalse(dest.exists())
                    self.assertEqual(events, metadata if case == 'invalid' else metadata + ['verified', name])
