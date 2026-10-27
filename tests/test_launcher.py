import socket
import subprocess
import tempfile
import unittest
from pathlib import Path

from meter_hub import launcher
from meter_hub.config import LaunchSpec

SPEC = LaunchSpec(["C:\\x\\python.exe", "-m", "m", "serve"], "C:\\x")


class FakePopen:
    """Popen 대신 인자를 기록한다. errors에 든 예외를 차례로 낸다."""

    def __init__(self, errors=()):
        self.calls, self.errors = [], list(errors)

    def __call__(self, args, **kw):
        self.calls.append((args, kw))
        if self.errors:
            raise self.errors.pop(0)
        return f"proc-{len(self.calls)}"


class PortFreeTest(unittest.TestCase):
    def test_port_free_true_for_unused_port(self):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        self.assertTrue(launcher.port_free(f"http://127.0.0.1:{port}/api"))

    def test_port_free_false_when_listening(self):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        s.listen()
        try:
            self.assertFalse(launcher.port_free(f"http://127.0.0.1:{s.getsockname()[1]}/api"))
        finally:
            s.close()


class SpawnTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.log = Path(self.tmp.name) / "launch" / "codex-20261027-120000.log"

    def tearDown(self):
        self.tmp.cleanup()

    def test_spawn_passes_flags_cwd_and_log(self):
        popen = FakePopen()
        self.assertEqual(launcher.spawn(SPEC, self.log, popen=popen), "proc-1")
        args, kw = popen.calls[0]
        self.assertEqual(args, SPEC.command)
        self.assertEqual(kw["cwd"], SPEC.cwd)
        self.assertIs(kw["stdin"], subprocess.DEVNULL)
        self.assertIs(kw["stderr"], subprocess.STDOUT)
        self.assertFalse(kw.get("shell", False))
        self.assertEqual(kw["creationflags"], launcher.FLAGS | launcher.BREAKAWAY)
        self.assertTrue(self.log.is_file())

    def test_spawn_retries_without_breakaway_when_refused(self):
        popen = FakePopen([PermissionError("거부")])
        self.assertEqual(launcher.spawn(SPEC, self.log, popen=popen), "proc-2")
        self.assertEqual(len(popen.calls), 2)
        self.assertEqual(popen.calls[1][1]["creationflags"] & launcher.BREAKAWAY, 0)
        self.assertEqual(popen.calls[1][1]["creationflags"], launcher.FLAGS)

    def test_spawn_retries_when_winerror_5(self):
        err = OSError("액세스 거부")
        err.winerror = 5
        popen = FakePopen([err])
        self.assertEqual(launcher.spawn(SPEC, self.log, popen=popen), "proc-2")

    def test_spawn_propagates_other_errors(self):
        popen = FakePopen([FileNotFoundError("없음")])
        with self.assertRaises(FileNotFoundError):
            launcher.spawn(SPEC, self.log, popen=popen)
        self.assertEqual(len(popen.calls), 1)


class LogFileTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_log_path_for_uses_local_time(self):
        import time
        now = time.mktime((2026, 10, 27, 13, 5, 9, 0, 0, -1))
        self.assertEqual(launcher.log_path_for(self.dir, "ghcp", now), self.dir / "ghcp-20261027-130509.log")

    def test_prune_logs_keeps_latest_five(self):
        for i in range(7):
            (self.dir / f"codex-20261027-12000{i}.log").write_text("x")
        (self.dir / "ghcp-20261027-120000.log").write_text("x")
        launcher.prune_logs(self.dir, "codex")
        left = sorted(p.name for p in self.dir.iterdir())
        self.assertEqual(left, [f"codex-20261027-12000{i}.log" for i in range(2, 7)] + ["ghcp-20261027-120000.log"])

    def test_prune_logs_without_dir(self):
        launcher.prune_logs(self.dir / "없음", "codex")


if __name__ == "__main__":
    unittest.main()
