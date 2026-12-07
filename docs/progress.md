# Project milestones

## 2026-12-08

- Initialized an independent x86-64 Arch packaging repository under 0BSD.
- Assigned official distribution research and recipe implementation separately from independent verification.
- Planned two distinct publication paths. GitHub Releases can publish the recipe from a verified Git revision. AUR publishing remains disabled while the existing desktop packages are evaluated under Arch's duplicate-package rules. GitHub binary distribution requires affirmative upstream permission.

- Recorded the upstream signed stable APT chain and checked the desktop-package overlap. Initial recipe targets 3.33.23 on x86-64 and downloads the official checksum-pinned DEB from a commit-addressed upstream URL.
- Created the public GitHub repository with read-only default workflow permissions, enabled automated PR creation, and required owner approval from the main-only release environment. Immutable recipe releases and private vulnerability reporting are enabled.
- Local signature verification and live stable metadata discovery passed. Workflow lint and local Git-backed tests passed for interrupted update recovery, PR deduplication, release verification, and release tag consistency.
