#!/usr/bin/env python3
"""Unprivileged static-site qualification; no upload, activation, or grant."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

ORIGIN = "https://github.com/QuietWire-Civic-AI/quietwire-site.git"
SHA = re.compile(r"[0-9a-f]{40}\Z")
SAFE = re.compile(r"[A-Za-z0-9._/-]+\Z")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def git(repo, *args):
    return subprocess.check_output(
        ["/usr/bin/git", "-C", str(repo), *args], timeout=60,
        env={"PATH":"/usr/bin:/bin","HOME":"/nonexistent","LC_ALL":"C",
             "GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null",
             "GIT_TERMINAL_PROMPT":"0","GIT_OPTIONAL_LOCKS":"0"}
    )


def require(condition, message):
    if not condition:
        raise ValueError(message)


def static_inventory(repo, commit):
    """Compare every regular static file with its exact committed Git blob."""
    require(bool(SHA.fullmatch(commit)), "invalid source commit")
    raw = git(repo, "ls-tree", "-r", "-z", commit, "--", "dist")
    expected = {}
    for entry in raw.split(b"\0"):
        if not entry:
            continue
        meta, name = entry.split(b"\t", 1)
        mode, typ, oid = meta.decode("ascii").split()
        rel = name.decode("ascii")
        require(rel.startswith("dist/") and SAFE.fullmatch(rel)
                and all(p not in ("", ".", "..") for p in rel.split("/")),
                "unsafe static path")
        require(mode in ("100644", "100755") and typ == "blob", "nonregular committed asset")
        expected[rel] = oid
    require(bool(expected), "empty committed dist")
    root = repo / "dist"
    require(stat.S_ISDIR(root.lstat().st_mode), "dist is not an ordinary directory")
    seen = {}
    for directory, dirs, files in os.walk(root, followlinks=False):
        for name in dirs:
            require(stat.S_ISDIR((Path(directory) / name).lstat().st_mode),
                    "nonregular static directory")
        for name in files:
            file = Path(directory) / name
            rel = file.relative_to(repo).as_posix()
            st = file.lstat()
            require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1, "nonregular or hardlinked static file")
            require(rel in expected, "unexpected static file")
            data = file.read_bytes()
            oid = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
            require(oid == expected[rel], "static bytes differ from committed blob: " + rel)
            seen[rel] = {"path": rel.removeprefix("dist/"), "bytes": len(data), "sha256": digest(data)}
    require(seen.keys() == expected.keys(), "missing committed static files")
    require("dist/index.html" in seen, "missing home page")
    return [seen[k] for k in sorted(seen)]


def check_checkout(repo, commit):
    require(bool(SHA.fullmatch(commit)), "invalid source commit")
    require(git(repo, "remote", "get-url", "origin").decode().strip() == ORIGIN,
            "not canonical origin")
    require(git(repo, "rev-parse", "HEAD").decode().strip() == commit, "HEAD differs from approved commit")
    require(not git(repo, "status", "--porcelain", "--untracked-files=all"), "dirty checkout")


def qualify(repo, commit, *, offline_source_tree=None):
    """Rebuild exact bytes; offline mode assumes separate source admission.

    The offline tree pin must come from an independently verified canonical
    source observation. Neither a local Git remote URL nor this unsigned
    receipt proves current remote main, sandboxing or owner approval.
    """
    require(os.geteuid() != 0, "must run unprivileged")
    check_checkout(repo, commit)
    source_tree = git(repo, "rev-parse", "HEAD^{tree}").decode().strip()
    require(bool(SHA.fullmatch(source_tree)), "invalid checkout tree")
    if offline_source_tree is None:
        remote = git(repo, "ls-remote", "--exit-code", "origin", "refs/heads/main").decode().strip()
        require(remote == commit + "\trefs/heads/main", "canonical main differs from approved commit")
    else:
        require(type(offline_source_tree) is str and SHA.fullmatch(offline_source_tree)
                and source_tree == offline_source_tree, "checkout tree differs from offline pin")
    before = static_inventory(repo, commit)
    # Build code is untrusted until review; execute only as a disposable,
    # credential-free nonroot builder. This is not itself a sandbox.
    with tempfile.TemporaryDirectory(prefix="qw-site-build-home-") as home:
        subprocess.run(["/usr/bin/make", "check"], cwd=repo, check=True,
                       timeout=180, stdout=sys.stderr,
                       env={"PATH": "/usr/bin:/bin", "HOME": home, "LC_ALL": "C.UTF-8",
                            "PYTHONDONTWRITEBYTECODE": "1","GIT_CONFIG_NOSYSTEM":"1",
                            "GIT_CONFIG_GLOBAL":"/dev/null","GIT_TERMINAL_PROMPT":"0"})
    check_checkout(repo, commit)
    require(git(repo, "rev-parse", "HEAD^{tree}").decode().strip() == source_tree,
            "checkout tree changed during build")
    after = static_inventory(repo, commit)
    require(before == after, "build output changed")
    body = {"schema": "quietwire.site-qualification/v0",
            "source_commit": commit, "source_tree": source_tree,
            "file_count": len(after), "html_routes": sum(x["path"].endswith("/index.html") or x["path"] == "index.html" for x in after),
            "files": after, "build_check": "passed", "activation": "not_attempted"}
    return {**body, "qualification_sha256": digest(canonical(body))}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("checkout", type=Path)
    p.add_argument("source_commit")
    p.add_argument("--offline-source-tree",
                   help="independently admitted full Git tree pin; no remote query by qualifier")
    a = p.parse_args()
    try:
        print(json.dumps(qualify(a.checkout.resolve(strict=True), a.source_commit,
                                 offline_source_tree=a.offline_source_tree), indent=2, sort_keys=True))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print("QUALIFICATION_REFUSED: " + str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
