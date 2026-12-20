"""Exercise the Schepfung compiler after rebuilding it with itself."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BUILD_SCRIPT = ROOT / "scripts" / "bootstrap.sh"


class BootstrapTests(unittest.TestCase):
    def run_checked(self, *args, input=None, timeout=30, env=None):
        result = subprocess.run(
            args, cwd=ROOT, input=input, capture_output=True, timeout=timeout, env=env, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        self.assertEqual(result.stderr, b"")
        return result.stdout

    def link(self, ir, executable):
        self.run_checked("clang", "-O0", "-Wno-override-module", ir, "-o", executable)

    def test_self_hosting_and_core_examples(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            self.run_checked(
                BUILD_SCRIPT, directory, timeout=90, env={**os.environ, "PYTHON": sys.executable},
            )
            compiler_two = directory / "schc"

            examples = (
                ("core0", b"", b"42\ntrue\n-2147483648\n"),
                ("core0_1", b"", b"42\n"),
                ("core0_2", b"", b"42\n"),
                ("core0_3", b"", b"55\n"),
                ("core0_4", b"", b"52\n"),
                ("core0_5", b"", b"42\n"),
                ("core0_6", bytes(range(256)), bytes(range(256))),
                ("core0_7", b"", b"7\n"),
                ("core0_8", b"", b"27 / 10 = 2, rest 7\n-2\n-7\n65\n"),
            )
            for example, data, expected in examples:
                with self.subTest(example=example):
                    example_ir = directory / "example.ll"
                    executable = directory / "example"
                    program = (ROOT / "examples" / f"{example}.sch").read_bytes()
                    example_ir.write_bytes(self.run_checked(compiler_two, input=program))
                    self.link(example_ir, executable)
                    self.assertEqual(self.run_checked(executable, input=data), expected)

            comparisons = b"""
                print(1 + 2 == 3);
                print(!(-2147483648 != -2147483648));
                print(2147483647 != -2147483648 && 0 == 0);
                print(2 == 3);
                print(3 != 3);
            """
            comparison_ir = directory / "comparisons.ll"
            comparison_ir.write_bytes(self.run_checked(compiler_two, input=comparisons))
            comparison_program = directory / "comparisons"
            self.link(comparison_ir, comparison_program)
            self.assertEqual(
                self.run_checked(comparison_program), b"true\ntrue\ntrue\nfalse\nfalse\n",
            )

            literals = rb"""
                let cells = buffer(6);
                cells[0] = b'X';
                cells[5] = b'Y';
                let end = copyBytes(cells, 1, b'A');
            """
            # The third argument must be a byte sequence, even for one byte.
            literal_error = subprocess.run(
                [compiler_two], input=literals, capture_output=True, timeout=30, check=False,
            )
            self.assertEqual(literal_error.returncode, 1)
            self.assertEqual(literal_error.stdout, b"")
            self.assertTrue(literal_error.stderr.endswith(b":6\n"), literal_error.stderr)

            literals = rb"""
                let cells = buffer(6);
                cells[0] = b'X';
                cells[5] = b'Y';
                print(copyBytes(cells, 1, b"A\xFF\0\n"));
                print(copyBytes(cells, 6, b""));
                let index: *Integer32 = 0;
                while index < 6 {
                    writeByte(cells[index]);
                    index = index + 1;
                }
                print(-2147483648 / -1);
                print(-2147483648 % -1);
                print(20 / 3 % 4);
                print(27 % -10);
            """
            literal_ir = directory / "literals.ll"
            literal_ir.write_bytes(self.run_checked(compiler_two, input=literals))
            literal_program = directory / "literals"
            self.link(literal_ir, literal_program)
            self.assertEqual(
                self.run_checked(literal_program),
                b"5\n6\nXA\xff\x00\nY-2147483648\n0\n2\n7\n",
            )

            for source in (
                b"print(1 / 0);",
                b"print(1 % 0);",
                b'let cells = buffer(2); copyBytes(cells, -1, b"A"); print(65);',
                b'let cells = buffer(2); copyBytes(cells, 1, b"AB"); print(65);',
                b'let cells = buffer(2); copyBytes(cells, 3, b""); print(65);',
            ):
                with self.subTest(runtime_failure=source):
                    failure_ir = directory / "failure.ll"
                    failure_ir.write_bytes(self.run_checked(compiler_two, input=source))
                    program = directory / "failure"
                    self.link(failure_ir, program)
                    result = subprocess.run(
                        [program], capture_output=True, timeout=30, check=False,
                    )
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, b"")

            for invalid, diagnostic in (
                (b"let number: Integer32 = ;", b":4\n"),
                (b"let number: Integer32 = true;", b":6\n"),
                (b"print(missing);", b":7\n"),
                (b"break;", b":8\n"),
                (b"print(true == false);", b":6\n"),
                (b"print(1 != true);", b":6\n"),
                (b"print(1 < 2 == 3);", b":6\n"),
                (b"print(true / 2);", b":6\n"),
                (b"print(2 % false);", b":6\n"),
                (b"print(b'');", b":3\n"),
                (b"print(b'AB');", b":3\n"),
                (rb"print(b'\xG0');", b":3\n"),
                (b'let bytes = b"unterminated;', b":3\n"),
                (b'let bytes = b"standalone";', b":6\n"),
                (b'let cells = buffer(2); copyBytes(cells, true, b"A");', b":6\n"),
            ):
                with self.subTest(invalid=invalid):
                    result = subprocess.run(
                        [compiler_two], input=invalid, capture_output=True, timeout=30, check=False,
                    )
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, b"")
                    self.assertTrue(result.stderr.endswith(diagnostic), result.stderr)
