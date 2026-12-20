"""Run Schepfung compiler regression tests through the command-line interface."""

import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TIMEOUT_SECONDS = 15


class CompilerTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)

    def source_file(self, source):
        path = self.directory / "test.sch"
        path.write_text(textwrap.dedent(source).lstrip(), encoding="utf-8")
        return path

    def run_command(self, *arguments):
        return subprocess.run(
            arguments, cwd=ROOT, capture_output=True, text=True,
            encoding="utf-8", timeout=TIMEOUT_SECONDS, check=False,
        )

    def compile(self, source_path):
        ir = self.directory / "test.ll"
        result = self.run_command(
            sys.executable, "-B", "-m", "compiler", str(source_path), "-o", str(ir)
        )
        return result, ir

    def assert_compilation_fails(self, source, diagnostic):
        source_path = self.source_file(source)
        result, ir = self.compile(source_path)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertIn(diagnostic, result.stderr)
        self.assertRegex(result.stderr, r"test\.sch:[0-9]+:[0-9]+:")
        self.assertFalse(ir.exists(), "the compiler wrote IR for rejected source")

    def assert_output(self, source_path, expected, optimization="-O0"):
        clang = shutil.which("clang")
        self.assertIsNotNone(clang, "Clang must be in PATH to run native tests")

        result, ir = self.compile(source_path)
        self.assertEqual(result.returncode, 0, result.stderr)
        executable = self.directory / "test_program"
        build = self.run_command(
            clang, optimization, "-Wno-override-module", str(ir), "-o", str(executable)
        )
        self.assertEqual(build.returncode, 0, build.stderr)
        run = self.run_command(str(executable))
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout, expected)
        self.assertEqual(run.stderr, "")

    def test_released_examples(self):
        examples = {
            "core0": "42\ntrue\n-2147483648\n",
            "core0_1": "42\n",
            "core0_2": "42\n",
            "core0_3": "55\n",
            "core0_4": "52\n",
            "core0_5": "42\n",
        }
        for name, expected in examples.items():
            with self.subTest(example=name):
                self.assert_output(ROOT / "examples" / f"{name}.sch", expected)

    def test_buffers_are_shared_through_calls_and_reset_at_each_declaration(self):
        source = self.source_file("""
            let fill = function(cells: Buffer, index: Integer32): Integer32 {
                return cells[index] = 42;
            };
            let forward = function(cells: Buffer): Integer32 {
                return fill(cells, 1);
            };
            let iteration: *Integer32 = 0;
            while iteration < 2 {
                let cells = buffer(2);
                print(cells[1]);
                print(forward(cells));
                print(cells[1]);
                iteration = iteration + 1;
            }
        """)
        self.assert_output(source, "0\n42\n42\n0\n42\n42\n", "-O2")

    def test_buffer_bounds_failure(self):
        for access in ("print(cells[-1]);", "cells[2] = 99;"):
            with self.subTest(access=access):
                source = self.source_file(
                    f"let cells = buffer(2); {access} let marker: Integer32 = 42; print(marker);"
                )
                result, ir = self.compile(source)
                self.assertEqual(result.returncode, 0, result.stderr)
                executable = self.directory / "test_program"
                build = self.run_command("clang", "-O2", "-Wno-override-module", str(ir), "-o", str(executable))
                self.assertEqual(build.returncode, 0, build.stderr)
                run = self.run_command(str(executable))
                self.assertEqual(run.returncode, 1, run.stderr)
                self.assertEqual(run.stdout, "")

    def test_buffer_type_and_allocation_errors(self):
        cases = (
            ("let cells = buffer(0);", "buffer capacity"),
            ("let cells = buffer(1048577);", "buffer capacity"),
            ("let cells = buffer(1 + 1);", "positive integer literal"),
            ("let cells = buffer(2); let alias = cells;", "buffers can only be indexed or borrowed"),
            ("let f = function(cells: Buffer): Buffer { return cells; };", "unsupported type"),
            ("let cells = buffer(2); print(cells[true]);", "expected Integer32"),
            ("let cells = buffer(2); cells[1] = true;", "expected Integer32"),
            ("let number: Integer32 = 5; print(number[0]);", "expected Buffer"),
            ("let f = function(cells: Buffer): Integer32 { return 0; }; f(42);", "expected Buffer"),
        )
        for source, diagnostic in cases:
            with self.subTest(source=source):
                self.assert_compilation_fails(source, diagnostic)

    def build_byte_program(self, source):
        result, ir = self.compile(source)
        self.assertEqual(result.returncode, 0, result.stderr)
        executable = self.directory / "byte_program"
        result = self.run_command("clang", "-O2", "-Wno-override-module", str(ir), "-o", str(executable))
        self.assertEqual(result.returncode, 0, result.stderr)
        return executable

    def test_byte_copy_preserves_all_values_and_stops_at_eof(self):
        program = self.build_byte_program(ROOT / "examples" / "core0_6.sch")
        for data in (b"", bytes(range(256))):
            with self.subTest(size=len(data)):
                result = subprocess.run([program], input=data, capture_output=True, timeout=TIMEOUT_SECONDS)
                self.assertEqual(result.returncode, 0)
                self.assertEqual(result.stdout, data)
                self.assertEqual(result.stderr, b"")

    def test_closed_input_is_a_failure_and_uses_standard_error(self):
        program = self.build_byte_program(ROOT / "examples" / "core0_6.sch")
        result = self.run_command("/bin/sh", "-c", 'exec "$1" 0<&-', "sh", str(program))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "!\n")

    def test_closed_output_reports_write_failure(self):
        program = self.build_byte_program(self.source_file("""
            if writeByte(65) < 0 {
                writeErrorByte(33);
                fail();
            }
        """))
        result = self.run_command("/bin/sh", "-c", 'exec "$1" 1>&-', "sh", str(program))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "!")

    def test_byte_output_orders_print_and_rejects_invalid_values(self):
        program = self.build_byte_program(self.source_file("""
            let number: Integer32 = 42;
            print(number);
            print(writeByte(-1));
            print(writeErrorByte(256));
            writeByte(65);
            writeErrorByte(33);
            writeByte(10);
        """))
        result = self.run_command(str(program))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "42\n-2\n-2\nA\n")
        self.assertEqual(result.stderr, "!")

    def test_byte_io_and_fail_validate_calls(self):
        cases = (
            ("readByte(1);", "expected 0 arguments, got 1"),
            ("writeByte();", "expected 1 arguments, got 0"),
            ("writeErrorByte(true);", "expected Integer32"),
            ("fail(1);", "expected 0 arguments, got 1"),
            ("let status = fail();", "fail can only be used as a statement"),
            ("fail(); writeByte(65);", "unreachable statement"),
        )
        for source, diagnostic in cases:
            with self.subTest(source=source):
                self.assert_compilation_fails(source, diagnostic)

    def test_short_circuit_skips_observable_calls(self):
        source = self.source_file("""
            let announce = function(): Boolean {
                let marker: Integer32 = 99;
                print(marker);
                return true;
            };
            print(false && announce());
            print(true || announce());
            print(true && announce());
        """)
        for optimization in ("-O0", "-O2"):
            with self.subTest(optimization=optimization):
                self.assert_output(source, "false\ntrue\n99\ntrue\n", optimization)

    def test_branch_returns_and_signed_comparison(self):
        source = self.source_file("""
            let max = function(a: Integer32, b: Integer32): Integer32 {
                if a > b {
                    return a;
                } else {
                    return b;
                }
            };

            print(max(-21, -42));
            print(max(-42, -21));
        """)
        self.assert_output(source, "-21\n-21\n")

    def test_loop_updates_storage_and_reinitializes_local_bindings(self):
        source = self.source_file("""
            let number: *Integer32 = 0;
            let snapshot = number;
            while number < 3 {
                let local: *Integer32 = 10;
                print(local = local + number);
                number = number + 1;
            }
            print(number);
            print(snapshot);
        """)
        for optimization in ("-O0", "-O2"):
            with self.subTest(optimization=optimization):
                self.assert_output(source, "10\n11\n12\n3\n0\n", optimization)

    def test_integer_wrap_and_signed_minimum(self):
        source = self.source_file("""
            let top: Integer32 = 2147483647;
            let minimum = top + 1;
            print(minimum);
            print(minimum - 1);
            print(top * 2);
            print(minimum < 0);
        """)
        self.assert_output(source, "-2147483648\n2147483647\n-2\ntrue\n", "-O2")

    def test_break_and_continue_target_the_innermost_loop(self):
        source = self.source_file("""
            let outer: *Integer32 = 0;
            let total: *Integer32 = 0;
            while outer < 3 {
                outer = outer + 1;
                let inner: *Integer32 = 0;
                while inner < 4 {
                    inner = inner + 1;
                    if inner < 2 { continue; }
                    if inner > 2 { break; }
                    total = total + outer * 10 + inner;
                }
                print(outer);
            }
            print(total);
        """)
        for optimization in ("-O0", "-O2"):
            with self.subTest(optimization=optimization):
                self.assert_output(source, "1\n2\n3\n66\n", optimization)

    def test_break_makes_loop_exit_reachable(self):
        source = self.source_file("""
            let answer = function(): Integer32 {
                while true { break; }
                return 42;
            };
            print(answer());
        """)
        self.assert_output(source, "42\n")

    def test_compiler_rejects_missing_return_after_break(self):
        self.assert_compilation_fails("""
            let bad = function(): Integer32 {
                while true { break; }
            };
        """, "must return Integer32")

    def test_inner_break_does_not_exit_an_infinite_outer_loop(self):
        self.assert_compilation_fails("""
            while true {
                while true { break; }
            }
            print(true);
        """, "unreachable statement")

    def test_compiler_rejects_loop_control_outside_loops(self):
        for keyword in ("break", "continue"):
            for source in (
                f"{keyword};",
                f"while false {{}} {keyword};",
                f"let bad = function(): Integer32 {{ if true {{ {keyword}; }} return 0; }};",
            ):
                with self.subTest(source=source):
                    self.assert_compilation_fails(source, f"{keyword} is only allowed inside a loop")

    def test_compiler_rejects_non_boolean_conditions(self):
        for keyword in ("if", "while"):
            with self.subTest(keyword=keyword):
                self.assert_compilation_fails(
                    f"let n: Integer32 = 1; {keyword} n {{}}",
                    "expected Boolean, got Integer32",
                )

    def test_compiler_rejects_mismatched_arguments_and_returns(self):
        self.assert_compilation_fails("""
            let f = function(flag: Boolean): Boolean { return flag; };
            print(f());
        """, "expected 1 arguments, got 0")
        self.assert_compilation_fails("""
            let f = function(flag: Boolean): Boolean { return flag; };
            print(f(1));
        """, "expected Boolean")
        self.assert_compilation_fails("""
            let f = function(flag: Boolean): Integer32 { return flag; };
        """, "expected Integer32, got Boolean")

    def test_compiler_rejects_missing_return(self):
        self.assert_compilation_fails("""
            let f = function(flag: Boolean): Integer32 {
                if flag { return 1; }
            };
        """, "must return Integer32")

    def test_compiler_rejects_invalid_assignments(self):
        self.assert_compilation_fails("let n: Integer32 = 1; n = 2;", "not a mutable binding")
        self.assert_compilation_fails("let n: *Integer32 = 1; n = true;", "expected Integer32")
        self.assert_compilation_fails("""
            let n: *Integer32 = 1;
            (n + 1) = 2;
        """, "assignment requires a mutable binding")

    def test_compiler_rejects_out_of_scope_names(self):
        self.assert_compilation_fails("""
            if true { let local: Integer32 = 0; }
            print(local);
        """, "undefined name 'local'")


if __name__ == "__main__":
    unittest.main()
