"""Exercise the Schepfung compiler after rebuilding it with itself."""

import errno
import os
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / "core1"


class BootstrapTests(unittest.TestCase):
    def fixture(self, filename):
        case = self._testMethodName.removeprefix("test_").removeprefix("core1_")
        return FIXTURES / case / filename

    def run_checked(self, *args, input=None, timeout=30, env=None):
        result = subprocess.run(
            args, cwd=ROOT, input=input, capture_output=True, timeout=timeout, env=env, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        self.assertEqual(result.stderr, b"")
        return result.stdout

    def link(self, ir, executable):
        self.run_checked(
            "clang", "-O0", "-Wno-override-module", ir, ROOT / "runtime" / "file.c", "-o", executable,
        )

    def link_bootstrap(self, executable):
        # Optimization keeps the recursive compiler within the default stack
        # when it compiles its own source, as in scripts/selfhost.sh.
        self.run_checked(
            "clang", "-O1", "-Wno-override-module", ROOT / "bootstrap" / "schc.ll",
            ROOT / "runtime" / "compiler_driver.c", "-o", executable,
        )

    def test_core1_for_break_result_reachability(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            program = directory / "first-iteration-exits"
            self.link_bootstrap(compiler)
            self.run_checked(compiler, "-o", program, self.fixture("01-first-iteration-exits.schepf"))
            self.assertEqual(self.run_checked(program), "8\n3\n한\n65\n9\n5\n6\n".encode())
            self.assertEqual(self.run_checked(program, "arg"), "7\n3\n한\n65\n9\n5\n6\n".encode())
            for filename in ("02-named-continue-keeps-null.schepf", "03-body-fallthrough-keeps-null.schepf"):
                with self.subTest(filename=filename):
                    result = subprocess.run(
                        [compiler], input=self.fixture(filename).read_bytes(), capture_output=True, timeout=30,
                    )
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"expected Integer32, got Integer32 | Null", result.stderr)

    def test_core1_static_empty_for_ignores_unreachable_breaks(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            program = directory / "empty-for"
            self.link_bootstrap(compiler)
            self.run_checked(compiler, "-o", program, self.fixture("01-empty-for-results.schepf"))
            self.assertEqual(self.run_checked(program), b"7\nnull\nnull\nnull\nnull\nnull\nnull\nnull\n8\n")
            self.run_checked(compiler, "-o", program, self.fixture("04-dynamic-zero-step.schepf"))
            self.assertEqual(
                self.run_checked(program, "arg"),
                b"1\n2\n3\n4\n5\n6\n9\n10\n11\nnull\nnull\nnull\nnull\nnull\n",
            )
            for filename, diagnostic in (
                ("02-check-empty-loop-binding-type.schepf", b"expected Boolean, got Integer32"),
                ("03-dynamic-range-result.schepf", b"expected Null, got Integer32 | Null"),
                ("05-step-may-change.schepf", b"expected Null, got Integer32 | Null"),
            ):
                with self.subTest(filename=filename):
                    result = subprocess.run(
                        [compiler], input=self.fixture(filename).read_bytes(), capture_output=True, timeout=30,
                    )
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(diagnostic, result.stderr)

    def test_core1_type_match_mutable_subjects(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            program = directory / "match-subject"
            self.link_bootstrap(compiler)

            self.run_checked(compiler, "-o", program, self.fixture("01-reassign-matched-variable.schepf"))
            self.assertEqual(self.run_checked(program), b"2\n10\n7\n10\n7\n17\n17\n")
            self.run_checked(compiler, "-o", program, self.fixture("03-read-only-mutable-subject.schepf"))
            self.assertEqual(self.run_checked(program), b"6\n0\n6\n")

            result = subprocess.run(
                [compiler], input=self.fixture("02-reassign-immutable-subject.schepf").read_bytes(),
                capture_output=True, timeout=30,
            )
            self.assertEqual((result.returncode, result.stdout), (1, b""))
            self.assertIn(b"type mismatch or invalid operation", result.stderr)

    def test_core1_control_body_markers(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            program = directory / "body-markers"
            self.link_bootstrap(compiler)
            self.run_checked(compiler, "-o", program, self.fixture("01-valid-body-markers.schepf"))
            self.assertEqual(self.run_checked(program), b"10\nnull\n3\n")

            for filename, diagnostic in (
                ("02-missing-then.schepf", b"expected then before an unbraced if body"),
                ("03-missing-while-do.schepf", b"expected do before an unbraced loop body"),
                ("04-missing-for-do.schepf", b"expected do before an unbraced loop body"),
                ("05-otherwise-then.schepf", b"otherwise takes its body without then"),
            ):
                with self.subTest(filename=filename):
                    result = subprocess.run(
                        [compiler], input=self.fixture(filename).read_bytes(), capture_output=True, timeout=30,
                    )
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(diagnostic, result.stderr)

    def test_core1_block_comments_separate_tokens_and_end_at_first_closer(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "comments.schepf"
            program = directory / "comments"
            source.write_bytes(self.fixture("01-comments.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"4\n/* literal */ //\n10\n")
            for invalid, diagnostic in (
                (self.fixture("02-stdin.schepf").read_bytes(), b"2:1: error: unterminated block comment"),
                (self.fixture("03-stdin.schepf").read_bytes(), b"error:"),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(diagnostic, result.stderr)

    def test_core1_trailing_commas_in_parameters_and_calls(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "trailing.schepf"
            program = directory / "trailing"
            source.write_bytes(self.fixture("01-trailing.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"7\nA")
            for invalid in (self.fixture("02-stdin.schepf").read_bytes(), self.fixture("03-stdin.schepf").read_bytes(),
                            self.fixture("04-stdin.schepf").read_bytes()):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_named_arguments_and_parameter_defaults(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "named-defaults.schepf"
            program = directory / "named-defaults"
            source.write_bytes(self.fixture("01-named-defaults.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(
                self.run_checked(program),
                b"10\n20\n31\n3\n14\n2\n1\n20\n23\n2\n3\n4\n9\n1\n2\n3\n-1\n3\n30\n7\n3\n11\n5\n15\n20\n",
            )

            compile_source = directory / "compile-named.schepf"
            compile_program = directory / "compile-named"
            compile_source.write_bytes(self.fixture("02-compile-named.schepf").read_bytes())
            self.run_checked(compiler, "-o", compile_program, compile_source)
            self.assertEqual(self.run_checked(compile_program), b"111\n14\n103\n")

            invalid = (
                self.fixture("03-stdin.schepf").read_bytes(),
                self.fixture("04-stdin.schepf").read_bytes(),
                self.fixture("05-stdin.schepf").read_bytes(),
                self.fixture("06-stdin.schepf").read_bytes(),
                self.fixture("07-stdin.schepf").read_bytes(),
                self.fixture("08-stdin.schepf").read_bytes(),
                self.fixture("09-stdin.schepf").read_bytes(),
                self.fixture("10-stdin.schepf").read_bytes(),
                self.fixture("11-stdin.schepf").read_bytes(),
            )
            for program_source in invalid:
                with self.subTest(source=program_source):
                    result = subprocess.run([compiler], input=program_source, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_call_time_default_defects_propagate_from_the_call(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "default-defect.schepf"
            program = directory / "default-defect"
            source.write_bytes(self.fixture("01-default-defect.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"hello\n"), b"hello\n\ngiven\n")
            rejected = subprocess.run([program], input=b"\xff\n", capture_output=True, timeout=30)
            self.assertEqual((rejected.returncode, rejected.stdout), (10, b""))

    def test_core1_named_scope_yields_to_an_enclosing_scope(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "named-scope.schepf"
            program = directory / "named-scope"
            source.write_bytes(self.fixture("01-named-scope.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"3\n5\n")

            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
                self.fixture("04-stdin.schepf").read_bytes(),
                self.fixture("05-stdin.schepf").read_bytes(),
                self.fixture("06-stdin.schepf").read_bytes(),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_compile_named_scope_propagates_targeted_yield(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "compile-named-scope.schepf"
            program = directory / "compile-named-scope"
            source.write_bytes(self.fixture("01-compile-named-scope.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"255\n7\n")
            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
                self.fixture("04-stdin.schepf").read_bytes(),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_named_match_accepts_targeted_yield(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "named-match.schepf"
            program = directory / "named-match"
            source.write_bytes(self.fixture("01-named-match.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"text\n"), b"7\n9\n")
            self.assertEqual(self.run_checked(program, input=b"\xff\n"), b"8\n10\n")
            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_compile_named_match_routes_yield(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "compile-named-match.schepf"
            program = directory / "compile-named-match"
            source.write_bytes(self.fixture("01-compile-named-match.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"255\n7\n")
            invalid = self.fixture("02-stdin.schepf").read_bytes()
            result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout), (1, b""))
            self.assertIn(b"error:", result.stderr)

    def test_core1_ungrouped_nullable_integer_read_result(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "nullable-read.schepf"
            program = directory / "nullable-read"
            source.write_bytes(self.fixture("01-nullable-read.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"A"), b"65\n")
            self.assertEqual(self.run_checked(program, input=b""), b"42\n")
            with (directory / "write-only").open("wb") as stream:
                result = subprocess.run([program], stdin=stream, capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (7, b"", b""))

    def test_core1_nullable_byte_read_contract(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "byte-read.schepf"
            program = directory / "byte-read"
            source.write_bytes(self.fixture("01-byte-read.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"\xff"), b"\xff")
            self.assertEqual(self.run_checked(program, input=b""), b"*")
            with (directory / "write-only").open("wb") as stream:
                result = subprocess.run([program], stdin=stream, capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (7, b"", b""))

    def test_core1_nullable_success_widens_to_read_contract(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "read-widen.schepf"
            program = directory / "read-widen"
            source.write_bytes(self.fixture("01-read-widen.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"\xffA"), b"\xff\xff65\n")
            self.assertEqual(self.run_checked(program, input=b""), b"**42\n")
            invalid = self.fixture("02-stdin.schepf").read_bytes()
            result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout), (1, b""))

    def test_core1_read_error_type_check_preserves_read_defect(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "read-error-type.schepf"
            program = directory / "read-error-type"
            source.write_bytes(self.fixture("01-read-error-type.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"A"), b"A")
            self.assertEqual(self.run_checked(program, input=b""), b"*")
            with (directory / "write-only").open("wb") as stream:
                result = subprocess.run([program], stdin=stream, capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (10, b"", b""))

    def test_core1_invalid_utf8_type_check_preserves_defect(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "invalid-utf8-type.schepf"
            program = directory / "invalid-utf8-type"
            source.write_bytes(self.fixture("01-invalid-utf8-type.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"ok\n"), b"ok\n")
            invalid = subprocess.run([program], input=b"\xff\n", capture_output=True, timeout=30)
            self.assertEqual((invalid.returncode, invalid.stdout, invalid.stderr), (10, b"", b""))
            with (directory / "write-only").open("wb") as stream:
                failed = subprocess.run([program], stdin=stream, capture_output=True, timeout=30)
            self.assertEqual((failed.returncode, failed.stdout, failed.stderr), (11, b"", b""))

    def test_core1_write_error_type_check_preserves_defect(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "write-error-type.schepf"
            program = directory / "write-error-type"
            source.write_bytes(self.fixture("01-write-error-type.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"ok")
            with source.open("rb") as stream:
                failed = subprocess.run([program], stdout=stream, stderr=subprocess.PIPE, timeout=30)
            self.assertEqual((failed.returncode, failed.stderr), (10, f"{errno.EBADF}\n".encode()))

    def test_core1_success_type_is_related_to_its_defect_contract(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "defect-type-relation.schepf"
            program = directory / "defect-type-relation"
            source.write_bytes(self.fixture("01-defect-type-relation.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"ok\n"), b"")
            self.assertEqual(self.run_checked(program, input=b"\xff\n"), b"")

    def test_type_diagnostics_report_expected_and_actual_types(self):
        with tempfile.TemporaryDirectory() as temp:
            compiler = Path(temp) / "schc"
            self.link_bootstrap(compiler)
            for source, diagnostic in (
                (self.fixture("01-stdin.schepf").read_bytes(), b"expected Integer32, got Boolean"),
                (self.fixture("02-stdin.schepf").read_bytes(), b"expected Byte | Null, got Boolean"),
                (self.fixture("03-stdin.schepf").read_bytes(), b"expected Integer32, got Byte"),
                (self.fixture("04-stdin.schepf").read_bytes(), b"expected Byte | Null, got Integer32"),
                (self.fixture("05-stdin.schepf").read_bytes(),
                 b"expected String ! ReadError, got Boolean"),
                (self.fixture("06-stdin.schepf").read_bytes(), b"expected Byte, got Boolean"),
                (self.fixture("07-stdin.schepf").read_bytes(), b"expected Integer32, got Boolean"),
                (self.fixture("08-stdin.schepf").read_bytes(), b"operand types Byte and Integer32"),
                (self.fixture("09-stdin.schepf").read_bytes(), b"operand types Boolean and Integer32"),
                (self.fixture("10-stdin.schepf").read_bytes(), b"expected A, got B"),
            ):
                with self.subTest(source=source):
                    result = subprocess.run([compiler], input=source, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(diagnostic, result.stderr)

    def test_core1_open_result_is_rejected_at_stream_use(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "open-result.schepf"
            program = directory / "open-result"
            output = directory / "a.txt"
            opening = 'let file = File::openWrite("a.txt")'
            for stream, column in (("file", 20), ("stream: file", 28)):
                with self.subTest(stream=stream):
                    result = subprocess.run(
                        [compiler], input=f'{opening};\nprintLine("Hello", {stream}) !! quit 1;'.encode(),
                        capture_output=True, timeout=30,
                    )
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(
                        f"2:{column}: error: type mismatch or invalid operation: "
                        "expected Writable, got File (write-only) ! OpenError".encode(),
                        result.stderr,
                    )

            for initializer, use, diagnostic in (
                ('File::open("a.txt")', "inputLine(stream: file)",
                 b"expected Readable, got File (read-only) ! OpenError"),
                ('File::open("a.txt")', "file.readByte()",
                 b"expected Readable, got File (read-only) ! OpenError"),
                ('File::openWrite("a.txt")', "file.writeByte(65u8)",
                 b"expected Writable, got File (write-only) ! OpenError"),
                ('File::openWrite("a.txt") !! quit 1', "file.readByte()",
                 b"expected Readable, got File (write-only)"),
            ):
                with self.subTest(use=use, initializer=initializer):
                    result = subprocess.run(
                        [compiler], input=f"let file = {initializer};\n{use} !! quit 1;".encode(),
                        capture_output=True, timeout=30,
                    )
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertTrue(result.stderr.startswith(b"2:"), result.stderr)
                    self.assertIn(diagnostic, result.stderr)

            for filename, diagnostic in (
                ("09-inline-write.schepf", b"expected Writable, got File (write-only) ! OpenError"),
                ("10-inline-read.schepf", b"expected Readable, got File (read-only) ! OpenError"),
                ("12-inline-read-byte.schepf", b"expected Readable, got File (read-only) ! OpenError"),
                ("13-inline-write-byte.schepf", b"expected Writable, got File (write-only) ! OpenError"),
            ):
                with self.subTest(filename=filename):
                    result = subprocess.run(
                        [compiler], input=self.fixture(filename).read_bytes(), capture_output=True, timeout=30,
                    )
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(diagnostic, result.stderr)

            result = subprocess.run(
                [compiler], input=self.fixture("11-invalid-path.schepf").read_bytes(),
                capture_output=True, timeout=30,
            )
            self.assertEqual((result.returncode, result.stdout), (1, b""))
            self.assertIn(b"2:5: error: type mismatch or invalid operation: expected String, got Integer32", result.stderr)

            source.write_text(f"{opening};\n")
            self.run_checked(compiler, "-o", program, source)
            self.assertFalse(output.exists())
            ran = subprocess.run([program], cwd=directory, capture_output=True, timeout=30)
            self.assertEqual((ran.returncode, ran.stdout, ran.stderr), (0, b"", b""))
            self.assertEqual(output.read_bytes(), b"")

            source.write_text(f'{opening} !! quit 1;\nprintLine("Hello", file) !! quit 1;\n')
            self.run_checked(compiler, "-o", program, source)
            ran = subprocess.run([program], cwd=directory, capture_output=True, timeout=30)
            self.assertEqual((ran.returncode, ran.stdout, ran.stderr), (0, b"", b""))
            self.assertEqual(output.read_bytes(), b"Hello\n")

    def test_core1_open_result_type_test_uses_known_type(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "open-type-test.schepf"
            program = directory / "open-type-test"
            source.write_bytes(self.fixture("01-open-type-test.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            for exists in (False, True):
                with self.subTest(exists=exists):
                    if exists:
                        (directory / "input.txt").write_bytes(b"A")
                    result = subprocess.run([program], cwd=directory, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"", b""))

            copied = subprocess.run(
                [compiler], input=self.fixture("02-stdin.schepf").read_bytes(),
                capture_output=True, timeout=30,
            )
            self.assertEqual((copied.returncode, copied.stdout), (1, b""))
            self.assertIn(b"error:", copied.stderr)

    def test_core1_line_read_error_exposes_host_code(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "line-read-code.schepf"
            program = directory / "line-read-code"
            source.write_bytes(self.fixture("01-line-read-code.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"ok\n"), b"ok\n")
            self.assertEqual(self.run_checked(program, input=b"\xff\n"), b"invalid UTF-8")
            with (directory / "write-only").open("wb") as stream:
                failed = subprocess.run([program], stdin=stream, capture_output=True, timeout=30)
            self.assertEqual((failed.returncode, failed.stdout, failed.stderr),
                             (0, b"read failure", f"{errno.EBADF}\n".encode()))

    def test_core1_range_loops_resume_and_stop_at_integer_bounds(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "ranges.schepf"
            program = directory / "ranges"
            source.write_bytes(self.fixture("01-ranges.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, timeout=10),
                             b"0\n1\n2\n2\n9\n5\n3\n1\n2147483646\n-2147483647\nnull\n1\n1\n")

    def test_core1_range_loops_require_mutable_iterators_and_matching_element_types(self):
        with tempfile.TemporaryDirectory() as temp:
            compiler = Path(temp) / "schc"
            self.link_bootstrap(compiler)
            for source, diagnostic in (
                (self.fixture("01-stdin.schepf").read_bytes(), b"requires a mutable binding"),
                (self.fixture("02-stdin.schepf").read_bytes(),
                 b"requires a mutable binding"),
                (self.fixture("03-stdin.schepf").read_bytes(), b"expected Byte, got Integer32"),
                (self.fixture("04-stdin.schepf").read_bytes(),
                 b"expected Byte, got Integer32"),
                (self.fixture("05-invalid-compile-stop.schepf").read_bytes(),
                 b"2:5: error: type mismatch or invalid operation: expected Integer32, got Boolean"),
                (self.fixture("06-invalid-compile-step.schepf").read_bytes(),
                 b"2:11: error: type mismatch or invalid operation: expected Integer32, got String"),
            ):
                with self.subTest(source=source):
                    result = subprocess.run([compiler], input=source, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(diagnostic, result.stderr)

    def test_core1_compile_string_assignment_replaces_and_deletes_scalars(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "compile-string-update.schepf"
            program = directory / "compile-string-update"
            source.write_bytes(self.fixture("01-compile-string-update.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), "가‍é!나\n가👩‍💻나\né!\n\nindex\n나!é‍가\n".encode())
            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
            ):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"error:", result.stderr)

    def test_core1_static_slice_lengths_prove_nonempty_indexing(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "slice-length.schepf"
            program = directory / "slice-length"
            source.write_bytes(self.fixture("01-slice-length.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), "20\n나\n3\n7\n".encode())
            self.assertEqual(self.run_checked(program, "one", "two"), "20\n나\n3\n7\ntwo\n".encode())
            self.run_checked(compiler, "-o", program, self.fixture("07-mutable-slice-lengths.schepf"))
            self.assertEqual(self.run_checked(program), b"20\n90\n90\n90\n-1\n-2\ntwo\n")

            self.run_checked(compiler, "-o", program, self.fixture("10-conditional-list-lengths.schepf"))
            self.assertEqual(self.run_checked(program), b"3\n40\nend\n3\n")
            self.assertEqual(self.run_checked(program, "arg"), b"1\n20\nlast\n3\n")

            self.run_checked(compiler, "-o", program, self.fixture("13-match-list-lengths.schepf"))
            self.assertEqual(self.run_checked(program), b"10\na\n5\n")
            self.assertEqual(self.run_checked(program, "arg"), b"21\nb\n5\n")
            self.assertEqual(self.run_checked(program, "one", "two"), b"32\nc\n5\n")

            self.run_checked(compiler, "-o", program, self.fixture("16-yield-list-lengths.schepf"))
            self.assertEqual(self.run_checked(program), b"2\na\n30\n")
            self.assertEqual(self.run_checked(program, "arg"), b"4\nb\n30\n")

            self.run_checked(compiler, "-o", program, self.fixture("19-indexed-nested-list-lengths.schepf"))
            self.assertEqual(self.run_checked(program), b"3\nright\n30\n4\n")

            self.run_checked(compiler, "-o", program, self.fixture("22-dynamic-inner-list-lengths.schepf"))
            self.assertEqual(self.run_checked(program), b"10\na\n101\n4\n")
            self.assertEqual(self.run_checked(program, "arg"), b"21\nb\n201\n4\n")

            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
                self.fixture("04-stdin.schepf").read_bytes(),
                self.fixture("05-stdin.schepf").read_bytes(),
                self.fixture("06-stdin.schepf").read_bytes(),
                self.fixture("08-invalidated-mutable-slice.schepf").read_bytes(),
                self.fixture("09-empty-mutable-slice.schepf").read_bytes(),
                self.fixture("11-conditional-list-may-be-empty.schepf").read_bytes(),
                self.fixture("12-conditional-list-different-lengths.schepf").read_bytes(),
                self.fixture("14-match-list-may-be-empty.schepf").read_bytes(),
                self.fixture("15-match-list-different-lengths.schepf").read_bytes(),
                self.fixture("17-yield-shadowed-list.schepf").read_bytes(),
                self.fixture("18-match-block-may-yield-empty-list.schepf").read_bytes(),
                self.fixture("20-indexed-empty-nested-list.schepf").read_bytes(),
                self.fixture("21-mutable-nested-list-index.schepf").read_bytes(),
                self.fixture("23-dynamic-inner-lengths-disagree.schepf").read_bytes(),
            ):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"! EmptyListError", result.stderr)

    def test_core1_nullable_list_checks_narrow_and_coalesce_without_consuming_empty(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "nullable-list-checks.schepf"
            program = directory / "nullable-list-checks"
            source.write_bytes(self.fixture("01-nullable-list-checks.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"9\n1\nfalse\n-1\nfalse\ntrue\n")
            self.assertEqual(self.run_checked(program, "present"), b"0\ntrue\n0\nfalse\ntrue\n")
            invalid = self.fixture("02-stdin.schepf").read_bytes()
            result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout), (1, b""))
            self.assertIn(b"error:", result.stderr)

            source.write_bytes(self.fixture("03-coalesce-context.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"0\n0\n0\n")

    def test_core1_match_get_type_dispatches_nullable_and_nested_lists(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "list-type-match.schepf"
            program = directory / "list-type-match"
            source.write_bytes(self.fixture("01-list-type-match.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"2\n0\n-1\n")
            self.assertEqual(self.run_checked(program, "present"), b"2\n0\n2\n")
            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
            ):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"error:", result.stderr)

    def test_core1_list_type_values_distinguish_elements_and_defects(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "list-type-values.schepf"
            program = directory / "list-type-values"
            source.write_bytes(self.fixture("01-list-type-values.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"true\n" * 10)
            for invalid in (self.fixture("02-stdin.schepf").read_bytes(),
                            self.fixture("03-stdin.schepf").read_bytes()):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"error:", result.stderr)

    def test_core1_mutable_list_length_guards(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            program = directory / "mutable-list-guards"
            self.link_bootstrap(compiler)
            self.run_checked(compiler, "-o", program, self.fixture("01-guarded-updates.schepf"))
            self.assertEqual(self.run_checked(program), b"9\n3\n")
            self.assertEqual(self.run_checked(program, "one", "two"), b"one\nupdated\nupdated\nempty\n9\n3\n")

            self.run_checked(compiler, "-o", program, self.fixture("05-compound-guards.schepf"))
            self.assertEqual(self.run_checked(program), b"1\nafter\n1\nafter\n3\n7\n")

            self.run_checked(compiler, "-o", program, self.fixture("07-early-exit-guards.schepf"))
            self.assertEqual(self.run_checked(program), b"7\nempty\nfirst\n7\nword\ncompile\n")

            self.run_checked(compiler, "-o", program, self.fixture("10-initializer-length-facts.schepf"))
            self.assertEqual(self.run_checked(program), b"9\n9\nbefore\nempty\n0\n1\n3\n")

            self.run_checked(compiler, "-o", program, self.fixture("12-rebind-length-facts.schepf"))
            self.assertEqual(self.run_checked(program), b"4\n5\n5\n0\n1\n-1\n")

            for filename in (
                "02-invalidated-by-rebind.schepf",
                "03-invalidated-at-loop.schepf",
                "04-invalidated-by-right-hand-side.schepf",
                "06-invalidated-by-later-condition.schepf",
                "08-invalidated-by-surviving-branch.schepf",
                "09-assert-handler-falls-through.schepf",
                "11-invalidated-in-one-branch.schepf",
                "13-for-source-length-not-invariant.schepf",
            ):
                with self.subTest(filename=filename):
                    result = subprocess.run(
                        [compiler], input=self.fixture(filename).read_bytes(), capture_output=True, timeout=30,
                    )
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"expected Integer32, got Integer32 ! EmptyListError", result.stderr)

    def test_core1_text_list_assignment_preserves_copies(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            program = directory / "text-list-assignment"
            self.link_bootstrap(compiler)
            self.run_checked(compiler, "-o", program, self.fixture("01-text-list-assignment.schepf"))
            self.assertEqual(
                self.run_checked(program),
                "한글\n한글\nlast\n3\n3\n1\nempty\n0\nafter\nafter\nbefore\n2\n2\n1\n0\n".encode(),
            )
            self.run_checked(compiler, "-o", program, self.fixture("02-process-list-assignment.schepf"))
            self.assertEqual(self.run_checked(program, "one", "two!"), b"changed\ntwo!\none\n6\n4\n3\n")

    def test_core1_nested_list_assignment_replaces_a_whole_inner_list(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "nested-list-update.schepf"
            program = directory / "nested-list-update"
            source.write_bytes(self.fixture("01-nested-list-update.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"2\n7\n8\n2\n3\n9\n0\nfalse\nfalse\ntrue\n")
            for invalid in (self.fixture("02-stdin.schepf").read_bytes(),
                            self.fixture("03-stdin.schepf").read_bytes()):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"error:", result.stderr)

    def test_core1_deep_list_types_preserve_context_and_shift_tokens(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "deep-list.schepf"
            program = directory / "deep-list"
            source.write_bytes(self.fixture("01-deep-list.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"5\n6\ntrue\n8\n")
            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                b"let values: " + b"List<" * 129 + b"Byte" + b">" * 129 + b" = [];",
            ):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"error:", result.stderr)

    def test_core1_nested_lists_propagate_context_to_empty_inner_literals(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "nested-list.schepf"
            program = directory / "nested-list"
            source.write_bytes(self.fixture("01-nested-list.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), "6\n7\n0\n8\n가\n나\n".encode())
            mismatch = self.fixture("02-stdin.schepf").read_bytes()
            result = subprocess.run([compiler], input=mismatch, capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout), (1, b""))
            self.assertIn(b"expected Integer32, got String", result.stderr)

    def test_core1_byte_and_boolean_lists_preserve_scalar_types(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "scalar-lists.schepf"
            program = directory / "scalar-lists"
            source.write_bytes(self.fixture("01-scalar-lists.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"128\n255\n9\n128\n0\nfalse\ntrue\ntrue\nfalse\n")
            for invalid, diagnostic in (
                (self.fixture("02-stdin.schepf").read_bytes(), b"outside the Byte range"),
                (self.fixture("03-stdin.schepf").read_bytes(), b"expected Boolean, got Integer32"),
            ):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(diagnostic, result.stderr)

    def test_core1_compile_nonempty_list_operations_have_pure_result_types(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "compile-list-length.schepf"
            program = directory / "compile-list-length"
            source.write_bytes(self.fixture("01-compile-list-length.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), "20\n둘\n3\n38\n7\n42\n".encode())
            invalid = self.fixture("02-stdin.schepf").read_bytes()
            result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout), (1, b""))
            self.assertIn(b"got Integer32 ! EmptyListError", result.stderr)

    def test_core1_nonempty_list_literals_keep_length_facts_through_copies(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "literal-facts.schepf"
            program = directory / "literal-facts"
            source.write_bytes(self.fixture("01-literal-facts.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), "9\n20\n가\n3\n".encode())
            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
                self.fixture("04-stdin.schepf").read_bytes(),
            ):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"got Integer32 ! EmptyListError", result.stderr)

    def test_core1_compile_integer_list_assignment_preserves_value_copies(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "compile-list-update.schepf"
            program = directory / "compile-list-update"
            source.write_bytes(self.fixture("01-compile-list-update.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"77\n77\n30\n30\n-1\n0\n123\n")
            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
            ):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"error:", result.stderr)

            result = subprocess.run(
                [compiler], input=self.fixture("04-invalid-assigned-value.schepf").read_bytes(),
                capture_output=True, timeout=30,
            )
            self.assertEqual((result.returncode, result.stdout), (1, b""))
            self.assertIn(b"4:9: error: type mismatch or invalid operation: expected Integer32, got String", result.stderr)

    def test_core1_compile_string_slices_preserve_decoded_scalars(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "compile-string-slice.schepf"
            program = directory / "compile-string-slice"
            source.write_bytes(self.fixture("01-compile-string-slice.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            expected = "́e💻‍👩가\n라나\n4\n\n" + chr(92) + '"a\n다\n0\ntrue\ń\n'
            self.assertEqual(self.run_checked(program), expected.encode())

    def test_core1_compile_list_slices_match_runtime_boundaries(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "compile-slices.schepf"
            program = directory / "compile-slices"
            source.write_bytes(self.fixture("01-compile-slices.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"40\n30\n20\n10\nd\nb\n3\n1\n30\n0\n0\n0\n")
            invalid = self.fixture("02-stdin.schepf").read_bytes()
            result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout), (1, b""))
            self.assertIn(b"expected Integer32, got Boolean", result.stderr)

    def test_core1_compile_lists_iterate_index_and_preserve_defects(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "compile-list.schepf"
            program = directory / "compile-list"
            source.write_bytes(self.fixture("01-compile-list.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), "93\n한\né\n2\n42\n9\n0\n2\n0\n".encode())
            for invalid in (self.fixture("02-stdin.schepf").read_bytes(), self.fixture("03-stdin.schepf").read_bytes()):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"error:", result.stderr)

            for filename, actual in (
                ("04-invalid-list-index.schepf", b"String"),
                ("05-invalid-string-index.schepf", b"Boolean"),
                ("06-invalid-bytes-index.schepf", b"Null"),
            ):
                with self.subTest(filename=filename):
                    result = subprocess.run(
                        [compiler], input=self.fixture(filename).read_bytes(), capture_output=True, timeout=30,
                    )
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"2:5: error: type mismatch or invalid operation: expected Integer32, got " + actual, result.stderr)

    def test_core1_integer_list_assignment_returns_value_and_preserves_copies(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "integer-list-update.schepf"
            program = directory / "integer-list-update"
            source.write_bytes(self.fixture("01-integer-list-update.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"1\n2\n77\n77\n30\n30\n-1\n0\n10\n20\n77\n55\n")
            for invalid in (self.fixture("02-stdin.schepf").read_bytes(),
                            self.fixture("03-stdin.schepf").read_bytes()):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"error:", result.stderr)

    def test_core1_integer_lists_support_literals_iteration_and_index_contracts(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "integer-list.schepf"
            program = directory / "integer-list"
            source.write_bytes(self.fixture("01-integer-list.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"30\n-20\n10\n30\n42\n-20\n-7\n")
            result = subprocess.run([compiler], input=self.fixture("02-stdin.schepf").read_bytes(),
                                    capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout), (1, b""))
            self.assertIn(b"expected Integer32, got String", result.stderr)

    def test_core1_text_list_literals_use_context_and_share_list_operations(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "list-literals.schepf"
            program = directory / "list-literals"
            source.write_bytes(self.fixture("01-list-literals.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), "가\n나\n나\n가\n2\n0\nempty\nsafe\n".encode())
            for invalid, diagnostic in (
                (self.fixture("02-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("03-stdin.schepf").read_bytes(), b"expected Bytes, got String"),
            ):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(diagnostic, result.stderr)

    def test_core1_argument_list_types_cross_function_boundaries(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "list-contracts.schepf"
            program = directory / "list-contracts"
            source.write_bytes(self.fixture("01-list-contracts.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"0\n")
            self.assertEqual(self.run_checked(program, "a", "한"), "3\n1\n한\na\n2\n".encode())
            result = subprocess.run([bytes(program), b"a", bytes([255])], capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (7, b"1\n1\n1\n", b""))

            source.write_bytes(self.fixture("02-list-contracts.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            mismatch = self.fixture("03-stdin.schepf").read_bytes()
            result = subprocess.run([compiler], input=mismatch, capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout), (1, b""))
            self.assertIn(b"expected List<String>, got List<Bytes>", result.stderr)

    def test_core1_argument_slices_compose_with_iteration_and_indexing(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "argument-slices.schepf"
            program = directory / "argument-slices"
            source.write_bytes(self.fixture("01-argument-slices.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, "a", "bb", "한", ""),
                             "4\n\n한\nbb\na\n\nbb\na\n\nbb\n0\n0\n2\n2\n".encode())
            self.assertEqual(self.run_checked(program), b"0\nempty\n0\n0\n")

    def test_core1_argument_length_accepts_static_comparison_bounds(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "argument-bounds.schepf"
            program = directory / "argument-bounds"
            source.write_bytes(self.fixture("01-argument-bounds.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"")
            self.assertEqual(self.run_checked(program, "one", "two"), b"one\ntwo\none\n")
            self.assertEqual(self.run_checked(program, "one", "two", "three"), b"three\none\n")

            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
                self.fixture("04-stdin.schepf").read_bytes(),
            ):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"got Bytes ! EmptyListError", result.stderr)

    def test_core1_positive_argument_length_excludes_empty_list_error(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "nonempty-args.schepf"
            program = directory / "nonempty-args"
            source.write_bytes(self.fixture("01-nonempty-args.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"")
            self.assertEqual(self.run_checked(program, "abc", "def"), b"def\n3\nabc\n")

            self.run_checked(compiler, "-o", program, self.fixture("03-mutable-guard.schepf"))
            self.assertEqual(self.run_checked(program, "abc"), b"")

            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("04-stdin.schepf").read_bytes(),
            ):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"got Bytes ! EmptyListError", result.stderr)

    def test_core1_empty_list_contract_crosses_function_boundaries(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "index-contract.schepf"
            program = directory / "index-contract"
            source.write_bytes(self.fixture("01-index-contract.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"8\nfallback\nready\n2\n")
            self.assertEqual(self.run_checked(program, "hello"), b"5\nhello\nready\n2\n")
            invalid = self.fixture("02-stdin.schepf").read_bytes()
            result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout), (1, b""))
            self.assertIn(b"expected String ! EmptyListError, got String ! IndexError", result.stderr)

            source.write_bytes(self.fixture("05-empty-list-literals.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"0\n0\n0\n")

            source.write_bytes(self.fixture("06-empty-list-arguments.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"0\n0\n0\n0\n0\n1\n")

    def test_core1_process_argument_lists_wrap_and_report_empty(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "process-index.schepf"
            program = directory / "process-index"
            source.write_bytes(self.fixture("01-process-index.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            for arguments, expected in (
                ([b"a"], b"97\n0\nempty\n"),
                ([b"a", b"first", b"middle", "한".encode()], "97\n6\nmiddle\n".encode()),
            ):
                result = subprocess.run(arguments, executable=program, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, expected, b""))
            result = subprocess.run([compiler], input=self.fixture("02-stdin.schepf").read_bytes(),
                                    capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout), (1, b""))
            self.assertIn(b"got Bytes ! EmptyListError", result.stderr)

    def test_core1_runner_preserves_source_spelling_and_program_arguments(self):
        runner = ROOT / "scripts" / "run.sh"
        help_output = self.run_checked(runner, "--help")
        self.assertIn(b"Usage:", help_output)

        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            source = directory / "with space.schepf"
            source.write_bytes(self.fixture("01-with space.schepf").read_bytes())
            source_spelling = "./with space.schepf"
            args = ["--help", "--", "-x", "", "한"]
            result = subprocess.run([runner, source_spelling, *args], cwd=directory,
                                    capture_output=True, timeout=60)
            expected = b"".join(
                b"".join(f"{value}\n".encode() for value in argument.encode()) + b"-1\n"
                for argument in [source_spelling, *args]
            ) + b"5\n"
            self.assertEqual((result.returncode, result.stdout, result.stderr), (5, expected, b""))

    def test_core1_process_string_arguments_decode_atomically(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "process-strings.schepf"
            program = directory / "process-strings"
            source.write_bytes(self.fixture("01-process-strings.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"0\n0\n")
            self.assertEqual(self.run_checked(program, "--", "한", ""),
                             "3\n2\n--\n1\n한\n0\n\n3\n".encode())
            result = subprocess.run([bytes(program), b"ok", b"a" + bytes([255]), bytes([255])],
                                    capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (7, b"1\n1\n2\n2\n1\n", b""))

            source.write_bytes(self.fixture("02-process-strings.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"a" + bytes([255]) + b"\n"), b"-1\n1\n")
            source.write_bytes(self.fixture("05-list-recovery.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, "one"), b"1\n1\n1\n")
            for arguments, expected in (
                ([bytes([255])], b"0\n0\nnull\n"),
                ([b"ok", bytes([255])], b"0\n0\n0\n"),
            ):
                result = subprocess.run([bytes(program), *arguments], capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, expected, b""))

            for invalid in (self.fixture("03-stdin.schepf").read_bytes(),
                            self.fixture("04-stdin.schepf").read_bytes()):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"error:", result.stderr)

    def test_core1_process_raw_argument_views_preserve_os_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "process-arguments.schepf"
            program = directory / "process-arguments"
            source.write_bytes(self.fixture("01-process-arguments.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            for arguments, expected in (
                ([b"app"], b"1\n0\n97\n112\n112\n-1\n"),
                ([b"app", b"--", b"-x", b"", bytes([255]), b"--"],
                 b"6\n5\n97\n112\n112\n-1\n45\n45\n-1\n45\n120\n-1\n-1\n"
                 b"255\n-1\n45\n45\n-1\n2\n2\n0\n1\n2\n2\n2\n0\n1\n2\n"),
            ):
                result = subprocess.run(arguments, executable=program, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, expected, b""))
            for invalid in (self.fixture("02-stdin.schepf").read_bytes(),
                            self.fixture("03-stdin.schepf").read_bytes()):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"error:", result.stderr)

    def test_core1_bytes_loops_produce_bytes_and_restart_from_the_source(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "bytes-for.schepf"
            program = directory / "bytes-for"
            source.write_bytes(self.fixture("01-bytes-for.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"65\n65\n10\n90\n3\n89\n")
            invalid = subprocess.run(
                [compiler], input=self.fixture("02-stdin.schepf").read_bytes(),
                capture_output=True, timeout=30,
            )
            self.assertEqual((invalid.returncode, invalid.stdout), (1, b""))
            self.assertIn(b"expected Integer32, got Byte", invalid.stderr)

    def test_core1_strings_iterate_unicode_scalars_at_runtime(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "string-for.schepf"
            program = directory / "string-for"
            source.write_bytes(self.fixture("01-string-for.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            result = self.run_checked(program, input="é가\n".encode())
            self.assertEqual(result, "é\né|👩|‍|💻|\n4\né가\né\n".encode())

    def test_core1_string_slices_follow_scalar_boundaries_and_wrap(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "string-slice.schepf"
            program = directory / "string-slice"
            source.write_bytes(self.fixture("01-string-slice.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program),
                             "가👩‍💻é\ńe💻‍👩가\ń\ń👩\n가e\né\ńe\n\n\n\n".encode())
            for invalid in (self.fixture("02-stdin.schepf").read_bytes(),
                            self.fixture("03-stdin.schepf").read_bytes()):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))

    def test_core1_string_indexing_preserves_scalars_and_exposes_index_error(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "string-index.schepf"
            program = directory / "string-index"
            source.write_bytes(self.fixture("01-string-index.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input="x한\n".encode()),
                             "‍\ń\nend\ń\nnegative\nempty\n한\n".encode())
            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
            ):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"got String ! IndexError", result.stderr)

    def test_core1_string_index_assignment_is_atomic_and_returns_the_stored_value(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "string-update.schepf"
            program = directory / "string-update"
            source.write_bytes(self.fixture("01-string-update.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program),
                             "새🙂\n가새🙂끝\n가새🙂\npreserved\n가새🙂\n가👩끝\n".encode())
            invalid = subprocess.run(
                [compiler], input=self.fixture("02-stdin.schepf").read_bytes(),
                capture_output=True, timeout=30,
            )
            self.assertEqual((invalid.returncode, invalid.stdout), (1, b""))

    def test_core1_compile_string_loops_preserve_unicode_scalars_as_values(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "compile-string-loop.schepf"
            program = directory / "compile-string-loop"
            source.write_bytes(self.fixture("01-compile-string-loop.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), "💻\n\n5\n".encode())

    def test_core1_compile_string_indexing_and_recovery(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "compile-index.schepf"
            program = directory / "compile-index"
            source.write_bytes(self.fixture("01-compile-index.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), "👩\nout\nempty\ń\n".encode())

    def test_schc_driver_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "hello world.schepf"
            source.write_bytes(self.fixture("01-hello world.schepf").read_bytes())

            def compile_file(*args):
                return subprocess.run(
                    [compiler, *args], cwd=directory, capture_output=True,
                    timeout=30, check=False,
                )

            executable = directory / "a.out"
            for options, path in (
                ((), executable),
                (("--output", "named program"), directory / "named program"),
            ):
                result = compile_file(*options, source.name)
                self.assertEqual(result.returncode, 0, result.stderr.decode())
                self.assertEqual(result.stdout, b"")
                self.assertEqual(self.run_checked(path), b"42\n")

            for options, path in (
                ((), directory / "a.ll"),
                (("-o", "named ir.ll"), directory / "named ir.ll"),
            ):
                result = compile_file("--emit-llvm", *options, source.name)
                self.assertEqual(result.returncode, 0, result.stderr.decode())
                self.assertEqual(result.stdout, b"")
                self.assertIn(b"@main(", path.read_bytes())
            self.assertEqual(
                (directory / "a.ll").read_bytes(), (directory / "named ir.ll").read_bytes(),
            )

            broken = directory / "broken.schepf"
            broken.write_bytes(self.fixture("02-broken.schepf").read_bytes())
            result = compile_file(broken.name)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(self.run_checked(executable), b"42\n")

            result = compile_file("-o", source.name, source.name)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(source.read_text(), "printLine(42);\n")

    def test_core1_control_flow_bodies(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = self.fixture("01-stdin.schepf").read_bytes()
            ir = directory / "flow.ll"
            ir.write_bytes(self.run_checked(compiler, input=source))
            program = directory / "flow"
            self.link(ir, program)
            self.assertEqual(self.run_checked(program), b"0\n3\n17\nnull\n21\nnull\n23\n25\nnull\nnull\n27\n")

            union = b"""
                let Present = record { value: Integer32; };
                let Absent = record { reserved: Integer32; };
                let Choice = Present | Absent;
                let choice: Choice = Present { value: 1 };
            """
            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
                union + b"match getType(choice) { Present, otherwise, };",
                union + b"match getType(choice) { Present then 1, otherwise then 2, };",
                union + b"match getType(choice) { otherwise 2, Present then 1, };",
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, b"")
                    self.assertIn(b"error:", result.stderr)

    def test_core1_copy_returns_read_and_write_errors(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            program = directory / "copy"
            self.run_checked(compiler, "-o", program, self.fixture("01-copy-handle.schepf"))
            file_bytes = b"\x00\xffAB"
            pipe_bytes = b"\xff\x00CD"
            (directory / "input.bin").write_bytes(file_bytes)
            copied = subprocess.run(
                [program], cwd=directory, input=pipe_bytes, capture_output=True, timeout=30,
            )
            self.assertEqual((copied.returncode, copied.stdout, copied.stderr), (0, pipe_bytes, b""))
            self.assertEqual((directory / "output.bin").read_bytes(), file_bytes)

            with (directory / "bad-input").open("wb") as bad_input:
                failed = subprocess.run(
                    [program], cwd=directory, stdin=bad_input, capture_output=True, timeout=30,
                )
                self.assertEqual((failed.returncode, failed.stdout, failed.stderr), (7, b"", b""))

            with (directory / "input.bin").open("rb") as bad_output:
                failed = subprocess.run(
                    [program], cwd=directory, input=pipe_bytes, stdout=bad_output,
                    stderr=subprocess.PIPE, timeout=30,
                )
                self.assertEqual((failed.returncode, failed.stderr), (8, b""))
            self.assertEqual((directory / "input.bin").read_bytes(), file_bytes)

            source = directory / "recover.schepf"
            source.write_bytes(self.fixture("02-recover.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            eof = subprocess.run([program], input=b"", capture_output=True, timeout=30)
            self.assertEqual((eof.returncode, eof.stdout, eof.stderr), (0, b"", b""))
            with (directory / "bad-input").open("wb") as bad_input:
                recovered = subprocess.run(
                    [program], stdin=bad_input, capture_output=True, timeout=30,
                )
                self.assertEqual((recovered.returncode, recovered.stdout, recovered.stderr), (0, b"A", b""))

            source.write_bytes(self.fixture("03-recover.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            with (directory / "bad-input").open("wb") as bad_input:
                recovered = subprocess.run(
                    [program], stdin=bad_input, capture_output=True, timeout=30,
                )
                self.assertEqual((recovered.returncode, recovered.stdout, recovered.stderr), (0, b"", b""))
            with (directory / "input.bin").open("rb") as bad_output:
                failed = subprocess.run(
                    [program], input=b"B", stdout=bad_output, stderr=subprocess.PIPE, timeout=30,
                )
                self.assertEqual((failed.returncode, failed.stderr), (8, b""))

            undeclared = subprocess.run(
                [compiler], input=self.fixture("04-stdin.schepf").read_bytes(), capture_output=True, timeout=30,
            )
            self.assertEqual((undeclared.returncode, undeclared.stdout), (1, b""))
            self.assertIn(b"error:", undeclared.stderr)

    def test_core1_null_coalescing(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "coalesce.schepf"
            program = directory / "coalesce"
            source.write_bytes(self.fixture("01-coalesce.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"11\n11\n12\n12\n13\nfalse\n14\n15\n16\n")

            source.write_bytes(self.fixture("02-coalesce.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b""), b"A")
            self.assertEqual(self.run_checked(program, input=b"\x00"), b"\x00")
            with (directory / "bad-input").open("wb") as bad_input:
                failed = subprocess.run(
                    [program], stdin=bad_input, capture_output=True, timeout=30,
                )
                self.assertEqual((failed.returncode, failed.stdout, failed.stderr), (9, b"", b""))

    def test_core1_inline_defect_handlers(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "recover.schepf"
            program = directory / "recover"
            for handler in ("!! fallback()", "handle (_: ReadError) fallback()"):
                with self.subTest(handler=handler):
                    source.write_text("""
                        let fallback = function(): Byte {
                            writeErrorByte(82);
                            let byte: Byte = 65;
                            return byte;
                        };
                        let byte = io::stdin().readByte() HANDLER;
                        match getType(byte) {
                            Byte then io::stdout().writeByte(byte) handle quit 8,
                            Null then,
                        };
                    """.replace("HANDLER", handler))
                    self.run_checked(compiler, "-o", program, source)
                    self.assertEqual(self.run_checked(program, input=b"\x00"), b"\x00")
                    self.assertEqual(self.run_checked(program, input=b""), b"")
                    with (directory / "bad-input").open("wb") as bad_input:
                        recovered = subprocess.run(
                            [program], stdin=bad_input, capture_output=True, timeout=30,
                        )
                        self.assertEqual((recovered.returncode, recovered.stdout, recovered.stderr), (0, b"A", b"R"))

            source.write_bytes(self.fixture("03-recover.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b""), b"null\n1\n2\n")
            with (directory / "bad-input").open("wb") as bad_input:
                recovered = subprocess.run(
                    [program], stdin=bad_input, capture_output=True, timeout=30,
                )
                self.assertEqual((recovered.returncode, recovered.stdout, recovered.stderr), (0, b"null\n1\n2\n", b""))

            source.write_bytes(self.fixture("04-recover.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            with source.open("rb") as bad_output:
                recovered = subprocess.run([program], stdout=bad_output, stderr=subprocess.PIPE, timeout=30)
                self.assertEqual((recovered.returncode, recovered.stderr), (0, b"R"))

            invalid = subprocess.run(
                [compiler], input=self.fixture("05-stdin.schepf").read_bytes(),
                capture_output=True, timeout=30,
            )
            self.assertEqual((invalid.returncode, invalid.stdout), (1, b""))

    def test_core1_print_line_streams_and_errors(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "lines.schepf"
            program = directory / "lines"
            source.write_bytes(self.fixture("01-lines.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            result = subprocess.run([program], cwd=directory, capture_output=True, timeout=30)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "\n한글\0😎\n-2147483648\nnull\n".encode())
            self.assertEqual(result.stderr, b"false\nnamed\npositional\n\n")
            self.assertEqual((directory / "lines.txt").read_bytes(), b"file\n")

            with source.open("rb") as closed_output:
                result = subprocess.run([program], stdout=closed_output, stderr=subprocess.PIPE, timeout=30)
                self.assertEqual((result.returncode, result.stderr), (7, b""))

            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
                self.fixture("04-stdin.schepf").read_bytes(),
                self.fixture("05-stdin.schepf").read_bytes(),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_print_writes_content_without_a_newline(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "print.schepf"
            program = directory / "print"
            source.write_bytes(self.fixture("01-print.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            result = subprocess.run([program], cwd=directory, capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (0, "한글\x0042\n".encode(), "false끝".encode()))
            self.assertEqual((directory / "text.bin").read_bytes(), b"file")

            source.write_bytes(self.fixture("02-print.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            with source.open("rb") as bad_output:
                failed = subprocess.run(
                    [program], stdout=bad_output, stderr=subprocess.PIPE, timeout=30,
                )
                self.assertEqual((failed.returncode, failed.stderr), (8, b""))

            for invalid in (self.fixture("03-stdin.schepf").read_bytes(), self.fixture("04-stdin.schepf").read_bytes()):
                with self.subTest(source=invalid):
                    rejected = subprocess.run(
                        [compiler], input=invalid, capture_output=True, timeout=30,
                    )
                    self.assertEqual((rejected.returncode, rejected.stdout), (1, b""))
                    self.assertIn(b"error:", rejected.stderr)

            for filename, location, actual in (
                ("05-invalid-content.schepf", b"2:5", b"List<Integer32>"),
                ("06-invalid-optional-content.schepf", b"2:16", b"List<Integer32> | Null"),
            ):
                with self.subTest(filename=filename):
                    rejected = subprocess.run(
                        [compiler], input=self.fixture(filename).read_bytes(), capture_output=True, timeout=30,
                    )
                    self.assertEqual((rejected.returncode, rejected.stdout), (1, b""))
                    self.assertIn(location + b": error: type mismatch or invalid operation: expected Stringifiable, got " + actual, rejected.stderr)

    def test_core1_input_line_shares_stream_position_and_handles_defects(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "line.schepf"
            program = directory / "line"
            source.write_bytes(self.fixture("01-line.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            data = "한\0글\r\n".encode() + b"X\xff\nlast"
            self.assertEqual(self.run_checked(program, input=data),
                             "한\0글\r\n88\n[fault]last".encode())
            self.assertEqual(self.run_checked(program, input=b"\xed\xa0\x80\nX"),
                             b"[invalid]88\n")
            with (directory / "write-only").open("wb") as stream:
                failed = subprocess.run([program], stdin=stream, capture_output=True, timeout=30)
            self.assertEqual((failed.returncode, failed.stdout, failed.stderr), (7, b"", b""))

            rejected = subprocess.run(
                [compiler], input=self.fixture("02-stdin.schepf").read_bytes(), capture_output=True, timeout=30,
            )
            self.assertEqual((rejected.returncode, rejected.stdout), (1, b""))
            self.assertIn(b"error:", rejected.stderr)

    def test_core1_input_line_defects_cross_function_boundaries(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "line-contract.schepf"
            program = directory / "line-contract"
            source.write_bytes(self.fixture("01-line-contract.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"hello\n"), b"hello\n!")
            self.assertEqual(self.run_checked(program, input=b"\xff\n"), b"invalid!")
            with (directory / "write-only").open("wb") as stream:
                result = subprocess.run([program], stdin=stream, capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"unreadable!", b""))

            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
                self.fixture("04-stdin.schepf").read_bytes(),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_input_line_handler_fallthrough_is_null(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "line-fallthrough.schepf"
            program = directory / "line-fallthrough"
            source.write_bytes(self.fixture("01-line-fallthrough.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b""), b"")
            self.assertEqual(self.run_checked(program, input=b"one\ntwo\nthree"),
                             b"one\ntwo\nthree")
            self.assertEqual(self.run_checked(program, input=b"\xff\n\xff\n\xff\n"),
                             b"first-fault;handled;second-fault;third-fault;")

    def test_core1_partial_input_line_handler_preserves_null_and_other_defect(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "partial-line-handler.schepf"
            program = directory / "partial-line-handler"
            source.write_bytes(self.fixture("01-partial-line-handler.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"one\ntwo"), b"one\ntwo")
            self.assertEqual(self.run_checked(program, input=b""), b"")
            self.assertEqual(self.run_checked(program, input=b"\xff\n\xff\n"),
                             b"first-null;second-utf8;")
            with (directory / "write-only").open("wb") as stream:
                result = subprocess.run([program], stdin=stream, capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (0, b"first-read;second-null;", b""))

    def test_core1_nullable_input_line_result_crosses_function_boundaries(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "nullable-line-contract.schepf"
            program = directory / "nullable-line-contract"
            source.write_bytes(self.fixture("01-nullable-line-contract.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"line\n"), b"line\nconstant;")
            self.assertEqual(self.run_checked(program, input=b"\xff\n\xff\n"),
                             b"null;constant;handled;")
            with (directory / "write-only").open("wb") as stream:
                result = subprocess.run([program], stdin=stream, capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (0, b"read;constant;handled;", b""))

            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_nullable_string_can_be_declared_after_handling_input(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "nullable-string.schepf"
            program = directory / "nullable-string"
            source.write_bytes(self.fixture("01-nullable-string.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"one\n"), b"one\ntext;null;")
            self.assertEqual(self.run_checked(program, input=b""), b"text;null;")
            self.assertEqual(self.run_checked(program, input=b"\xff\n"), b"fault;text;null;")

            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
                self.fixture("04-stdin.schepf").read_bytes(),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_nullable_scalars_cross_runtime_function_boundaries(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "nullable-scalar-contracts.schepf"
            program = directory / "nullable-scalar-contracts"
            source.write_bytes(self.fixture("01-nullable-scalar-contracts.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"null\n0\n0\nfalse\nnull\ntrue\nfalse\nnull\nnull\n255\n8\n255\n")

            for invalid, diagnostic in (
                (self.fixture("02-stdin.schepf").read_bytes(), b"outside the Byte range"),
                (self.fixture("03-stdin.schepf").read_bytes(), b"variable may be uninitialized"),
                (self.fixture("04-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("05-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("06-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("07-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("08-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("09-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("10-stdin.schepf").read_bytes(), b"type mismatch"),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(diagnostic, result.stderr)

    def test_core1_compile_nullable_scalar_contracts(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "compile-nullable.schepf"
            program = directory / "compile-nullable"
            source.write_bytes(self.fixture("01-compile-nullable.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"0\n7\n0\nnull\n\nnull\ntrue\ntrue\n2\n3\n2\n4\n")

            for invalid, diagnostic in (
                (self.fixture("02-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("03-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("04-stdin.schepf").read_bytes(), b"missing match branch"),
                (self.fixture("05-stdin.schepf").read_bytes(), b"type mismatch"),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(diagnostic, result.stderr)

    def test_core1_compile_nullable_byte_contracts(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "compile-nullable-byte.schepf"
            program = directory / "compile-nullable-byte"
            source.write_bytes(self.fixture("01-compile-nullable-byte.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"0\nnull\n255\n1\n5\ntrue\n7\ntrue\n42\n255\n8\n255\n")

            for invalid, diagnostic in (
                (self.fixture("02-stdin.schepf").read_bytes(), b"outside the Byte range"),
                (self.fixture("03-stdin.schepf").read_bytes(), b"outside the Byte range"),
                (self.fixture("04-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("05-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("06-stdin.schepf").read_bytes(), b"outside the Byte range"),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(diagnostic, result.stderr)

    def test_core1_match_narrows_nullable_string(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "nullable-string-match.schepf"
            program = directory / "nullable-string-match"
            source.write_bytes(self.fixture("01-nullable-string-match.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"one\ntwo"), b"one\ntwo")
            self.assertEqual(self.run_checked(program, input=b""), b"")
            self.assertEqual(self.run_checked(program, input=b"\xff\n\xff\n"),
                             b"fault;fallback;")

            declaration = b"let line: String | Null = null; "
            for invalid in (
                b'match getType(line) { String then "incomplete", };',
                b"match getType(line) { String then, String then, Null then, };",
                b"match getType(line) { Byte then, Null then, };",
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run(
                        [compiler], input=declaration + invalid, capture_output=True, timeout=30,
                    )
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_type_match_accepts_scalars_and_narrows_nullable_booleans(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "scalar-type-match.schepf"
            program = directory / "scalar-type-match"
            source.write_bytes(self.fixture("01-scalar-type-match.schepf").read_bytes())
            built = subprocess.run([compiler, "-o", program, source], capture_output=True, timeout=30)
            self.assertEqual((built.returncode, built.stdout), (0, b""), built.stderr)
            self.assertEqual(built.stderr.count(b"warning: unreachable match branch"), 1)
            self.assertEqual(self.run_checked(program), b"1\n2\n3\n5\n1\n255\n2\n9\n7\n1\n3\n3\nnull\ntrue\n")

            for invalid, diagnostic in (
                (self.fixture("02-stdin.schepf").read_bytes(), b"missing match branch"),
                (self.fixture("03-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("04-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("05-stdin.schepf").read_bytes(), b"missing match branch"),
                (self.fixture("06-stdin.schepf").read_bytes(), b"missing match branch"),
                (self.fixture("07-stdin.schepf").read_bytes(), b"type mismatch"),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(diagnostic, result.stderr)

    def test_core1_type_match_excludes_unreachable_nullable_constant_arms(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "nullable-constant-type-match.schepf"
            program = directory / "nullable-constant-type-match"
            source.write_bytes(self.fixture("01-nullable-constant-type-match.schepf").read_bytes())
            built = subprocess.run([compiler, "-o", program, source], capture_output=True, timeout=30)
            self.assertEqual((built.returncode, built.stdout), (0, b""), built.stderr)
            self.assertEqual(built.stderr.count(b"warning: unreachable match branch"), 1)
            self.assertEqual(self.run_checked(program), b"0\ntrue\n3\n42\n2\n")

            for arms, diagnostic in (
                (b"Boolean then,", b"missing match branch"),
                (b"Boolean then, Null then, Null then,", b"type mismatch"),
                (b"Boolean then, Null then, Byte then,", b"type mismatch"),
            ):
                with self.subTest(arms=arms):
                    invalid = b"let flag: Boolean | Null = compile false; match getType(flag) { " + arms + b" };"
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(diagnostic, result.stderr)

    def test_core1_integer_match_snapshots_subject_and_skips_shadowed_arms(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "integer-match.schepf"
            program = directory / "integer-match"
            source.write_bytes(self.fixture("01-integer-match.schepf").read_bytes())
            built = subprocess.run([compiler, "-o", program, source], capture_output=True, timeout=30)
            self.assertEqual((built.returncode, built.stdout), (0, b""), built.stderr)
            self.assertEqual(built.stderr.count(b"warning: unreachable match branch"), 1)
            self.assertEqual(self.run_checked(program), b"3\n5\n7\n")

            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
                self.fixture("04-stdin.schepf").read_bytes(),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_integer_literal_radices_and_separators(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "integer-literals.schepf"
            program = directory / "integer-literals"
            source.write_bytes(self.fixture("01-integer-literals.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"0\n-2147483648\n2147483647\n255\n10\n10\n")

            for spelling in (b"0b", b"0x_", b"0b102", b"0x1G", b"0x1_", b"1_"):
                with self.subTest(spelling=spelling):
                    result = subprocess.run([compiler], input=b"let x = " + spelling + b";",
                                            capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

            for invalid, diagnostic in (
                (self.fixture("08-stdin.schepf").read_bytes(), b"out of range"),
                (self.fixture("09-stdin.schepf").read_bytes(), b"out of range"),
                (self.fixture("10-stdin.schepf").read_bytes(), b"out of range"),
                (self.fixture("11-stdin.schepf").read_bytes(), b"outside the Byte range"),
                (self.fixture("12-stdin.schepf").read_bytes(), b"outside the Byte range"),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(diagnostic, result.stderr)

    def test_core1_numeric_literal_suffixes_and_positive_signs(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "literal-suffixes.schepf"
            program = directory / "literal-suffixes"
            source.write_bytes(self.fixture("01-literal-suffixes.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(
                self.run_checked(program),
                b"10\n255\n16\n170\n128\n-16\n-2147483648\n127\n3\n4\n1\n",
            )

            for invalid, diagnostic in (
                (self.fixture("02-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("03-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("04-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("05-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("06-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("07-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("08-stdin.schepf").read_bytes(), b"outside the Byte range"),
                (self.fixture("09-stdin.schepf").read_bytes(), b"outside the Byte range"),
                (self.fixture("10-stdin.schepf").read_bytes(), b"outside the Byte range"),
                (self.fixture("11-stdin.schepf").read_bytes(), b"out of range"),
                (self.fixture("12-stdin.schepf").read_bytes(), b"expected ';'"),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(diagnostic, result.stderr)

    def test_core1_fixed_width_integer_arithmetic_and_comparisons(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "fixed-width-arithmetic.schepf"
            program = directory / "fixed-width-arithmetic"
            source.write_bytes(self.fixture("01-fixed-width-arithmetic.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(
                self.run_checked(program),
                b"1\n3\n254\n127\n1\ntrue\ntrue\nfalse\ntrue\ntrue\ntrue\nfalse\nfalse\n"
                b"555\n555\n254\n254\nfalse\ntrue\n1\n256\n256\ntrue\n1\n",
            )

            for invalid, diagnostic in (
                (self.fixture("02-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("03-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("04-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("05-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("06-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("07-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("08-stdin.schepf").read_bytes(), b"type mismatch"),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(diagnostic, result.stderr)

            for filename, diagnostic in (
                ("09-invalid-compile-not.schepf", b"1:22: error: type mismatch or invalid operation: expected Boolean, got Integer32"),
                ("10-invalid-compile-negation.schepf", b"1:22: error: type mismatch or invalid operation: expected Integer32, got String"),
            ):
                result = subprocess.run(
                    [compiler], input=self.fixture(filename).read_bytes(), capture_output=True, timeout=30,
                )
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(diagnostic, result.stderr)

    def test_core1_fixed_width_bitwise_and_shift_operations(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "fixed-width-bitwise.schepf"
            program = directory / "fixed-width-bitwise"
            source.write_bytes(self.fixture("01-fixed-width-bitwise.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(
                self.run_checked(program),
                b"90\n255\n0\n-1\n2147483647\n5\n175\n90\n255\n128\n254\n64\n"
                b"128\n-1\n2147483647\n-1\n1\n1073741824\n-2\n0\n0\n-1\n0\n0\n"
                b"64\n-1\n64\n64\n-1\n8\n6\n8\n3\ntrue\n90\n-1\n5\n-1\n2147483647\n"
                b"0\n64\n-1\n64\n-4\n-1\n1\n-2147483648\n",
            )

            for invalid, diagnostic in (
                (self.fixture("02-stdin.schepf").read_bytes(),
                 b"expected operands of the same integer type, got Byte and Integer32"),
                (self.fixture("03-stdin.schepf").read_bytes(),
                 b"expected operands of the same integer type, got Integer32 and Byte"),
                (self.fixture("04-stdin.schepf").read_bytes(),
                 b"expected operands of the same integer type, got Integer32 and Byte"),
                (self.fixture("05-stdin.schepf").read_bytes(),
                 b"1:10: error: type mismatch or invalid operation: expected Integer32 or Byte, got Boolean"),
                (self.fixture("06-stdin.schepf").read_bytes(),
                 b"1:16: error: type mismatch or invalid operation: expected Integer32 or Byte, got Boolean"),
                (self.fixture("07-stdin.schepf").read_bytes(),
                 b"1:9: error: type mismatch or invalid operation: expected Integer32 or Byte, got Boolean"),
                (self.fixture("08-stdin.schepf").read_bytes(),
                 b"1:20: error: type mismatch or invalid operation: expected Integer32 or Byte, got Boolean"),
                (self.fixture("09-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("10-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("11-stdin.schepf").read_bytes(),
                 b"expected operands of the same integer type, got Byte and Integer32"),
                (self.fixture("12-stdin.schepf").read_bytes(),
                 b"1:19: error: type mismatch or invalid operation: expected Integer32 or Byte, got Boolean"),
                (self.fixture("13-invalid-compile-shift.schepf").read_bytes(),
                 b"1:25: error: type mismatch or invalid operation: expected Integer32 or Byte, got Boolean"),
                (self.fixture("14-invalid-compile-bitwise.schepf").read_bytes(),
                 b"1:22: error: type mismatch or invalid operation: expected Integer32 or Byte, got Boolean"),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(diagnostic, result.stderr)

    def test_core1_boolean_and_byte_match_are_exhaustive(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "scalar-match.schepf"
            program = directory / "scalar-match"
            byte_cases = "\n".join(f"{value} then {value}," for value in range(256))
            source.write_text(f"""
                let asNumber = function(value: Boolean): Integer32 {{
                    return match value {{
                        false then 0,
                        true then 1,
                        otherwise "shadowed",
                    }};
                }};
                let byte: Byte = 255;
                let result = match byte {{
                    {byte_cases}
                }};
                printLine(asNumber(false)) handle quit 9;
                printLine(asNumber(true)) handle quit 9;
                printLine(compile match true {{ false then 0, true then 7, }}) handle quit 9;
                printLine(result) handle quit 9;
                printLine(match byte {{ 0 then 4, otherwise 8, }}) handle quit 9;
            """)
            built = subprocess.run([compiler, "-o", program, source], capture_output=True, timeout=30)
            self.assertEqual((built.returncode, built.stdout), (0, b""), built.stderr)
            self.assertEqual(built.stderr.count(b"warning: unreachable match branch"), 1)
            self.assertEqual(self.run_checked(program), b"0\n1\n7\n255\n8\n")

            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
                self.fixture("04-stdin.schepf").read_bytes(),
                self.fixture("05-stdin.schepf").read_bytes(),
                self.fixture("06-stdin.schepf").read_bytes(),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_value_match_distinguishes_null_from_optional_payloads(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "nullable-match.schepf"
            program = directory / "nullable-match"
            byte_cases = "\n".join(f"{value} then {value}," for value in range(256))
            source.write_text(f"""
                let classifyFlag = function(present: Boolean, value: Boolean): Integer32 {{
                    let optional = if present then value else null;
                    return match optional {{ false then 0, null then 2, true then 1, }};
                }};
                let classifyNumber = function(present: Boolean, value: Integer32): Integer32 {{
                    let optional = if present then value else null;
                    return match optional {{ 0 then 3, null then 4, otherwise 5, }};
                }};
                let classifyByte = function(present: Boolean): Integer32 {{
                    let value: Byte = 255;
                    let optional = if present then value else null;
                    return match optional {{ {byte_cases} null then 256, }};
                }};
                let text: String | Null = inputLine() handle;
                let classified = match text {{ "" then 6, null then 7, "한" then 8, otherwise 9, }};
                let nothing = function(): Null {{
                    print("seen:") handle quit 9;
                    return null;
                }};
                printLine(classifyFlag(true, false)) handle quit 9;
                printLine(classifyFlag(true, true)) handle quit 9;
                printLine(classifyFlag(false, false)) handle quit 9;
                printLine(classifyNumber(true, 0)) handle quit 9;
                printLine(classifyNumber(false, 0)) handle quit 9;
                printLine(classifyNumber(true, 1)) handle quit 9;
                printLine(classifyByte(true)) handle quit 9;
                printLine(classifyByte(false)) handle quit 9;
                printLine(classified) handle quit 9;
                printLine(match nothing() {{ null then 10, null then "shadowed", }}) handle quit 9;
                printLine(compile match null {{ null then 11, otherwise "unreachable", }}) handle quit 9;
            """)
            built = subprocess.run([compiler, "-o", program, source], capture_output=True, timeout=30)
            self.assertEqual((built.returncode, built.stdout), (0, b""), built.stderr)
            self.assertEqual(built.stderr.count(b"warning: unreachable match branch"), 2)
            for data, classified in ((b"", b"6"), (b"\xff", b"7"), ("한".encode(), b"8"), (b"x", b"9")):
                with self.subTest(data=data):
                    self.assertEqual(self.run_checked(program, input=data),
                                     b"0\n1\n2\n3\n4\n5\n255\n256\n" + classified + b"\nseen:10\n11\n")

            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
                self.fixture("04-stdin.schepf").read_bytes(),
                self.fixture("05-stdin.schepf").read_bytes(),
                self.fixture("06-stdin.schepf").read_bytes(),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_value_match_excludes_unreachable_nullable_constant_arms(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "nullable-constant-match.schepf"
            program = directory / "nullable-constant-match"
            source.write_bytes(self.fixture("01-nullable-constant-match.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"26\n2\n3\n")

            for invalid, diagnostic in (
                (self.fixture("02-stdin.schepf").read_bytes(),
                 b"missing match branch"),
                (self.fixture("03-stdin.schepf").read_bytes(),
                 b"outside the Byte range"),
                (self.fixture("04-stdin.schepf").read_bytes(),
                 b"variable may be uninitialized"),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(diagnostic, result.stderr)

    def test_core1_string_match_compares_decoded_content(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "string-match.schepf"
            program = directory / "string-match"
            source.write_bytes(self.fixture("01-string-match.schepf").read_bytes())
            built = subprocess.run([compiler, "-o", program, source], capture_output=True, timeout=30)
            self.assertEqual((built.returncode, built.stdout), (0, b""), built.stderr)
            self.assertEqual(built.stderr.count(b"warning: unreachable match branch"), 1)
            self.assertEqual(self.run_checked(program, input=b""), b"0\n7\n")
            self.assertEqual(self.run_checked(program, input="한\0😎\n".encode()), b"1\n7\n")
            self.assertEqual(self.run_checked(program, input="한\0😏\n".encode()), b"2\n7\n")
            self.assertEqual(self.run_checked(program, input="한\0a\n".encode()), b"3\n7\n")

            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
                self.fixture("04-stdin.schepf").read_bytes(),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_string_equality_compares_contents_and_optional_values(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "string-equality.schepf"
            program = directory / "string-equality"
            source.write_bytes(self.fixture("01-string-equality.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input="한\0😎\n".encode()),
                             b"true\nfalse\nfalse\nfalse\ntrue\ntrue\ntrue\n")
            self.assertEqual(self.run_checked(program, input=b""),
                             b"false\ntrue\nfalse\ntrue\ntrue\ntrue\ntrue\n")
            self.assertEqual(self.run_checked(program, input=b"\xff\n"),
                             b"false\ntrue\ntrue\nfalse\ntrue\ntrue\ntrue\n")
            self.assertEqual(self.run_checked(program, input="한\0😏\n".encode()),
                             b"false\ntrue\nfalse\nfalse\ntrue\ntrue\ntrue\n")

            for invalid in (self.fixture("02-stdin.schepf").read_bytes(), self.fixture("03-stdin.schepf").read_bytes(), self.fixture("04-stdin.schepf").read_bytes()):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_strict_equality_compares_concrete_types_and_values(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "strict-equality.schepf"
            program = directory / "strict-equality"
            source.write_bytes(self.fixture("01-strict-equality.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input="A한\0\n".encode()),
                             b"false\ntrue\ntrue\nfalse\nfalse\nfalse\nfalse\ntrue\ntrue\ntrue\n")
            self.assertEqual(self.run_checked(program, input=b""),
                             b"false\ntrue\nfalse\nfalse\ntrue\nfalse\ntrue\nfalse\ntrue\ntrue\n")
            self.assertEqual(self.run_checked(program, input=b"A\xff\n"),
                             b"false\ntrue\ntrue\nfalse\nfalse\ntrue\nfalse\nfalse\ntrue\ntrue\n")

            for invalid in (self.fixture("02-stdin.schepf").read_bytes(), self.fixture("03-stdin.schepf").read_bytes(), self.fixture("04-stdin.schepf").read_bytes()):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_null_comparison_narrows_immutable_bindings_on_edges(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "null-narrowing.schepf"
            program = directory / "null-narrowing"
            source.write_bytes(self.fixture("01-null-narrowing.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"Aok\n"), b"65\nok\nok\nok\nor;")
            self.assertEqual(self.run_checked(program, input=b"A\xff\n"), b"65\nnull;or;")
            self.assertEqual(self.run_checked(program, input=b""), b"")

            render = b"let render = function(value: String): String { return value; }; "
            for invalid in (
                b'let text: String | Null = null; if text !== null {}; render(text);',
                b'hold text: *String | Null = "before"; if text !== null { text = null; render(text); };',
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=render + invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_strict_comparison_narrows_true_equality_and_loop_body(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "strict-narrowing.schepf"
            program = directory / "strict-narrowing"
            source.write_bytes(self.fixture("01-strict-narrowing.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"Aok\n"), b"65\n65\nok\nok\nok\n")
            self.assertEqual(self.run_checked(program, input=b"Bother\n"), b"other\n")
            self.assertEqual(self.run_checked(program, input=b"A\xff\n"), b"65\n65\n")

            prefix = (
                b"let text: String | Null = inputLine() handle; "
                b"let asText = function(value: String): String { return value; }; "
            )
            for invalid in (
                rb'if text !=== "ok\n" { asText(text); };',
                rb'if text == "ok\n" { asText(text); };',
                rb'while text === "ok\n" { break; }; asText(text);',
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=prefix + invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_guard_preserves_only_the_reachable_refinement(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "guard-narrowing.schepf"
            program = directory / "guard-narrowing"
            source.write_bytes(self.fixture("01-guard-narrowing.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"hello\nX"), b"hello\nhello\nX")
            recovered = subprocess.run(
                [program], input=b"\xff\n", capture_output=True, timeout=30,
            )
            self.assertEqual((recovered.returncode, recovered.stdout, recovered.stderr),
                             (7, b"recovered;recovered;", b""))

            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_is_tests_the_value_type_at_the_use_site(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "value-type-test.schepf"
            program = directory / "value-type-test"
            source.write_bytes(self.fixture("01-value-type-test.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"ok\n"),
                             b"true\ntrue\ntrue\nfalse\nfalse\ntrue\ntrue\ntrue\ntrue\n")
            self.assertEqual(self.run_checked(program, input=b"\xff\n"),
                             b"true\ntrue\ntrue\nfalse\nfalse\ntrue\ntrue\ntrue\n")

            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
                self.fixture("04-stdin.schepf").read_bytes(),
                self.fixture("05-stdin.schepf").read_bytes(),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_get_type_checks_current_variant_and_interface(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "actual-type.schepf"
            program = directory / "actual-type"
            source.write_bytes(self.fixture("01-actual-type.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"line\n"),
                             b"true\ntrue\ntrue\nfalse\ntrue\ntrue\ntrue\ntrue\ntrue\n")
            self.assertEqual(self.run_checked(program, input=b"\xff\n"),
                             b"true\ntrue\nfalse\ntrue\ntrue\nfalse\nfalse\ntrue\ntrue\n")
            for invalid in (self.fixture("02-stdin.schepf").read_bytes(), self.fixture("03-stdin.schepf").read_bytes()):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_get_type_values_can_be_stored_and_compared(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "stored-type.schepf"
            program = directory / "stored-type"
            source.write_bytes(self.fixture("01-stored-type.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"text\n"),
                             b"true\ntrue\ntrue\ntrue\ntrue\ntrue\ntrue\n")
            self.assertEqual(self.run_checked(program, input=b"\xff\n"),
                             b"false\nfalse\ntrue\ntrue\nfalse\ntrue\ntrue\n")

    def test_core1_type_names_are_values_in_expressions(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "type-names.schepf"
            program = directory / "type-names"
            source.write_bytes(self.fixture("01-type-names.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"line\n"),
                             b"true\nfalse\ntrue\ntrue\ntrue\ntrue\ntrue\n")
            self.assertEqual(self.run_checked(program, input=b"\xff\n"),
                             b"false\ntrue\ntrue\ntrue\ntrue\ntrue\ntrue\n")

            for invalid in (self.fixture("02-stdin.schepf").read_bytes(), self.fixture("03-stdin.schepf").read_bytes(), self.fixture("04-stdin.schepf").read_bytes()):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_is_accepts_bindings_holding_type_values(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "type-target.schepf"
            program = directory / "type-target"
            source.write_bytes(self.fixture("01-type-target.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"line\n"), b"true\ntrue\ntrue\ntrue\ntrue\n")
            self.assertEqual(self.run_checked(program, input=b"\xff\n"), b"true\nfalse\ntrue\ntrue\ntrue\n")

            rejected = subprocess.run(
                [compiler], input=self.fixture("02-stdin.schepf").read_bytes(), capture_output=True, timeout=30,
            )
            self.assertEqual((rejected.returncode, rejected.stdout), (1, b""))
            self.assertIn(b"error:", rejected.stderr)

    def test_core1_is_accepts_type_expressions_and_evaluates_operands_in_order(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "type-expression.schepf"
            program = directory / "type-expression"
            source.write_bytes(self.fixture("01-type-expression.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            expected = b"LRfalse\ntrue\ntrue\ntrue\ntrue\n"
            self.assertEqual(self.run_checked(program, input=b"text\n"), expected)
            self.assertEqual(self.run_checked(program, input=b"\xff\n"), expected)

            for invalid in (self.fixture("02-stdin.schepf").read_bytes(), self.fixture("03-stdin.schepf").read_bytes()):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_assert_runs_failure_handler_and_narrows_success(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "assert.schepf"
            program = directory / "assert"
            source.write_bytes(self.fixture("01-assert.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"line\n"), b"line\ncheck;handled;")
            failed = subprocess.run([program], input=b"\xff\n", capture_output=True, timeout=30)
            self.assertEqual((failed.returncode, failed.stdout, failed.stderr),
                             (7, b"fallback;check;", b""))

            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
                self.fixture("04-stdin.schepf").read_bytes(),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_if_excludes_unreachable_branch_results(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "reachable-if.schepf"
            program = directory / "reachable-if"
            source.write_bytes(self.fixture("01-reachable-if.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"7\n8\n9\n10\n")

            invalid = self.fixture("02-stdin.schepf").read_bytes()
            result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout), (1, b""))
            self.assertIn(b"error:", result.stderr)

    def test_core1_match_excludes_results_when_subject_is_known(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "reachable-match.schepf"
            program = directory / "reachable-match"
            source.write_bytes(self.fixture("01-reachable-match.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"7\n8\n9\n10\n11\n")

            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
                self.fixture("04-stdin.schepf").read_bytes(),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_while_returns_break_value_or_null(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "while-value.schepf"
            program = directory / "while-value"
            source.write_bytes(self.fixture("01-while-value.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"line\n"),
                             b"7\nline\nnull\nnull\nevaluated;11\n")
            self.assertEqual(self.run_checked(program, input=b"\xff\n"),
                             b"7\nfallback;null\nnull\nevaluated;11\n")

            source.write_bytes(self.fixture("04-list-break-context.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"true\ntrue\ntrue\ntrue\ntrue\n")

            for invalid in (self.fixture("02-stdin.schepf").read_bytes(), self.fixture("03-stdin.schepf").read_bytes()):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_named_while_transfers_to_the_enclosing_loop(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "named-while.schepf"
            program = directory / "named-while"
            source.write_bytes(self.fixture("01-named-while.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"42\n3\nnull\n")

            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
                self.fixture("04-stdin.schepf").read_bytes(),
                self.fixture("05-stdin.schepf").read_bytes(),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

    def test_core1_compile_named_while_transfers_to_the_enclosing_loop(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "compile-named-while.schepf"
            program = directory / "compile-named-while"
            source.write_bytes(self.fixture("01-compile-named-while.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"444\nnull\nnull\n4\n")

            source.write_bytes(self.fixture("07-list-break-context.schepf").read_bytes())
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"0\n0\n")

            for filename, diagnostic in (
                ("08-invalid-if-condition.schepf", b"1:25: error: type mismatch or invalid operation: expected Boolean, got Integer32"),
                ("09-invalid-while-condition.schepf", b"1:28: error: type mismatch or invalid operation: expected Boolean, got String"),
                ("10-invalid-logical-left.schepf", b"2:5: error: type mismatch or invalid operation: expected Boolean, got Integer32"),
                ("11-invalid-logical-right.schepf", b"3:5: error: type mismatch or invalid operation: expected Boolean, got String"),
            ):
                result = subprocess.run(
                    [compiler], input=self.fixture(filename).read_bytes(), capture_output=True, timeout=30,
                )
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(diagnostic, result.stderr)

            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
                self.fixture("04-stdin.schepf").read_bytes(),
                self.fixture("05-stdin.schepf").read_bytes(),
                self.fixture("06-stdin.schepf").read_bytes(),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"invalid control flow", result.stderr)

    def test_file_open_reads_and_closes_in_reverse_order(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            first = directory / "첫 파일"
            second = directory / "second"
            first.write_bytes(b"ZA")
            second.write_bytes(b"QB")
            source = f"""
let printFirst = function(file: &File): Null {{
    let next = file.readByte();
    match getType(next) {{
        Byte {{ printLine(next); }},
        Null {{ quit 1; }},
        ReadError {{ quit 1; }},
    }};
    return null;
}};
scope {{
    let first = File::open("{first}") handle (_: OpenError) quit 1;
    let second = File::open("{second}") handle quit 1;
    printFirst(&first);
    let nextSecond = second.readByte();
    match getType(nextSecond) {{
        Byte {{ printLine(nextSecond); }},
        Null {{ quit 1; }},
        ReadError {{ quit 1; }},
    }};
}} handle (_: ScopeExit<CloseError>) quit 1;
printLine(999);
""".encode()
            ir = directory / "file.ll"
            ir.write_bytes(self.run_checked(compiler, input=source))

            # Read the untouched marker from each descriptor at cleanup, then
            # verify that POSIX actually closed that descriptor.
            probe = directory / "probe.c"
            probe.write_bytes(self.fixture("probe-01.c").read_bytes())
            runtime = directory / "file.o"
            self.run_checked("clang", "-Dclose=observe_close", "-c", ROOT / "runtime" / "file.c", "-o", runtime)
            program = directory / "read-file"
            self.run_checked("clang", "-Wno-override-module", ir, runtime, probe, "-o", program)
            self.assertEqual(self.run_checked(program), b"90\n81\nB\nA\n999\n")

            environment = dict(os.environ, SCHEPFUNG_TEST_CLOSE_FAILURE="1")
            failed = subprocess.run([program], env=environment, capture_output=True, check=False, timeout=30)
            self.assertEqual((failed.returncode, failed.stdout, failed.stderr), (1, b"90\n81\nB\nA\n", b""))

            copied = source.replace(b"    printFirst(&first);", b"    let copy = first;\n    printFirst(&first);")
            rejected = subprocess.run([compiler], input=copied, capture_output=True, check=False, timeout=30)
            self.assertEqual(rejected.returncode, 1)
            self.assertEqual(rejected.stdout, b"")
            self.assertIn(b"error:", rejected.stderr)

            early_exit = f"""
scope {{
    let first = File::open("{first}") handle quit 1;
    let second = File::open("{second}") handle quit 1;
    quit 3;
}} handle quit 1;
""".encode()
            ir.write_bytes(self.run_checked(compiler, input=early_exit))
            exited_program = directory / "quit-with-files"
            self.run_checked("clang", "-Wno-override-module", ir, runtime, probe, "-o", exited_program)
            exited = subprocess.run([exited_program], capture_output=True, check=False, timeout=30)
            self.assertEqual((exited.returncode, exited.stdout, exited.stderr), (3, b"Q\nZ\n", b""))

            first.unlink()
            missing = subprocess.run([program], capture_output=True, check=False, timeout=30)
            self.assertEqual((missing.returncode, missing.stdout, missing.stderr), (1, b"", b""))

    def test_file_error_fields_and_function_propagation(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            first = directory / "first"
            second = directory / "second"
            first.write_bytes(b"A")
            second.write_bytes(b"B")
            source = f"""
let identity = function(reason: OpenErrorReason): OpenErrorReason {{ return reason; }};
let forwardOpen = function(error: OpenError): OpenError {{
    assert error.code > 0 handle quit 90;
    return error;
}};
let forwardClose = function(error: CloseError): CloseError {{
    assert error.reason === CloseErrorReason::Other handle quit 91;
    return error;
}};
let forwardCleanup = function(failure: ScopeExit<CloseError>): ScopeExit<CloseError> {{
    assert failure.errors.length > 0 handle quit 89;
    return failure;
}};
let closeFiles = function(): Null ! ScopeExit<CloseError> {{
    return scope {{
        let first = File::open("{first}") handle (error: OpenError) {{
            let saved: OpenError = forwardOpen(error);
            assert saved is OpenError && saved !is CloseError handle quit 92;
            let reason: OpenErrorReason = match getType(saved) {{ OpenError then identity(saved.reason), }};
            assert reason is OpenErrorReason handle quit 95;
            let missing = match getType(reason) {{
                OpenErrorReason then reason === OpenErrorReason::Missing,
            }};
            assert missing handle quit 95;
            printLine(error.code);
            quit 1;
        }};
        let second = File::open("{second}") handle quit 1;
        yield null;
    }};
}};
let forward = function(): Null ! ScopeExit<CloseError> {{
    return closeFiles();
}};
let result = forward();
assert result is Null ! ScopeExit<CloseError> handle quit 90;
assert result !is Null handle quit 91;
assert result !is ScopeExit<CloseError> handle quit 88;
result handle (failure: ScopeExit<CloseError>) {{
    let saved: ScopeExit<CloseError> = forwardCleanup(failure);
    assert saved is ScopeExit<CloseError> && saved is (ScopeExit<CloseError>) handle quit 89;
    let cleanupType = ScopeExit<CloseError>;
    assert saved is cleanupType && getType(saved) === cleanupType handle quit 89;
    assert (compile (ScopeExit<CloseError> === ScopeExit<CloseError>)) handle quit 89;
    let count = match getType(saved) {{
        ScopeExit<CloseError> then saved.errors.length,
    }};
    printLine(count);
    for closeError: CloseError in saved.errors {{
        printLine(closeError.code);
    }};
    let last: CloseError = forwardClose(saved.errors[1]);
    assert last is CloseError && last !is OpenError handle quit 93;
    assert (compile (CloseError !is OpenError)) handle quit 94;
    let reason: CloseErrorReason = match getType(last) {{ CloseError then last.reason, }};
    assert reason is CloseErrorReason handle quit 96;
    let other = match getType(reason) {{
        CloseErrorReason then reason === CloseErrorReason::Other,
    }};
    assert other handle quit 96;
    assert last.code > 0 handle quit 99;
}};
assert (compile (OpenErrorReason::Other !=== OpenErrorReason::PermissionDenied)) handle quit 97;
let compileReason = compile match getType(let reason = CloseErrorReason::Other) {{
    CloseErrorReason then reason === CloseErrorReason::Other,
}};
assert compileReason handle quit 98;
printLine(999);
""".encode()
            ir = directory / "file-errors.ll"
            ir.write_bytes(self.run_checked(compiler, input=source))
            undeclared = source.replace(
                b"let forward = function(): Null ! ScopeExit<CloseError>",
                b"let forward = function(): Null",
            )
            rejected = subprocess.run([compiler], input=undeclared, capture_output=True, check=False, timeout=30)
            self.assertEqual(rejected.returncode, 1)
            self.assertEqual(rejected.stdout, b"")
            self.assertIn(b"return type does not declare ScopeExit<CloseError>", rejected.stderr)

            probe = directory / "probe.c"
            probe.write_bytes(self.fixture("probe-01.c").read_bytes())
            runtime = directory / "file.o"
            self.run_checked("clang", "-Dclose=observe_close", "-c", ROOT / "runtime" / "file.c", "-o", runtime)
            program = directory / "file-errors"
            self.run_checked("clang", "-Wno-override-module", ir, runtime, probe, "-o", program)
            self.assertEqual(self.run_checked(program), b"999\n")

            environment = dict(os.environ, SCHEPFUNG_TEST_CLOSE_FAILURE="1")
            expected = f"2\n{errno.EIO}\n{errno.ENOSPC}\n999\n".encode()
            self.assertEqual(self.run_checked(program, env=environment), expected)

            first.unlink()
            missing = subprocess.run([program], capture_output=True, check=False, timeout=30)
            self.assertEqual((missing.returncode, missing.stdout, missing.stderr),
                             (1, f"{errno.ENOENT}\n".encode(), b""))

            recovery = f"""
scope {{
    let file = File::open("{first}") handle (error: OpenError) {{
        printLine(error.code);
    }};
    match getType(file) {{
        File {{ quit 1; }},
        Null {{ printLine(777); }},
    }};
}} handle quit 1;
""".encode()
            ir.write_bytes(self.run_checked(compiler, input=recovery))
            self.run_checked("clang", "-Wno-override-module", ir, ROOT / "runtime" / "file.c", "-o", program)
            self.assertEqual(self.run_checked(program), f"{errno.ENOENT}\n777\n".encode())

    def test_numeric_result_keeps_independent_file_defects(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            input_file = directory / "input"
            input_file.write_bytes(b"Z")
            source = f"""
let getNumber = function(): Integer32 ! ScopeExit<CloseError>, ReadError {{
    return scope {{
        let file = File::open("{input_file}") handle quit 1;
        let next = file.readByte();
        yield match getType(next) {{
            Byte {{ yield 5; }},
            Null {{ yield 5; }},
            ReadError {{ yield next; }},
        }};
    }};
}};
let forward = function(): Integer32 ! ReadError, ScopeExit<CloseError> {{
    return getNumber();
}};
let initial: Integer32 ! ReadError = 6;
assert (initial handle quit 90) === 6 handle quit 90;
hold a: *Integer32 ! ReadError, ScopeExit<CloseError> = initial;
a = 8;
assert (a handle quit 90) === 8 handle quit 90;
a = forward();
assert a is Integer32 ! ScopeExit<CloseError>, ReadError handle quit 91;
assert a is (Integer32 ! ReadError, ScopeExit<CloseError>) handle quit 92;
assert a !is Integer32 ! ScopeExit<CloseError> handle quit 93;
let b: Integer32 ! ReadError = a handle (error: ScopeExit<CloseError>) {{
    printLine(error.errors.length);
    yield 7;
}};
assert b is Integer32 ! ReadError handle quit 94;
let c: Integer32 = b handle (error: ReadError) {{
    printLine(error.code);
    yield 9;
}};
printLine(c);
""".encode()
            ir = directory / "effects.ll"
            generated = self.run_checked(compiler, input=source)
            ir.write_bytes(generated)
            probe = directory / "probe.c"
            probe.write_bytes(self.fixture("probe-01.c").read_bytes())
            runtime = directory / "file.o"
            self.run_checked("clang", "-Dclose=observe_close", "-Dread=observe_read", "-c", ROOT / "runtime" / "file.c", "-o", runtime)
            program = directory / "effects"
            self.run_checked("clang", "-Wno-override-module", ir, runtime, probe, "-o", program)
            for fail_read, fail_close, expected in (
                (False, False, b"5\n"),
                (False, True, b"1\n7\n"),
                (True, False, f"{errno.EIO}\n9\n".encode()),
                (True, True, f"1\n{errno.EIO}\n9\n".encode()),
            ):
                with self.subTest(fail_read=fail_read, fail_close=fail_close):
                    environment = {
                        key: value for key, value in os.environ.items()
                        if key not in ("SCHEPFUNG_TEST_READ_FAILURE", "SCHEPFUNG_TEST_CLOSE_FAILURE")
                    }
                    if fail_read:
                        environment["SCHEPFUNG_TEST_READ_FAILURE"] = "1"
                    if fail_close:
                        environment["SCHEPFUNG_TEST_CLOSE_FAILURE"] = "1"
                    self.assertEqual(self.run_checked(program, env=environment), expected)

            keeping = source.replace(b"yield 7;", b"keep;").replace(b"yield 9;", b"keep else 0;")
            ir.write_bytes(self.run_checked(compiler, input=keeping))
            keep_program = directory / "keep"
            self.run_checked("clang", "-Wno-override-module", ir, runtime, probe, "-o", keep_program)
            failed_close = dict(os.environ, SCHEPFUNG_TEST_CLOSE_FAILURE="1")
            self.assertEqual(self.run_checked(keep_program, env=failed_close), b"1\n5\n")
            failed_both = dict(failed_close, SCHEPFUNG_TEST_READ_FAILURE="1")
            self.assertEqual(self.run_checked(keep_program, env=failed_both), f"1\n{errno.EIO}\n0\n".encode())

            unsafe_keep = keeping.replace(b"keep else 0;", b"keep;")
            rejected = subprocess.run([compiler], input=unsafe_keep, capture_output=True, check=False, timeout=30)
            self.assertEqual(rejected.returncode, 1)
            self.assertIn(b"use keep else", rejected.stderr)

            fallback = b"let fallback = function(): Integer32 { printLine(123); return 0; };\n"
            lazy_keep = fallback + keeping.replace(b"keep;\n};", b"keep else fallback();\n};", 1)
            ir.write_bytes(self.run_checked(compiler, input=lazy_keep))
            self.run_checked("clang", "-Wno-override-module", ir, runtime, probe, "-o", keep_program)
            self.assertEqual(self.run_checked(keep_program, env=failed_close), b"1\n5\n")
            self.assertEqual(self.run_checked(keep_program, env=failed_both), f"1\n{errno.EIO}\n0\n".encode())

            unreadable = source[:source.index(b"let c:")] + b"printLine(b);"
            rejected = subprocess.run([compiler], input=unreadable, capture_output=True, check=False, timeout=30)
            self.assertEqual(rejected.returncode, 1)
            self.assertEqual(rejected.stdout, b"")
            self.assertIn(b"error:", rejected.stderr)

            scope_only = f"""
let five = function(): Integer32 ! ScopeExit<CloseError> {{
    return scope {{
        let file = File::open("{input_file}") handle quit 1;
        yield 5;
    }};
}};
let result = five() handle (_: ScopeExit<CloseError>) {{ yield 7; }};
printLine(result);
""".encode()
            scope_ir = self.run_checked(compiler, input=scope_only)
            ir.write_bytes(scope_ir)
            self.run_checked("clang", "-Wno-override-module", ir, runtime, probe, "-o", program)
            self.assertEqual(self.run_checked(program), b"5\n")
            environment = dict(os.environ, SCHEPFUNG_TEST_CLOSE_FAILURE="1")
            self.assertEqual(self.run_checked(program, env=environment), b"7\n")

            # The payload stays in the returned carrier even when the public
            # result must be handled before a numeric operation can read it.
            declaration = next(
                line for line in scope_ir.splitlines()
                if line.startswith(b"define internal { i32, ptr, i32, i32 } @f")
            )
            function = declaration.split(b"@", 1)[1].split(b"(", 1)[0].decode()
            probe_ir = f"""
define i32 @main() {{
    %result = call {{ i32, ptr, i32, i32 }} @{function}()
    %payload = extractvalue {{ i32, ptr, i32, i32 }} %result, 0
    %errors = extractvalue {{ i32, ptr, i32, i32 }} %result, 1
    %kept = icmp eq i32 %payload, 5
    %failed = icmp ne ptr %errors, null
    %both = and i1 %kept, %failed
    %status = select i1 %both, i32 0, i32 1
    ret i32 %status
}}
""".encode()
            ir.write_bytes(scope_ir.replace(b"@main(", b"@observed_program(") + probe_ir)
            self.run_checked("clang", "-Wno-override-module", ir, runtime, probe, "-o", program)
            self.assertEqual(self.run_checked(program, env=environment), b"")

    def test_file_write_modes_and_permissions(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source_file = directory / "source"
            destination = directory / "destination"
            source_file.write_bytes(b"\xff")
            ir = directory / "write.ll"
            program = directory / "write"
            runtime_file = ROOT / "runtime" / "file.c"

            def source(operation, before_write="", action="output.writeByte(next) handle quit 1;"):
                return f"""
scope {{
    let input = File::open("{source_file}") handle quit 1;
    let output = File::{operation} handle quit 1;
    {before_write}
    let next = input.readByte();
    match getType(next) {{
        Byte {{ {action} }},
        Null {{ quit 1; }},
        ReadError {{ quit 1; }},
    }};
}} handle quit 1;
""".encode()

            def compile_program(text, *runtime):
                ir.write_bytes(self.run_checked(compiler, input=text))
                self.run_checked("clang", "-Wno-override-module", ir, *runtime, "-o", program)

            for method in ("openWrite", "openReadWrite"):
                with self.subTest(method=method):
                    destination.unlink(missing_ok=True)
                    compile_program(source(f'{method}("{destination}")'), runtime_file)
                    self.assertEqual(self.run_checked(program), b"")
                    self.assertEqual(destination.read_bytes(), b"\xff")
                    destination.write_bytes(b"old content")
                    self.assertEqual(self.run_checked(program), b"")
                    self.assertEqual(destination.read_bytes(), b"\xff")

            existence = "File::FLAGS::OPEN_EXISTING"
            append = "File::FLAGS::APPEND"
            destination.write_bytes(b"ABC")
            append_write = source(f'openWrite("{destination}", {existence}, {append})')
            compile_program(append_write, runtime_file)
            self.assertEqual(self.run_checked(program), b"")
            self.assertEqual(destination.read_bytes(), b"ABC\xff")

            read_first = """
let before = output.readByte();
match getType(before) {
    Byte { printLine(before); },
    Null { quit 1; },
    ReadError { quit 1; },
};
"""
            append_read_write = source(f'openReadWrite("{destination}", {existence}, {append})', read_first)
            compile_program(append_read_write, runtime_file)
            self.assertEqual(self.run_checked(program), b"65\n")
            self.assertEqual(destination.read_bytes(), b"ABC\xff\xff")

            for unwritable in (
                source(f'open("{destination}")'),
                source(f'openWrite("{destination}")', read_first),
                source(f'openWrite("{destination}", {append}, {existence})'),
                source(f'openWrite("{destination}")', action="output.writeByte(256) handle quit 1;"),
                source(f'openWrite("{destination}")', action="let code: Integer32 = 255; output.writeByte(code) handle quit 1;"),
            ):
                rejected = subprocess.run([compiler], input=unwritable, capture_output=True, check=False, timeout=30)
                self.assertEqual(rejected.returncode, 1)
                self.assertEqual(rejected.stdout, b"")
                self.assertIn(b"error:", rejected.stderr)

            compile_program(source(f'openWrite("{destination}")',
                                   action="output.writeByte(255) handle quit 1;"), runtime_file)
            self.assertEqual(self.run_checked(program), b"")
            self.assertEqual(destination.read_bytes(), b"\xff")

            probe = directory / "write-error.c"
            probe.write_bytes(self.fixture("probe-01.c").read_bytes())
            runtime = directory / "write-error.o"
            self.run_checked("clang", "-Dwrite=observe_write", "-c", runtime_file, "-o", runtime)
            caught = """
let written: Null ! WriteError = output.writeByte(next);
written handle (_: WriteError) { printLine(77); };
"""
            compile_program(source(f'openWrite("{destination}")', action=caught), runtime, probe)
            self.assertEqual(self.run_checked(program), b"77\n")
            self.assertEqual(destination.read_bytes(), b"")

    def test_copy_borrows_files_and_standard_streams(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            input_file = directory / "input"
            output_file = directory / "output"
            file_bytes = bytes(reversed(range(256)))
            input_file.write_bytes(file_bytes)
            source = f"""
let copy = function(input: &Readable, output: &Writable): Null {{
    while true {{
        let next = input.readByte();
        match getType(next) {{
            Byte {{ output.writeByte(next) handle quit 1; }},
            Null {{ return null; }},
            ReadError {{ quit 1; }},
        }};
    }};
}};
printLine(9);
scope {{
    let output = io::stdout();
    copy(io::stdin(), output);
}};
scope {{
    let input = File::open("{input_file}") handle quit 1;
    let output = File::openReadWrite("{output_file}") handle quit 1;
    copy(&input, &output);
}} handle quit 1;
scope {{
    let input = File::open("{input_file}") handle quit 1;
    copy(&input, io::stderr());
}} handle quit 1;
scope {{
    let input = File::open("{input_file}") handle quit 1;
    copy(&input, io::stdout());
}} handle quit 1;
copy(io::stdin(), io::stdout());
""".encode()
            runtime = ROOT / "runtime" / "file.c"
            ir = directory / "copy.ll"
            program = directory / "copy"
            ir.write_bytes(self.run_checked(compiler, input=source))
            self.run_checked("clang", "-Wno-override-module", ir, runtime, "-o", program)

            standard_bytes = bytes(range(256))
            result = subprocess.run([program], input=standard_bytes, capture_output=True, check=False, timeout=30)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (0, b"9\n" + standard_bytes + file_bytes, file_bytes))
            self.assertEqual(output_file.read_bytes(), file_bytes)

            wrong_direction = source.replace(b"copy(io::stdin(), output);", b"copy(io::stdout(), io::stdin());")
            rejected = subprocess.run([compiler], input=wrong_direction, capture_output=True, check=False, timeout=30)
            self.assertEqual(rejected.returncode, 1)
            self.assertEqual(rejected.stdout, b"")
            self.assertIn(b"error:", rejected.stderr)

            broken_pipe = self.fixture("03-stdin.schepf").read_bytes()
            ir.write_bytes(self.run_checked(compiler, input=broken_pipe))
            self.run_checked("clang", "-Wno-override-module", ir, runtime, "-o", program)
            read_end, write_end = os.pipe()
            os.close(read_end)
            try:
                result = subprocess.run([program], input=b"Z", stdout=write_end, stderr=subprocess.PIPE,
                                        check=False, timeout=30)
            finally:
                os.close(write_end)
            self.assertEqual((result.returncode, result.stderr), (0, b"Z"))

            relay = self.fixture("04-stdin.schepf").read_bytes()
            ir.write_bytes(self.run_checked(compiler, input=relay))
            self.run_checked("clang", "-Wno-override-module", ir, runtime, "-o", program)
            self.assertEqual(self.run_checked(program), b"")

    def test_quit_uses_byte_exit_status(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            ir = directory / "quit.ll"
            program = directory / "quit"
            for source, expected in (
                (self.fixture("01-stdin.schepf").read_bytes(), 0),
                (self.fixture("02-stdin.schepf").read_bytes(), 0),
                (self.fixture("03-stdin.schepf").read_bytes(), 1),
                (self.fixture("04-stdin.schepf").read_bytes(), 255),
                (self.fixture("05-stdin.schepf").read_bytes(), 17),
                (self.fixture("06-stdin.schepf").read_bytes(), 19),
            ):
                with self.subTest(source=source):
                    ir.write_bytes(self.run_checked(compiler, input=source))
                    self.link(ir, program)
                    result = subprocess.run([program], capture_output=True, check=False, timeout=30)
                    self.assertEqual((result.returncode, result.stdout, result.stderr), (expected, b"", b""))

            for source, diagnostic in (
                (self.fixture("07-stdin.schepf").read_bytes(), b"outside the Byte range"),
                (self.fixture("08-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("09-stdin.schepf").read_bytes(), b"unknown name"),
            ):
                with self.subTest(source=source):
                    rejected = subprocess.run([compiler], input=source, capture_output=True, check=False, timeout=30)
                    self.assertEqual((rejected.returncode, rejected.stdout), (1, b""))
                    self.assertIn(diagnostic, rejected.stderr)

            path = directory / "missing"
            for status, expected in (("", 0), (" 1", 1)):
                with self.subTest(handler_status=status):
                    source = f"""
scope {{
    let file = File::open("{path}") handle quit{status};
}} handle quit 1;
""".encode()
                    ir.write_bytes(self.run_checked(compiler, input=source))
                    self.run_checked("clang", "-Wno-override-module", ir, ROOT / "runtime" / "file.c", "-o", program)
                    result = subprocess.run([program], capture_output=True, check=False, timeout=30)
                    self.assertEqual((result.returncode, result.stdout, result.stderr), (expected, b"", b""))

    def test_read_byte_result(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            ir = directory / "read.ll"
            program = directory / "read"
            source = self.fixture("01-stdin.schepf").read_bytes()
            ir.write_bytes(self.run_checked(compiler, input=source))
            self.link(ir, program)
            self.assertEqual(self.run_checked(program, input=b"\xff"), b"255\n")
            self.assertEqual(self.run_checked(program, input=b""), b"null\n")

            with (directory / "write-only").open("wb") as unreadable:
                failed = subprocess.run([program], stdin=unreadable, capture_output=True, check=False, timeout=30)
                self.assertEqual((failed.returncode, failed.stdout, failed.stderr), (1, b"", b""))
                failed = subprocess.run([compiler], stdin=unreadable, capture_output=True, check=False, timeout=30)
                self.assertEqual((failed.returncode, failed.stdout), (1, b""))
                self.assertIn(b"could not read source from standard input", failed.stderr)

            for rejected_source in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
                self.fixture("04-stdin.schepf").read_bytes(),
                self.fixture("05-stdin.schepf").read_bytes(),
                self.fixture("06-stdin.schepf").read_bytes(),
            ):
                with self.subTest(source=rejected_source):
                    rejected = subprocess.run(
                        [compiler], input=rejected_source, capture_output=True, check=False, timeout=30,
                    )
                    self.assertEqual((rejected.returncode, rejected.stdout), (1, b""))
                    self.assertRegex(rejected.stderr, rb"type mismatch or invalid operation|missing match branch")

    def test_negated_operators_and_else_if(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            ir = directory / "operators.ll"
            program = directory / "operators"
            source = self.fixture("01-stdin.schepf").read_bytes()
            ir.write_bytes(self.run_checked(compiler, input=source))
            self.link(ir, program)
            self.assertEqual(
                self.run_checked(program),
                b"0\n1\n2\ntrue\ntrue\nfalse\n99\ntrue\n99\ntrue\n"
                b"true\nfalse\ntrue\nfalse\ntrue\ntrue\ntrue\nfalse\nfalse\ntrue\n2\n",
            )
            for source in (self.fixture("02-stdin.schepf").read_bytes(), self.fixture("03-stdin.schepf").read_bytes()):
                with self.subTest(source=source):
                    rejected = subprocess.run(
                        [compiler], input=source, capture_output=True, check=False, timeout=30,
                    )
                    self.assertEqual((rejected.returncode, rejected.stdout), (1, b""))
                    self.assertIn(b"invalid character", rejected.stderr)
            rejected = subprocess.run(
                [compiler], input=self.fixture("04-stdin.schepf").read_bytes(), capture_output=True, check=False, timeout=30,
            )
            self.assertEqual((rejected.returncode, rejected.stdout), (1, b""))
            self.assertIn(b"syntax error", rejected.stderr)

    def test_statement_termination_and_discard(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = self.fixture("01-stdin.schepf").read_bytes()
            ir = directory / "statements.ll"
            ir.write_bytes(self.run_checked(compiler, input=source))
            program = directory / "statements"
            self.link(ir, program)
            self.assertEqual(
                self.run_checked(program, input=b"A"),
                b"1\n4\nnull\n3\n65\n5\nnull\nnull\n12\nnull\ntrue\n",
            )

            for invalid in (
                self.fixture("02-stdin.schepf").read_bytes(),
                self.fixture("03-stdin.schepf").read_bytes(),
                self.fixture("04-stdin.schepf").read_bytes(),
                self.fixture("05-stdin.schepf").read_bytes(),
                self.fixture("06-stdin.schepf").read_bytes(),
                self.fixture("07-stdin.schepf").read_bytes(),
                self.fixture("08-stdin.schepf").read_bytes(),
                self.fixture("09-stdin.schepf").read_bytes(),
                self.fixture("10-stdin.schepf").read_bytes(),
                self.fixture("11-stdin.schepf").read_bytes(),
                self.fixture("12-stdin.schepf").read_bytes(),
                self.fixture("13-stdin.schepf").read_bytes(),
                self.fixture("14-stdin.schepf").read_bytes(),
                self.fixture("15-stdin.schepf").read_bytes(),
                self.fixture("16-stdin.schepf").read_bytes(),
                self.fixture("17-stdin.schepf").read_bytes(),
            ):
                with self.subTest(source=invalid):
                    rejected = subprocess.run(
                        [compiler], input=invalid, capture_output=True, timeout=30, check=False,
                    )
                    self.assertEqual((rejected.returncode, rejected.stdout), (1, b""))
                    if b"; else" not in invalid:
                        self.assertRegex(rejected.stderr, rb"^1:[1-9][0-9]*: error: expected ';'\n$")

    def test_core1_self_hosting(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            seed = directory / "seed"
            self.link_bootstrap(seed)
            compiler_source = (ROOT / "bootstrap" / "schc.schepf").read_bytes()
            first_ir = directory / "schc1.ll"
            first_ir.write_bytes(self.run_checked(seed, input=compiler_source))
            compiler_one = directory / "schc1"
            compiler_two = directory / "schc"
            for generation, ir_path in ((compiler_one, first_ir), (compiler_two, directory / "schc2.ll")):
                if generation == compiler_two:
                    ir_path.write_bytes(self.run_checked(compiler_one, input=compiler_source))
                    self.assertEqual(ir_path.read_bytes(), first_ir.read_bytes())
                self.run_checked(
                    "clang", "-O1", "-Wno-override-module", ir_path,
                    ROOT / "runtime" / "compiler_driver.c", "-o", generation,
                )
            self.assertEqual(self.run_checked(compiler_two, input=compiler_source), first_ir.read_bytes())

            driver_root = directory / "driver"
            driver_scripts = driver_root / "scripts"
            driver_scripts.mkdir(parents=True)
            (driver_root / "build").symlink_to(directory, target_is_directory=True)
            driver = driver_scripts / "emit-llvm.sh"
            driver.write_bytes((ROOT / "scripts" / driver.name).read_bytes())
            source = directory / "optimized.schepf"
            source.write_bytes(self.fixture("01-optimized.schepf").read_bytes())
            optimized_ir = directory / "optimized.ll"
            optimized_ir.write_bytes(self.run_checked("sh", driver, source))
            self.assertNotIn(b"alloca", optimized_ir.read_bytes())
            optimized_program = directory / "optimized"
            self.link(optimized_ir, optimized_program)
            self.assertEqual(self.run_checked(optimized_program), b"3\n")

            invalid_source = directory / "invalid.schepf"
            invalid_source.write_bytes(self.fixture("02-invalid.schepf").read_bytes())
            rejected = subprocess.run(
                ["sh", driver, invalid_source], cwd=ROOT, capture_output=True, timeout=30, check=False,
            )
            self.assertEqual(rejected.returncode, 1)
            self.assertEqual(rejected.stdout, b"")
            self.assertEqual(rejected.stderr, b"1:9: error: expected ';'\n")

            invalid_strings = (
                (self.fixture("03-stdin.schepf").read_bytes(), b"invalid character"),
                (self.fixture("04-stdin.schepf").read_bytes(), b"invalid character"),
                (self.fixture("05-stdin.schepf").read_bytes(), b"invalid character"),
                (self.fixture("06-stdin.schepf").read_bytes(), b"invalid character"),
                (self.fixture("07-stdin.schepf").read_bytes(), b"invalid character"),
                (self.fixture("08-stdin.schepf").read_bytes(), b"type mismatch"),
                (self.fixture("09-stdin.schepf").read_bytes(), b"type mismatch"),
            )
            for program, diagnostic in invalid_strings:
                with self.subTest(program=program):
                    rejected = subprocess.run(
                        [compiler_two], input=program, capture_output=True, timeout=30, check=False,
                    )
                    self.assertEqual(rejected.returncode, 1)
                    self.assertEqual(rejected.stdout, b"")
                    self.assertIn(diagnostic, rejected.stderr)

            readable = b"let Readable = interface { let read: Method<Self> = method(n: Integer32): Integer32; }; "
            invalid_objects = (
                readable + b"let Counter = class @ Readable {};",
                readable + b"let Counter = class @ Readable { public let read = method(x: Integer32): Integer32 { return x; }; };",
                readable + b"let Counter = class @ Readable { let read = method(n: Integer32): Integer32 { return n; }; };",
                self.fixture("13-stdin.schepf").read_bytes(),
                self.fixture("14-stdin.schepf").read_bytes(),
                self.fixture("15-stdin.schepf").read_bytes(),
            )
            for program in invalid_objects:
                with self.subTest(program=program):
                    rejected = subprocess.run(
                        [compiler_two], input=program, capture_output=True, timeout=30, check=False,
                    )
                    self.assertEqual(rejected.returncode, 1)
                    self.assertEqual(rejected.stdout, b"")
                    self.assertIn(b"type mismatch", rejected.stderr)

            comparisons = self.fixture("16-stdin.schepf").read_bytes()
            comparison_ir = directory / "comparisons.ll"
            comparison_ir.write_bytes(self.run_checked(compiler_two, input=comparisons))
            comparison_program = directory / "comparisons"
            self.link(comparison_ir, comparison_program)
            self.assertEqual(
                self.run_checked(comparison_program), b"true\ntrue\ntrue\nfalse\nfalse\n",
            )

            literals = self.fixture("17-stdin.schepf").read_bytes()
            # The third argument must be a byte sequence, even for one byte.
            literal_error = subprocess.run(
                [compiler_two], input=literals, capture_output=True, timeout=30, check=False,
            )
            self.assertEqual(literal_error.returncode, 1)
            self.assertEqual(literal_error.stdout, b"")
            self.assertRegex(literal_error.stderr, rb"^\d+:\d+: error: type mismatch or invalid operation: expected Bytes, got Integer32\n$")

            literals = self.fixture("18-stdin.schepf").read_bytes()
            literal_ir = directory / "literals.ll"
            literal_ir.write_bytes(self.run_checked(compiler_two, input=literals))
            literal_program = directory / "literals"
            self.link(literal_ir, literal_program)
            self.assertEqual(
                self.run_checked(literal_program),
                b"5\n6\nXA\xff\x00\nY-2147483648\n0\n2\n7\n",
            )

            record = b"let Entry = record { count: Integer32; readyFlag: Boolean; }; "
            record_cases = (
                (b"let rows = buffer<Entry>(1); printLine(rows[0].count); printLine(rows[0].readyFlag);",
                 b"0\nfalse\n", 0),
                (b"let rows = buffer<Entry>(1); printLine(rows[-1].count);", b"", 1),
                (b"let rows = buffer<Entry>(1); rows[1] = Entry { count: 1, readyFlag: true };",
                 b"", 1),
                (b"let rows = buffer<Entry>(1); let index: *Integer32 = 0; "
                 b"while index < 2 { let local = buffer<Entry>(1); printLine(local[0].count); "
                 b"local[0] = Entry { count: 7, readyFlag: false }; index = index + 1; };",
                 b"0\n0\n", 0),
            )
            for body, output, status in record_cases:
                with self.subTest(record_body=body):
                    record_ir = directory / "record.ll"
                    record_ir.write_bytes(self.run_checked(compiler_two, input=record + body))
                    program = directory / "record"
                    self.link(record_ir, program)
                    result = subprocess.run(
                        [program], capture_output=True, timeout=30, check=False,
                    )
                    self.assertEqual(result.returncode, status, result.stderr)
                    self.assertEqual(result.stdout, output)

            for source in (
                self.fixture("23-stdin.schepf").read_bytes(),
                self.fixture("24-stdin.schepf").read_bytes(),
                self.fixture("25-stdin.schepf").read_bytes(),
                self.fixture("26-stdin.schepf").read_bytes(),
                self.fixture("27-stdin.schepf").read_bytes(),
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

            union = b"let Empty = record { reserved: Integer32; }; " \
                    b"let Item = record { value: Integer32; }; let Row = Empty | Item; "
            union_behavior = union + b"""
                let create = function(): Integer32 { printLine(99); return 7; };
                let set = function(rows: &Buffer<Row>): Integer32 {
                    rows[0] = Empty { reserved: 13 };
                    return 0;
                };
                let rows = buffer<Row>(2, Item { value: create() });
                let snapshot: Row = rows[0];
                set(&rows);
                match getType(let row = rows[0]) {
                    Empty { printLine(row.reserved); },
                    Item { printLine(row.value); },
                };
                match getType(snapshot) {
                    Item { printLine(snapshot.value); },
                    Empty { printLine(snapshot.reserved); },
                };
                rows[1] = snapshot;
                match getType(let row = rows[1]) {
                    Empty { printLine(row.reserved); },
                    Item { printLine(row.value); },
                };
            """
            union_ir = directory / "union.ll"
            union_ir.write_bytes(self.run_checked(compiler_two, input=union_behavior))
            union_program = directory / "union"
            self.link(union_ir, union_program)
            self.assertEqual(self.run_checked(union_program), b"99\n13\n7\n7\n")

            borrow = b"let State = record { count: Integer32; readyFlag: Boolean; }; "
            mutable_record = borrow + b"""
                let inspect = function(state: &*State): Integer32 {
                    let old = *state;
                    *state = State { count: 42, readyFlag: true };
                    return old.count;
                };
                let index: *Integer32 = 0;
                while index < 2 {
                    let value: *State = State { count: 7, readyFlag: false };
                    printLine(inspect(&value));
                    printLine(value.count);
                    printLine(value.readyFlag = false);
                    index = index + 1;
                };
            """
            mutable_ir = directory / "mutable_record.ll"
            mutable_ir.write_bytes(self.run_checked(compiler_two, input=mutable_record))
            mutable_program = directory / "mutable_record"
            self.link(mutable_ir, mutable_program)
            self.assertEqual(self.run_checked(mutable_program), b"7\n42\nfalse\n7\n42\nfalse\n")

            copy_order = self.fixture("30-stdin.schepf").read_bytes()
            copy_ir = directory / "copy_order.ll"
            copy_ir.write_bytes(self.run_checked(compiler_two, input=copy_order))
            copy_program = directory / "copy_order"
            self.link(copy_ir, copy_program)
            self.assertEqual(self.run_checked(copy_program), b"7\n42\n")

            grow_behavior = self.fixture("31-stdin.schepf").read_bytes()
            grow_ir = directory / "grow.ll"
            grow_ir.write_bytes(self.run_checked(compiler_two, input=grow_behavior))
            grow_program = directory / "grow"
            self.link(grow_ir, grow_program)
            self.assertEqual(
                self.run_checked(grow_program), b"0\n0\n0\n1\n13\n255\n0\n99\n25\n1000\n",
            )

            for access in (b"printLine(values[-1]);", b"printLine(values[1]);", b"values[1] = 2;"):
                with self.subTest(grow_access=access):
                    growth_ir = directory / "bounds.ll"
                    source = b"let values = growBuffer<Integer32>(); append(&values, 1); " + access
                    growth_ir.write_bytes(self.run_checked(compiler_two, input=source))
                    executable = directory / "bounds"
                    self.link(growth_ir, executable)
                    result = subprocess.run(
                        [executable], capture_output=True, timeout=30, check=False,
                    )
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, b"")

            # A long comment covers input growth without exhausting the fixed AST tables.
            prefix = b"// " + b"x" * (128 * 1024) + b"\n"
            byte_values = prefix + rb"""
                let lengthOf = function(value: Bytes): Integer32 { return value.length; };
                let letter = b"let";
                let EmptyBytes = b"";
                let output = growBuffer<Integer32>();
                printLine(lengthOf(letter));
                printLine(lengthOf(EmptyBytes));
                printLine(appendBytes(&output, b"\0\xFF"));
                printLine(appendBytes(&output, letter));
                printLine(output[0]);
                printLine(output[1]);
                printLine(output[2]);
            """
            bytes_ir = directory / "bytes.ll"
            bytes_ir.write_bytes(self.run_checked(compiler_two, input=byte_values))
            bytes_program = directory / "bytes"
            self.link(bytes_ir, bytes_program)
            self.assertEqual(self.run_checked(bytes_program), b"3\n0\n0\n2\n0\n255\n108\n")

            for source in (self.fixture("36-stdin.schepf").read_bytes(), self.fixture("37-stdin.schepf").read_bytes(), self.fixture("38-stdin.schepf").read_bytes()):
                with self.subTest(bytes_bounds=source):
                    bounds_ir = directory / "bytes_bounds.ll"
                    bounds_ir.write_bytes(self.run_checked(compiler_two, input=source))
                    executable = directory / "bytes_bounds"
                    self.link(bounds_ir, executable)
                    result = subprocess.run(
                        [executable], capture_output=True, timeout=30, check=False,
                    )
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, b"")

            returns_source = self.fixture("39-stdin.schepf").read_bytes()
            returns_ir = directory / "returns.ll"
            returns_ir.write_bytes(self.run_checked(compiler_two, input=returns_source))
            returns_program = directory / "returns"
            self.link(returns_ir, returns_program)
            self.assertEqual(self.run_checked(returns_program), b"9\n42\n17\n2\n255\n")

            match_values = union + b"""
                let read = function(row: Row, earlyFlag: Boolean): Integer32 {
                    let answer = match getType(let selected = row) {
                        Empty { return selected.reserved; },
                        Item {
                            let inner: Row = match getType(let nested = row) {
                                Empty { yield nested; },
                                Item { yield Item { value: nested.value + 1 }; },
                            };
                            let next = match getType(inner) {
                                Empty { yield inner.reserved; },
                                Item { yield inner.value; },
                            };
                            if earlyFlag {
                                let scratch = growBuffer<Integer32>();
                                append(&scratch, next);
                                yield scratch[0];
                            };
                            yield next + 1;
                        },
                    };
                    return answer;
                };
                printLine(read(Empty { reserved: 7 }, true));
                printLine(read(Item { value: 40 }, true));
                printLine(read(Item { value: 40 }, false));
                let row: Row = Item { value: 99 };
                match getType(row) { Empty { yield row.reserved; }, Item { yield row.value; }, };
                printLine(43);
            """
            match_ir = directory / "match_values.ll"
            match_ir.write_bytes(self.run_checked(compiler_two, input=match_values))
            match_program = directory / "match_values"
            self.link(match_ir, match_program)
            self.assertEqual(self.run_checked(match_program), b"7\n41\n42\n43\n")

            scope_values = self.fixture("41-stdin.schepf").read_bytes()
            scope_ir = directory / "scope_values.ll"
            scope_ir.write_bytes(self.run_checked(compiler_two, input=scope_values))
            scope_program = directory / "scope_values"
            self.link(scope_ir, scope_program)
            self.assertEqual(self.run_checked(scope_program), b"1\n2\n3\n-3\nnull\n9\nnull\n")

            constants = self.fixture("42-stdin.schepf").read_bytes()
            constants_ir = directory / "constants.ll"
            constants_ir.write_bytes(self.run_checked(compiler_two, input=constants))
            constants_program = directory / "constants"
            self.link(constants_ir, constants_program)
            self.assertEqual(self.run_checked(constants_program), b"8\n3\n5\n")

            compile_time = self.fixture("43-stdin.schepf").read_bytes()
            compile_ir = directory / "compile_time.ll"
            compile_ir.write_bytes(self.run_checked(compiler_two, input=compile_time))
            self.assertNotRegex(compile_ir.read_bytes(), rb"@f[0-9]+\(")
            compile_program = directory / "compile_time"
            self.link(compile_ir, compile_program)
            self.assertEqual(self.run_checked(compile_program), b"147\n148\n121\n8\nnull\n")

            assignment_paths = union + b"""
                let choose = function(flag: Boolean): Integer32 {
                    let result: *Integer32;
                    if flag { return 3; } else { result = 4; };
                    return result;
                };
                let afterLoop = function(flag: Boolean): Integer32 {
                    hold result: *Integer32;
                    while true {
                        if flag { result = 5; break; };
                        result = 6;
                        break;
                    };
                    return result;
                };
                let afterScope = function(flag: Boolean): Integer32 {
                    hold result: *Integer32;
                    scope {
                        if flag { result = 7; yield 0; };
                        result = 8;
                    };
                    return result;
                };
                let afterMatch = function(row: Row): Integer32 {
                    hold result: *Integer32;
                    match getType(row) {
                        Empty { result = row.reserved; },
                        Item { result = row.value; },
                    };
                    return result;
                };
                printLine(choose(true));
                printLine(choose(false));
                printLine(afterLoop(true));
                printLine(afterLoop(false));
                printLine(afterScope(true));
                printLine(afterScope(false));
                printLine(afterMatch(Item { value: 9 }));
                hold entry = Item { value: 10 };
                entry = Item { value: 11 };
                printLine(entry.value);
                hold bytes: *Bytes;
                bytes = b"ok";
                printLine(bytes.length);
            """
            assignment_ir = directory / "assignment_paths.ll"
            assignment_ir.write_bytes(self.run_checked(compiler_two, input=assignment_paths))
            assignment_program = directory / "assignment_paths"
            self.link(assignment_ir, assignment_program)
            self.assertEqual(self.run_checked(assignment_program), b"3\n4\n5\n6\n7\n8\n9\n11\n2\n")

            embedded_controls = union + b"""
                let mark = function(value: Integer32): Integer32 { printLine(value); return value; };
                let sum = function(left: Integer32, right: Integer32): Integer32 { return left + right; };
                printLine(sum(if false then mark(90) else mark(1), scope { yield mark(2); }));
                let choose = function(row: Row): Integer32 {
                    return match getType(row) {
                        Item { yield row.value; },
                        Empty { yield row.reserved; },
                    };
                };
                printLine(choose(if true then Item { value: 4 } else Empty { reserved: 5 }));
                printLine((scope { yield Item { value: 5 }; }).value);
                let take = function(flag: Boolean): Integer32 {
                    return 100 + (if flag { return 8; } else 3);
                };
                printLine(take(true));
                printLine(take(false));
                let escaped = scope {
                    printLine(1 + (if true { yield 7; } else 0));
                    yield 99;
                };
                printLine(escaped);
                let shortcut = scope {
                    let choice = true || (if true { yield 98; } else { yield 99; });
                    if choice { yield 6; };
                    yield 0;
                };
                printLine(shortcut);
                hold initialized: *Integer32;
                printLine(if true then scope { initialized = 7; yield 0; }
                      else scope { initialized = 9; yield 0; });
                printLine(initialized);
                while true { printLine(scope { break; }); };
                let pair = function(values: Buffer, number: Integer32): Integer32 {
                    return values[0] + number;
                };
                let storage = buffer(16384);
                hold index = 0;
                hold total = 0;
                while index < 256 {
                    total = total + (scope {
                        pair(storage, if true { yield 7; } else 3);
                        yield 0;
                    });
                    index = index + 1;
                };
                printLine(total);
            """
            embedded_ir = directory / "embedded_controls.ll"
            embedded_ir.write_bytes(self.run_checked(compiler_two, input=embedded_controls))
            embedded_program = directory / "embedded_controls"
            self.link(embedded_ir, embedded_program)
            self.assertEqual(
                self.run_checked(embedded_program), b"1\n2\n3\n4\n5\n8\n103\n7\n6\n0\n7\n1792\n",
            )

            exact_diagnostics = (
                (self.fixture("02-invalid.schepf").read_bytes(), b"1:9: error: expected ';'\n"),
                (self.fixture("46-stdin.schepf").read_bytes(), b"2:9: error: expected ';'\n"),
                (self.fixture("47-stdin.schepf").read_bytes(), b"2:14: error: expected ';'\n"),
                (self.fixture("48-stdin.schepf").read_bytes(), b"1:10: error: expected ')'\n"),
                (self.fixture("49-stdin.schepf").read_bytes(), b"1:22: error: expected ';'\n"),
                (self.fixture("50-stdin.schepf").read_bytes(), b"2:7: error: unknown name 'missing'\n"),
                (self.fixture("51-stdin.schepf").read_bytes(), b"2:7: error: variable may be uninitialized\n"),
            )
            for source, expected in exact_diagnostics:
                with self.subTest(source=source):
                    result = subprocess.run(
                        [compiler_two], input=source, capture_output=True, timeout=30, check=False,
                    )
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, b"")
                    self.assertEqual(result.stderr, expected)

            for invalid, diagnostic in (
                (self.fixture("52-stdin.schepf").read_bytes(), rb"(?:syntax error|expected [^\n]+)"),
                (self.fixture("53-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("54-stdin.schepf").read_bytes(), rb"unknown name '[^'\n]+'"),
                (self.fixture("55-stdin.schepf").read_bytes(), rb"invalid control flow"),
                (self.fixture("56-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("57-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("58-stdin.schepf").read_bytes(), rb"invalid control flow"),
                (self.fixture("59-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("60-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("61-stdin.schepf").read_bytes(), rb"unknown name '[^'\n]+'"),
                (self.fixture("62-stdin.schepf").read_bytes(), rb"(?:syntax error|expected [^\n]+)"),
                (self.fixture("63-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("64-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("65-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("66-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("67-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("68-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("69-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("70-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("71-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("72-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (borrow + b"let state = State { count: 1, readyFlag: false }; state.count = 2;", rb"type mismatch or invalid operation"),
                (borrow + b"let state: *State = State { count: 1, readyFlag: false }; state.count = true;", rb"type mismatch or invalid operation"),
                (borrow + b"let state: *State = State { count: 1, readyFlag: false }; state.missing = 2;", rb"type mismatch or invalid operation"),
                (borrow + b"let state: *State = State { count: 1, readyFlag: false }; let reference = &state;", rb"type mismatch or invalid operation"),
                (borrow + b"let read = function(state: &*State): Integer32 { return (*state).count; }; "
                 b"let state = State { count: 1, readyFlag: false }; printLine(read(&state));", rb"type mismatch or invalid operation"),
                (borrow + b"let read = function(state: &*State): Integer32 { return (*state).count; }; "
                 b"printLine(read(&State { count: 1, readyFlag: false }));", rb"type mismatch or invalid operation"),
                (borrow + b"let Other = record { count: Integer32; readyFlag: Boolean; }; "
                 b"let read = function(state: &*State): Integer32 { return (*state).count; }; "
                 b"let other: *Other = Other { count: 1, readyFlag: false }; printLine(read(&other));", rb"type mismatch or invalid operation"),
                (borrow + b"let escape = function(state: &*State): Integer32 { return state; };", rb"type mismatch or invalid operation"),
                (borrow + b"let value = buffer<State>(1); value[0].count = 2;", rb"type mismatch or invalid operation"),
                (self.fixture("82-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (union + b"let rows = buffer<Row>(1);", rb"type mismatch or invalid operation"),
                (union + b"let rows = buffer<Row>(1, 42);", rb"type mismatch or invalid operation"),
                (union + b"let rows = buffer<Row>(1, Item { value: 1 }, Item { value: 2 });", rb"type mismatch or invalid operation"),
                (union + b"let rows = buffer<Row>(1, Item { value: 1 }); "
                 b"match getType(let row = rows[0]) { Item { printLine(row.value); }, };", rb"missing match branch"),
                (union + b"let value: Row = Item { value: 1 }; "
                 b"match getType(value) { Item {}, Item {}, };", rb"type mismatch or invalid operation"),
                (union + b"let Extra = record { value: Integer32; }; "
                 b"let rows = buffer<Row>(1, Extra { value: 1 });", rb"type mismatch or invalid operation"),
                (union + b"let item: Row = Item { value: 1 }; printLine(item.value);", rb"type mismatch or invalid operation"),
                (union + b"let item: Row = Item { value: 1 }; "
                 b"match getType(item) { Item {}, Empty {}, } printLine(item.value);", rb"(?:syntax error|expected [^\n]+)"),
                (union + b"let row: Row = Item { value: 1 }; "
                 b"match getType(let inner = row) { Item {} , Empty {} , }; printLine(inner.value);", rb"unknown name '[^'\n]+'"),
                (union + b"let row: Row = Item { value: 1 }; "
                 b"match getType(row) { Item {} , };", rb"missing match branch"),
                (union + b"let row: Row = Item { value: 1 }; "
                 b"let result: Integer32 = match getType(row) { Item { yield row.value; }, Empty {}, };", rb"type mismatch or invalid operation"),
                (union + b"let row: Row = Item { value: 1 }; "
                 b"let result = match getType(row) { Item { yield row.value; }, Empty { yield false; }, };", rb"type mismatch or invalid operation"),
                (self.fixture("95-stdin.schepf").read_bytes(), rb"invalid control flow"),
                (self.fixture("96-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("97-stdin.schepf").read_bytes(), rb"unknown name '[^'\n]+'"),
                (self.fixture("98-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("99-stdin.schepf").read_bytes(), rb"compile expression depends on runtime data or I/O"),
                (self.fixture("100-stdin.schepf").read_bytes(),
                 rb"compile expression depends on runtime data or I/O"),
                (self.fixture("101-stdin.schepf").read_bytes(), rb"compile expression depends on runtime data or I/O"),
                (self.fixture("102-stdin.schepf").read_bytes(),
                 rb"compile function must be called in a compile expression"),
                (self.fixture("103-stdin.schepf").read_bytes(), rb"division by zero during compile-time evaluation"),
                (self.fixture("104-stdin.schepf").read_bytes(),
                 rb"compile-time evaluation limit exceeded"),
                (self.fixture("105-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("106-stdin.schepf").read_bytes(), rb"(?:syntax error|expected [^\n]+)"),
                (self.fixture("107-stdin.schepf").read_bytes(), rb"hold requires a mutable type annotation[^\n]+"),
                (self.fixture("108-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("109-stdin.schepf").read_bytes(), rb"variable may be uninitialized"),
                (record + b"hold uninitialized: *Entry; printLine(uninitialized.count);", rb"variable may be uninitialized"),
                (self.fixture("111-stdin.schepf").read_bytes(), rb"variable may be uninitialized"),
                (self.fixture("112-stdin.schepf").read_bytes(), rb"variable may be uninitialized"),
                (self.fixture("113-stdin.schepf").read_bytes(), rb"variable may be uninitialized"),
                (self.fixture("114-stdin.schepf").read_bytes(), rb"variable may be uninitialized"),
                (union + b"let Bad = Item | Item;", rb"type mismatch or invalid operation"),
                (union + b"let Bad = Row | Item;", rb"type mismatch or invalid operation"),
                (self.fixture("117-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("118-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (record + b"let row = Entry { count: 1 };", rb"type mismatch or invalid operation"),
                (record + b"let row = Entry { count: 1, count: 2 };", rb"type mismatch or invalid operation"),
                (record + b"let row = Entry { count: true, readyFlag: false };", rb"type mismatch or invalid operation"),
                (record + b"let row = Entry { count: 1, readyFlag: false }; printLine(row.missing);", rb"type mismatch or invalid operation"),
                (record + b"let rows = buffer<Entry>(524289);", rb"integer or buffer capacity is out of range"),
                (record + b"let rows = buffer<Entry>(1); rows[0] = 42;", rb"type mismatch or invalid operation"),
                (record + b"let rows = buffer<Entry>(1); let alias = rows;", rb"type mismatch or invalid operation"),
                (record + b"let Other = record { count: Integer32; readyFlag: Boolean; }; "
                 b"let rows = buffer<Entry>(1); let other = buffer<Other>(1); rows[0] = other[0];", rb"type mismatch or invalid operation"),
                (record + b"let Other = record { count: Integer32; readyFlag: Boolean; }; "
                 b"let read = function(rows: Buffer<Entry>): Integer32 { return rows[0].count; }; "
                 b"let other = buffer<Other>(1); printLine(read(other));", rb"type mismatch or invalid operation"),
                (self.fixture("128-stdin.schepf").read_bytes(), rb"unknown name '[^'\n]+'"),
                (self.fixture("129-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("130-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("131-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("132-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("133-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("134-stdin.schepf").read_bytes(), rb"invalid character or byte literal"),
                (self.fixture("135-stdin.schepf").read_bytes(), rb"invalid character or byte literal"),
                (self.fixture("136-stdin.schepf").read_bytes(), rb"invalid character or byte literal"),
                (self.fixture("137-stdin.schepf").read_bytes(), rb"invalid character or byte literal"),
                (self.fixture("138-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("139-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("140-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("141-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("142-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
                (self.fixture("143-stdin.schepf").read_bytes(), rb"type mismatch or invalid operation"),
            ):
                with self.subTest(invalid=invalid):
                    result = subprocess.run(
                        [compiler_two], input=invalid, capture_output=True, timeout=30, check=False,
                    )
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, b"")
                    if diagnostic == rb"type mismatch or invalid operation":
                        diagnostic += rb"(?:: [^\n]+)?"
                    self.assertRegex(result.stderr, rb"^[1-9]\d*:[1-9]\d*: error: " + diagnostic + rb"\n$")
