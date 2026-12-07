#!/usr/bin/env bash
set -euo pipefail

root=$(git rev-parse --show-toplevel)
case ${1:-} in
    verify)
        base=${2:-}
        ;;
    discover)
        output=${2:?Provide an empty output directory}
        mkdir -p "$output"
        output=$(realpath "$output")
        [[ -z $(ls -A "$output") ]] || { echo "Output directory must be empty" >&2; exit 1; }
        ;;
    *)
        echo "Usage: $0 verify [base-ref] | discover OUTPUT_DIRECTORY" >&2
        exit 2
        ;;
esac

scratch=$(mktemp -d)
container=
offline_image=
cleanup() {
    if [[ -n $container ]]; then docker rm --force "$container" >/dev/null || true; fi
    if [[ -n $offline_image ]]; then docker image rm "$offline_image" >/dev/null || true; fi
    rm -rf "$scratch"
}
trap cleanup EXIT

# Snapshot committed sources so private files and credentials in the checkout stay on the host.
mkdir "$scratch/current" "$scratch/base"
git -C "$root" archive HEAD | tar -x -C "$scratch/current"
if [[ -n ${base:-} ]]; then
    git -C "$root" archive "$base" | tar -x -C "$scratch/base"
fi

image=$(docker build --quiet --pull --file "$scratch/current/tests/arch.Dockerfile" "$scratch/current/tests")
container=$(docker create --init "$image" sleep infinity)
docker start "$container" >/dev/null
docker cp "$scratch/." "$container:/work"
docker exec "$container" chown -R builder:builder /work

if [[ $1 == discover ]]; then
    docker exec --user builder --workdir /work/current "$container" python scripts/update_release.py
    for file in PKGBUILD .SRCINFO provenance/InRelease provenance/Packages.gz; do
        mkdir -p "$output/$(dirname "$file")"
        docker cp "$container:/work/current/$file" "$output/$file"
    done
    exit
fi

docker exec "$container" bash /work/current/tests/arch-test.sh prepare
# The GUI runs without a network. Docker's default seccomp filter blocks Electron's
# namespace setup, so this disposable runtime uses Electron's own renderer filter.
offline_image=$(docker commit "$container")
docker rm --force "$container" >/dev/null
container=$(docker create --init --network none --security-opt seccomp=unconfined "$offline_image" \
    bash /work/current/tests/arch-test.sh offline)
docker start --attach "$container"
[[ $(docker inspect --format '{{.State.ExitCode}}' "$container") == 0 ]]
