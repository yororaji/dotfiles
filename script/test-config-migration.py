import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ConfigMigration(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="config migration ")
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.old = self.home / ".config/nix/user.toml"
        self.new = self.home / ".config/yororaji/dotfiles/user.toml"
        self.env = dict(os.environ, HOME=str(self.home))

    def run_migration(self):
        return subprocess.run(["bash", str(ROOT / "script/migrate-config.sh")],
                              env=self.env, text=True, capture_output=True)

    def seed(self, path, content="synthetic = true\n"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        return path

    def test_move_preserves_bytes_and_mode_and_is_idempotent(self):
        self.seed(self.old, "# keep comment\nvalue = 'synthetic'\n")
        self.old.chmod(0o600)
        original = self.old.read_bytes()
        result = self.run_migration()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.old.exists())
        self.assertEqual(self.new.read_bytes(), original)
        self.assertEqual(stat.S_IMODE(self.new.stat().st_mode), 0o600)
        rerun = self.run_migration()
        self.assertEqual(rerun.returncode, 0, rerun.stderr)
        self.assertEqual(rerun.stdout.splitlines(), ["NO CHANGE: user.toml is already at the new path."])
        self.assertEqual(self.new.read_bytes(), original)

    def test_absent_config_is_noop(self):
        result = self.run_migration()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.new.parent.exists())
        self.assertEqual(result.stdout.splitlines(), ["SKIP: no standalone user.toml to migrate."])

    def test_no_source_does_not_require_unused_destination_parent(self):
        (self.home / ".config").mkdir()
        parent = self.new.parent.parent
        elsewhere = self.home / "elsewhere"
        elsewhere.mkdir()
        parent.symlink_to(elsewhere)
        result = self.run_migration()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), ["SKIP: no standalone user.toml to migrate."])
        self.assertEqual(list(elsewhere.iterdir()), [])

    def test_conflict_preserves_both(self):
        self.seed(self.old, "old\n")
        self.seed(self.new, "new\n")
        self.assertNotEqual(self.run_migration().returncode, 0)
        self.assertEqual(self.old.read_text(), "old\n")
        self.assertEqual(self.new.read_text(), "new\n")

    def test_target_broken_symlink_is_not_overwritten(self):
        self.seed(self.old)
        self.new.parent.mkdir(parents=True)
        self.new.symlink_to(self.home / "missing")
        self.assertNotEqual(self.run_migration().returncode, 0)
        self.assertTrue(self.old.exists())
        self.assertTrue(self.new.is_symlink())

    def test_source_symlink_is_not_followed(self):
        target = self.seed(self.home / "elsewhere")
        self.old.parent.mkdir(parents=True)
        self.old.symlink_to(target)
        self.assertNotEqual(self.run_migration().returncode, 0)
        self.assertTrue(self.old.is_symlink())
        self.assertFalse(self.new.exists())

    def test_source_directory_is_not_moved(self):
        self.old.mkdir(parents=True)
        self.assertNotEqual(self.run_migration().returncode, 0)
        self.assertTrue(self.old.is_dir())

    def test_target_parent_conflicts_stop_before_move(self):
        for kind in ("file", "symlink"):
            with self.subTest(kind=kind):
                self.seed(self.old)
                parent = self.new.parent.parent
                if kind == "file":
                    parent.write_text("keep")
                else:
                    target = self.home / "other-directory"
                    target.mkdir()
                    parent.symlink_to(target, target_is_directory=True)
                self.assertNotEqual(self.run_migration().returncode, 0)
                self.assertTrue(self.old.exists())
                parent.unlink()

    def test_generated_git_and_nix_configuration_are_untouched(self):
        self.seed(self.old)
        nix_conf = self.seed(self.old.parent / "nix.conf", "keep-nix\n")
        git_dir = self.old.parent / "git"
        git_dir.mkdir()
        link = git_dir / "synthetic.inc"
        link.symlink_to("/nix/store/synthetic-home-manager-files/.config/nix/git/synthetic.inc")
        result = self.run_migration()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(link.is_symlink())
        self.assertEqual(nix_conf.read_text(), "keep-nix\n")

    def test_creator_uses_only_new_path(self):
        result = subprocess.run(["bash", str(ROOT / "script/create-user-toml.sh")],
                                env=dict(self.env, USER="synthetic"), input="\n" * 20,
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.new.is_file())
        self.assertFalse(self.old.exists())

    def test_creator_preserves_git_lookup_diagnostic_and_allows_manual_input(self):
        bin_dir = self.home / "bin"
        bin_dir.mkdir()
        git = bin_dir / "git"
        git.write_text('#!/bin/sh\nprintf "partial-value\\n"\nprintf "fatal: synthetic Git configuration parse error\\n" >&2\nexit 128\n')
        git.chmod(0o755)
        env = dict(self.env, USER="synthetic", PATH=str(bin_dir) + os.pathsep + self.env["PATH"])
        result = subprocess.run(["bash", str(ROOT / "script/create-user-toml.sh")],
                                env=env, input="\n" * 20, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("fatal: synthetic Git configuration parse error", result.stderr)
        self.assertIn("Git default lookup failed (exit 128)", result.stderr)
        self.assertNotIn("partial-value", self.new.read_text())

    def test_creator_refuses_legacy_before_prompting(self):
        self.seed(self.old)
        result = subprocess.run(["bash", str(ROOT / "script/create-user-toml.sh")],
                                env=self.env, input="", text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("migrate", result.stderr)
        self.assertFalse(self.new.exists())

    def test_active_consumers_have_new_path(self):
        for name in ("script/bootstrap.sh", ".mise/config.toml", "nix/helper/user-config.nix"):
            text = (ROOT / name).read_text()
            self.assertIn(".config/yororaji/dotfiles", text, name)
            self.assertNotIn(".config/nix", text, name)


unittest.main()
