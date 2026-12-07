# Upstream release verification

`anysphere.asc` is the public key from the [Grok Build Linux installation guide]. The updater pins the [published key file]'s SHA-256 and the full signing fingerprint `380FF4BCDC34A4BD92A3565342A1772E62E492D6`. GnuPG verifies the checked-in [InRelease] in a temporary keyring. The signed file authenticates the exact compressed `stable/main` amd64 package index, whose `cursor` stanza specifies the stable desktop release and its DEB SHA-256 and size. The `.deb` is fetched separately from the build-addressed URL on Cursor's CDN and checked against the signed size and hash.

Run `python scripts/update_release.py --check` to verify the checked-in evidence and compare it to `PKGBUILD` and `.SRCINFO` without a download. `--check --download` additionally fetches and verifies the pinned CDN artifact, and `--check --artifact FILE` checks a local DEB. The live updater fetches signed metadata, resolves the release's exact golden DEB redirect, verifies the candidate CDN bytes, and updates `PKGBUILD`, `.SRCINFO`, `InRelease`, and `Packages.gz` together in a single reviewed Git commit. The build-addressed URL identifies the CDN location. The signed APT hash authenticates the bytes served there.

The updater rejects live metadata more than 30 days old, expired `Valid-Until` values when present, dates more than one hour in the future, downgrades, and changed bytes or a changed CDN build for the same version. Its offline check supports historical metadata. For a key rotation, verify the new full fingerprint using upstream channels, then review the key, its pinned hash and fingerprint, and a signed release together. An interrupted local update may leave a mixture of changed files. Review the diff and restore the previously matching versions of the four managed files before retrying.

[Grok Build Linux installation guide]: https://docs.grok.com/build/agents-window/get-started/quickstart
[Published key file]: https://downloads.cursor.com/keys/anysphere.asc
[InRelease]: https://downloads.cursor.com/aptrepo/dists/stable/InRelease
