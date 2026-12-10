#!/usr/bin/env python3
"""Exercise the exact embedded legacy guard in disposable directories only."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT=Path(__file__).with_name("release-site.sh")
DOC=Path(__file__).with_name("README.md")
START='# Legacy owner path only: serialize with owner-held managed-mode enrollment.'
END='  exit 24\nfi'


def extract(text):
    start=text.index(START)
    end=text.index(END,start)+len(END)
    return text[start:end]


class LegacyGuard(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="qw-legacy-transition-")
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.guard=extract(SCRIPT.read_text())
    def call(self):
        return subprocess.run(["/bin/bash","-c",'set -eu; BASE="$1";\n'+self.guard+
              '\nprintf "LEGACY_GUARD_PASS\\n"',"fixture",str(self.root)],
              capture_output=True,text=True,timeout=5)
    def test_absent(self):
        r=self.call(); self.assertEqual(r.returncode,0,r.stderr)
        self.assertIn("LEGACY_GUARD_PASS",r.stdout)
    def test_managed_directory(self):
        (self.root/".release-state").mkdir(mode=0o700)
        self.assertEqual(self.call().returncode,24)
    def test_managed_regular_file(self):
        (self.root/".release-state").touch()
        self.assertEqual(self.call().returncode,24)
    def test_managed_dangling_symlink(self):
        (self.root/".release-state").symlink_to("nonexistent")
        self.assertEqual(self.call().returncode,24)
    def test_lock_contention(self):
        import fcntl
        fd=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY)
        try:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            self.assertEqual(self.call().returncode,23)
        finally:
            os.close(fd)
    def test_same_guard_in_documented_rollback(self):
        self.assertEqual(self.guard,extract(DOC.read_text()))
    def test_stale_and_rollback_cas_present(self):
        s=SCRIPT.read_text()
        self.assertGreaterEqual(s.count('[ "$(readlink "$BASE/current")" = "$PREVIOUS" ]'),2)
        self.assertIn('[ "$(readlink "$BASE/current")" = "$PUBLIC_DIR" ]',s)
        self.assertIn('[ "$ACTIVE" = "$RELEASE_DIR/public" ]',s)
    def test_shell_syntax(self):
        subprocess.run(["/bin/bash","-n",str(SCRIPT)],check=True,timeout=5)
        remote=SCRIPT.read_text().split("<<'REMOTE'\n",1)[1].split("\nREMOTE\n",1)[0]
        subprocess.run(["/bin/bash","-n"],input=remote,text=True,check=True,timeout=5)

if __name__=="__main__":
    unittest.main(verbosity=2)
