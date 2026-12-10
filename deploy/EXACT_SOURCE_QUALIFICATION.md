# Exact-source website qualification (v0)

This is preparation, not activation authority. In a disposable, unprivileged, credential-free checkout of the public repository at an explicitly reviewed full SHA that is also current canonical main, run:

```sh
python3 -I -B deploy/qualify-site.py "$PWD" "$(git rev-parse HEAD)" > /path/to/evidence/qualification.json
```

Write the output outside the checkout (for example, an independently created temporary evidence directory), since the checkout must remain clean. The command runs the existing checks, compares every static output byte with its committed Git blob, and emits a deterministic per-file SHA-256 inventory and qualification digest. It never uploads, activates, grants privileges, or calls SSH. A qualification receipt is unsigned evidence, not an authorization. The caller must use an isolated nonroot worker; the helper is not a sandbox. A protected relying point must independently authenticate approval, revalidate source/artifact and exact current-at-decision state, and own the effect lock and rollback.

The existing owner-operated release script now also accepts `--expected-commit <full lowercase SHA>`. In this mode it rejects a noncanonical origin or differing fetched main and fast-forwards only to the explicit commit (no second pull). It rechecks HEAD after the build. This is still the existing human-operated SSH release path, not a safe delegated shell; do not grant a companion access to its owner account, SSH credentials or environment overrides. Existing unpinned invocation is retained for compatibility. No production activation is performed by these changes.

Tests: `python3 -I -B deploy/test-qualify-site.py`, `bash -n deploy/release-site.sh`, and `make check`.