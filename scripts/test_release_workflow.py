"""static checks on .github/workflows/release.yml and scripts/bump.py."""

import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/release.yml"
RELEASE_NOTES = ROOT / ".github/release-notes.md"
GRADLE = ROOT / "app/build.gradle.kts"
MAKEFILE = ROOT / "Makefile"
BUMP_SCRIPT = ROOT / "scripts/bump.py"
SHA_USES = re.compile(r"^\s*-?\s*uses:\s*([^\s#]+)")
FULL_SHA = re.compile(r"^[^@]+@[0-9a-f]{40}$")
BAD_TAG_GLOB = re.compile(r"v\[0-9\]\+")
CANONICAL_TARGETS = (
    "build",
    "lint",
    "test",
    "test-e2e",
    "precommit",
    "bump",
    "release",
    "clean",
    "clean-intermediates",
)


class ReleaseWorkflowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = WORKFLOW.read_text(encoding="utf-8")

    def test_exists_and_ascii(self):
        self.assertTrue(WORKFLOW.is_file())
        self.assertTrue(self.text.isascii(), "workflow must be ASCII only")

    def test_tag_glob_has_no_regex_plus(self):
        top = self.text.split("\njobs:", 1)[0]
        self.assertIsNone(
            BAD_TAG_GLOB.search(top),
            "github actions tag filters use glob syntax, not regex '+'",
        )
        self.assertIn("v[0-9]*.[0-9]*.[0-9]*", top)
        self.assertIn("^v[0-9]+\\.[0-9]+\\.[0-9]+$", self.text)

    def test_actions_pinned_to_full_sha(self):
        uses = [
            m.group(1) for line in self.text.splitlines() if (m := SHA_USES.match(line))
        ]
        self.assertTrue(uses, "expected at least one uses: step")
        for ref in uses:
            self.assertRegex(ref, FULL_SHA, f"action not pinned to 40-char sha: {ref}")

    def test_concurrency_and_least_privilege(self):
        self.assertIn("cancel-in-progress: false", self.text)
        # top-level permissions must be read-only (write belongs only on publish)
        top = self.text.split("\njobs:", 1)[0]
        self.assertIn("contents: read", top)
        self.assertNotIn("contents: write", top)

    def test_no_workflow_level_secrets(self):
        top = self.text.split("\njobs:", 1)[0]
        self.assertNotIn(
            "secrets.", top, "scope secrets to individual steps, not workflow env"
        )

    def test_uses_gh_release_and_checksums(self):
        self.assertNotIn("softprops/action-gh-release", self.text)
        self.assertIn("gh release create", self.text)
        self.assertIn("SHA256SUMS", self.text)

    def test_check_job_enforces_manifest_version_matches_tag(self):
        check_section = self.text.split("\n  check:", 1)[1].split("\n  build:", 1)[0]
        self.assertIn("GITHUB_REF_NAME#v", check_section)
        self.assertIn("app/build.gradle.kts", check_section)
        self.assertIn("versionName", check_section)

    def test_android_signing_verification_and_cleanup(self):
        self.assertIn("versionName=", self.text)
        self.assertIn("apksigner", self.text)
        self.assertIn("CN=Android Debug", self.text)
        self.assertIn("if: always()", self.text)
        self.assertNotIn("--clobber", self.text)

    def test_mise_action_scopes_install_args(self):
        self.assertIn("install_args:", self.text)
        install_line = self.text.split("install_args:", 1)[1].splitlines()[0]
        self.assertIn("java", install_line)
        self.assertIn("android-sdk", install_line)
        self.assertIn("ruff", install_line)
        self.assertNotIn("gradle", install_line)

    def test_release_notes_template_and_obtainium_publish(self):
        self.assertTrue(RELEASE_NOTES.is_file(), "missing .github/release-notes.md")
        notes = RELEASE_NOTES.read_text(encoding="utf-8")
        self.assertTrue(notes.isascii(), "release-notes.md must be ASCII only")
        self.assertIn("## install", notes)
        self.assertIn("## quick start", notes)
        self.assertIn("Obtainium", notes)
        self.assertIn("https://github.com/khimaros/booster", notes)
        self.assertIn("SHA256SUMS", notes)
        publish_section = self.text.split("\n  publish:", 1)[1]
        self.assertIn("actions/checkout@", publish_section)
        self.assertIn('--notes "$(cat .github/release-notes.md)"', publish_section)
        self.assertIn("--generate-notes", publish_section)
        self.assertIn("booster-${GITHUB_REF_NAME}.apk", self.text)

    def test_canonical_makefile_targets_and_release_packaging(self):
        makefile = MAKEFILE.read_text(encoding="utf-8")
        for target in CANONICAL_TARGETS:
            self.assertRegex(
                makefile, rf"(?m)^{re.escape(target)}:", f"missing target {target}"
            )
        release_block = makefile.split("\nrelease:", 1)[1].split("\n\n", 1)[0]
        self.assertIn("SHA256SUMS", release_block)
        self.assertIn("dist/", release_block)

    def test_cargo_build_locked_and_remapped(self):
        if "cargo build" in self.text:
            self.assertIn("--locked", self.text)
            self.assertIn("--remap-path-prefix", self.text)


class BumpScriptTest(unittest.TestCase):
    def run_bump(self, gradle_text: str, *args: str) -> tuple[str, str]:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            gradle = root / "app/build.gradle.kts"
            gradle.parent.mkdir(parents=True)
            gradle.write_text(gradle_text, encoding="utf-8")
            res = subprocess.run(
                [sys.executable, str(BUMP_SCRIPT), "--root", str(root), *args],
                capture_output=True,
                text=True,
                check=True,
            )
            return gradle.read_text(encoding="utf-8"), res.stdout

    def test_makefile_wires_bump(self):
        self.assertTrue(BUMP_SCRIPT.is_file())
        makefile = MAKEFILE.read_text(encoding="utf-8")
        self.assertIn("bump:", makefile)
        self.assertIn("scripts/bump.py", makefile)

    def test_gradle_has_canonical_version_fields(self):
        text = GRADLE.read_text(encoding="utf-8")
        mn = re.search(
            r'(?m)^\s*versionName\s*=\s*"([0-9]+)\.([0-9]+)\.([0-9]+)"', text
        )
        mc = re.search(r"(?m)^\s*versionCode\s*=\s*([0-9]+)", text)
        self.assertIsNotNone(mn)
        self.assertIsNotNone(mc)
        major, minor, patch = int(mn.group(1)), int(mn.group(2)), int(mn.group(3))
        expected_min = (major * 10_000 + minor * 100 + patch) * 10_000
        self.assertGreaterEqual(int(mc.group(1)), expected_min)

    def test_default_minor_bump_and_code_formula(self):
        sample = '    versionCode = 500\n    versionName = "0.5.0"\n'
        updated, out = self.run_bump(sample)
        self.assertIn("versionCode = 6000000", updated)
        self.assertIn('versionName = "0.6.0"', updated)
        self.assertIn("git tag v0.6.0", out)

    def test_patch_and_major_levels(self):
        sample = '    versionCode = 5020000\n    versionName = "0.5.2"\n'
        updated, _ = self.run_bump(sample, "--level", "patch")
        self.assertIn("versionCode = 5030000", updated)
        self.assertIn('versionName = "0.5.3"', updated)
        updated, _ = self.run_bump(sample, "--level", "major")
        self.assertIn("versionCode = 100000000", updated)
        self.assertIn('versionName = "1.0.0"', updated)

    def test_monotonic_headroom_and_explicit_override(self):
        sample = '    versionCode = 7000000\n    versionName = "0.5.0"\n'
        updated, _ = self.run_bump(sample)
        self.assertIn("versionCode = 7010000", updated)
        self.assertIn('versionName = "0.6.0"', updated)
        updated, out = self.run_bump(sample, "--version", "1.2.3", "--build", "200")
        self.assertIn("versionCode = 200", updated)
        self.assertIn('versionName = "1.2.3"', updated)
        self.assertIn("git push origin v1.2.3", out)

    def test_rejects_version_outside_formula_range(self):
        sample = '    versionCode = 500\n    versionName = "0.5.0"\n'
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_bump(sample, "--version", "21.0.0")


if __name__ == "__main__":
    unittest.main()
