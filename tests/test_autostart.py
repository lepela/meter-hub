import unittest
from pathlib import Path
from unittest import mock

from meter_hub import autostart
from meter_hub.autostart import run_value


class AutostartTest(unittest.TestCase):
    def test_run_value_quotes_both_paths(self):
        self.assertEqual(run_value(Path("C:/Py/pythonw.exe"), Path("C:/hub/run.pyw")),
                         '"C:\\Py\\pythonw.exe" "C:\\hub\\run.pyw"')

    def test_enable_writes_run_key(self):
        with mock.patch.object(autostart, "winreg") as w:
            autostart.enable(Path("C:/Py/pythonw.exe"), Path("C:/hub/run.pyw"))
        args = w.SetValueEx.call_args.args
        self.assertEqual((args[1], args[4]), ("meter-hub", '"C:\\Py\\pythonw.exe" "C:\\hub\\run.pyw"'))

    def test_disable_deletes_run_value(self):
        with mock.patch.object(autostart, "winreg") as w:
            autostart.disable()
        self.assertEqual(w.DeleteValue.call_args.args[1], "meter-hub")

    def test_is_enabled_false_when_value_missing(self):
        with mock.patch.object(autostart, "winreg") as w:
            w.QueryValueEx.side_effect = FileNotFoundError
            self.assertFalse(autostart.is_enabled())


if __name__ == "__main__":
    unittest.main()
