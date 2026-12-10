# Exact-source website qualification (v0)

This is preparation, not activation authority. In a disposable, unprivileged, credential-free checkout of the public repository at an explicitly reviewed full SHA that is also current canonical main, run:

```sh
python3 -I -B deploy/qualify-site.py "$PWD" "$(git rev-parse HEAD)" > /path/to/evidence/qualification.json
```

Write the output outside the checkout (for example, an independently created temporary evidence directory), since the checkout must remain clean. The command runs the existing checks, compares every static output byte with its committed Git blob, and emits a deterministic per-file SHA-256 inventory and qualification digest. It never uploads, activates, grants privileges, or calls SSH. A qualification receipt is unsigned evidence, not an authorization. The caller must use an isolated nonroot worker; the helper is not a sandbox. A protected relying point must independently authenticate approval, revalidate source/artifact and exact current-at-decision state, and own the effect lock and rollback.

The existing owner-operated release script now also accepts `--expected-commit <full lowercase SHA>`. In this mode it rejects a noncanonical origin or differing fetched main and fast-forwards only to the explicit commit (no second pull). It rechecks HEAD after the build. This is still the existing human-operated SSH release path, not a safe delegated shell; do not grant a companion access to its owner account, SSH credentials or environment overrides. Existing unpinned invocation is retained for compatibility. No production activation is performed by these changes.

Tests: `python3 -I -B deploy/test-qualify-site.py`, `bash -n deploy/release-site.sh`, and `make check`.

## Offline worker qualification

Source admission and build are distinct phases. An independently controlled intake fetches canonical public main over verified HTTPS, checks the full reviewed commit and tree, and stages a fresh exact checkout with no inherited credential helpers, hooks or secrets. The offline builder can then run the same deterministic inventory and build checks with an explicit independently pinned tree:

```sh
python3 -I -B deploy/qualify-site.py "$PWD" "$REVIEWED_COMMIT" --offline-source-tree "$REVIEWED_TREE"
```

The qualifier does not perform a remote lookup in this mode; the remote URL in local Git config is not proof of origin. The receipt is intentionally identical in both modes and does not attest source admission, isolation, network denial, or owner authority. Keep separate evidence for those facts. Run build code only in the separately accepted credential-free worker with network and home access denied; this helper and its sanitized environment are not a sandbox. No release upload or activation. The target must independently verify bytes against canonical source, pins and the exact approval. The same tests cover offline tree binding, refusal before build and receipt compatibility.