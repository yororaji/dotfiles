import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "home/files/bin/wbin"


class RemoveCommand(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.bin_dir = self.home / "workspace/bin"
        self.link = self.bin_dir / "demo"

    def remove(self, *args):
        return subprocess.run(
            ["sh", str(SCRIPT), "rm", *args],
            env={**os.environ, "HOME": str(self.home)},
            capture_output=True, text=True,
        )

    def test_no_target(self):
        result = self.remove("demo")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), ["SKIP: command is already absent: demo"])
        self.assertFalse(self.bin_dir.exists())

    def test_remove_live_link_then_rerun(self):
        self.bin_dir.mkdir(parents=True)
        target = self.home / "target"
        target.write_text("keep")
        self.link.symlink_to(target)
        self.assertEqual(self.remove("demo").returncode, 0)
        self.assertFalse(self.link.is_symlink())
        self.assertEqual(target.read_text(), "keep")
        self.assertEqual(self.remove("demo").returncode, 0)

    def test_remove_dangling_link(self):
        self.bin_dir.mkdir(parents=True)
        self.link.symlink_to(self.home / "missing")
        self.assertEqual(self.remove("demo").returncode, 0)
        self.assertFalse(self.link.is_symlink())

    def test_regular_file_is_not_removed(self):
        self.bin_dir.mkdir(parents=True)
        self.link.write_text("keep")
        result = self.remove("demo")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not a symbolic link", result.stderr)
        self.assertEqual(self.link.read_text(), "keep")

    def test_missing_argument_is_an_error(self):
        self.assertNotEqual(self.remove().returncode, 0)


unittest.main()
