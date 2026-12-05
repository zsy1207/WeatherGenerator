"""Regression tests for the package-metadata CI command."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECKER = Path(__file__).resolve().parents[1] / "scripts" / "check_tomls.py"
PROJECT = '[project]\nrequires-python = ">=3.12,<3.13"\n'
BUILD_SYSTEM = '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
METADATA = PROJECT + "\n" + BUILD_SYSTEM


class CheckTomlsTest(unittest.TestCase):
    """Run the actual checker against an isolated copy of the package layout."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.checker = root / "scripts" / CHECKER.name
        self.checker.parent.mkdir()
        shutil.copyfile(CHECKER, self.checker)
        self.main = root / "pyproject.toml"
        self.main.write_text(METADATA)
        for name in ("evaluate", "common", "metrics", "readers_extra"):
            path = root / "packages" / name / "pyproject.toml"
            path.parent.mkdir(parents=True)
            path.write_text(METADATA)
        self.package = root / "packages" / "common" / "pyproject.toml"

    def run_checker(self, *options):
        """Run in a subprocess so failures exercise the CI exit status."""
        return subprocess.run(
            [sys.executable, *options, str(self.checker)],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_matching_metadata(self):
        self.assertEqual(self.run_checker().returncode, 0)

    def test_mismatches_fail_even_under_optimized_python(self):
        for name, old, new in (
            ("project.requires-python", ">=3.12,<3.13", ">=3.11"),
            ("build-system", "hatchling.build", "setuptools.build_meta"),
        ):
            self.package.write_text(METADATA.replace(old, new))
            for options in ((), ("-O",)):
                with self.subTest(field=name, options=options):
                    result = self.run_checker(*options)
                    self.assertEqual(result.returncode, 1)
                    self.assertIn(name, result.stderr)
                    self.assertIn(str(self.package), result.stderr)

    def test_missing_required_keys_report_the_offending_file(self):
        for path in (self.main, self.package):
            for field, content in (
                ("project.requires-python", "[project]\n\n" + BUILD_SYSTEM),
                ("build-system", PROJECT),
            ):
                with self.subTest(file=path, field=field):
                    path.write_text(content)
                    try:
                        result = self.run_checker("-O")
                        self.assertEqual(result.returncode, 1)
                        self.assertIn(f"{path}: missing {field}", result.stderr)
                    finally:
                        path.write_text(METADATA)
