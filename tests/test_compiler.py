"""Run Schepfung compiler regression tests through the command-line interface."""

import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / "core0"
TIMEOUT_SECONDS = 15


class CompilerTests(unittest.TestCase):
    def fixture(self, filename):
        case = self._testMethodName.removeprefix("test_")
        return FIXTURES / case / filename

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
        for index, (name, expected) in enumerate(examples.items(), 1):
            with self.subTest(example=name):
                self.assert_output(self.fixture(f"{index:02}-{name}.sch"), expected)

    def test_buffers_are_shared_through_calls_and_reset_at_each_declaration(self):
        source = self.source_file(self.fixture("01-test.sch").read_text(encoding="utf-8"))
        self.assert_output(source, "0\n42\n42\n0\n42\n42\n", "-O2")

    def test_buffer_bounds_failure(self):
        for filename in ("01-test.sch", "02-test.sch"):
            with self.subTest(filename=filename):
                source = self.fixture(filename)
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
            (self.fixture("01-test.sch").read_text(encoding="utf-8"), "buffer capacity"),
            (self.fixture("02-test.sch").read_text(encoding="utf-8"), "buffer capacity"),
            (self.fixture("03-test.sch").read_text(encoding="utf-8"), "positive integer literal"),
            (self.fixture("04-test.sch").read_text(encoding="utf-8"), "buffers can only be indexed or borrowed"),
            (self.fixture("05-test.sch").read_text(encoding="utf-8"), "unsupported type"),
            (self.fixture("06-test.sch").read_text(encoding="utf-8"), "expected Integer32"),
            (self.fixture("07-test.sch").read_text(encoding="utf-8"), "expected Integer32"),
            (self.fixture("08-test.sch").read_text(encoding="utf-8"), "expected Buffer"),
            (self.fixture("09-test.sch").read_text(encoding="utf-8"), "expected Buffer"),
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
        program = self.build_byte_program(self.fixture("01-core0_6.sch"))
        for data in (b"", bytes(range(256))):
            with self.subTest(size=len(data)):
                result = subprocess.run([program], input=data, capture_output=True, timeout=TIMEOUT_SECONDS)
                self.assertEqual(result.returncode, 0)
                self.assertEqual(result.stdout, data)
                self.assertEqual(result.stderr, b"")

    def test_closed_input_is_a_failure_and_uses_standard_error(self):
        program = self.build_byte_program(self.fixture("01-core0_6.sch"))
        result = self.run_command("/bin/sh", "-c", 'exec "$1" 0<&-', "sh", str(program))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "!\n")

    def test_closed_output_reports_write_failure(self):
        program = self.build_byte_program(self.source_file(self.fixture("01-test.sch").read_text(encoding="utf-8")))
        result = self.run_command("/bin/sh", "-c", 'exec "$1" 1>&-', "sh", str(program))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "!")

    def test_byte_output_orders_print_and_rejects_invalid_values(self):
        program = self.build_byte_program(self.source_file(self.fixture("01-test.sch").read_text(encoding="utf-8")))
        result = self.run_command(str(program))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "42\n-2\n-2\nA\n")
        self.assertEqual(result.stderr, "!")

    def test_byte_io_and_fail_validate_calls(self):
        cases = (
            (self.fixture("01-test.sch").read_text(encoding="utf-8"), "expected 0 arguments, got 1"),
            (self.fixture("02-test.sch").read_text(encoding="utf-8"), "expected 1 arguments, got 0"),
            (self.fixture("03-test.sch").read_text(encoding="utf-8"), "expected Integer32"),
            (self.fixture("04-test.sch").read_text(encoding="utf-8"), "expected 0 arguments, got 1"),
            (self.fixture("05-test.sch").read_text(encoding="utf-8"), "fail can only be used as a statement"),
            (self.fixture("06-test.sch").read_text(encoding="utf-8"), "unreachable statement"),
        )
        for source, diagnostic in cases:
            with self.subTest(source=source):
                self.assert_compilation_fails(source, diagnostic)

    def test_short_circuit_skips_observable_calls(self):
        source = self.source_file(self.fixture("01-test.sch").read_text(encoding="utf-8"))
        for optimization in ("-O0", "-O2"):
            with self.subTest(optimization=optimization):
                self.assert_output(source, "false\ntrue\n99\ntrue\n", optimization)

    def test_branch_returns_and_signed_comparison(self):
        source = self.source_file(self.fixture("01-test.sch").read_text(encoding="utf-8"))
        self.assert_output(source, "-21\n-21\n")

    def test_loop_updates_storage_and_reinitializes_local_bindings(self):
        source = self.source_file(self.fixture("01-test.sch").read_text(encoding="utf-8"))
        for optimization in ("-O0", "-O2"):
            with self.subTest(optimization=optimization):
                self.assert_output(source, "10\n11\n12\n3\n0\n", optimization)

    def test_integer_wrap_and_signed_minimum(self):
        source = self.source_file(self.fixture("01-test.sch").read_text(encoding="utf-8"))
        self.assert_output(source, "-2147483648\n2147483647\n-2\ntrue\n", "-O2")

    def test_break_and_continue_target_the_innermost_loop(self):
        source = self.source_file(self.fixture("01-test.sch").read_text(encoding="utf-8"))
        for optimization in ("-O0", "-O2"):
            with self.subTest(optimization=optimization):
                self.assert_output(source, "1\n2\n3\n66\n", optimization)

    def test_break_makes_loop_exit_reachable(self):
        source = self.source_file(self.fixture("01-test.sch").read_text(encoding="utf-8"))
        self.assert_output(source, "42\n")

    def test_compiler_rejects_missing_return_after_break(self):
        self.assert_compilation_fails(self.fixture("01-test.sch").read_text(encoding="utf-8"), "must return Integer32")

    def test_inner_break_does_not_exit_an_infinite_outer_loop(self):
        self.assert_compilation_fails(self.fixture("01-test.sch").read_text(encoding="utf-8"), "unreachable statement")

    def test_compiler_rejects_loop_control_outside_loops(self):
        for number, keyword in enumerate(("break",) * 3 + ("continue",) * 3, 1):
            with self.subTest(case=number, keyword=keyword):
                source = self.fixture(f"{number:02}-test.sch").read_text(encoding="utf-8")
                self.assert_compilation_fails(source, f"{keyword} is only allowed inside a loop")

    def test_compiler_rejects_non_boolean_conditions(self):
        for number in (1, 2):
            with self.subTest(case=number):
                source = self.fixture(f"{number:02}-test.sch").read_text(encoding="utf-8")
                self.assert_compilation_fails(source, "expected Boolean, got Integer32")

    def test_compiler_rejects_mismatched_arguments_and_returns(self):
        self.assert_compilation_fails(self.fixture("01-test.sch").read_text(encoding="utf-8"), "expected 1 arguments, got 0")
        self.assert_compilation_fails(self.fixture("02-test.sch").read_text(encoding="utf-8"), "expected Boolean")
        self.assert_compilation_fails(self.fixture("03-test.sch").read_text(encoding="utf-8"), "expected Integer32, got Boolean")

    def test_compiler_rejects_missing_return(self):
        self.assert_compilation_fails(self.fixture("01-test.sch").read_text(encoding="utf-8"), "must return Integer32")

    def test_compiler_rejects_invalid_assignments(self):
        self.assert_compilation_fails(self.fixture("01-test.sch").read_text(encoding="utf-8"), "not a mutable binding")
        self.assert_compilation_fails(self.fixture("02-test.sch").read_text(encoding="utf-8"), "expected Integer32")
        self.assert_compilation_fails(self.fixture("03-test.sch").read_text(encoding="utf-8"), "assignment requires a mutable binding")

    def test_compiler_rejects_out_of_scope_names(self):
        self.assert_compilation_fails(self.fixture("01-test.sch").read_text(encoding="utf-8"), "undefined name 'local'")


if __name__ == "__main__":
    unittest.main()
