# Grok Build desktop upstream and AUR research

Checked on December 8, 2026 (Asia/Kolkata).

## Official desktop release

SpaceXSI announced on November 30 that Cursor became the Grok Build desktop app. Grok Build TUI is its companion terminal product, and Grok Bot is a separate application. The upstream desktop installation guide directs Debian users to install the package named `cursor` from the Cursor repository. [Rebrand announcement] · [Installation guide]

The official download page lists the current desktop series as 3.33 and offers native `.deb`, `.rpm`, and AppImage downloads for Linux x86-64 and ARM64. Its golden x86-64 endpoints resolved to release 3.33.23 on `downloads.cursor.com`, under the build identifier `2e11a4762cfadb754c867325465bb36973a214ed`. The upstream release announcement also identifies 3.33.23 as stable on Linux. The official installation guide prefers native packages for desktop integration and CLI tools. This recipe uses the native `.deb` data payload and leaves Debian maintainer scripts unexecuted. [Download page] · [Upstream stable release confirmation] · [DEB endpoint] · [RPM endpoint] · [AppImage endpoint]

The official installation guide links the Anysphere OpenPGP key and specifies `stable main` at `https://downloads.cursor.com/aptrepo`. Its served RSA 4096-bit key has UID `Anysphere Inc <security@anysphere.co>` and full fingerprint `380F F4BC DC34 A4BD 92A3 5653 42A1 772E 62E4 92D6`. The repository's InRelease from December 7 at 08:17:46 UTC verified against that exact primary fingerprint. The SHA-256 of the public key file fetched from the guide was `9d2adcc95efdf65e6e76f964968734551ab70181634781f9d5952b271895ec03`. [Installation guide] · [Anysphere OpenPGP key] · [InRelease]

The signed release listed `main/binary-amd64/Packages.gz` with size 1,459 bytes and SHA-256 `788c9c33a8bffa9a0cb38955da74d5d4abe5d5340243666252b14dd13601c055`. The verified AMD64 package index carries one exact `Package: cursor` stanza. It identifies Debian version `3.33.23-1796366965`, the versioned x86-64 DEB at `pool/stable/c/cu/cursor_3.33.23_amd64.deb`, size 224,506,744 bytes, and SHA-256 `a749006ac3349fba0f3563412e746d63cfc45ed503b7e7ee57a3b74e2cdfbd80`. The index also lists a separately named `cursor-nightly` package. The complete package from the build-addressed CDN URL independently matched the signed size and hash. The recipe uses that build-addressed URL for repeatable downloads. [InRelease] · [amd64 package index] · [Versioned x86-64 DEB] · [Build-addressed CDN URL]

The versioned APT URL for the previous 3.32.25 x86-64 DEB returned HTTP 200. The current signed APT index contains only 3.33.23 for the stable `cursor` package, so it authenticates only that stable version. A historical signed index would be needed to use the same proof for 3.32.25. [3.32.25 x86-64 DEB] · [amd64 package index]

## Licensing

The APT index reports `License: unknown`. The DEB contains Anysphere's Cursor End User License Agreement at `usr/share/cursor/resources/app/LICENSE.txt`, which grants limited installation and use and restricts redistribution. It also contains a separate Chromium license notice. The Arch recipe installs links to both upstream files under `/usr/share/licenses/grok-build-desktop-bin`. The original packaging work is 0BSD. The desktop software comes directly from upstream and remains governed by its own terms and third-party notices. [Build-addressed CDN URL] · [Anysphere terms]

## Desktop integration

The DEB contains the `grokbuild` executable, both desktop entries, `co.anysphere.cursor.png`, the `cursor:` URL handler, MIME definitions and shell completions. Its application metadata retains the `Cursor` user-data directory and `.cursor` extension base. Its post-install script creates the `grok-build` and `cursor` command links and also performs Debian system integration. The Arch recipe recreates those links, places the application under `/usr/lib/grok-build`, preserves the upstream `root:root` mode `4755` for `chrome-sandbox`, and uses Arch's desktop, MIME and shell-completion locations. Recent Electron releases select native Wayland or X11 automatically. [Build-addressed CDN URL] · [Electron Wayland notes] · [VS Code Linux sandbox documentation]

Upstream support documents that DEB installs delegate updates to the package manager. The current DEB's CLI and main process recognize `--disable-updates`. The recipe passes that flag at desktop launch and when the upstream CLI starts the local application, so update notifications follow the Arch package lifecycle. [Upstream DEB update behavior] · [Build-addressed CDN URL]

## Existing AUR packages

Package names and versions below were checked against the AUR package RPC. The recipes are accessible through the AUR's Git mirror. [AUR package RPC]

| Package | Observed scope |
| --- | --- |
| [`spacex-grok-build`](https://github.com/archlinux/aur/tree/spacex-grok-build) | Maintained stable Grok Build desktop, version 3.33.23-1. It uses the same versioned APT `.deb` on x86-64 and publishes ARM64 as well. It provides `cursor`, `cursor-bin`, and `grok-build-desktop`. |
| [`cursor-bin`](https://github.com/archlinux/aur/tree/cursor-bin) | Maintained stable Cursor desktop, version 3.32.25-1, from upstream's native `.deb`. It uses Arch's Electron, Node.js, and ripgrep with the upstream desktop application. |
| [`cursor-appimage`](https://github.com/archlinux/aur/tree/cursor-appimage) | Orphaned Cursor AppImage recipe, version 3.30.8-1. |
| [`cursor-early-access-bin`](https://github.com/archlinux/aur/tree/cursor-early-access-bin) and [`cursor-nightly-bin`](https://github.com/archlinux/aur/tree/cursor-nightly-bin) | Maintained desktop packages for separate prerelease channels, version 3.33.23-1 and 3.33.30-1 respectively. Their metadata lists `cursor-ide-bin` as a conflict, but the AUR RPC did not return an active entry for that name. |
| [`cursor-cli`](https://github.com/archlinux/aur/tree/cursor-cli), [`grok-build`](https://github.com/archlinux/aur/tree/grok-build), [`grok-build-bin`](https://github.com/archlinux/aur/tree/grok-build-bin), and [`grok-build-git`](https://github.com/archlinux/aur/tree/grok-build-git) | Terminal products. |
| [`grok-desktop`](https://github.com/archlinux/aur/tree/grok-desktop) and [`grok-desktop-bin`](https://github.com/archlinux/aur/tree/grok-desktop-bin) | Independent GUI frontends. The similarly named `grok-bot*` packages target the separate Grok Bot product. |

The incumbent stable recipe pins the same DEB hash and includes a Wayland and input-method launcher. Its 3.33.23 desktop rewrite matches the older `cursor` executable name, while the official desktop entries now invoke `grokbuild`. Its setuid fallback mode also depends on whether the build host supports unprivileged user namespaces. This project checks the desktop entry against the current layout, builds the upstream sandbox mode consistently, commits signed update provenance, and tests X11 and native Wayland. The incumbent's ARM64 and input-method coverage remain separate areas for evaluation. [Current incumbent recipe](https://github.com/archlinux/aur/blob/spacex-grok-build/PKGBUILD) · [Build-addressed CDN URL]

The RPC lookup returned no exact `grok-build-desktop-bin` entry. The `-bin` suffix describes the upstream prebuilt payload. Arch's submission rules prohibit duplicate packages. Since `spacex-grok-build` already ships this same stable application from the same `.deb`, keep `grok-build-desktop-bin` as the independently maintained repository and build recipe. An AUR path would require coordinating a contribution or migration with the incumbent maintainer. [AUR package RPC] · [AUR submission guidelines] · [Arch package guidelines]

[Rebrand announcement]: https://grok.com/news/cursor-is-now-grok-build
[Installation guide]: https://docs.grok.com/build/agents-window/get-started/quickstart
[Download page]: https://cursor.com/en-US/download
[Upstream stable release confirmation]: https://forum.cursor.com/t/grok-build-3-32-25-spawns-one-cursor-agent-worker-per-workspace-90-on-launch-eats-16-gb-ram-in-10s-workers-orphaned-on-force-quit/179873/18
[DEB endpoint]: https://api2.cursor.sh/updates/download/golden/linux-x64-deb/cursor/3.33
[RPM endpoint]: https://api2.cursor.sh/updates/download/golden/linux-x64-rpm/cursor/3.33
[AppImage endpoint]: https://api2.cursor.sh/updates/download/golden/linux-x64/cursor/3.33
[Anysphere OpenPGP key]: https://downloads.cursor.com/keys/anysphere.asc
[InRelease]: https://downloads.cursor.com/aptrepo/dists/stable/InRelease
[amd64 package index]: https://downloads.cursor.com/aptrepo/dists/stable/main/binary-amd64/Packages.gz
[Versioned x86-64 DEB]: https://downloads.cursor.com/aptrepo/pool/stable/c/cu/cursor_3.33.23_amd64.deb
[Build-addressed CDN URL]: https://downloads.cursor.com/production/2e11a4762cfadb754c867325465bb36973a214ed/linux/x64/deb/amd64/deb/cursor_3.33.23_amd64.deb
[3.32.25 x86-64 DEB]: https://downloads.cursor.com/aptrepo/pool/stable/c/cu/cursor_3.32.25_amd64.deb
[Anysphere terms]: https://cursor.com/terms-of-service
[Electron Wayland notes]: https://www.electronjs.org/blog/tech-talk-wayland
[VS Code Linux sandbox documentation]: https://code.visualstudio.com/docs/setup/portable#_linux
[Upstream DEB update behavior]: https://forum.cursor.com/t/new-update-loop/166346/5
[AUR package RPC]: https://aur.archlinux.org/rpc/v5/info?arg[]=spacex-grok-build&arg[]=cursor-bin&arg[]=cursor-appimage&arg[]=cursor-early-access-bin&arg[]=cursor-nightly-bin&arg[]=cursor-ide-bin&arg[]=cursor-cli&arg[]=grok-build&arg[]=grok-build-bin&arg[]=grok-build-git&arg[]=grok-desktop&arg[]=grok-desktop-bin&arg[]=grok-build-desktop-bin
[AUR submission guidelines]: https://wiki.archlinux.org/title/AUR_submission_guidelines
[Arch package guidelines]: https://wiki.archlinux.org/title/Arch_package_guidelines
