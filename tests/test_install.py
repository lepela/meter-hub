import tempfile
import unittest
from pathlib import Path

from meter_hub.install import install_wallpaper

SHELL_DIR = Path(__file__).resolve().parents[1] / "wallpaper" / "meter-hub"


class InstallTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_install_copies_shell_files(self):
        we = self.tmp / "we"
        we.mkdir()
        dest = install_wallpaper(SHELL_DIR, we)
        self.assertEqual(dest, we / "projects" / "myprojects" / "meter-hub")
        self.assertEqual(sorted(p.name for p in dest.iterdir()), ["index.html", "project.json", "shell.js"])

    def test_install_overwrites_previous_copy(self):
        we = self.tmp / "we"
        (we / "projects" / "myprojects" / "meter-hub").mkdir(parents=True)
        (we / "projects" / "myprojects" / "meter-hub" / "shell.js").write_text("old", encoding="utf-8")
        dest = install_wallpaper(SHELL_DIR, we)
        self.assertNotEqual((dest / "shell.js").read_text(encoding="utf-8"), "old")

    def test_install_without_we_dir_raises(self):
        self.assertRaises(FileNotFoundError, install_wallpaper, SHELL_DIR, self.tmp / "nope")


if __name__ == "__main__":
    unittest.main()
