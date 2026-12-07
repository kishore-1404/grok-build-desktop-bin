#!/usr/bin/env bash
set -euo pipefail

export XDG_RUNTIME_DIR="$SMOKE_HOME/runtime"
export XDG_CONFIG_HOME="$SMOKE_HOME/.config"
export XDG_DATA_HOME="$SMOKE_HOME/.local/share"
export XDG_CACHE_HOME="$SMOKE_HOME/.cache"
export ELECTRON_ENABLE_LOGGING=1

mode=${1:?x11 or wayland}
work=$(mktemp -d)
compositor=
editor=
profile_args=()
cleanup() {
    local status=$?
    if [[ $status -ne 0 ]]; then
        echo "$mode desktop smoke test failed" >&2
        tail -n 70 "$work"/*.log >&2 || true
    fi
    if [[ -n $editor ]]; then kill -- "-$editor" 2>/dev/null || true; fi
    if [[ -n $compositor ]]; then kill "$compositor" 2>/dev/null || true; fi
    wait 2>/dev/null || true
    rm -rf "$work"
    return "$status"
}
trap cleanup EXIT
mkdir "$work/grok-ci-project"
printf 'Grok Build smoke test\n' > "$work/grok-ci-project/smoke.txt"

case $mode in
    x11)
        export DISPLAY=:97
        Xvfb "$DISPLAY" -screen 0 1280x800x24 -nolisten tcp > "$work/display.log" 2>&1 &
        compositor=$!
        for ((i=0; i<50; i++)); do
            if xdpyinfo >/dev/null 2>&1; then break; fi
            sleep .2
        done
        xdpyinfo >/dev/null
        ;;
    wayland)
        unset DISPLAY
        export WAYLAND_DISPLAY=grok-ci-wayland
        profile_args=(--user-data-dir "$work/profile" --extensions-dir "$work/extensions")
        WAYLAND_DEBUG=server weston --backend=headless --renderer=pixman --socket="$WAYLAND_DISPLAY" --idle-time=0 \
            > "$work/display.log" 2>&1 &
        compositor=$!
        for ((i=0; i<50; i++)); do
            if [[ -S $XDG_RUNTIME_DIR/$WAYLAND_DISPLAY ]]; then break; fi
            sleep .2
        done
        [[ -S $XDG_RUNTIME_DIR/$WAYLAND_DISPLAY ]]
        ;;
    *) exit 2 ;;
esac

setsid /usr/bin/grok-build --wait --new-window --disable-gpu --skip-welcome --disable-workspace-trust \
    --ozone-platform="$mode" "${profile_args[@]}" "$work/grok-ci-project" "$work/grok-ci-project/smoke.txt" \
    > "$work/editor.log" 2>&1 &
editor=$!

for ((i=0; i<90; i++)); do
    if [[ $mode == x11 ]]; then
        if xdotool search --onlyvisible --name 'smoke.txt' >/dev/null; then break; fi
    elif grep -qE 'xdg_surface[@#][0-9]+\.ack_configure' "$work/display.log" &&
        grep -qE 'xdg_toplevel[@#][0-9]+\.set_title.*smoke.txt' "$work/display.log"; then
        break
    fi
    sleep 1
done
[[ $i -lt 90 ]]

# The container has no ambient seccomp filter, so this confirms Electron applied its own.
for pid in $(pgrep -u "$(id -u)" -f -- '--type=renderer' || true); do
    if [[ -r /proc/$pid/status ]] && grep -qE '^Seccomp:[[:space:]]+2$' "/proc/$pid/status"; then
        echo "$mode window opened with a sandboxed renderer."
        exit 0
    fi
done
echo "No sandboxed renderer observed" >&2
exit 1
