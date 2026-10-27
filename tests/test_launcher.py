import socket
import subprocess
import tempfile
import threading
import unittest
from dataclasses import replace
from pathlib import Path

from meter_hub import launcher
from meter_hub.config import LaunchSettings, LaunchSpec, load_config
from meter_hub.runner import SourceStatus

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

    def test_port_free_false_when_wildcard_listening(self):
        """다른 프로그램이 0.0.0.0에서 들으면 127.0.0.1 bind는 성공한다(2026-10-27 실측). 그것도 점유로 본다."""
        s = socket.socket()
        s.bind(("0.0.0.0", 0))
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


class FakeClock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


class FakeRunner:
    def __init__(self, state="down"):
        self.state = state

    def status(self):
        if isinstance(self.state, Exception):
            raise self.state
        return SourceStatus(self.state, 3 if self.state == "down" else 0, None, None)


class FakeProc:
    def __init__(self, pid):
        self.pid, self.returncode = pid, None

    def poll(self):
        return self.returncode


T0 = 1_792_742_400.0


class SupervisorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.clock = FakeClock(T0)
        self.runners = {"codex": FakeRunner(), "claude": FakeRunner()}
        self.spawned, self.port_ok, self.spawn_error, self.logs = [], True, None, []

    def tearDown(self):
        self.tmp.cleanup()

    def config(self, codex_launch=SPEC, **settings):
        cfg = load_config(None)
        cfg.launch = LaunchSettings(log_dir=Path(self.tmp.name), **settings)
        cfg.sources = [replace(s, launch=codex_launch) if s.name == "codex" else s for s in cfg.sources]
        return cfg

    def fake_spawn(self, spec, log_path):
        if self.spawn_error is not None:
            raise self.spawn_error
        proc = FakeProc(1000 + len(self.spawned))
        self.spawned.append((spec, log_path, proc))
        return proc

    def supervisor(self, codex_launch=SPEC, log=None, **settings):
        return launcher.Supervisor(self.config(codex_launch, **settings), self.runners, clock=self.clock,
                                   spawn=self.fake_spawn, port_free=lambda url: self.port_ok,
                                   log=log or self.logs.append)

    def run_until(self, sup, t, step=5):
        while self.clock.t < t:
            self.clock.t = min(self.clock.t + step, t)
            sup.tick()

    def launch_now(self, sup):
        """시작 유예와 끊김 지속을 채워 한 번 띄운다."""
        sup.tick()
        self.run_until(sup, self.clock.t + 120)
        self.assertEqual(len(self.spawned), 1)

    def test_no_launch_within_startup_grace(self):
        sup = self.supervisor()
        sup.tick()
        self.run_until(sup, T0 + 119)
        self.assertEqual(self.spawned, [])
        self.run_until(sup, T0 + 120)
        self.assertEqual(len(self.spawned), 1)
        spec, log_path, _ = self.spawned[0]
        self.assertEqual(spec, SPEC)
        self.assertEqual(log_path.parent, Path(self.tmp.name))
        self.assertTrue(log_path.name.startswith("codex-"))

    def test_no_launch_until_down_for_elapsed(self):
        self.runners["codex"].state = "ok"
        sup = self.supervisor()
        self.run_until(sup, T0 + 200)
        self.runners["codex"].state = "down"
        sup.tick()
        self.run_until(sup, T0 + 259)
        self.assertEqual(self.spawned, [])
        self.run_until(sup, T0 + 260)
        self.assertEqual(len(self.spawned), 1)

    def test_idle_is_not_launched(self):
        self.runners["codex"].state = "idle"
        sup = self.supervisor()
        self.run_until(sup, T0 + 3600)
        self.assertEqual(self.spawned, [])
        self.assertEqual(sup.status("codex")["state"], "waiting")

    def test_source_without_launch_is_off(self):
        sup = self.supervisor()
        self.run_until(sup, T0 + 600)
        self.assertEqual(len(self.spawned), 1)              # codex만 띄운다
        self.assertEqual(sup.status("claude"),
                         {"state": "off", "attempts": 0, "last_launch_at": None, "last_error": None})
        self.assertEqual(sup.status("없는출처")["state"], "off")

    def test_global_disabled_launches_nothing(self):
        sup = self.supervisor(enabled=False)
        self.run_until(sup, T0 + 600)
        self.assertEqual(self.spawned, [])
        self.assertEqual(sup.status("codex")["state"], "off")

    def test_disabled_source_launch_is_off(self):
        sup = self.supervisor(codex_launch=replace(SPEC, enabled=False))
        self.run_until(sup, T0 + 600)
        self.assertEqual(self.spawned, [])
        self.assertEqual(sup.status("codex")["state"], "off")

    def test_port_busy_does_not_launch(self):
        self.port_ok = False
        sup = self.supervisor()
        self.run_until(sup, T0 + 600)
        self.assertEqual(self.spawned, [])
        self.assertEqual(sup.status("codex")["state"], "port_busy")

    def test_starting_then_recovery_resets(self):
        sup = self.supervisor()
        self.launch_now(sup)
        st = sup.status("codex")
        self.assertEqual((st["state"], st["attempts"], st["last_launch_at"]), ("starting", 0, T0 + 120))
        self.runners["codex"].state = "ok"
        sup.tick()
        self.assertEqual((sup.status("codex")["state"], sup.status("codex")["attempts"]), ("waiting", 0))
        self.assertTrue(any("pid=1000" in m for m in self.logs))

    def test_quick_exit_counts_failure_and_backs_off(self):
        sup = self.supervisor()
        self.launch_now(sup)
        self.spawned[0][2].returncode = 1
        sup.tick()
        failed_at = self.clock.t
        st = sup.status("codex")
        self.assertEqual((st["state"], st["attempts"]), ("waiting", 1))
        self.assertIn("1", st["last_error"])
        self.run_until(sup, failed_at + 299)
        self.assertEqual(len(self.spawned), 1)
        self.run_until(sup, failed_at + 300)
        self.assertEqual(len(self.spawned), 2)

    def test_timeout_counts_failure_and_live_process_blocks_relaunch(self):
        sup = self.supervisor()
        self.launch_now(sup)
        launched = self.clock.t
        self.run_until(sup, launched + 89)
        self.assertEqual(sup.status("codex")["state"], "starting")
        self.run_until(sup, launched + 90)
        self.assertEqual(sup.status("codex")["attempts"], 1)
        self.run_until(sup, launched + 3600)
        self.assertEqual(len(self.spawned), 1)              # 앞서 띄운 프로세스가 아직 살아 있다
        self.spawned[0][2].returncode = 0
        self.run_until(sup, launched + 3605)
        self.assertEqual(len(self.spawned), 2)

    def test_stops_after_max_attempts(self):
        sup = self.supervisor()
        sup.tick()
        for _ in range(10 * 3600 // 5):
            self.clock.t += 5
            sup.tick()
            for _, _, proc in self.spawned:
                proc.returncode = 1
        self.assertEqual(len(self.spawned), 3)
        st = sup.status("codex")
        self.assertEqual((st["state"], st["attempts"]), ("stopped", 3))

    def test_recovery_resets_attempts(self):
        sup = self.supervisor(max_attempts=1)
        self.launch_now(sup)
        self.spawned[0][2].returncode = 1
        sup.tick()
        self.assertEqual(sup.status("codex")["state"], "stopped")
        self.runners["codex"].state = "ok"
        sup.tick()
        self.assertEqual(sup.status("codex")["attempts"], 0)
        self.runners["codex"].state = "down"
        start = self.clock.t
        self.run_until(sup, start + 59)
        self.assertEqual(len(self.spawned), 1)
        self.run_until(sup, start + 65)
        self.assertEqual(len(self.spawned), 2)

    def test_spawn_error_counts_failure(self):
        self.spawn_error = FileNotFoundError("실행 파일이 없다")
        sup = self.supervisor()
        sup.tick()
        self.run_until(sup, T0 + 120)
        st = sup.status("codex")
        self.assertEqual((st["state"], st["attempts"]), ("waiting", 1))
        self.assertIn("실행 파일이 없다", st["last_error"])

    def test_tick_error_does_not_kill_loop(self):
        self.runners["codex"].state = RuntimeError("상태 오류")
        old = launcher.TICK_SECONDS
        launcher.TICK_SECONDS = 0.01
        logged = threading.Event()
        sup = self.supervisor(log=lambda m: logged.set())
        try:
            sup.start()
            self.assertTrue(logged.wait(2))
            self.assertTrue(sup._thread.is_alive())
        finally:
            sup.stop()
            launcher.TICK_SECONDS = old


if __name__ == "__main__":
    unittest.main()
