"""Exercise the Schepfung compiler after rebuilding it with itself."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "bootstrap" / "schc.sch"


class BootstrapTests(unittest.TestCase):
    def run_checked(self, *args, input=None):
        result = subprocess.run(
            args, cwd=ROOT, input=input, capture_output=True, timeout=30, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        self.assertEqual(result.stderr, b"")
        return result.stdout

    def link(self, ir, executable):
        self.run_checked("clang", "-O0", "-Wno-override-module", ir, "-o", executable)

    def test_self_hosting_and_core_examples(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            seed_ir = directory / "seed.ll"
            compiler_one = directory / "schc1"
            compiler_two_ir = directory / "schc2.ll"
            compiler_two = directory / "schc2"
            self.run_checked(sys.executable, "-B", "-m", "compiler", SOURCE, "-o", seed_ir)
            self.link(seed_ir, compiler_one)
            source = SOURCE.read_bytes()
            second_generation = self.run_checked(compiler_one, input=source)
            compiler_two_ir.write_bytes(second_generation)
            self.link(compiler_two_ir, compiler_two)
            self.assertEqual(self.run_checked(compiler_two, input=source), second_generation)

            examples = (
                ("core0", b"", b"42\ntrue\n-2147483648\n"),
                ("core0_1", b"", b"42\n"),
                ("core0_2", b"", b"42\n"),
                ("core0_3", b"", b"55\n"),
                ("core0_4", b"", b"52\n"),
                ("core0_5", b"", b"42\n"),
                ("core0_6", bytes(range(256)), bytes(range(256))),
            )
            for example, data, expected in examples:
                with self.subTest(example=example):
                    example_ir = directory / "example.ll"
                    executable = directory / "example"
                    program = (ROOT / "examples" / f"{example}.sch").read_bytes()
                    example_ir.write_bytes(self.run_checked(compiler_two, input=program))
                    self.link(example_ir, executable)
                    self.assertEqual(self.run_checked(executable, input=data), expected)

            for invalid, diagnostic in (
                (b"let number: Integer32 = ;", b":4\n"),
                (b"let number: Integer32 = true;", b":6\n"),
                (b"print(missing);", b":7\n"),
                (b"break;", b":8\n"),
            ):
                with self.subTest(invalid=invalid):
                    result = subprocess.run(
                        [compiler_two], input=invalid, capture_output=True, timeout=30, check=False,
                    )
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, b"")
                    self.assertTrue(result.stderr.endswith(diagnostic), result.stderr)
