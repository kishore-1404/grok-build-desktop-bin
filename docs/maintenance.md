# Maintenance and releases

```mermaid
flowchart LR
    upstream[Signed upstream APT] --> discovery[Read-only release discovery]
    discovery --> proposal[One pull request per stable version]
    proposal --> ci[Clean Arch verification]
    ci --> merge[Maintainer review and merge]
    merge --> verified[Verify the exact main commit]
    verified --> approval[Maintainer deployment approval]
    approval --> release[Immutable GitHub source release]
```

## Run the checks

The repository uses Python, Bash and GitHub Actions. The updater verifies the current signed stable APT index and its chosen x86-64 artifact, then stages the release fields and the exact signed provenance. See [upstream and AUR research](upstream-and-aur.md) for the trust anchor and upstream distribution details.

On x86-64 Arch Linux with the project dependencies installed:

```bash
python scripts/update_release.py --check
python scripts/update_release.py --check --download
python -m pytest -q
```

For the containerized end-to-end check, commit the change and run:

```bash
scripts/arch-ci.sh verify origin/main
scripts/arch-ci.sh discover "$(mktemp -d)"
```

The verification starts from the official Arch base-devel image. For local retries, set `ARCH_DEB_CACHE_FILE` to a previously downloaded official `cursor_VERSION_amd64.deb` to reuse the file. Makepkg verifies the full SHA-256 before extraction. It checks the saved signature and hashes, renders `.SRCINFO`, builds with makepkg, and runs namcap. A separate clean Arch base image installs the candidate and checks its shared libraries before adding GUI test tools. The application itself runs offline with a synthetic user profile. It checks the pacman transaction, an editor window on X11 and Wayland with an active Electron renderer sandbox, upgrade, removal and preservation of profile data. The first release uses a lower packaging revision of the same signed artifact when an older committed Arch recipe is unavailable. Subsequent upstream updates build the previous accepted recipe as the upgrade baseline.

For a separate Arch devtools chroot check, use `pkgctl build` on a configured Arch host. A virtual desktop test covers the display protocols and local editor startup. To verify a hardware or account-dependent issue, use a clean test profile on the relevant hardware and record the display server, GPU, driver and sign-in result. [Arch clean chroot documentation](https://wiki.archlinux.org/title/DeveloperWiki:Building_in_a_clean_chroot)

## Review a stable update

1. **Check upstream** runs daily at 03:23 UTC and on manual dispatch from `main`. The discovery job uses read-only repository permissions and exports only the candidate recipe and provenance. A separate job creates one PR per upstream version and can resume a branch push that completed before PR creation.
2. Read the proposal and review the exact verification run. Pay particular attention to changes in upstream package layout, libraries, sandbox behavior, licensing and the upgrade baseline.
3. Merge after verification and review. Wait for **Verify** to succeed on the resulting `main` commit. Dispatch **Verify** on `main` if the push did not start a run. An upstream checksum change under an existing version requires investigation and an explicit reviewed change to the recipe. Preserve the previous upstream evidence in Git history.
4. Run **Publish recipe** on `main` when the exact verified commit is ready. Publication checks the Git revision and verification result before creating a release tag. The release contains GitHub-generated source archives. Retry an interrupted run on the same commit to accept the existing release or finish creating it. For a later packaging correction, increment `pkgrel` and publish the newly verified revision.

Rerun a failed **Verify** job for the exact proposal commit from its Actions run. If an update PR was closed, GitHub preserves that version's PR record. Reopen and review that PR when appropriate. If the same-version upstream artifact changes, or the signing key or metadata format changes, check upstream through its official channels and review the revised trust material and tests before resuming automation.

## Repository settings

- Under **Actions → General**, use restricted default permissions and enable **Allow GitHub Actions to create and approve pull requests** so the built-in token can create update PRs. Workflows request the individual permissions they use. The verification workflow can be dispatched directly for a bot branch because PR events initiated by the built-in token may await approval. [GitHub token behavior](https://docs.github.com/en/actions/concepts/security/github_token)
- Restrict the `recipe-release` environment to `main`. The workflow is manually dispatched and the repository owner is a required deployment reviewer. Self-approval is available to the sole maintainer; disable it when a second reviewer is available. Enable immutable releases so public release tags cannot be moved. [GitHub environments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments) · [Immutable releases](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository)
- Use GitHub-hosted runners. The public project uses standard runners and Git state. The package build and the application receive no GitHub token, account credentials, AUR SSH key or personal profile. AUR credentials are unnecessary while submission is on hold.

## AUR and binary publication

AUR eligibility is unresolved. Coordinate improvements or a possible migration with the existing maintainer and the Arch community before considering submission. Review the proposed package name and the treatment of existing names as part of that process. GitHub release assets containing the upstream application require affirmative upstream redistribution rights. [AUR submission guidelines](https://wiki.archlinux.org/title/AUR_submission_guidelines)
