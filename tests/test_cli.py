# tests/test_cli.py —— 回归测试：把 main.py 当成黑盒，从命令行跑，检查输出和退出码
# 运行：python -m unittest discover -s tests -t .
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

HEADER_OK = "n = int(input())\na = list(map(int, input().split()))\nprint(sum(a))\n"
# 典型的差一错误：切片应为 t[1:1+n]，少取了最后一个数
HEADER_OFF_BY_ONE = "import sys\nt = list(map(int, sys.stdin.read().split()))\nn = t[0]\nprint(sum(t[1:n]))\n"


class CliTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = self._tmp.name

    def write(self, name, text):
        path = os.path.join(self.dir, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def run_main(self, *args, cwd=ROOT, env=None):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "main.py"), *args],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           encoding="utf-8", cwd=cwd, env=env)
        return r.returncode, r.stdout + r.stderr

    def demo(self, name):
        return os.path.join("examples", name)

    # ---- 原有行为 ----
    def test_default_cases(self):
        code, out = self.run_main("--no-analyze", "--seed", "42")
        self.assertEqual(code, 0)
        self.assertEqual(out.count("[正常结束]"), 10)

    def test_check_pass(self):
        code, out = self.run_main("--check", "--seed", "1")
        self.assertEqual(code, 0)
        self.assertIn("[通过] 20 组", out)

    def test_check_wa_pe_exit_code(self):
        code, out = self.run_main("--check", "--code", self.demo("demo_wa.py"), "--seed", "1")
        self.assertIn("[WA]", out)
        self.assertEqual(code, 1)
        code, out = self.run_main("--check", "--code", self.demo("demo_pe.py"),
                                  "--brute", self.demo("demo_pe_judge.py"), "--seed", "1")
        self.assertIn("[PE 格式错误]", out)
        self.assertEqual(code, 1)

    # ---- 解释器 ----
    def test_works_without_python_on_path(self):
        env = dict(os.environ, PATH=self.dir)   # PATH 里没有 python 命令（macOS / Ubuntu 常见）
        code, out = self.run_main("--no-analyze", env=env)
        self.assertEqual(code, 0, out)
        self.assertEqual(out.count("[正常结束]"), 10)

    # ---- 首行参数 ----
    def test_header_check_sends_n(self):
        ok = self.write("ok.py", HEADER_OK)
        code, out = self.run_main("--check", "--header", "--code", ok, "--brute", ok, "--seed", "1")
        self.assertEqual(code, 0, out)
        self.assertIn("[通过] 20 组", out)

    def test_header_check_catches_off_by_one(self):
        bad = self.write("bad.py", HEADER_OFF_BY_ONE)
        code, out = self.run_main("--check", "--header", "--code", bad,
                                  "--brute", self.demo("demo_header.py"), "--min", "5", "--seed", "1")
        self.assertIn("[WA]", out)
        self.assertEqual(code, 1)

    def test_header_analyze_sends_n(self):
        ok = self.write("ok.py", "n = int(input())\na = input().split() if n else []\nassert len(a) == n\n")
        code, out = self.run_main("--header", "--code", ok)
        self.assertIn("复杂度分析", out)
        self.assertNotIn("分析中止", out)

    # ---- 参数 ----
    def test_pid_keeps_leading_zero(self):
        self.write("03726.py", "print(1)\n")
        self.write(os.path.join("solutions", "03726.py"), "print(1)\n")
        code, out = self.run_main("--check", "--pid", "03726", cwd=self.dir)
        self.assertEqual(code, 0, out)

    def test_bad_arguments_are_reported(self):
        for args in (["--min", "10", "--max", "5"], ["--timeout", "0"], ["--timeout", "-1"]):
            with self.subTest(args=args):
                code, out = self.run_main(*args, "--no-analyze")
                self.assertEqual(code, 2)
                self.assertNotIn("Traceback", out)


if __name__ == "__main__":
    unittest.main()
