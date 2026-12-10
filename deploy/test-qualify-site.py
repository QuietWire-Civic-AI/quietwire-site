#!/usr/bin/env python3
import importlib.util
from pathlib import Path
import os
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).with_name("qualify-site.py")
spec = importlib.util.spec_from_file_location("qualifier", SCRIPT)
q = importlib.util.module_from_spec(spec)
spec.loader.exec_module(q)


class StaticInventory(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name)
        self.g("init", "-q")
        self.g("config", "user.name", "Fixture")
        self.g("config", "user.email", "fixture@example.invalid")
        self.g("remote", "add", "origin", q.ORIGIN)
        self.dist = self.repo / "dist"
        self.dist.mkdir()
        (self.dist / "index.html").write_text("fixture")
        self.g("add", ".")
        self.g("commit", "-qm", "fixture")
        self.commit = self.g("rev-parse", "HEAD").decode().strip()

    def g(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args])

    def test_inventory(self):
        rows = q.static_inventory(self.repo, self.commit)
        self.assertEqual(rows, [{"path": "index.html", "bytes": 7,
                                "sha256": q.digest(b"fixture")}])

    def test_modified(self):
        (self.dist / "index.html").write_text("changed")
        with self.assertRaisesRegex(ValueError, "differ"):
            q.static_inventory(self.repo, self.commit)

    def test_missing(self):
        (self.dist / "index.html").unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            q.static_inventory(self.repo, self.commit)

    def test_untracked(self):
        (self.dist / "extra").write_text("no")
        with self.assertRaisesRegex(ValueError, "unexpected"):
            q.static_inventory(self.repo, self.commit)

    def test_symlink_file(self):
        (self.dist / "index.html").unlink()
        (self.dist / "index.html").symlink_to("/dev/null")
        with self.assertRaisesRegex(ValueError, "nonregular"):
            q.static_inventory(self.repo, self.commit)

    def test_symlink_directory(self):
        (self.dist / "link").symlink_to(self.repo, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "nonregular"):
            q.static_inventory(self.repo, self.commit)

    def test_hardlink(self):
        os.link(self.dist / "index.html", self.repo / "alias")
        with self.assertRaisesRegex(ValueError, "hardlinked"):
            q.static_inventory(self.repo, self.commit)

    def test_wrong_commit(self):
        with self.assertRaisesRegex(ValueError, "HEAD differs"):
            q.check_checkout(self.repo, "a" * 40)

    def test_malformed_commit(self):
        with self.assertRaisesRegex(ValueError, "invalid"):
            q.check_checkout(self.repo, "--help")

    def test_dirty(self):
        (self.dist / "index.html").write_text("changed")
        with self.assertRaisesRegex(ValueError, "dirty"):
            q.check_checkout(self.repo, self.commit)

    def test_wrong_origin(self):
        self.g("remote", "set-url", "origin", "https://example.invalid/site.git")
        with self.assertRaisesRegex(ValueError, "canonical"):
            q.check_checkout(self.repo, self.commit)

    def test_root_refused(self):
        with patch.object(q.os, "geteuid", return_value=0):
            with self.assertRaisesRegex(ValueError, "unprivileged"):
                q.qualify(self.repo, self.commit)

    def test_main_drift_no_build(self):
        actual = q.git
        def fake(repo, *args):
            if args[0] == "ls-remote":
                return b"a" * 40 + b"\trefs/heads/main\n"
            return actual(repo, *args)
        with patch.object(q.os, "geteuid", return_value=1000), patch.object(q, "git", side_effect=fake):
            with patch.object(q.subprocess, "run", wraps=subprocess.run) as run:
                with self.assertRaisesRegex(ValueError, "canonical main differs"):
                    q.qualify(self.repo, self.commit)
                # check_output invokes run for git; no make invocation allowed.
                self.assertFalse(any(c.args[0][0] == "/usr/bin/make" for c in run.call_args_list))

if __name__ == "__main__":
    unittest.main()
