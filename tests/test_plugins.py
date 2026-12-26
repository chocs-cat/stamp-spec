"""Run the validator on real systems, at the commits plugins.toml pins."""

import subprocess
import tomllib
import unittest
from pathlib import Path

import stamp_check

HERE = Path(__file__).parent
CACHE = HERE.parent / ".cache" / "plugins"


def git(directory, *args):
    subprocess.run(["git", "-C", str(directory), *args], check=True, capture_output=True, text=True)


def checkout(name, url, commit):
    """Fetch the pinned commit once, and return its directory."""
    directory = CACHE / f"{name}-{commit}"
    done = directory / ".git" / "stamp-check-done"
    if not done.exists():
        directory.mkdir(parents=True, exist_ok=True)
        git(directory, "init", "-q")
        git(directory, "fetch", "-q", "--depth", "1", url, commit)
        git(directory, "checkout", "-q", "--force", "FETCH_HEAD")
        done.touch()
    return directory


class Plugins(unittest.TestCase):
    def test_pinned_plugins_pass(self):
        pins = tomllib.loads((HERE / "plugins.toml").read_text(encoding="utf-8"))
        for name, pin in pins.items():
            with self.subTest(name):
                problems, migrations, stamps = stamp_check.check(checkout(name, pin["url"], pin["commit"]))
                self.assertEqual([str(p) for p in problems], [])
                self.assertEqual(migrations, 1)
                self.assertGreaterEqual(stamps, 1)


if __name__ == "__main__":
    unittest.main()
