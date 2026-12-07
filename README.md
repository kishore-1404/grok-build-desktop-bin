# grok-build-desktop-bin

Independent Arch Linux packaging for the official Grok Build desktop editor, formerly Cursor. The recipe builds a pacman package from the upstream stable DEB. The desktop editor and the separately distributed `grok` terminal application have separate installation paths. [Official installation guide](https://docs.grok.com/build/agents-window/help/getting-started/install)

## Install on Arch Linux x86-64

Use a reviewed Git revision from this repository. Read the PKGBUILD before running it.

```bash
sudo pacman -Syu --needed base-devel git
git clone https://github.com/kishore-1404/grok-build-desktop-bin.git
cd grok-build-desktop-bin
makepkg -si
```

Launch the application from your desktop menu or run `grok-build`. The legacy `cursor` desktop CLI is also available. Sign in with your Grok Build account to use connected features. If you already have another Cursor or Grok Build desktop package installed, allow pacman to resolve the conflict and review the transaction. Keep any user settings and extensions you want to reuse.

## Upgrade and remove

Review the update, then build from the new revision. Pacman owns installation and upgrades.

```bash
git pull --ff-only
makepkg -si
```

Remove the package with `sudo pacman -R grok-build-desktop-bin`. Pacman leaves your home-directory settings and extensions in place.

## Troubleshooting

- **Checksum mismatch or upstream download failure** — keep the existing installation and report the release and error. The checksum must match authenticated upstream metadata.
- **Native Wayland or X11 issue** — try `grok-build --ozone-platform=wayland` in a Wayland session or `grok-build --ozone-platform=x11` with an X11 or XWayland display. Report the desktop environment, display protocol and GPU driver.
- **Sandbox startup error** — verify package ownership and integrity with `pacman -Qkk grok-build-desktop-bin` and include the diagnostic output in a report. Electron relies on a working Linux namespace or setuid sandbox.
- **Sign-in issue** — consult the upstream account and network guidance. [Grok Build sign-in domains](https://docs.grok.com/x-subscription/sign-in-domains)

## Scope and licensing

The packaging supports x86-64. ARM64 and physical GPU or display configurations require separate verification. See the [independent audit](docs/independent-audit.md) for the precise test coverage.

AUR submission is on hold because an existing package covers the same application. GitHub distributes the build recipe and its provenance. The recipe downloads the proprietary application directly from upstream. The project's packaging code is licensed under [0BSD](LICENSE), and [upstream terms](https://cursor.com/en-US/terms-of-service) apply to the application. [Upstream and AUR research](docs/upstream-and-aur.md)

See the [contribution guide](CONTRIBUTING.md) and [maintainer runbook](docs/maintenance.md) for verification and releases.
