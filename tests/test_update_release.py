# SPDX-License-Identifier: 0BSD

from dataclasses import replace
from datetime import datetime, timedelta, timezone
import gzip
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts import update_release as updater


SIGNED_AT = datetime(2026, 12, 7, 8, 17, 46, tzinfo=timezone.utc)
VERSION = "3.33.23"
DEB_VERSION = "3.33.23-1796366965"
ARTIFACT_SHA256 = "a" * 64
INDEX_SHA256 = "b" * 64
BUILD = "c" * 40
PATH = "pool/stable/c/cu/cursor_3.33.23_amd64.deb"
INDEX_ENTRY = f" {INDEX_SHA256} 1459 {updater.INDEX_PATH}"
RELEASE = f"""Codename: stable
Date: Mon, 07 Dec 2026 08:17:46 UTC
Architectures: amd64 arm64 all
Components: main
Suite:
SHA256:
{INDEX_ENTRY}
""".encode()
PACKAGE = f"""Package: cursor
Version: {DEB_VERSION}
Architecture: amd64
Filename: {PATH}
Size: 224506744
SHA256: {ARTIFACT_SHA256}
Description: The AI Code Editor.
 A multiline description.
""".encode()
CURRENT = updater.Release(VERSION, DEB_VERSION, PATH, 224506744, ARTIFACT_SHA256, SIGNED_AT)


def verify_index(content):
    compressed = gzip.compress(content)
    return updater.index_release(
        compressed, hashlib.sha256(compressed).hexdigest(), len(compressed), SIGNED_AT,
    )


class ReleaseTests(unittest.TestCase):
    def test_live_stable_release(self):
        self.assertEqual(
            updater.index_digest(RELEASE, SIGNED_AT, SIGNED_AT), (INDEX_SHA256, 1459),
        )

    def test_stale_release_can_only_verify_historical_evidence(self):
        future = SIGNED_AT + timedelta(days=31)
        with self.assertRaisesRegex(updater.VerificationError, "stale"):
            updater.index_digest(RELEASE, SIGNED_AT, future)
        self.assertEqual(updater.index_digest(RELEASE, SIGNED_AT), (INDEX_SHA256, 1459))

    def test_live_release_cannot_be_in_future_or_expired(self):
        with self.assertRaisesRegex(updater.VerificationError, "future"):
            updater.index_digest(RELEASE, SIGNED_AT, SIGNED_AT - timedelta(hours=2))
        expired = RELEASE + b"Valid-Until: Mon, 07 Dec 2026 09:17:46 UTC\n"
        with self.assertRaisesRegex(updater.VerificationError, "expired"):
            updater.index_digest(expired, SIGNED_AT, SIGNED_AT + timedelta(hours=2))

    def test_index_checksum_must_be_unique(self):
        duplicate = RELEASE + INDEX_ENTRY.encode() + b"\n"
        with self.assertRaisesRegex(updater.VerificationError, "duplicate"):
            updater.index_digest(duplicate, SIGNED_AT)

    def test_gpgv_authenticates_checked_in_release_and_rejects_tampering(self):
        with TemporaryDirectory() as temporary:
            working = Path(temporary)
            official = updater.PROVENANCE / "InRelease"
            authenticated, _ = updater.authenticate(official, working)
            self.assertIn(b"Codename: stable\n", authenticated)
            tampered = working / "tampered"
            tampered.write_bytes(official.read_bytes().replace(b"Codename: stable", b"Codename: stable2"))
            with self.assertRaisesRegex(updater.VerificationError, "gpgv failed"):
                updater.authenticate(tampered, working)


class IndexTests(unittest.TestCase):
    def test_only_exact_stable_name_matches(self):
        nightly = PACKAGE.replace(b"Package: cursor", b"Package: cursor-nightly")
        self.assertEqual(verify_index(nightly + b"\n" + PACKAGE), CURRENT)
        with self.assertRaisesRegex(updater.VerificationError, "Expected one stable"):
            verify_index(nightly)

    def test_rejects_mismatched_index_even_if_gzip_is_valid(self):
        compressed = gzip.compress(PACKAGE)
        with self.assertRaisesRegex(updater.VerificationError, "signed size and SHA-256"):
            updater.index_release(compressed, "0" * 64, len(compressed), SIGNED_AT)

    def test_rejects_architecture_version_path_and_digest_drift(self):
        replacements = (
            (b"Architecture: amd64", b"Architecture: arm64"),
            (DEB_VERSION.encode(), b"3.33.23-beta"),
            (PATH.encode(), b"pool/stable/c/cu/../../other.deb"),
            (ARTIFACT_SHA256.encode(), b"1" * 63),
        )
        for old, new in replacements:
            with self.subTest(field=old), self.assertRaises(updater.VerificationError):
                verify_index(PACKAGE.replace(old, new))

    def test_rejects_duplicate_package_stanzas_and_fields(self):
        with self.assertRaises(updater.VerificationError):
            verify_index(PACKAGE + b"\n" + PACKAGE)
        with self.assertRaises(updater.VerificationError):
            verify_index(PACKAGE + b"package: other\n")


class RecipeTests(unittest.TestCase):
    def test_only_exact_golden_cdn_redirect_is_accepted(self):
        target = updater.cdn_url(CURRENT, BUILD)
        self.assertEqual(updater.build_from_redirect(f"302\t{target}".encode(), CURRENT), BUILD)
        invalid = (
            f"301\t{target}", f"302\t{target}?ignored=value", f"302\t{target}#fragment",
            f"302\t{target.replace('downloads.cursor.com', 'downloads.cursor.com.example')}",
            f"302\t{target.replace('x64', 'arm64')}", f"302\t{target.replace('3.33.23', '3.33.30')}",
        )
        for response in invalid:
            with self.subTest(response=response), self.assertRaises(updater.VerificationError):
                updater.build_from_redirect(response.encode(), CURRENT)

    def test_same_version_with_changed_artifact_fails_closed(self):
        later = replace(CURRENT, signed_at=SIGNED_AT + timedelta(days=1))
        self.assertFalse(updater.changed_release(CURRENT, later))
        with self.assertRaisesRegex(updater.VerificationError, "changed the DEB"):
            updater.changed_release(CURRENT, replace(later, sha256="0" * 64))
        with self.assertRaisesRegex(updater.VerificationError, "changed the DEB"):
            updater.changed_release(CURRENT, replace(later, deb_version=DEB_VERSION[:-1] + "6"))

    def test_downgrade_and_older_signed_release_fail_closed(self):
        with self.assertRaisesRegex(updater.VerificationError, "roll back"):
            updater.changed_release(CURRENT, replace(CURRENT, version="3.30.11"))
        with self.assertRaisesRegex(updater.VerificationError, "roll back"):
            previous = SIGNED_AT - timedelta(hours=1)
            updater.changed_release(CURRENT, replace(CURRENT, version="3.33.24", signed_at=previous))
        next_release = replace(CURRENT, version="3.33.24", signed_at=SIGNED_AT + timedelta(hours=1))
        self.assertTrue(updater.changed_release(CURRENT, next_release))

    def test_srcinfo_cannot_add_unverified_sources_or_checksums(self):
        srcinfo = (
            f"\tsource = {updater.cdn_url(CURRENT, BUILD)}\n"
            f"\tnoextract = {updater.source_name(CURRENT)}\n"
            f"\tsha256sums = {CURRENT.sha256}\n"
        ).encode()
        updater.check_srcinfo(srcinfo, CURRENT, BUILD)
        with self.assertRaises(updater.VerificationError):
            updater.check_srcinfo(srcinfo + b"\tsource_x86_64 = other\n", CURRENT, BUILD)
        with self.assertRaises(updater.VerificationError):
            updater.check_srcinfo(b"\tsha256sums = SKIP\n" + srcinfo, CURRENT, BUILD)

    def test_unexpected_archive_format_is_rejected_after_digest_verification(self):
        content = b"wrong format"
        expected = replace(CURRENT, size=len(content), sha256=hashlib.sha256(content).hexdigest())
        with TemporaryDirectory() as temporary:
            artifact = Path(temporary) / "artifact.deb"
            artifact.write_bytes(content)
            with self.assertRaisesRegex(updater.VerificationError, "SHA-256"):
                updater.verify_artifact(replace(expected, sha256="1" * 64), artifact)
            with self.assertRaisesRegex(updater.VerificationError, "ar failed"):
                updater.verify_artifact(expected, artifact)
