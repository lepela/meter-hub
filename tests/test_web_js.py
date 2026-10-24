"""화면 JS 시험(tests/js/*.test.js)을 Node 내장 시험 실행기로 돌린다. Node가 없으면 건너뛴다.

Node 24의 --test는 폴더 인자를 받지 않는다. 파일을 하나씩 넘긴다.
"""
import shutil
import subprocess
import unittest
from pathlib import Path

JS_DIR = Path(__file__).parent / "js"


@unittest.skipUnless(shutil.which("node"), "node 없음")
class WebJsTest(unittest.TestCase):
    def test_node_suite_passes(self):
        files = sorted(str(p) for p in JS_DIR.glob("*.test.js"))
        result = subprocess.run(["node", "--test", *files], capture_output=True, text=True, encoding="utf-8",
                                timeout=120)
        self.assertEqual(result.returncode, 0, result.stdout[-4000:] + result.stderr[-2000:])


if __name__ == "__main__":
    unittest.main()
