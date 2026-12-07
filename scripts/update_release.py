#!/usr/bin/env python3
# SPDX-License-Identifier: 0BSD
"""Verify the Cursor APT release chain and update the Grok Build Arch recipe."""

import argparse
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import gzip
import hashlib
import io
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory


REPO = Path(__file__).resolve().parents[1]
PROVENANCE = REPO / "provenance"
APT_REPO = "https://downloads.cursor.com/aptrepo"
APT_STABLE = f"{APT_REPO}/dists/stable"
GOLDEN = "https://api2.cursor.sh/updates/download/golden/linux-x64-deb/cursor"
CDN = "https://downloads.cursor.com/production"
INDEX_PATH = "main/binary-amd64/Packages.gz"
KEY_FINGERPRINT = "380FF4BCDC34A4BD92A3565342A1772E62E492D6"
KEY_SHA256 = "9d2adcc95efdf65e6e76f964968734551ab70181634781f9d5952b271895ec03"
MAX_INDEX_SIZE = 1024 * 1024
MAX_RELEASE_SIZE = 64 * 1024
MAX_DEB_SIZE = 1024 * 1024 * 1024
MAX_RELEASE_AGE = timedelta(days=30)
MAX_CLOCK_SKEW = timedelta(hours=1)
SHA256 = r"[0-9a-f]{64}"
VERSION = r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}"
DEB_VERSION = re.compile(rf"({VERSION})-([1-9][0-9]{{9}})")
RECIPE_FIELDS = re.compile(
    rf"^# BEGIN signed APT release\npkgver=({VERSION})\n"
    rf"pkgrel=([1-9][0-9]*)\n_deb_sha256='({SHA256})'\n"
    rf"_deb_build='([0-9a-f]{{40}})'\n# END signed APT release$",
    re.MULTILINE,
)


class VerificationError(Exception):
    """The update cannot be authenticated or safely applied."""


@dataclass(frozen=True)
class Release:
    version: str
    deb_version: str
    filename: str
    size: int
    sha256: str
    signed_at: datetime

    @property
    def upstream_version(self):
        return tuple(int(part) for part in self.version.split("."))


def run(args, **kwargs):
    result = subprocess.run(args, capture_output=True, **kwargs)
    if result.returncode:
        details = result.stderr.decode(errors="replace").strip()
        raise VerificationError(f"{args[0]} failed ({result.returncode}): {details}")
    return result.stdout


CURL = [
    "curl", "--disable", "--fail", "--silent", "--show-error", "--proto", "=https",
    "--connect-timeout", "20", "--max-time", "900", "--retry", "3", "--retry-max-time", "120",
]


def fetch(url, destination, maximum_size):
    status = run(CURL + [
        "--max-filesize", str(maximum_size), "--output", str(destination),
        "--write-out", "%{http_code}", url,
    ])
    # The fixed repository does not require redirects. Reject unexpected destinations.
    if status != b"200" or destination.stat().st_size > maximum_size:
        raise VerificationError(f"Unexpected HTTP response for {url}")


def source_name(release):
    return f"cursor_{release.version}_amd64.deb"


def cdn_url(release, build):
    return f"{CDN}/{build}/linux/x64/deb/amd64/deb/{source_name(release)}"


def build_from_redirect(response, release):
    filename = re.escape(source_name(release))
    match = re.fullmatch(
        rf"302\t{re.escape(CDN)}/([0-9a-f]{{40}})/linux/x64/deb/amd64/deb/{filename}",
        response.decode("ascii"),
    )
    if not match:
        raise VerificationError("Unexpected golden stable DEB redirect")
    return match[1]


def resolve_build(release):
    response = run(CURL + [
        "--head", "--output", "/dev/null", "--write-out", "%{http_code}\t%{redirect_url}",
        f"{GOLDEN}/{release.version}",
    ])
    return build_from_redirect(response, release)


def paragraphs(content):
    """Read Debian control paragraphs, rejecting duplicate or malformed fields."""
    stanza = {}
    current = None
    for line in content.decode("utf-8").splitlines():
        if not line:
            if stanza:
                yield stanza
                stanza = {}
                current = None
            continue
        if line.startswith((" ", "\t")) and current is not None:
            stanza[current] += "\n" + line[1:]
            continue
        field = re.fullmatch(r"([A-Za-z0-9][-A-Za-z0-9]*):[ \t]*(.*)", line)
        if not field or field[1].lower() in stanza:
            raise VerificationError(f"Malformed or duplicate Debian field: {line!r}")
        current = field[1].lower()
        stanza[current] = field[2]
    if stanza:
        yield stanza


def release_date(value):
    date = parsedate_to_datetime(value)
    if date.tzinfo is None or date.utcoffset() != timedelta(0):
        raise VerificationError("Expected a UTC date in the signed APT release")
    return date.astimezone(timezone.utc)


def authenticate(envelope, workspace):
    public_key = PROVENANCE / "anysphere.asc"
    if hashlib.sha256(public_key.read_bytes()).hexdigest() != KEY_SHA256:
        raise VerificationError("Pinned Anysphere key file hash mismatch")
    keyring = workspace / "anysphere.gpg"
    plaintext = workspace / "Release"
    plaintext.unlink(missing_ok=True)
    if not keyring.exists():
        run([
            "gpg", "--no-options", "--homedir", str(workspace), "--batch", "--dearmor",
            "--output", str(keyring), str(public_key),
        ])
    status = run([
        "gpgv", "--homedir", str(workspace), "--keyring", str(keyring), "--status-fd", "1",
        "--output", str(plaintext), str(envelope),
    ])
    lines = [line.split() for line in status.decode("utf-8").splitlines()]
    signatures = [line[2:] for line in lines if line[:2] == ["[GNUPG:]", "VALIDSIG"]]
    failures = {"BADSIG", "ERRSIG", "EXPSIG", "EXPKEYSIG", "REVKEYSIG", "NO_PUBKEY"}
    if len(signatures) != 1 or any(line[1] in failures for line in lines if len(line) > 1):
        raise VerificationError("Expected one valid and current Anysphere signature")
    signature = signatures[0]
    # Require both the signing and primary fingerprints and a SHA-2 signature.
    if (
        len(signature) != 10
        or signature[0] != KEY_FINGERPRINT
        or signature[9] != KEY_FINGERPRINT
        or signature[7] not in {"8", "9", "10"}
    ):
        raise VerificationError("APT release was not signed by the pinned Anysphere key with SHA-2")
    return plaintext.read_bytes(), datetime.fromtimestamp(int(signature[2]), timezone.utc)


def index_digest(content, signed_at, now=None):
    if len(content) > MAX_RELEASE_SIZE:
        raise VerificationError("Signed APT release exceeds size limit")
    stanzas = list(paragraphs(content))
    if len(stanzas) != 1:
        raise VerificationError("Expected one signed APT release paragraph")
    fields = stanzas[0]
    if (
        fields.get("codename") != "stable"
        or fields.get("suite", "") not in {"", "stable"}
        or "main" not in fields.get("components", "").split()
        or "amd64" not in fields.get("architectures", "").split()
    ):
        raise VerificationError("Signed APT release is not the stable amd64 main repository")
    issued_at = release_date(fields["date"])
    if abs(signed_at - issued_at) > MAX_CLOCK_SKEW:
        raise VerificationError("Signed APT release date and signature date disagree")
    if now is not None:
        if not now - MAX_RELEASE_AGE <= min(issued_at, signed_at) <= now + MAX_CLOCK_SKEW:
            raise VerificationError("Live APT release is stale or dated in the future")
        if max(issued_at, signed_at) > now + MAX_CLOCK_SKEW:
            raise VerificationError("Live APT release is dated in the future")
        if "valid-until" in fields and release_date(fields["valid-until"]) < now:
            raise VerificationError("Live APT release has expired")
    indexes = {}
    for entry in fields.get("sha256", "").splitlines():
        if not entry:
            continue
        digest = re.fullmatch(rf"\s*({SHA256})\s+([0-9]+)\s+(\S+)", entry)
        if not digest or digest[3] in indexes:
            raise VerificationError("Malformed or duplicate APT index checksum")
        indexes[digest[3]] = (digest[1], int(digest[2]))
    if INDEX_PATH not in indexes or not 0 < indexes[INDEX_PATH][1] <= MAX_INDEX_SIZE:
        raise VerificationError("Missing or oversized signed amd64 index")
    return indexes[INDEX_PATH]


def index_release(compressed, expected_hash, expected_size, signed_at):
    if len(compressed) != expected_size or hashlib.sha256(compressed).hexdigest() != expected_hash:
        raise VerificationError("Compressed amd64 index does not match the signed size and SHA-256")
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as archive:
        content = archive.read(MAX_INDEX_SIZE + 1)
    if len(content) > MAX_INDEX_SIZE:
        raise VerificationError("Uncompressed index exceeds size limit")
    matching = [stanza for stanza in paragraphs(content) if stanza.get("package") == "cursor"]
    if len(matching) != 1:
        raise VerificationError("Expected one stable cursor package in the signed amd64 index")
    package = matching[0]
    version = DEB_VERSION.fullmatch(package.get("version", ""))
    if package.get("architecture") != "amd64" or not version:
        raise VerificationError("Unexpected stable cursor architecture or Debian version")
    filename = f"pool/stable/c/cu/cursor_{version[1]}_amd64.deb"
    if package.get("filename") != filename:
        raise VerificationError("Unexpected stable cursor artifact path")
    sha256 = package.get("sha256", "")
    size_text = package.get("size", "")
    if not re.fullmatch(SHA256, sha256) or not re.fullmatch(r"[1-9][0-9]*", size_text):
        raise VerificationError("Missing or invalid stable cursor artifact size or SHA-256")
    size = int(size_text)
    if size > MAX_DEB_SIZE:
        raise VerificationError("Stable cursor artifact exceeds size limit")
    return Release(version[1], version[0], filename, size, sha256, signed_at)


def read_release(folder, workspace, live=False):
    envelope = folder / "InRelease"
    index = folder / "Packages.gz"
    if live:
        fetch(f"{APT_STABLE}/InRelease", envelope, MAX_RELEASE_SIZE)
    if envelope.stat().st_size > MAX_RELEASE_SIZE:
        raise VerificationError("APT InRelease exceeds size limit")
    content, signed_at = authenticate(envelope, workspace)
    now = datetime.now(timezone.utc) if live else None
    digest, size = index_digest(content, signed_at, now)
    if live:
        fetch(f"{APT_STABLE}/{INDEX_PATH}", index, size)
    if index.stat().st_size != size:
        raise VerificationError("Compressed amd64 index size does not match signed metadata")
    return index_release(index.read_bytes(), digest, size, signed_at)


def verify_artifact(release, artifact):
    if artifact.stat().st_size != release.size:
        raise VerificationError("DEB size does not match the signed amd64 index")
    with artifact.open("rb") as package:
        if hashlib.file_digest(package, "sha256").hexdigest() != release.sha256:
            raise VerificationError("DEB SHA-256 does not match the signed amd64 index")
    if run(["ar", "t", str(artifact)]).splitlines() != [
        b"debian-binary", b"control.tar.xz", b"data.tar.xz",
    ] or run(["ar", "p", str(artifact), "debian-binary"]) != b"2.0\n":
        raise VerificationError("Unexpected upstream Debian archive format")


def check_recipe(recipe, current):
    matches = list(RECIPE_FIELDS.finditer(recipe))
    if len(matches) != 1 or matches[0][1] != current.version or matches[0][3] != current.sha256:
        raise VerificationError("PKGBUILD release fields do not match the pinned signed APT release")
    return matches[0]


def generate_srcinfo(recipe_dir):
    return run(["makepkg", "--printsrcinfo"], cwd=recipe_dir)


def check_srcinfo(srcinfo, release, build):
    expected = [
        ("source", cdn_url(release, build)),
        ("noextract", source_name(release)),
        ("sha256sums", release.sha256),
    ]
    release_fields = (
        r"(?:source|noextract|(?:md5|sha1|sha224|sha256|sha384|sha512|b2)sums)(?:_[a-z0-9_]+)?"
    )
    fields = []
    for line in srcinfo.decode().splitlines():
        key, _, value = line.strip().partition(" = ")
        if re.fullmatch(release_fields, key):
            fields.append((key, value))
    if sorted(fields) != sorted(expected):
        raise VerificationError(".SRCINFO source and digest do not match the signed release and pinned build")


def changed_release(current, candidate):
    if candidate.signed_at < current.signed_at or candidate.upstream_version < current.upstream_version:
        raise VerificationError("The live APT release would roll back the pinned release")
    if candidate.version == current.version:
        if (
            candidate.sha256 != current.sha256
            or candidate.deb_version != current.deb_version
            or candidate.size != current.size
        ):
            raise VerificationError("Upstream changed the DEB for the pinned version; review manually")
        return False
    if candidate.signed_at == current.signed_at:
        raise VerificationError("Different versions share the same APT signature timestamp")
    return True


def update(args):
    recipe = (REPO / "PKGBUILD").read_text()
    with TemporaryDirectory(prefix=".grok-build-update-", dir=REPO) as temporary:
        workspace = Path(temporary)
        current = read_release(PROVENANCE, workspace)
        fields = check_recipe(recipe, current)
        build = fields[4]
        srcinfo = (REPO / ".SRCINFO").read_bytes()
        check_srcinfo(srcinfo, current, build)
        if generate_srcinfo(REPO) != srcinfo:
            raise VerificationError(".SRCINFO differs from makepkg --printsrcinfo")
        release = current
        changed = False
        if not args.check:
            release = read_release(workspace, workspace, live=True)
            changed = changed_release(current, release)
            candidate_build = resolve_build(release)
            if not changed and candidate_build != build:
                raise VerificationError("Upstream changed the CDN build for the pinned version; review manually")
            build = candidate_build
        artifact = args.artifact
        if artifact is None and (changed or args.download):
            artifact = workspace / "cursor.deb"
            fetch(cdn_url(release, build), artifact, release.size)
        if artifact is not None:
            verify_artifact(release, artifact)
        if not changed:
            proof = " and its DEB" if artifact is not None else ""
            print(f"Authenticated Grok Build {current.version}{proof}; recipe is current for this release.")
            return
        replacement = (
            f"# BEGIN signed APT release\npkgver={release.version}\npkgrel=1\n"
            f"_deb_sha256='{release.sha256}'\n_deb_build='{build}'\n# END signed APT release"
        )
        updated_recipe = recipe[:fields.start()] + replacement + recipe[fields.end():]
        (workspace / "PKGBUILD").write_text(updated_recipe)
        srcinfo = generate_srcinfo(workspace)
        check_srcinfo(srcinfo, release, build)
        (workspace / ".SRCINFO").write_bytes(srcinfo)
        for name, destination in (
            ("PKGBUILD", REPO), (".SRCINFO", REPO),
            ("InRelease", PROVENANCE), ("Packages.gz", PROVENANCE),
        ):
            (workspace / name).replace(destination / name)
        print(f"Authenticated Grok Build {release.version} and its DEB; updated the recipe and signed evidence.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify the checked-in APT evidence offline")
    artifact = parser.add_mutually_exclusive_group()
    artifact.add_argument("--download", action="store_true", help="also download and verify the current DEB")
    artifact.add_argument("--artifact", type=Path, help="verify an already downloaded DEB against signed metadata")
    args = parser.parse_args()
    if args.artifact is not None and not args.check:
        parser.error("--artifact requires --check so candidate updates always verify the CDN download")
    try:
        update(args)
    except (VerificationError, OSError, EOFError, KeyError, ValueError, subprocess.SubprocessError) as error:
        print(f"Release verification failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
