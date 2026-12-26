import os
import subprocess
import shutil
import tempfile
from pathlib import Path
import unittest


@unittest.skipUnless(os.uname().sysname=='Linux', 'GNU coreutils')
class Update(unittest.TestCase):
    def test_refuse_unsigned_and_downgrade(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for f in ('update', 'allowed_signers'):
                shutil.copy(f, root/f)
            (root/'VERSION').write_text('1.7.0')
            c = root/'curl'
            c.write_text('#!/bin/sh\nif [ "$7" = nope ]; then exit 1; fi\ncase "$*" in *latest) echo "https://github.com/Mentigen/${REPO:-remark-linux}/releases/tag/v$NEXT";; *) while [ "$1" != -o ]; do shift; done; echo invalid > "$2";; esac\n')
            c.chmod(0o700)
            for repo in ("remark-linux", "remark"):
              for v,ok in [('1.6.1',True),('1.7.0',True),('2.0.0',True),('1.7.1',False)]:
                env=dict(os.environ,PATH=d+':'+os.environ['PATH'],NEXT=v,REPO=repo)
                r=subprocess.run([root/'update','--apply'],capture_output=True,env=env,timeout=5)
                self.assertEqual(r.returncode==0,ok)
                if v=='1.7.1':
                    self.assertIn(b'signature',r.stderr.lower()+r.stdout.lower())
