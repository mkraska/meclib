"""The STACK API follows the STACK version of the workbench header: several versions can be built
(settings-<version>.json); up(version=...) switches the compose file to the images of that
version without building, and refuses a version that was not built. Docker is replaced by stubs."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import stackapi  # noqa: E402


def entry(version, release):
    return {"stack": version, "release": release, "maxima": "5.45.1",
            "stack_image": "meclib-stackapi:%s" % version, "maxima_image": "meclib-goemaxima:%s-5.45.1" % version}


class Versions(unittest.TestCase):

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.calls = []
        self.running = [False]
        p = [mock.patch.object(stackapi, "CACHE", self.dir),
             mock.patch.object(stackapi, "COMPOSE", self.dir / "docker-compose.yml"),
             mock.patch.object(stackapi, "SETTINGS", self.dir / "settings.json"),
             mock.patch.object(stackapi, "docker_ok", lambda: True),
             mock.patch.object(stackapi, "alive", lambda timeout=3: self.running[0]),
             mock.patch.object(stackapi.subprocess, "run", self.fake_run),
             mock.patch.object(stackapi.time, "sleep", lambda s: None)]
        for x in p:
            x.start()
            self.addCleanup(x.stop)

    def fake_run(self, cmd, **kw):
        self.calls.append(cmd)
        self.running[0] = True
        return mock.Mock(returncode=0, stdout="", stderr="")

    def old_build(self, s):
        """the state a build before this change left: only settings.json + compose file"""
        stackapi.write_active(s)

    def test_old_settings_count_as_built(self):
        self.old_build(entry("2026080600", "4.13.1"))
        self.assertEqual(sorted(stackapi.versions()), ["2026080600"])
        self.assertTrue((self.dir / "settings-2026080600.json").exists())

    def test_switch_without_build(self):
        (self.dir / "settings-2026111800.json").write_text(json.dumps(entry("2026111800", "4.15.0")))
        self.old_build(entry("2026080600", "4.13.1"))
        self.running[0] = True                       # containers of 4.13.1 are running
        st = stackapi.up(version="2026111800")
        self.assertEqual(st["active"], "2026111800")
        self.assertEqual(st["settings"]["release"], "4.15.0")
        self.assertIn("meclib-stackapi:2026111800", (self.dir / "docker-compose.yml").read_text())
        self.assertEqual([c[:2] + c[-2:] for c in self.calls], [["docker", "compose", "up", "-d"]])
        self.calls.clear()
        stackapi.up(version="2026111800")            # already active: nothing to do
        self.assertEqual(self.calls, [])

    def test_not_built(self):
        self.old_build(entry("2026080600", "4.13.1"))
        with self.assertRaises(RuntimeError) as cm:
            stackapi.up(version="2026111800")
        self.assertIn("build --stack 2026111800", str(cm.exception))
        self.assertIn("meclib-stackapi:2026080600", (self.dir / "docker-compose.yml").read_text())

    def test_status_of_chosen_version(self):
        self.old_build(entry("2026080600", "4.13.1"))
        st = stackapi.status("2026111800")
        self.assertFalse(st["built"])
        self.assertEqual((st["active"], st["versions"]), ("2026080600", ["2026080600"]))
        self.assertTrue(stackapi.status("2026080600")["built"])


if __name__ == "__main__":
    unittest.main()
