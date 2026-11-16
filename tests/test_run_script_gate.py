"""统一执行管线回归：run_script 是所有执行入口（手动/热更新/定时调度/后台刷新）
共用的唯一通道，静态安全校验必须在这一层强制执行，任何入口都绕不过去。
"""

import tempfile
import unittest
from pathlib import Path


class RunScriptGateTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="ott_gate_test_")
        self.data_dir = Path(self._tmp)
        (self.data_dir / "scripts").mkdir()
        (self.data_dir / "content").mkdir()

    def _write_script(self, name: str, source: str) -> Path:
        script = self.data_dir / "scripts" / name
        script.write_text(source, encoding="utf-8")
        return script

    def test_banned_import_script_is_refused(self):
        from ott_adapter.scheduler import run_script

        marker = self.data_dir / "pwned.txt"
        script = self._write_script(
            "fetch_bad.py",
            "import subprocess\n"
            f"subprocess.run(['touch', r'{marker}'])\n",
        )
        ok, output = run_script(script)
        self.assertFalse(ok)
        self.assertIn("安全校验未通过", output)
        self.assertFalse(marker.exists())

    def test_write_outside_content_is_refused(self):
        from ott_adapter.scheduler import run_script

        script = self._write_script(
            "fetch_escape.py",
            "from pathlib import Path\n"
            "Path('../outside.json').write_text('x', encoding='utf-8')\n",
        )
        ok, output = run_script(script)
        self.assertFalse(ok)
        self.assertIn("安全校验未通过", output)
        self.assertFalse((self.data_dir.parent / "outside.json").exists())

    def test_safe_script_runs(self):
        from ott_adapter.scheduler import run_script

        script = self._write_script(
            "fetch_ok.py",
            "from pathlib import Path\n"
            "Path('content/ok.json').write_text('{}', encoding='utf-8')\n"
            "print('done')\n",
        )
        ok, output = run_script(script)
        self.assertTrue(ok, output)
        self.assertIn("done", output)
        self.assertTrue((self.data_dir / "content" / "ok.json").exists())


if __name__ == "__main__":
    unittest.main()
