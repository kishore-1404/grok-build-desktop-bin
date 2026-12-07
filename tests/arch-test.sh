#!/usr/bin/env bash
set -euo pipefail

package=grok-build-desktop-bin
workspace=/work
current="$workspace/current"
base="$workspace/base"

build_recipe() {
    local recipe=$1 destination=$2
    install -d -o builder -g builder "$destination"
    runuser -u builder -- env SRCDEST="$workspace/sources" PKGDEST="$destination" \
        bash -c 'cd "$1"; makepkg --config /work/makepkg.conf --syncdeps --noconfirm --cleanbuild --clean' bash "$recipe"
}

one_package() {
    local -a archives
    shopt -s nullglob
    archives=("$1"/"$package"-*.pkg.tar.zst)
    [[ ${#archives[@]} -eq 1 ]] || { echo "Expected one package in $1" >&2; return 1; }
    realpath "${archives[0]}"
}

package_version() {
    pacman -Qp "$1" | cut -d ' ' -f 2
}

lint() {
    local file report
    for file; do
        report=$(namcap "$file" 2>&1)
        printf '%s\n' "$report"
        if [[ $report == *' E: '* ]]; then
            echo "namcap reported errors for $file" >&2
            return 1
        fi
    done
}

case ${1:?build, prepare or offline} in
    build)
        cd "$current"
        runuser -u builder -- python scripts/update_release.py --check
        runuser -u builder -- python -m pytest -q
        runuser -u builder -- makepkg --printsrcinfo > "$workspace/generated-srcinfo"
        diff -u .SRCINFO "$workspace/generated-srcinfo"
        install -d -o builder -g builder "$workspace/sources"
        cp /etc/makepkg.conf "$workspace/makepkg.conf"
        printf '\nCOMPRESSZST=(zstd -c -T2 -6 -)\n' >> "$workspace/makepkg.conf"

        build_recipe "$current" "$workspace/candidate"
        candidate=$(one_package "$workspace/candidate")

        if [[ -f $base/PKGBUILD ]]; then
            build_recipe "$base" "$workspace/baseline"
            previous=$(one_package "$workspace/baseline")
            if [[ $(vercmp "$(package_version "$previous")" "$(package_version "$candidate")") -gt 0 ]]; then
                echo "The candidate would downgrade the existing recipe" >&2
                exit 1
            fi
        fi
        if [[ -z ${previous:-} || $(package_version "$previous") == "$(package_version "$candidate")" ]]; then
            echo "Testing a same-upstream-version upgrade from a synthetic pkgrel 0.1"
            install -d -o builder -g builder "$workspace/fixture"
            cp -a "$current/." "$workspace/fixture/"
            sed -Ei 's/^pkgrel=[0-9.]+$/pkgrel=0.1/' "$workspace/fixture/PKGBUILD"
            build_recipe "$workspace/fixture" "$workspace/fixture-packages"
            previous=$(one_package "$workspace/fixture-packages")
        fi
        [[ $(vercmp "$(package_version "$previous")" "$(package_version "$candidate")") -lt 0 ]]
        printf '%s\n%s\n' "$previous" "$candidate" > "$workspace/archives"

        lint PKGBUILD "$candidate"
        ;;
    prepare)
        mapfile -t archives < "$workspace/archives"
        previous=${archives[0]}
        candidate=${archives[1]}
        sed -i 's/^#DisableSandboxFilesystem$/DisableSandboxFilesystem/' /etc/pacman.conf
        mirror='Server = https://mirror.osbeck.com/archlinux/$repo/os/$arch'
        if ! grep -Fxq "$mirror" /etc/pacman.d/mirrorlist; then
            printf '\n%s\n' "$mirror" >> /etc/pacman.d/mirrorlist
        fi
        pacman -Syu --noconfirm --needed archlinux-keyring
        pacman -U --noconfirm "$candidate"
        pacman -Qk "$package"
        # Inspect the application before installing any GUI testing tools.
        libraries=$(ldd /usr/lib/grok-build/grokbuild)
        [[ $libraries != *'not found'* ]] || { echo "$libraries" >&2; exit 1; }
        pacman -R --noconfirm "$package"
        pacman -U --noconfirm "$previous"
        pacman -S --noconfirm --needed desktop-file-utils weston xdotool xorg-server-xvfb xorg-xdpyinfo
        pacman -Scc --noconfirm
        ;;
    offline)
        mapfile -t archives < "$workspace/archives"
        previous=${archives[0]}
        candidate=${archives[1]}

        install -m 0644 "$current/tests/gui-smoke.sh" /run/grok-build-gui-smoke.sh
        useradd --create-home smoke
        export SMOKE_HOME=/home/smoke
        install -d -m 700 -o smoke -g smoke "$SMOKE_HOME/runtime"
        launcher=/usr/bin/grok-build
        desktop=/usr/share/applications/cursor.desktop
        sandbox=/usr/lib/grok-build/chrome-sandbox

        check_install() {
            local expected=$1
            [[ $(pacman -Q "$package") == "$package $expected" ]]
            pacman -Qk "$package"
            [[ $(pacman -Qoq "$launcher") == "$package" ]]
            [[ $(pacman -Qoq "$desktop") == "$package" ]]
            desktop-file-validate "$desktop" /usr/share/applications/cursor-url-handler.desktop
            [[ $(pacman -Qoq /usr/bin/cursor) == "$package" ]]
            local icon
            icon=$(sed -n 's/^Icon=//p' "$desktop" | sed -n '1p')
            [[ -n $icon && -s /usr/share/pixmaps/$icon.png ]]
            [[ $(stat -c "%u:%g:%a" "$sandbox") == 0:0:4755 ]]
            runuser -u smoke -- "$launcher" --version | sed -n '1p' | grep -Fx "${expected%-*}"
            local libraries
            libraries=$(ldd "$(dirname "$sandbox")/grokbuild")
            [[ $libraries != *'not found'* ]] || { echo "$libraries" >&2; return 1; }
        }

        run_gui() {
            local status=0
            runuser -u smoke -- dbus-run-session -- bash /run/grok-build-gui-smoke.sh "$1" || status=$?
            pkill -TERM -u smoke || true
            for ((i=0; i<20; i++)); do
                if ! pgrep -u smoke >/dev/null; then return "$status"; fi
                sleep .25
            done
            pkill -KILL -u smoke || true
            return "$status"
        }

        user_path="$SMOKE_HOME/.cursor/extensions/regression-fixture"
        profile="$SMOKE_HOME/.config/Cursor/User"
        runuser -u smoke -- mkdir -p "$user_path" "$profile"
        runuser -u smoke -- sh -c 'printf "extension fixture\n" > "$1"; printf "{\"editor.tabSize\": 7}\n" > "$2"' sh \
            "$user_path/marker" "$profile/settings.json"

        check_install "$(package_version "$previous")"
        run_gui x11
        pacman -U --noconfirm "$candidate"
        check_install "$(package_version "$candidate")"
        run_gui x11
        run_gui wayland

        pacman -Qlq "$package" > "$workspace/installed-paths"
        pacman -R --noconfirm "$package"
        if pacman -Q "$package" >/dev/null 2>&1; then
            echo "Package remained installed" >&2
            exit 1
        fi
        while IFS= read -r path; do
            [[ $path == */ || ( ! -e $path && ! -L $path ) ]] || {
                echo "Installed path remained after removal: $path" >&2
                exit 1
            }
        done < "$workspace/installed-paths"
        grep -Fx 'extension fixture' "$user_path/marker"
        grep -Eq '"editor\.tabSize"[[:space:]]*:[[:space:]]*7[[:space:]]*([,}]|$)' "$profile/settings.json"
        echo "Installation, offline GUI, upgrade and removal checks passed."
        ;;
    *) exit 2 ;;
esac
