import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


@unittest.skipUnless(sys.platform.startswith('linux'), 'Linux service switch')
class Switch(unittest.TestCase):
    def test_switch_and_rollback(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            env = dict(os.environ, XDG_CONFIG_HOME=d, XDG_DATA_HOME=d, XDG_RUNTIME_DIR=d,
                       PATH=d+':'+os.environ['PATH'])
            mock = p/'systemctl'
            mock.write_text('''#!/bin/bash
case "$2" in
restart) if [ -e "$XDG_DATA_HOME/fail" ]; then rm "$XDG_DATA_HOME/fail"; exit 1; fi;;
show) cat "$XDG_CONFIG_HOME/systemd/user/$6.service.d/zz-remark-version.conf";;
esac
''')
            mock.chmod(0o700)
            (p/'sleep').symlink_to('/usr/bin/true')
            def run(v, *, expect_failure=False):
                result = subprocess.run(['./switch', v], env=env, capture_output=True, text=True)
                if expect_failure:
                    self.assertNotEqual(result.returncode, 0)
                else:
                    self.assertEqual(result.returncode, 0, f'switch {v}: {result.stderr}')
            for version in ('0.9.0', '1.0.0'):
                build = p/'remark-linux/releases'/version
                (build/'bin').mkdir(parents=True)
                (build/'panel').mkdir()
                (build/'bin/hyprwhspr').symlink_to('/usr/bin/true')
                (build/'panel/shell.qml').touch()
                (build/'VERSION').write_text(version)
            run('0.9.0')
            (p/'fail').touch()
            run('1.0.0', expect_failure=True)
            for f in (p/'systemd').rglob('*.conf'):
                self.assertIn('0.9.0',f.read_text())
            (p/'hyprwhspr').mkdir()
            (p/'hyprwhspr/recording_status').write_text('true')
            run('1.0.0', expect_failure=True)
            (p/'hyprwhspr/recording_status').write_text('false')
            run('1.0.0')
            run('original')
            self.assertFalse(list((p/'systemd').rglob('*.conf')))
