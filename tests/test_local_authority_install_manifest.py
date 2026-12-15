#!/usr/bin/env python3
"""Regression tests for the root installation content manifest."""

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_local_authority_install_manifest as manifest


class InstallationManifestTests(unittest.TestCase):
    def test_committed_manifest_covers_and_verifies_complete_install_set(self):
        self.assertEqual(manifest.verify(ROOT), [])

    def test_manifest_rejects_digest_tampering_and_missing_entries(self):
        with tempfile.TemporaryDirectory(prefix="genetik-install-manifest-") as temporary:
            copy = Path(temporary)
            for relative in manifest.EXPECTED | {"scripts/local_authority_install_manifest.sha256"}:
                target = copy / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / relative, target)
            self.assertEqual(manifest.verify(copy), [])
            path = copy / "scripts/local_authority_install_manifest.sha256"
            text = path.read_text()
            path.write_text("0" * 64 + text[64:])
            self.assertTrue(any("SHA-256 mismatch" in error for error in manifest.verify(copy)))
            path.write_text("\n".join(line for line in text.splitlines()
                                        if not line.endswith("docs/LOCAL_RESEARCH_AUTHORITY.md")) + "\n")
            self.assertTrue(any("complete expected" in error for error in manifest.verify(copy)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
