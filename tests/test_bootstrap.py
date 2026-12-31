"""Exercise the Schepfung compiler after rebuilding it with itself."""

import errno
import os
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class BootstrapTests(unittest.TestCase):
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

    def test_core1_block_comments_separate_tokens_and_end_at_first_closer(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "comments.schepf"
            program = directory / "comments"
            source.write_text(
                '/* outside /* ignored opener */\n'
                'printLine(12 /* divisor follows */ / 3);\n'
                'printLine("/* literal */ //");\n'
                'let bytes = b"/* data */";\n'
                'printLine(bytes.length); // EOF'
            )
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"4\n/* literal */ //\n10\n")
            for invalid, diagnostic in (
                (b"// first line\n/* unfinished*", b"2:1: error: unterminated block comment"),
                (b"let name: Int/* separator */eger32 = 1;", b"error:"),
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
            source.write_text("""
                let twice = function(value: Integer32,): Integer32 { return value + value; };
                let Counter = class {
                    public let add = method(left: Integer32, right: Integer32,): Integer32 {
                        return left + right;
                    };
                };
                let counter = Counter();
                printLine(counter.add(twice(3,), 1,),);
                io::stdout().writeByte(65u8,) handle quit 4;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"7\nA")
            for invalid in (b"printLine(,);", b"printLine(1,,);",
                            b"let f = function(x: Integer32,,): Integer32 { return x; };"):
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
            source.write_text("""
                let mark = function(n: Integer32): Integer32 { printLine(n); return n; };
                let f = function(a: Integer32, b: Integer32 = mark(10), c: Integer32 ?= mark(20)): Integer32 { return a + b + c; };
                printLine(f(1));
                printLine(f(1, c: mark(3)));
                printLine(f(b: mark(2), a: mark(1)));
                let g = function(a: Integer32 ?= mark(1), b: Integer32 ?= mark(2), c: Integer32 ?= 0): Integer32 { return a + b + c; };
                printLine(g(c: mark(3), a: mark(4)));
                printLine(g());
                let h = function(x: Integer32 | Null ?= mark(99)): Integer32 { if x == null { return -1; }; return x; };
                printLine(h(x: null));
                let Point = record { x: Integer32; y: Integer32; };
                let sum = function(point: Point = Point { x: 1, y: 2 }): Integer32 { return point.x + point.y; };
                printLine(sum());
                printLine(sum(point: Point { x: 10, y: 20 }));
                let Counter = class {
                    public let count: Integer32 = 5;
                    public let add = method(base: Integer32, extra: Integer32 ?= 100): Integer32 { return base + extra + this.count; };
                };
                let counter = Counter(count: 7);
                printLine(counter.count);
                printLine(counter.add(extra: 1, base: mark(3)));
                printLine(Counter().count);
                let Scaleable = interface { let scale: Method<Self> = method(value: Integer32, factor: Integer32 ?= 2): Integer32; };
                let Scaled = class @ Scaleable {
                    public let scale = method(value: Integer32, factor: Integer32 = 3): Integer32 { return value * factor; };
                };
                let scaled = Scaled();
                printLine(scaled.scale(5));
                printLine(scaled.scale(factor: 4, value: 5));
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(
                self.run_checked(program),
                b"10\n20\n31\n3\n14\n2\n1\n20\n23\n2\n3\n4\n9\n1\n2\n3\n-1\n3\n30\n7\n3\n11\n5\n15\n20\n",
            )

            compile_source = directory / "compile-named.schepf"
            compile_program = directory / "compile-named"
            compile_source.write_text("""
                let add = compile function(a: Integer32, b: Integer32 = 10, c: Integer32 ?= 100): Integer32 { return a + b + c; };
                let r1 = compile add(1);
                let r2 = compile add(c: 3, a: 1);
                let r3 = compile add(1, 2);
                printLine(r1);
                printLine(r2);
                printLine(r3);
            """)
            self.run_checked(compiler, "-o", compile_program, compile_source)
            self.assertEqual(self.run_checked(compile_program), b"111\n14\n103\n")

            invalid = (
                b"let f = function(a: Integer32, b: Integer32): Integer32 { return a; }; printLine(f(1, z: 2));",
                b"let f = function(a: Integer32, b: Integer32): Integer32 { return a; }; printLine(f(a: 1, a: 2));",
                b"let f = function(a: Integer32, b: Integer32): Integer32 { return a; }; printLine(f(b: 2, 1, 3));",
                b"let f = function(a: Integer32, b: Integer32): Integer32 { return a; }; printLine(f(1));",
                b"let f = function(a: Integer32 ?= 1, b: Integer32): Integer32 { return a; };",
                b"let f = function(a: Integer32, b: Integer32 ?= a): Integer32 { return b; };",
                b"let f = function(a: Integer32 ?= b, b: Integer32 ?= a): Integer32 { return a + b; };",
                b"let S = interface { let scale: Method<Self> = method(value: Integer32, factor: Integer32 ?= 2): Integer32; }; let C = class @ S { public let scale = method(value: Integer32, factor: Integer32): Integer32 { return value; }; };",
                b"let add = compile function(a: Integer32): Integer32 { return a; }; let r = compile add(z: 1);",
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
            source.write_text("""
                let select = function(text: String ! ReadError, InvalidUTF8Error ?= inputLine()): String ! ReadError, InvalidUTF8Error { return text; };
                let omitted = select();
                assert omitted is String ! InvalidUTF8Error, ReadError handle quit 6;
                let shown = omitted handle (_: InvalidUTF8Error) quit 10 handle (_: ReadError) quit 11;
                printLine(shown) handle quit 6;
                let explicit = select(text: "given");
                let shownExplicit = explicit handle quit 12;
                printLine(shownExplicit) handle quit 6;
            """)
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
            source.write_text("""
                let outer = 3;
                let result: Integer32 = scope outer {
                    scope named inner { yield outer to outer; };
                    yield "unreachable";
                };
                let local = scope named outer { yield 5 to outer; };
                printLine(result) handle quit 9;
                printLine(local) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"3\n5\n")

            for invalid in (
                b"scope a { yield 1 to unknown; };",
                b"scope a { scope named a { yield 1; }; };",
                b"scope a { while true named a { break; }; };",
                b"while true named a { scope a { yield 1; }; break; };",
                b"while true named a { yield 1 to a; };",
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
            source.write_text("""
                let value: Byte = compile scope named outer {
                    while true {
                        match 1 {
                            1 { scope inner { yield 255 to outer; }; },
                            otherwise,
                        };
                        break;
                    };
                    yield 0;
                };
                let local = compile scope outer { yield 7 to outer; };
                printLine(value) handle quit 9;
                printLine(local) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"255\n7\n")
            for invalid in (
                b"let value = compile scope a { yield 1 to missing; };",
                b"let value = compile scope a { scope a { yield 1; }; };",
                b"let value = compile scope a { while true named a { break; }; };",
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
            source.write_text("""
                let line = inputLine() handle;
                let present = line !== null;
                let value = match present named chosen {
                    true { scope inner { yield 7 to chosen; }; },
                    false then 8,
                };
                let classified = match getType(line) named chosen {
                    String { scope named inner { yield 9 to chosen; }; },
                    Null then 10,
                };
                printLine(value) handle quit 4;
                printLine(classified) handle quit 4;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"text\n"), b"7\n9\n")
            self.assertEqual(self.run_checked(program, input=b"\xff\n"), b"8\n10\n")
            for invalid in (
                b"scope same { match 1 named same { otherwise, }; };",
                b"match 1 named chosen { otherwise { continue to chosen; }, };",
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
            source.write_text("""
                let value: Byte = compile match 1 named chosen {
                    1 { scope inner { yield 255 to chosen; }; },
                    otherwise 0,
                };
                let result = compile scope outer {
                    match getType(let item = 7) named chosen {
                        Integer32 { yield item to outer; },
                    };
                    yield 0;
                };
                printLine(value) handle quit 9;
                printLine(result) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"255\n7\n")
            invalid = b"let x = compile scope a { match 1 named a { otherwise, }; };"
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
            source.write_text("""
                let read = function(): Integer32 | Null ! ReadError {
                    return readByte();
                };
                let state: (Integer32 | Null) ! ReadError = read();
                printLine((state handle quit 7) ?? 42) handle quit 8;
            """)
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
            source.write_text("""
                let read = function(): Byte | Null ! ReadError {
                    return io::stdin().readByte();
                };
                let forward = function(value: (Byte | Null) ! ReadError): Byte | Null ! ReadError {
                    return value;
                };
                let raw: (Byte | Null) ! ReadError = read();
                let value = forward(raw) handle quit 7;
                io::stdout().writeByte(value ?? 42u8) handle quit 8;
            """)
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
            source.write_text("""
                let byteResult = function(value: Byte | Null): Byte | Null ! ReadError {
                    return value;
                };
                let intResult = function(value: Integer32 | Null ! ReadError): Integer32 | Null ! ReadError {
                    return value;
                };
                let byte: Byte | Null = io::stdin().readByte() handle quit 7;
                let integer: Integer32 | Null = readByte() handle quit 7;
                let widened: Byte | Null ! ReadError = byte;
                io::stdout().writeByte((widened handle quit 8) ?? 42u8) handle quit 9;
                io::stdout().writeByte((byteResult(byte) handle quit 8) ?? 42u8) handle quit 9;
                printLine((intResult(integer) handle quit 8) ?? 42) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"\xffA"), b"\xff\xff65\n")
            self.assertEqual(self.run_checked(program, input=b""), b"**42\n")
            invalid = b"let n: Integer32 | Null = 1; let result: Byte | Null ! ReadError = n;"
            result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout), (1, b""))

    def test_core1_read_error_type_check_preserves_read_defect(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "read-error-type.schepf"
            program = directory / "read-error-type"
            source.write_text("""
                let result = io::stdin().readByte();
                assert result is Byte | Null ! ReadError handle quit 6;
                assert result !is ReadError handle quit 7;
                assert (ReadError is ReadError) handle quit 8;
                assert (compile (1 !is ReadError)) handle quit 9;
                let value = result handle (_: ReadError) quit 10;
                io::stdout().writeByte(value ?? 42u8) handle quit 11;
            """)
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
            source.write_text("""
                let read = function(): String ! ReadError, InvalidUTF8Error {
                    return inputLine();
                };
                let result = read();
                assert result is String ! InvalidUTF8Error, ReadError handle quit 6;
                assert result !is InvalidUTF8Error handle quit 7;
                assert (InvalidUTF8Error !is ReadError) handle quit 8;
                assert (compile (InvalidUTF8Error is InvalidUTF8Error)) handle quit 9;
                let line = result handle (_: InvalidUTF8Error) quit 10
                    handle (_: ReadError) quit 11;
                print(line) handle quit 12;
            """)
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
            source.write_text("""
                let forward = function(error: WriteError): WriteError { return error; };
                let result: Null ! WriteError = print("ok");
                assert result is Null ! WriteError handle quit 6;
                assert result !is WriteError handle quit 7;
                assert (compile (WriteError !is ReadError)) handle quit 8;
                result handle (error: WriteError) {
                    let saved: WriteError = forward(error);
                    assert saved is WriteError handle quit 9;
                    let code: Integer32 | Null = match getType(saved) { WriteError then saved.code, };
                    printLine(code, stream: io::stderr()) handle quit 11;
                    quit 10;
                };
            """)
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
            source.write_text("""
                assert Integer32 is (Integer32 ! ReadError) handle quit 6;
                assert Null is (Null ! ScopeExit<CloseError>) handle quit 7;
                assert ReadError !is (Integer32 ! ReadError) handle quit 8;
                assert (compile (Byte is (Byte | Null ! ReadError))) handle quit 9;
                assert (compile (Integer32 !is (Byte | Null ! ReadError))) handle quit 10;
                assert (42 !is (Integer32 ! ReadError)) handle quit 11;
                let line: String | Null = inputLine() handle;
                let kind = getType(line);
                assert kind is (String | Null ! ReadError, InvalidUTF8Error) handle quit 12;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"ok\n"), b"")
            self.assertEqual(self.run_checked(program, input=b"\xff\n"), b"")

    def test_type_diagnostics_report_expected_and_actual_types(self):
        with tempfile.TemporaryDirectory() as temp:
            compiler = Path(temp) / "schc"
            self.link_bootstrap(compiler)
            for source, diagnostic in (
                (b"let number: Integer32 = true;", b"expected Integer32, got Boolean"),
                (b"let byte: Byte | Null = true;", b"expected Byte | Null, got Boolean"),
                (b"let number: Integer32 = 1u8;", b"expected Integer32, got Byte"),
                (b"let byte: Byte | Null = compile +1i32;", b"expected Byte | Null, got Integer32"),
                (b"let read = function(): String ! ReadError { return true; };",
                 b"expected String ! ReadError, got Boolean"),
                (b"let get = function(): Byte { return false; };", b"expected Byte, got Boolean"),
                (b"let n: Integer32 = compile true;", b"expected Integer32, got Boolean"),
                (b"let a: Byte = 1; let b = a - 2i32;", b"operand types Byte and Integer32"),
                (b"let n = compile true / 2;", b"operand types Boolean and Integer32"),
                (b"let A = record { n: Integer32; }; let B = record { n: Integer32; }; "
                 b"let get = function(): A { return B { n: 1 }; };", b"expected A, got B"),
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
            source.write_text("""
                let result = File::open("input.txt");
                let errorType = OpenError;
                assert result !is OpenError handle quit 1;
                assert result !is errorType handle quit 2;
            """)
            self.run_checked(compiler, "-o", program, source)
            for exists in (False, True):
                with self.subTest(exists=exists):
                    if exists:
                        (directory / "input.txt").write_bytes(b"A")
                    result = subprocess.run([program], cwd=directory, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"", b""))

            copied = subprocess.run(
                [compiler], input=b'let result = File::open("input.txt"); let copy = result;',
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
            source.write_text("""
                let forward = function(error: ReadError): ReadError { return error; };
                let read = function(): String ! ReadError, InvalidUTF8Error {
                    return inputLine();
                };
                let line = read() handle (error: ReadError) {
                    let saved: ReadError = forward(error);
                    let code: Integer32 | Null = match getType(saved) { ReadError then saved.code, };
                    printLine(code, stream: io::stderr()) handle quit 2;
                    yield "read failure";
                } handle (_: InvalidUTF8Error) "invalid UTF-8";
                print(line) handle quit 3;
            """)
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
            source.write_text("""
                hold values = rangeTo(2147483647);
                let first = for i: Integer32 in values { break i; };
                let second = for i in values { break i; };
                printLine(first);
                printLine(second);
                hold independent = values;
                printLine(for i in independent { break i; });
                printLine(for i in values { break i; });
                scope { independent = range(9, 10); };
                printLine(for i in independent { break i; });

                for i in range(5, 0, step: -2) { printLine(i); };
                for i in inclusiveRange(2147483646, 2147483647, step: 2) { printLine(i); };
                for i in inclusiveRange(-2147483647, -2147483648, step: -2) { printLine(i); };
                for rangeTo(4, step: 0) do quit 10;
                for rangeTo(2) do;
                let done = for inclusiveRangeTo(2) {};
                printLine(done);
                let jumped = for i in rangeTo(3) named outer {
                    for j in rangeTo(3) {
                        if j === 0 { continue; };
                        if i === 0 { continue to outer; };
                        break j to outer;
                    };
                };
                printLine(jumped);

                let computed = compile scope {
                    hold digits = rangeTo(2147483647);
                    for digits { break; };
                    hold copied = digits;
                    for copied { break; };
                    for digit: Integer32 in digits { yield digit; };
                    yield 99;
                };
                printLine(computed);
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, timeout=10),
                             b"0\n1\n2\n2\n9\n5\n3\n1\n2147483646\n-2147483647\nnull\n1\n1\n")

    def test_core1_range_loops_require_mutable_iterators_and_matching_element_types(self):
        with tempfile.TemporaryDirectory() as temp:
            compiler = Path(temp) / "schc"
            self.link_bootstrap(compiler)
            for source, diagnostic in (
                (b"let r = rangeTo(3); for r do;", b"requires a mutable binding"),
                (b"let result = compile scope { let r = rangeTo(3); for r do; yield 1; };",
                 b"requires a mutable binding"),
                (b"for value: Byte in rangeTo(0) {};", b"expected Byte, got Integer32"),
                (b"let result = compile scope { for value: Byte in rangeTo(0) {}; yield 1; };",
                 b"expected Byte, got Integer32"),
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
            source.write_text("""
                let result = compile scope {
                    hold text = "가👩‍💻나";
                    let original = text;
                    let inserted = (text[-2] = "é!") !! "bad";
                    let deleted = (text[1] = "") !! "bad";
                    let failure = (text[99] = "missing") handle (e: IndexError) {
                        if e is IndexError { yield "index"; };
                        yield "bad";
                    };
                    yield [text, original, inserted, deleted, failure, text[::-1]];
                };
                for text in result { printLine(text); };
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), "가‍é!나\n가👩‍💻나\né!\n\nindex\n나!é‍가\n".encode())
            for invalid in (
                b'let r = compile scope { let text = "a"; text[0] = "b"; yield text; };',
                b'let r = compile scope { hold text = "a"; text[0] = 1; yield text; };',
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
            source.write_text("""
                let stride = compile 2;
                let values = [10, 20, 30, 40];
                let copy = values;
                let wrapped = copy[3:2:stride];
                let result: Integer32 = wrapped[-1];
                printLine(result);
                let reversed: String = ["가", "나"][::-1][0];
                printLine(reversed);
                let saved = compile [1, 2, 3];
                let edge: Integer32 = saved[-1:99][0];
                printLine(edge);
                let empty = values[::0];
                printLine(empty[0] !! 7);
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), "20\n나\n3\n7\n".encode())
            for invalid in (
                b"let value: Integer32 = [1][::0][0];",
                b"let value: Integer32 = [1][1:1][0];",
                b"hold step = compile 1; step = 0; let value: Integer32 = [1][::step][0];",
            ):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"got Integer32 ! EmptyListError", result.stderr)

    def test_core1_nullable_list_checks_narrow_and_coalesce_without_consuming_empty(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "nullable-list-checks.schepf"
            program = directory / "nullable-list-checks"
            source.write_text("""
                let args = process::args() !! quit 8;
                let fallback = function(): List<Integer32> {
                    printLine(9);
                    return [5];
                };
                let values: List<Integer32> | Null = if args.length > 0 then [] else null;
                let selected = values ?? fallback();
                printLine(selected.length);
                printLine(values !== null && values.length === 0);
                if null == values { printLine(-1); } else { printLine(values.length); };
                let now: List<Integer32> = [];
                printLine(now === null);
                let checked = compile scope {
                    let optional: List<Integer32> | Null = null;
                    let replacement = optional ?? [7];
                    yield optional === null && replacement[0] === 7;
                };
                printLine(checked);
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"9\n1\nfalse\n-1\nfalse\ntrue\n")
            self.assertEqual(self.run_checked(program, "present"), b"0\ntrue\n0\nfalse\ntrue\n")
            invalid = b"let x = compile scope { let empty: List<Integer32> = []; yield empty[0] ?? 2; };"
            result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout), (1, b""))
            self.assertIn(b"error:", result.stderr)

    def test_core1_match_get_type_dispatches_nullable_and_nested_lists(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "list-type-match.schepf"
            program = directory / "list-type-match"
            source.write_text("""
                let rows: List<List<Integer32>> = [[1], [2, 3]];
                let count = match getType(rows) {
                    List<List<Integer32>> then rows.length,
                };
                printLine(count);
                let seen = compile scope {
                    let maybe: List<Byte> | Null = [];
                    yield match getType(maybe) {
                        List<Byte> then maybe.length,
                        Null then -1,
                    };
                };
                printLine(seen);
                let texts = process::args() !! quit 1;
                let answer: List<Integer32> | Null = if texts.length > 0 then [10, 20] else null;
                match getType(answer) {
                    List<Integer32> { printLine(answer.length); },
                    Null then printLine(-1),
                };
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"2\n0\n-1\n")
            self.assertEqual(self.run_checked(program, "present"), b"2\n0\n2\n")
            for invalid in (
                b"let rows = [[1]]; match getType(rows) { List<List<Byte>> then 0, };",
                b"let a: List<Byte> | Null = null; match getType(a) { List<Byte> then 0, };",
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
            source.write_text("""
                let actual = List<List<Integer32>>;
                let groups: List<List<Integer32>> = [[], [1, 2]];
                printLine(groups is List<List<Integer32>>);
                printLine(groups !is List<List<Byte>>);
                printLine(groups is actual);
                printLine(getType(groups) === actual);
                printLine(getType(groups) is (List<List<Integer32>> ! EmptyListError));
                let check = compile scope {
                    let inferred = [[true]];
                    yield getType(inferred) === List<List<Boolean>>;
                };
                printLine(check);
                let empty: List<Integer32> = [];
                let unknown = empty[0];
                printLine(unknown is (Integer32 ! EmptyListError));
                printLine(unknown !is EmptyListError);
                let input = process::args();
                printLine(input is (List<String> ! InvalidUTF8Error));
                let List = 3;
                printLine(List < 4);
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"true\n" * 10)
            for invalid in (b"let t = getType(process::args());",
                            b"let t = compile scope { let empty: List<Byte> = []; yield getType(empty[0]); };"):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"error:", result.stderr)

    def test_core1_nested_list_assignment_replaces_a_whole_inner_list(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "nested-list-update.schepf"
            program = directory / "nested-list-update"
            source.write_text("""
                hold rows: *List<List<Integer32>> = [[1], [2, 3]];
                let original = rows;
                let replacement = (rows[-3] = [7, 8]) !! quit 1;
                printLine(replacement.length);
                for value in rows[1] !! quit 2 { printLine(value); };
                for value in original[1] !! quit 4 { printLine(value); };
                hold empty: *List<List<Integer32>> = [];
                let fallback = (empty[0] = []) !! [9];
                printLine(fallback[0] !! quit 3);
                printLine(empty.length);
                let folded = compile scope {
                    hold values: *List<List<Boolean>> = [[true], [true, true]];
                    let copy = values;
                    let stored: List<Boolean> = values[0] = [false];
                    yield [stored, values[0], copy[0]];
                };
                for group in folded {
                    for flag in group { printLine(flag); };
                };
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"2\n7\n8\n2\n3\n9\n0\nfalse\nfalse\ntrue\n")
            for invalid in (b"let rows = [[1]]; rows[0] = [2];",
                            b'hold rows = [[1]]; rows[0] = ["wrong"];'):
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
            source.write_text("""
                let source: List<List<List<List<Integer32>>>> = compile [[], [[[], [5, 6]]]];
                let outer: List<List<List<Integer32>>> = source[1];
                let middle = outer[0] !! quit 1;
                let row = middle[1] !! quit 2;
                for number in row { printLine(number); };
                let forward = function(values: List<List<List<Boolean>>>): List<List<Boolean>> ! EmptyListError {
                    return values[0];
                };
                let flagRows = forward([[[], [true]]]) !! quit 3;
                for flags in flagRows {
                    for flag in flags { printLine(flag); };
                };
                let shift = 32 >> 2;
                printLine(shift);
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"5\n6\ntrue\n8\n")
            for invalid in (
                b"let values: List<List<Integer32>>> = [];",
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
            source.write_text("""
                let count = function(groups: List<List<Integer32>>): Integer32 {
                    hold total = 0;
                    for group: List<Integer32> in groups {
                        for item in group { total = total + item; };
                    };
                    return total;
                };
                let groups: List<List<Integer32>> = [[], [1, 2], [3]];
                printLine(count(groups[::-1]));
                printLine(count([[], [7]]));
                let selected: List<Integer32> = groups[-3];
                printLine(selected.length);
                let empty: List<List<Integer32>> = [];
                let read = function(values: List<List<Integer32>>): List<Integer32> ! EmptyListError {
                    return values[0];
                };
                let fallback: List<Integer32> = read(empty) !! [8];
                printLine(fallback[0] !! quit 1);
                let source: List<List<String>> = compile [[], ["가", "나"]];
                for row in source {
                    for text in row { printLine(text); };
                };
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), "6\n7\n0\n8\n가\n나\n".encode())
            mismatch = b'let groups: List<List<Integer32>> = [["text"]];'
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
            source.write_text("""
                let select = function(items: List<Byte>, index: Integer32): Byte ! EmptyListError {
                    return items[index];
                };
                hold octets: *List<Byte> = [0, 255];
                let copy = octets;
                printLine((octets[-3] = 128) !! quit 1);
                printLine(select(copy, -1) !! quit 2);
                printLine(select([], 4) !! 9u8);
                for value: Byte in octets[::-1] { printLine(value); };
                let flags: List<Boolean> = compile scope {
                    hold values = [true, false];
                    let stored: Boolean = values[-1] = true;
                    yield [values[1], stored, false][::-1];
                };
                for flag: Boolean in flags { printLine(flag); };
                let absent: List<Boolean> = [];
                let fallback: Boolean ! EmptyListError = absent[0];
                printLine(fallback !! false);
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"128\n255\n9\n128\n0\nfalse\ntrue\ntrue\nfalse\n")
            for invalid, diagnostic in (
                (b"let octets: List<Byte> = [256];", b"outside the Byte range"),
                (b"let flags: List<Boolean> = [1];", b"expected Boolean, got Integer32"),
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
            source.write_text("""
                let number: Integer32 = compile [10, 20][-1];
                let word: String = compile ["하나", "둘"][3];
                let data: Bytes = compile [b"xyz"][0];
                let stored: Integer32 = compile scope {
                    hold values = [1];
                    let result: Integer32 = values[0] = 19;
                    yield result + values[0];
                };
                let recovered = compile scope {
                    hold values: *List<Integer32> = [1];
                    values = [];
                    yield (values[0] = 99) !! 7;
                };
                let forwarded: Integer32 ! EmptyListError = compile [42][0];
                printLine(number);
                printLine(word);
                printLine(data.length);
                printLine(stored);
                printLine(recovered);
                printLine(forwarded !! quit 1);
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), "20\n둘\n3\n38\n7\n42\n".encode())
            invalid = b"let x: Integer32 = compile scope { let v: List<Integer32> = []; yield v[0]; };"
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
            source.write_text("""
                let predefined = compile [8, 9];
                let fromConstant = function(): Integer32 { return predefined[-1]; };
                let direct: Integer32 = [10, 20][-1];
                let original = ["가", "나"];
                let alias = original;
                let word: String = alias[2];
                let compiled: List<Bytes> = compile [b"abc"];
                let raw: Bytes = compiled[0];
                printLine(fromConstant());
                printLine(direct);
                printLine(word);
                printLine(raw.length);
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), "9\n20\n가\n3\n".encode())
            for invalid in (
                b"let items: List<Integer32> = []; let x: Integer32 = items[0];",
                b"hold items = [1]; items = []; let x: Integer32 = items[0];",
                b"let items = [1]; let items: List<Integer32> = []; let x: Integer32 = items[0];",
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
            source.write_text("""
                let result = compile scope {
                    hold values: *List<Integer32> = [10, 20, 30];
                    let copy = values;
                    let reversed = values[::-1];
                    hold order = 0;
                    let stored = (values[scope { order = 1; yield -4; }] =
                        scope { order = order * 10 + 2; yield 77; }) !! 0;
                    hold empty: *List<Integer32> = [];
                    let fallback = (empty[4] = scope { order = order * 10 + 3; yield 9; })
                        handle (_: EmptyListError) { yield -1; };
                    yield [stored, values[2] !! 0, copy[2] !! 0, reversed[0] !! 0,
                           fallback, empty.length, order];
                };
                for value in result { printLine(value); };
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"77\n77\n30\n30\n-1\n0\n123\n")
            for invalid in (
                b"let r = compile scope { let x = [1]; x[0] = 2; yield x; };",
                b'let r = compile scope { hold x = [1]; x[0] = "wrong"; yield x; };',
            ):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"error:", result.stderr)

    def test_core1_compile_string_slices_preserve_decoded_scalars(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "compile-string-slice.schepf"
            program = directory / "compile-string-slice"
            source.write_text(r"""
                let reversed = compile "가👩‍💻é"[::-1];
                let wrapped = compile "가나다라"[3:2:2];
                let escaped = compile "a\"\\\n"[::-1];
                let short = compile "가나다"[::-2147483648];
                let empty = compile "abc"[::0];
                let proof = compile scope {
                    let sliced = "가👩‍💻é"[1:-1:2];
                    assert sliced === "👩💻" handle { yield 91; };
                    let first = sliced[0] !! "bad";
                    let selected = for item in sliced { break item; };
                    yield first === selected && sliced.length === 2;
                };
                printLine(reversed);
                printLine(wrapped);
                printLine(escaped.length);
                printLine(escaped);
                printLine(short);
                printLine(empty.length);
                printLine(proof);
                printLine((reversed[0] !! quit 1));
            """)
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
            source.write_text("""
                let reversed = compile [10, 20, 30, 40][::-1];
                let wrapped = compile ["a", "b", "c", "d"][3:2:2];
                let subset = compile [b"ab", b"c", b"def"][-2:99][::-1];
                let one = compile [10, 20, 30][::-2147483648];
                let zero = compile [10, 20, 30][-99:99:0];
                let typedEmpty: List<String> = compile [][::-1];
                let runtimeEmpty: List<String> = [][::-1];
                for number in reversed { printLine(number); };
                for word in wrapped { printLine(word); };
                for bytes in subset { printLine(bytes.length); };
                for number in one { printLine(number); };
                printLine(zero.length);
                printLine(typedEmpty.length);
                printLine(runtimeEmpty.length);
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"40\n30\n20\n10\nd\nb\n3\n1\n30\n0\n0\n0\n")
            invalid = b"let items = compile [1, 2][true:];"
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
            source.write_text("""
                let sum = compile scope {
                    let numbers = [10, 20, 30];
                    hold total: *Integer32 = numbers[-4] !! 0;
                    for item: Integer32 in numbers { total = total + item; };
                    yield total + numbers.length;
                };
                let text: List<String> = compile ["한", "é"];
                let raw: List<Bytes> = compile [b"ab", b"c"];
                let missing = compile scope {
                    let empty: List<Integer32> = [];
                    yield empty[0] handle (_: EmptyListError) { yield 42; };
                };
                let stored = compile scope {
                    let empty: List<Integer32> = [];
                    yield empty[0];
                };
                printLine(sum);
                for word in text { printLine(word); };
                printLine((raw[0] !! quit 1).length);
                printLine(missing);
                printLine(stored !! 9);
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), "93\n한\né\n2\n42\n9\n".encode())
            for invalid in (b"let x = compile [];", b'let x: List<Integer32> = compile ["text"];'):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))
                self.assertIn(b"error:", result.stderr)

    def test_core1_integer_list_assignment_returns_value_and_preserves_copies(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "integer-list-update.schepf"
            program = directory / "integer-list-update"
            source.write_text("""
                let index = function(): Integer32 { printLine(1); return -4; };
                let value = function(): Integer32 { printLine(2); return 77; };
                hold items: *List<Integer32> = [10, 20, 30];
                let copy = items;
                let reversed = items[::-1];
                let stored = (items[index()] = value()) !! quit 1;
                printLine(stored);
                printLine(items[2] !! quit 2);
                printLine(copy[2] !! quit 3);
                printLine(reversed[0] !! quit 4);
                hold empty: *List<Integer32> = [];
                let fallback = (empty[1] = 11) handle (_: EmptyListError) { yield -1; };
                printLine(fallback);
                printLine(empty.length);
                for number in items {
                    if number === 10 { (items[1] = 55) !! quit 5; };
                    printLine(number);
                };
                printLine(items[1] !! quit 6);
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"1\n2\n77\n77\n30\n30\n-1\n0\n10\n20\n77\n55\n")
            for invalid in (b"let list = [1]; list[0] = 2;",
                            b'hold list = [1]; list[0] = "wrong";'):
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
            source.write_text("""
                let pick = function(items: List<Integer32>, index: Integer32): Integer32 ! EmptyListError {
                    return items[index];
                };
                let values: List<Integer32> = [10, -20, 30,];
                for value: Integer32 in values[::-1] { printLine(value); };
                printLine(pick(values, -4) !! quit 1);
                printLine(pick([], 0) !! 42);
                if values.length > 0 { printLine(values[4]); };
                let promoted = function(): Integer32 ! EmptyListError { return -7; };
                printLine(promoted() !! quit 2);
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"30\n-20\n10\n30\n42\n-20\n-7\n")
            result = subprocess.run([compiler], input=b'let values: List<Integer32> = ["text"];',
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
            source.write_text("""
                let size = function(values: List<String>): Integer32 {
                    return values.length;
                };
                let tag = function(value: String): String {
                    printLine(value);
                    return value;
                };
                let letters = [tag("가"), tag("나"),];
                for text in letters[::-1] { printLine(text); };
                let raw: List<Bytes> = [b"a", b"bc"];
                printLine((raw[3] !! quit 1).length);
                printLine(size([]));
                let empty: List<String> = [];
                printLine(empty[0] !! "empty");
                let fallback: List<String> ! InvalidUTF8Error = ["safe"];
                for item in fallback !! quit 2 { printLine(item); };
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), "가\n나\n나\n가\n2\n0\nempty\nsafe\n".encode())
            for invalid, diagnostic in (
                (b"let x = [];", b"type mismatch"),
                (b'let x: List<Bytes> = ["text"];', b"expected Bytes, got String"),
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
            source.write_text("""
                let reverse = function(items: List<Bytes>): List<Bytes> {
                    return items[::-1];
                };
                let acquire = function(): List<String> ! InvalidUTF8Error {
                    return process::args();
                };
                let forward = function(items: List<String> ! InvalidUTF8Error): List<String> ! InvalidUTF8Error {
                    return items;
                };
                let raw: List<Bytes> = reverse(process::argsBytes());
                for arg in raw { printLine(arg.length); };
                let outcome: List<String> ! InvalidUTF8Error = forward(acquire());
                hold args: *List<String> = outcome handle (e: InvalidUTF8Error) {
                    printLine(e.argumentIndex ?? -1);
                    quit 7;
                };
                args = args[::-1];
                for arg in args { printLine(arg); };
                let clean = forward(args) !! quit 9;
                printLine(clean.length);
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"0\n")
            self.assertEqual(self.run_checked(program, "a", "한"), "3\n1\n한\na\n2\n".encode())
            result = subprocess.run([bytes(program), b"a", bytes([255])], capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (7, b"1\n1\n1\n", b""))

            source.write_text("""
                let unused = function(items: List<String>): List<String> { return items[::-1]; };
            """)
            self.run_checked(compiler, "-o", program, source)
            mismatch = b'let args: List<String> = process::argsBytes();'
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
            source.write_text("""
                let args = process::args() !! quit 8;
                let backward = args[::-1];
                printLine(backward.length);
                for argument in backward { printLine(argument); };
                for argument in args[3:2:2] { printLine(argument); };
                for argument in args[1:3:-1] { printLine(argument); };
                printLine(backward[-2:99][0] !! "empty");
                printLine(args[::0].length);
                let raw = process::argv()[1:][::-2];
                for argument in raw { printLine(argument.length); };
                printLine((raw[-1] handle (_: EmptyListError) { yield b""; }).length);
            """)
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
            source.write_text("""
                let minimum = compile 1 + 1;
                let args = process::args() !! quit 8;
                if args.length === 0x2 {
                    printLine(args[0]);
                };
                if 0b10 <= args.length {
                    printLine(args[-1]);
                };
                assert args.length !< minimum handle quit 0;
                printLine(args[0]);
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"")
            self.assertEqual(self.run_checked(program, "one", "two"), b"one\ntwo\none\n")
            self.assertEqual(self.run_checked(program, "one", "two", "three"), b"three\none\n")

            for invalid in (
                b"let args = process::argsBytes(); if args.length > -1 { let x: Bytes = args[0]; };",
                b"let args = process::argsBytes(); if args.length !== 0x2 { let x: Bytes = args[0]; };",
                b"let args = process::argsBytes(); hold n = compile 1; n = 0; "
                b"if args.length >= n { let x: Bytes = args[0]; };",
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
            source.write_text("""
                let args = process::args() !! quit 8;
                let raw = process::argsBytes();
                if args.length > 0 && args[0].length > 0 {
                    printLine(args[-1]);
                };
                while 1 <= raw.length {
                    printLine(raw[0].length);
                    break;
                };
                if 0 === args.length { quit 0; };
                printLine(args[0]);
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"")
            self.assertEqual(self.run_checked(program, "abc", "def"), b"def\n3\nabc\n")

            for invalid in (
                b"let args = process::argsBytes(); if args.length === 0 { let x: Bytes = args[0]; };",
                b"hold args = process::argsBytes(); if args.length > 0 { let x: Bytes = args[0]; };",
                b"let args = process::argsBytes(); if args.length > 0 {}; let x: Bytes = args[0];",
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
            source.write_text("""
                let readRaw = function(index: Integer32): Bytes ! EmptyListError {
                    return process::argsBytes()[index];
                };
                let forward = function(arg: Bytes ! EmptyListError): Bytes ! EmptyListError {
                    return arg;
                };
                let readText = function(): String ! EmptyListError {
                    let args = process::args() !! quit 9;
                    return args[0];
                };
                let raw: Bytes ! EmptyListError = forward(readRaw(-1));
                let clean = raw handle (_: EmptyListError) { yield b"fallback"; };
                printLine(clean.length);
                hold text: *String ! EmptyListError = readText();
                printLine(text !! "fallback");
                text = "ready";
                printLine(text !! "wrong");
                printLine((forward(b"ok") !! quit 8).length);
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"8\nfallback\nready\n2\n")
            self.assertEqual(self.run_checked(program, "hello"), b"5\nhello\nready\n2\n")
            invalid = b'let f = function(): String ! EmptyListError { return "a"[0]; };'
            result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout), (1, b""))
            self.assertIn(b"expected String ! EmptyListError, got String ! IndexError", result.stderr)

    def test_core1_process_argument_lists_wrap_and_report_empty(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "process-index.schepf"
            program = directory / "process-index"
            source.write_text("""
                let argv = process::argv();
                let invocation = argv[argv.length] !! quit 9;
                for value in invocation { printLine(value); };
                let args = process::args() !! quit 8;
                let item = args[-5] handle (error: EmptyListError) {
                    assert error is EmptyListError handle quit 7;
                    yield "empty";
                };
                let raw = process::argsBytes()[4] handle (_: EmptyListError) { yield b""; };
                printLine(raw.length);
                printLine(item);
            """)
            self.run_checked(compiler, "-o", program, source)
            for arguments, expected in (
                ([b"a"], b"97\n0\nempty\n"),
                ([b"a", b"first", b"middle", "한".encode()], "97\n6\nmiddle\n".encode()),
            ):
                result = subprocess.run(arguments, executable=program, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, expected, b""))
            result = subprocess.run([compiler], input=b'let value: Bytes = process::argsBytes()[0];',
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
            source.write_text("""
                for raw in process::argv() {
                    for value in raw { printLine(value); };
                    printLine(-1);
                };
                let args = process::args() !! quit 9;
                printLine(args.length);
                quit 5;
            """)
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
            source.write_text("""
                let result = process::args();
                let args = result handle (error: InvalidUTF8Error) {
                    printLine(error.argumentIndex ?? -1);
                    printLine(error.byteOffset);
                    for raw in process::argsBytes() { printLine(raw.length); };
                    quit 7;
                };
                printLine(args.length);
                for argument: String in args {
                    printLine(argument.length);
                    printLine(argument);
                };
                let again = process::args() !! quit 8;
                printLine(again.length);
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"0\n0\n")
            self.assertEqual(self.run_checked(program, "--", "한", ""),
                             "3\n2\n--\n1\n한\n0\n\n3\n".encode())
            result = subprocess.run([bytes(program), b"ok", b"a" + bytes([255]), bytes([255])],
                                    capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (7, b"1\n1\n2\n2\n1\n", b""))

            source.write_text("""
                let line = inputLine() handle (error: InvalidUTF8Error) {
                    printLine(error.argumentIndex ?? -1);
                    printLine(error.byteOffset);
                    quit 0;
                };
                printLine(line !! quit 9);
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"a" + bytes([255]) + b"\n"), b"-1\n1\n")
            for invalid in (b"let args = compile process::args();",
                            b"for arg in process::args() {};"):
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
            source.write_text("""
                let all = process::argv();
                let args = process::argsBytes();
                printLine(all.length);
                printLine(args.length);
                for arg: Bytes in all {
                    for byte in arg { printLine(byte); };
                    printLine(-1);
                };
                for arg in args { printLine(arg.length); };
                for arg in process::argsBytes() { printLine(arg.length); };
            """)
            self.run_checked(compiler, "-o", program, source)
            for arguments, expected in (
                ([b"app"], b"1\n0\n97\n112\n112\n-1\n"),
                ([b"app", b"--", b"-x", b"", bytes([255]), b"--"],
                 b"6\n5\n97\n112\n112\n-1\n45\n45\n-1\n45\n120\n-1\n-1\n"
                 b"255\n-1\n45\n45\n-1\n2\n2\n0\n1\n2\n2\n2\n0\n1\n2\n"),
            ):
                result = subprocess.run(arguments, executable=program, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, expected, b""))
            for invalid in (b"let args = compile process::argv();",
                            b"let args = process::argsBytes(1);"):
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
            source.write_text(r"""
                let data = b"A\nZ";
                let first = for item: Byte in data { break item; };
                printLine(first);
                for item in data { printLine(item); };
                hold count = 0;
                for data do count = count + 1;
                for b"" do quit 9;
                printLine(count);
                let computed = compile scope {
                    hold last: *Byte = 0;
                    for item: Byte in b"XY" { last = item; };
                    yield last;
                };
                printLine(computed);
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"65\n65\n10\n90\n3\n89\n")
            invalid = subprocess.run(
                [compiler], input=b'for item: Integer32 in b"" {};',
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
            source.write_text("""
                let word = "é👩‍💻";
                let first = for scalar: String in word { break scalar; };
                printLine(first ?? "");
                for scalar in word {
                    assert scalar.length === 1 handle quit 1;
                    print(scalar) handle quit 2;
                    print("|") handle quit 2;
                };
                printLine();
                hold count = 0;
                for "" do quit 3;
                for word do count = count + 1;
                printLine(count);
                let text = inputLine() handle quit 4;
                for scalar in text { print(scalar) handle quit 5; };
                printLine(first ?? "");
            """)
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
            source.write_text("""
                let text = "가👩‍💻é";
                let start = 5;
                printLine(text[:]) handle quit 1;
                printLine(text[::-1]) handle quit 1;
                printLine(text[start::2]) handle quit 1;
                printLine(text[5:2:2]) handle quit 1;
                printLine(text[1:4:-2]) handle quit 1;
                printLine(text[-2:99]) handle quit 1;
                printLine(text[:-2:-1]) handle quit 1;
                printLine(text[2:2]) handle quit 1;
                printLine(text[::0]) handle quit 1;
                printLine(""[::-1]) handle quit 1;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program),
                             "가👩‍💻é\ńe💻‍👩가\ń\ń👩\n가e\né\ńe\n\n\n\n".encode())
            for invalid in (b'let x = "a"[true:];',
                            b'hold x = "a"; x[:] = "b";'):
                result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                self.assertEqual((result.returncode, result.stdout), (1, b""))

    def test_core1_string_indexing_preserves_scalars_and_exposes_index_error(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "string-index.schepf"
            program = directory / "string-index"
            source.write_text("""
                let pick = function(text: String, index: Integer32): String ! IndexError {
                    return text[index];
                };
                let text = "가👩‍💻é";
                let joined: String ! IndexError = pick(text, 2);
                assert joined !is IndexError handle quit 2;
                assert joined is (String ! IndexError) handle quit 2;
                printLine(joined !! quit 3) handle quit 4;
                printLine(pick(text, 5) !! quit 3) handle quit 4;
                let missing = pick(text, text.length) handle (error: IndexError) {
                    assert error is IndexError handle quit 5;
                    yield "end";
                };
                printLine(missing) handle quit 4;
                printLine(text[-1] !! "wrong") handle quit 4;
                printLine(text[-7] !! "negative") handle quit 4;
                printLine(""[0] !! "empty") handle quit 4;
                let line = inputLine() !! quit 6;
                printLine(line[1] !! "short") handle quit 4;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input="x한\n".encode()),
                             "‍\ń\nend\ń\nnegative\nempty\n한\n".encode())
            for invalid in (
                b'let s: String = "x"[0];',
                b'let s: String ! ReadError = "x"[0];',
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
            source.write_text("""
                hold text: *String = "가👩끝";
                let old = text;
                let written = (text[1] = "새🙂") !! quit 2;
                printLine(written) handle quit 1;
                printLine(text) handle quit 1;
                let removed = (text[-1] = "") !! quit 2;
                assert removed.length === 0 handle quit 3;
                printLine(text) handle quit 1;
                let recovered = (text[-4] = "bad") handle (_: IndexError) "preserved";
                printLine(recovered) handle quit 1;
                printLine(text) handle quit 1;
                printLine(old) handle quit 1;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program),
                             "새🙂\n가새🙂끝\n가새🙂\npreserved\n가새🙂\n가👩끝\n".encode())
            invalid = subprocess.run(
                [compiler], input=b'let text = "x"; text[0] = "y";',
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
            source.write_text(r"""
                let result = compile scope {
                    for scalar: String in "é👩‍💻" {
                        if scalar === "💻" && scalar.length === 1 {
                            for one in scalar { yield one; };
                        };
                    };
                    yield "";
                };
                let escaped = compile scope named escapedResult {
                    for scalar in "x\n" {
                        match scalar {
                            "\n" { yield scalar to escapedResult; },
                            otherwise,
                        };
                    };
                    yield "";
                };
                let count = compile scope {
                    hold count = 0;
                    for "" do count = count + 100;
                    for "é👩‍💻" do count = count + 1;
                    yield count;
                };
                printLine(result);
                print(escaped);
                printLine(count);
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), "💻\n\n5\n".encode())

    def test_core1_compile_string_indexing_and_recovery(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "compile-index.schepf"
            program = directory / "compile-index"
            source.write_text(r"""
                let scalar = compile ("가👩‍💻"[-3] !! "wrong");
                let recovered = compile scope {
                    let access: String ! IndexError = "é"[-3];
                    yield access handle (error: IndexError) {
                        yield if error is IndexError then "out" else "wrong";
                    };
                };
                let lateFailure = compile ""[0];
                let lateSuccess = compile "é"[1];
                printLine(scalar);
                printLine(recovered);
                printLine(lateFailure !! "empty");
                printLine(lateSuccess !! "wrong");
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), "👩\nout\nempty\ń\n".encode())

    def test_schc_driver_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "hello world.schepf"
            source.write_text("printLine(42);\n")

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
            broken.write_text("printLine(42)\n")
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
            source = b"""
                hold remaining = 3;
                while remaining > 0 do remaining = remaining - 1;
                printLine(remaining);
                let Counter = record { value: Integer32; };
                let step = function(counter: &*Counter): Boolean {
                    (*counter).value = (*counter).value + 1;
                    return (*counter).value < 3;
                };
                hold counter: *Counter = Counter { value: 0 };
                if step(&counter) then;
                if step(&counter);
                while step(&counter) do;
                while false;
                printLine(counter.value);

                printLine(if false then 0 else 17);
                printLine(if true then (if false then 18) else 19);
                printLine(if true then (if false then 20 else 21));
                printLine(if false then if true then 22);

                let Present = record { value: Integer32; };
                let Absent = record { reserved: Integer32; };
                let Choice = Present | Absent;
                let make = function(flag: Boolean): Choice {
                    if flag { return Present { value: 23 }; };
                    return Absent { reserved: 0 };
                };
                printLine(match getType(let choice = make(true)) {
                    Present then choice.value,
                    otherwise 24,
                });
                printLine(match getType(let choice = make(false)) {
                    Present then { yield choice.value; },
                    otherwise 25,
                });
                printLine(match getType(let choice = make(true)) {
                    Present then,
                    otherwise 26,
                });
                printLine(match getType(let choice = make(false)) {
                    Present { yield choice.value; },
                    otherwise,
                });
                printLine(compile match getType(let choice = make(false)) {
                    Present then choice.value,
                    otherwise 27,
                });
            """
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
                b"if true then if false then 1 else 2;",
                b"if true then if false then 1\nelse 2;",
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
            self.run_checked(compiler, "-o", program, ROOT / "examples/core1/copy-handle.schepf")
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
            source.write_text("""
                let value = io::stdin().readByte() handle (_: ReadError) {
                    let fallback: Byte = 65;
                    yield fallback;
                };
                if value == null { quit; };
                if null !== value {
                    io::stdout().writeByte(value) handle quit 8;
                };
            """)
            self.run_checked(compiler, "-o", program, source)
            eof = subprocess.run([program], input=b"", capture_output=True, timeout=30)
            self.assertEqual((eof.returncode, eof.stdout, eof.stderr), (0, b"", b""))
            with (directory / "bad-input").open("wb") as bad_input:
                recovered = subprocess.run(
                    [program], stdin=bad_input, capture_output=True, timeout=30,
                )
                self.assertEqual((recovered.returncode, recovered.stdout, recovered.stderr), (0, b"A", b""))

            source.write_text("""
                let write = function(output: &Writable): Null ! WriteError {
                    let byte: Byte = 65;
                    return output.writeByte(byte);
                };
                let forward = function(result: Null ! ReadError, WriteError): Null ! ReadError, WriteError {
                    return result;
                };
                let copyOne = function(input: &Readable, output: &Writable):
                        Null ! WriteError, ReadError {
                    input.readByte() handle (error: ReadError) { return error; };
                    return forward(write(output));
                };
                hold raw: *Null ! ReadError, WriteError = null;
                raw = null;
                raw = copyOne(io::stdin(), io::stdout());
                let result = forward(raw) handle (_: ReadError) {
                    yield null;
                };
                result handle (_: WriteError) quit 8;
                raw = null;
                raw handle quit 9;
            """)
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
                [compiler], input=b"""
                    let copy = function(): Null ! ReadError {
                        let value: Byte = 65;
                        return io::stdout().writeByte(value);
                    };
                """, capture_output=True, timeout=30,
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
            source.write_text("""
                let mark = function(value: Integer32): Integer32 {
                    printLine(value);
                    return value;
                };
                printLine((if true then mark(11)) ?? mark(90));
                printLine((if false then mark(91)) ?? mark(12));
                printLine(null ?? null ?? 13);
                printLine(false ?? false || true);
                printLine(compile (null ?? 14));
                printLine(compile (15 ?? (1 / 0)));
                hold value = 0;
                value = (if false then 1) ?? 16;
                printLine(value);
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"11\n11\n12\n12\n13\nfalse\n14\n15\n16\n")

            source.write_text("""
                let input = io::stdin().readByte() handle (_: ReadError) quit 9;
                let value: Byte = input ?? 65;
                io::stdout().writeByte(value) handle quit 8;
            """)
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

            source.write_text("""
                let byte = readByte() handle;
                printLine(byte);
                printLine(1 !! (1 / 0));
                printLine(compile (2 !! (1 / 0)));
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b""), b"null\n1\n2\n")
            with (directory / "bad-input").open("wb") as bad_input:
                recovered = subprocess.run(
                    [program], stdin=bad_input, capture_output=True, timeout=30,
                )
                self.assertEqual((recovered.returncode, recovered.stdout, recovered.stderr), (0, b"null\n1\n2\n", b""))

            source.write_text("""
                let byte: Byte = 65;
                io::stdout().writeByte(byte) !! null;
                writeErrorByte(82);
            """)
            self.run_checked(compiler, "-o", program, source)
            with source.open("rb") as bad_output:
                recovered = subprocess.run([program], stdout=bad_output, stderr=subprocess.PIPE, timeout=30)
                self.assertEqual((recovered.returncode, recovered.stderr), (0, b"R"))

            invalid = subprocess.run(
                [compiler], input=b"let byte = readByte() !! (_: ReadError) 65;",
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
            source.write_text(r"""
                printLine() handle quit 7;
                printLine("한글\0😎") handle quit 7;
                printLine(-2147483648) handle quit 7;
                printLine(if false then true) handle quit 7;
                printLine(false, stream: io::stderr()) handle quit 8;
                printLine(stream: io::stderr(), content: "named",) handle quit 8;
                printLine(stream: io::stderr(), "positional") handle quit 8;
                printLine(stream: io::stderr()) handle quit 8;
                scope {
                    let file = File::openWrite("lines.txt") handle quit 1;
                    printLine("file", file) handle quit 1;
                } handle quit 1;
            """)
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
                b'printLine(content: "x", content: "y");',
                b'printLine(stream: io::stdin());',
                b'printLine("x", unknown: io::stdout());',
                b'let result = compile printLine("x");',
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
            source.write_text(r"""
                print("한") handle quit 7;
                print("글\0") handle quit 7;
                print(42) handle quit 7;
                printLine() handle quit 7;
                print(stream: io::stderr(), content: false) handle quit 8;
                print("끝", io::stderr()) handle quit 8;
                scope {
                    let output = File::openWrite("text.bin") handle quit 1;
                    print(content: "file", stream: output) handle quit 1;
                } handle quit 1;
            """)
            self.run_checked(compiler, "-o", program, source)
            result = subprocess.run([program], cwd=directory, capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (0, "한글\x0042\n".encode(), "false끝".encode()))
            self.assertEqual((directory / "text.bin").read_bytes(), b"file")

            source.write_text('print("") handle quit 7; print("x") handle quit 8;\n')
            self.run_checked(compiler, "-o", program, source)
            with source.open("rb") as bad_output:
                failed = subprocess.run(
                    [program], stdout=bad_output, stderr=subprocess.PIPE, timeout=30,
                )
                self.assertEqual((failed.returncode, failed.stderr), (8, b""))

            for invalid in (b"print();", b"print(stream: io::stderr());"):
                with self.subTest(source=invalid):
                    rejected = subprocess.run(
                        [compiler], input=invalid, capture_output=True, timeout=30,
                    )
                    self.assertEqual((rejected.returncode, rejected.stdout), (1, b""))
                    self.assertIn(b"error:", rejected.stderr)

    def test_core1_input_line_shares_stream_position_and_handles_defects(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "line.schepf"
            program = directory / "line"
            source.write_text("""
                let first = inputLine()
                    handle (_: InvalidUTF8Error) "[invalid]"
                    handle (_: ReadError) quit 7;
                print(first) handle quit 8;
                let byte = io::stdin().readByte() handle quit 7;
                printLine(byte) handle quit 8;
                print(inputLine(stream: io::stdin()) !! "[fault]") handle quit 8;
                print(inputLine() handle quit 7) handle quit 8;
                print(inputLine() handle quit 7) handle quit 8;
            """)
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
                [compiler], input=b"inputLine(io::stdout());", capture_output=True, timeout=30,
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
            source.write_text("""
                let read = function(): String ! InvalidUTF8Error, ReadError {
                    return inputLine();
                };
                let recover = function(value: String ! ReadError, other: String): String {
                    return value !! other;
                };
                let line: String ! ReadError = read() handle (_: InvalidUTF8Error) "invalid";
                hold suffix: *String ! ReadError, InvalidUTF8Error;
                suffix = "!";
                print(recover(line, "unreadable")) handle quit 9;
                print(suffix !! "?") handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"hello\n"), b"hello\n!")
            self.assertEqual(self.run_checked(program, input=b"\xff\n"), b"invalid!")
            with (directory / "write-only").open("wb") as stream:
                result = subprocess.run([program], stdin=stream, capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"unreadable!", b""))

            for invalid in (
                b"let read = function(): String ! ReadError { return inputLine(); };",
                b"let line: String ! InvalidUTF8Error = inputLine();",
                b"let line: String ! ReadError, ReadError = inputLine();",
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
            source.write_text("""
                let first = inputLine() handle;
                print(first ?? "first-fault;") handle quit 9;
                let second = inputLine() handle {
                    print("handled;") handle quit 9;
                };
                print(second ?? "second-fault;") handle quit 9;
                let third = inputLine()
                    handle (_: ReadError) quit 7
                    handle (_: InvalidUTF8Error) null;
                print(third ?? "third-fault;") handle quit 9;
            """)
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
            source.write_text("""
                let first = inputLine() handle (_: InvalidUTF8Error);
                let resolvedFirst = first handle (_: ReadError) "first-read;";
                print(resolvedFirst ?? "first-null;") handle quit 9;
                let second = inputLine() handle (_: ReadError) { yield null; };
                let resolvedSecond = second handle (_: InvalidUTF8Error) "second-utf8;";
                print(resolvedSecond ?? "second-null;") handle quit 9;
            """)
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
            source.write_text("""
                let read = function(): (String | Null) ! ReadError {
                    return inputLine() handle (_: InvalidUTF8Error);
                };
                let recover = function(line: String | Null ! InvalidUTF8Error, ReadError,
                        fallback: String): String {
                    let filtered = line handle (_: InvalidUTF8Error) "utf8;";
                    return (filtered handle (_: ReadError) "read;") ?? fallback;
                };
                let line: (String | Null) ! ReadError = read();
                print(recover(line, "null;")) handle quit 9;
                print(recover(null, "constant;")) handle quit 9;
                print(recover(inputLine() handle, "handled;")) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"line\n"), b"line\nconstant;")
            self.assertEqual(self.run_checked(program, input=b"\xff\n\xff\n"),
                             b"null;constant;handled;")
            with (directory / "write-only").open("wb") as stream:
                result = subprocess.run([program], stdin=stream, capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (0, b"read;constant;handled;", b""))

            for invalid in (
                b"let read = function(): String ! ReadError "
                b"{ return inputLine() handle (_: InvalidUTF8Error); };",
                b"let line: (String | Null) ! ReadError = inputLine();",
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
            source.write_text("""
                let read = function(): (String | Null) {
                    return inputLine() handle;
                };
                let preserve = function(value: String | Null): String | Null {
                    if value == null { return null; };
                    return value;
                };
                let line: String | Null = read();
                hold updated: *String | Null = null;
                updated = preserve(line);
                print(updated ?? "fault;") handle quit 9;
                print(preserve("text;") ?? "?") handle quit 9;
                print(preserve(null) ?? "null;") handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"one\n"), b"one\ntext;null;")
            self.assertEqual(self.run_checked(program, input=b""), b"text;null;")
            self.assertEqual(self.run_checked(program, input=b"\xff\n"), b"fault;text;null;")

            for invalid in (
                b"let line: String | Null = inputLine();",
                b"let line: String | Null = 42;",
                b"let read = function(): String { return inputLine() handle; };",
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
            source.write_text("""
                let number = function(value: Integer32 | Null): (Integer32 | Null) { return value; };
                let flag = function(present: Boolean): Boolean | Null {
                    if present { return false; };
                    return null;
                };
                let flip = function(value: (Boolean | Null)): Boolean | Null {
                    return match getType(value) { Boolean then !value, Null then null, };
                };
                let byte = function(present: Boolean, value: Byte | Null): Byte | Null {
                    return if present then value else null;
                };
                let literalByte = function(): Byte | Null { return 255; };
                hold n: *Integer32 | Null;
                n = number(null);
                printLine(n) handle quit 9;
                n = number(0);
                printLine(n) handle quit 9;
                n = number(n);
                printLine(n ?? 42) handle quit 9;
                let yes: Boolean | Null = true;
                hold b: *(Boolean | Null) = flag(true);
                printLine(match getType(b) { Boolean then b, Null then true, }) handle quit 9;
                b = flag(false);
                printLine(b) handle quit 9;
                b = yes;
                printLine(b) handle quit 9;
                printLine(flip(b)) handle quit 9;
                printLine(flip(null)) handle quit 9;
                let max: Byte | Null = byte(true, 255);
                hold result: *Byte | Null = byte(false, 0);
                printLine(result) handle quit 9;
                result = max;
                printLine(result) handle quit 9;
                result = 0;
                printLine(match result { 0 then 8, null then 9, otherwise 7, }) handle quit 9;
                printLine(literalByte()) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"null\n0\n0\nfalse\nnull\ntrue\nfalse\nnull\nnull\n255\n8\n255\n")

            for invalid, diagnostic in (
                (b"let x: Byte | Null = 256;", b"outside the Byte range"),
                (b"hold x: *Integer32 | Null; printLine(x);", b"variable may be uninitialized"),
                (b"let x: Integer32 | Null = true;", b"type mismatch"),
                (b"let x: Integer32 = 7; let y: Byte | Null = x;", b"type mismatch"),
                (b"hold x: *Boolean | Null = true; x = 0;", b"type mismatch"),
                (b"let f = function(): Boolean | Null { return 1; };", b"type mismatch"),
                (b"let f = function(x: Boolean | Null): Null { return null; }; f(0);", b"type mismatch"),
                (b"let f = function(x: Integer32 | Null): Integer32 { return x; };", b"type mismatch"),
                (b"let R = record { x: Byte | Null; };", b"type mismatch"),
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
            source.write_text("""
                let number = compile function(x: Integer32 | Null): Integer32 | Null {
                    hold copy: *Integer32 | Null;
                    copy = x;
                    return copy;
                };
                let text = function(x: String | Null): String | Null { return x; };
                let numberOr = compile function(x: Integer32 | Null): Integer32 {
                    return x ?? (1 / 0);
                };
                let describe = compile function(x: Boolean | Null): Integer32 {
                    return match getType(x) {
                        Boolean then if x then 1 else 2,
                        Null then 3,
                    };
                };
                let absent: Integer32 | Null = compile number(null);
                let zero = compile number(0);
                let first = compile numberOr(zero);
                let second = compile (absent ?? 7);
                let empty = compile text("");
                let absentText = compile text(null);
                let textChecks = compile (empty === "" && absentText !== empty && absentText == null);
                let typeChecks = compile (getType(zero) == Integer32 && getType(absent) == Null);
                let valueCase = compile scope {
                    let flag: Boolean | Null = false;
                    yield match flag { true then 1, false then 2, null then 3, };
                };
                let snapshotCase = compile scope {
                    hold current: *Integer32 | Null = 4;
                    let snapshot = current;
                    current = null;
                    yield match getType(let result = snapshot) {
                        Null then 10,
                        otherwise result ?? 11,
                    };
                };
                printLine(first) handle quit 9;
                printLine(second) handle quit 9;
                printLine(zero) handle quit 9;
                printLine(absent) handle quit 9;
                printLine(empty) handle quit 9;
                printLine(absentText) handle quit 9;
                printLine(textChecks) handle quit 9;
                printLine(typeChecks) handle quit 9;
                printLine(compile describe(false)) handle quit 9;
                printLine(compile describe(null)) handle quit 9;
                printLine(valueCase) handle quit 9;
                printLine(snapshotCase) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"0\n7\n0\nnull\n\nnull\ntrue\ntrue\n2\n3\n2\n4\n")

            for invalid, diagnostic in (
                (b"let x: Boolean | Null = compile 1;", b"type mismatch"),
                (b"let f = compile function(x: Integer32 | Null): Integer32 { return x; }; "
                 b"let y = compile f(0);", b"type mismatch"),
                (b"let x: Boolean | Null = compile true; "
                 b"let y = compile match getType(x) { Boolean then 1, };", b"missing match branch"),
                (b"let x: Boolean | Null = compile null; "
                 b"let y = compile match getType(x) { Boolean then 1, Boolean then 2, Null then 3, };", b"type mismatch"),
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
            source.write_text("""
                let copy = compile function(value: Byte | Null): Byte | Null {
                    hold result: *Byte | Null = 255;
                    result = value;
                    return result;
                };
                let pick = compile function(present: Boolean): Byte | Null {
                    return if present then 255 else null;
                };
                let unwrap = compile function(value: Byte | Null): Byte {
                    return match getType(value) { Byte then value, Null then 42, };
                };
                let zero = compile copy(0);
                let missing = compile copy(null);
                let maximum = compile pick(true);
                let fromScope: Byte | Null = compile scope { yield 1; };
                let ordinary: Byte = compile match true { true then 5, false then 6, };
                let fallback = compile (missing ?? 7);
                let notMissing = compile (zero ?? (1 / 0));
                let strict = compile (zero === notMissing && zero !=== 0 && missing == null);
                printLine(zero) handle quit 9;
                printLine(missing) handle quit 9;
                printLine(maximum) handle quit 9;
                printLine(fromScope) handle quit 9;
                printLine(ordinary) handle quit 9;
                printLine(compile (getType(fallback) == Byte)) handle quit 9;
                printLine(fallback) handle quit 9;
                printLine(strict) handle quit 9;
                printLine(compile unwrap(pick(false))) handle quit 9;
                printLine(compile unwrap(maximum)) handle quit 9;
                printLine(compile match zero { 0 then 8, null then 9, otherwise 10, }) handle quit 9;
                let runtime = function(value: Byte | Null): Byte | Null { return value; };
                printLine(runtime(maximum)) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"0\nnull\n255\n1\n5\ntrue\n7\ntrue\n42\n255\n8\n255\n")

            for invalid, diagnostic in (
                (b"let x: Byte | Null = compile 256;", b"outside the Byte range"),
                (b"let f = compile function(x: Byte | Null): Byte | Null { return x; }; "
                 b"let x = compile f(-1);", b"outside the Byte range"),
                (b"let x: Integer32 = compile 7; let y: Byte | Null = compile x;", b"type mismatch"),
                (b"let x: Byte | Null = compile (7 + 1);", b"type mismatch"),
                (b"let f = compile function(): Byte | Null { hold x: *Byte | Null = null; "
                 b"x = 256; return x; }; let y = compile f();", b"outside the Byte range"),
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
            source.write_text("""
                let render = function(text: String): String { return text; };
                hold line: *String | Null = inputLine() handle;
                let result = match getType(line) {
                    String {
                        yield render(line);
                    },
                    Null then "fault;",
                };
                print(result) handle quit 9;
                let fallback = match getType(let next = inputLine() handle) {
                    String then render(next),
                    otherwise "fallback;",
                };
                print(fallback) handle quit 9;
            """)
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
            source.write_text("""
                let classify = function(present: Boolean, flag: Boolean): Integer32 {
                    let value = if present then flag else null;
                    return match getType(value) {
                        Boolean then if value then 1 else 2,
                        Null then 3,
                    };
                };
                hold calls = 0;
                let result = match getType(let snapshot = scope {
                    calls = calls + 1;
                    yield calls * 4;
                }) {
                    Integer32 { yield snapshot + 1; },
                    otherwise "unreachable",
                };
                let flag: Byte = 255;
                let asByte = match getType(flag) { Byte then flag, };
                let onlyFallback = match getType(let text = "hi") { otherwise text.length, };
                hold assigned: *Integer32;
                match getType(let item = 8) { Integer32 { assigned = item + 1; }, };
                let computed = compile match getType(let number = 6) { Integer32 then number + 1, };
                let compileSize = compile match getType(let text = "한") { String then text.length, };
                let bytesSize = match getType(let bytes = b"abc") { Bytes then bytes.length, };
                let compiledBytes = compile match getType(let bytes = b"abc") { Bytes then bytes.length, };
                let compileNull = compile match getType(let nothing = null) { Null then nothing, };
                let compileFlag = compile match getType(let flag = false) { Boolean then !flag, };
                printLine(classify(true, true)) handle quit 9;
                printLine(classify(true, false)) handle quit 9;
                printLine(classify(false, true)) handle quit 9;
                printLine(result) handle quit 9;
                printLine(calls) handle quit 9;
                printLine(asByte) handle quit 9;
                printLine(onlyFallback) handle quit 9;
                printLine(assigned) handle quit 9;
                printLine(computed) handle quit 9;
                printLine(compileSize) handle quit 9;
                printLine(bytesSize) handle quit 9;
                printLine(compiledBytes) handle quit 9;
                printLine(compileNull) handle quit 9;
                printLine(compileFlag) handle quit 9;
            """)
            built = subprocess.run([compiler, "-o", program, source], capture_output=True, timeout=30)
            self.assertEqual((built.returncode, built.stdout), (0, b""), built.stderr)
            self.assertEqual(built.stderr.count(b"warning: unreachable match branch"), 1)
            self.assertEqual(self.run_checked(program), b"1\n2\n3\n5\n1\n255\n2\n9\n7\n1\n3\n3\nnull\ntrue\n")

            for invalid, diagnostic in (
                (b"match getType(let x = 0) {};", b"missing match branch"),
                (b"match getType(let x = 0) { String then, otherwise, };", b"type mismatch"),
                (b"let x = compile match getType(let y = null) { Null then, Null then, };", b"type mismatch"),
                (b"let x = compile match getType(let y = false) {};", b"missing match branch"),
                (b"let f = function(present: Boolean): Null { let flag = if present then false else null; "
                 b"return match getType(flag) { Boolean then, }; };", b"missing match branch"),
                (b"let f = function(present: Boolean): Null { let flag = if present then false else null; "
                 b"return match getType(flag) { Boolean then, Boolean then, Null then, }; };", b"type mismatch"),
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
            source.write_text("""
                let zero: Byte | Null = compile 0;
                let text = compile function(value: String | Null): String | Null { return value; };
                let describe = function(): Integer32 {
                    let flag: Boolean | Null = compile false;
                    hold assigned: *Integer32;
                    match getType(flag) { Null then, Boolean { assigned = if flag then 9 else 2; }, };
                    let byte: Byte = match getType(zero) { Byte then zero, Null then "unreachable", };
                    let size: Integer32 = match getType(let snapshot = compile text("한")) {
                        Null then "unreachable", String then snapshot.length, otherwise false,
                    };
                    let missing: Boolean | Null = compile null;
                    let isNull: Boolean = match getType(missing) { Boolean then "unreachable", Null then missing == null, };
                    printLine(byte) handle quit 9;
                    printLine(isNull) handle quit 9;
                    return assigned + size;
                };
                printLine(describe()) handle quit 9;
                let missing: Integer32 | Null = compile null;
                let fallback: Integer32 = match getType(missing) { Integer32 then false, otherwise missing ?? 42, };
                printLine(fallback) handle quit 9;
                hold mutable: *Byte | Null = compile 0;
                mutable = null;
                printLine(match getType(mutable) { Byte then 1, Null then 2, }) handle quit 9;
            """)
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
            source.write_text("""
                hold a = 1;
                match a = a + 1 {
                    1 then a = 9,
                    2 then a = 3,
                    3 then a = 4,
                    otherwise,
                };
                printLine(a) handle quit 9;
                let result = match -2147483648 {
                    -2147483648 { yield 5; },
                    -2147483648 then "shadowed",
                    otherwise 9,
                };
                printLine(result) handle quit 9;
                printLine(compile match 2 { 2 then 7, otherwise 9, }) handle quit 9;
            """)
            built = subprocess.run([compiler, "-o", program, source], capture_output=True, timeout=30)
            self.assertEqual((built.returncode, built.stdout), (0, b""), built.stderr)
            self.assertEqual(built.stderr.count(b"warning: unreachable match branch"), 1)
            self.assertEqual(self.run_checked(program), b"3\n5\n7\n")

            for invalid in (
                b"match 2 { 2 then, };",
                b"match true { 1 then, otherwise, };",
                b"match 2 { 2, otherwise, };",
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
            source.write_text("""
                let _0x1 = 0128;
                let _1 = 0__1;
                let minimum = compile -0x_8000_0000;
                let maximum: Integer32 = 0x7fFF_FfFF;
                let octet: Byte | Null = compile 0x__FF;
                let cells = buffer(0b_10);
                cells[_1] = 1__0;
                printLine(_0x1-0b_1000_0000) handle quit 9;
                printLine(minimum) handle quit 9;
                printLine(maximum) handle quit 9;
                printLine(octet ?? 0) handle quit 9;
                printLine(cells[0x1]) handle quit 9;
                let chosen = compile match -0b1010 { -0xA then 1__0, otherwise 0, };
                printLine(chosen) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"0\n-2147483648\n2147483647\n255\n10\n10\n")

            for spelling in (b"0b", b"0x_", b"0b102", b"0x1G", b"0x1_", b"1_"):
                with self.subTest(spelling=spelling):
                    result = subprocess.run([compiler], input=b"let x = " + spelling + b";",
                                            capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(b"error:", result.stderr)

            for invalid, diagnostic in (
                (b"let x = 0x8000_0000;", b"out of range"),
                (b"let x = compile -0x8000_0001;", b"out of range"),
                (b"let x = compile 0b10000000000000000000000000000000;", b"out of range"),
                (b"let x: Byte = 0b1_0000_0000;", b"outside the Byte range"),
                (b"let x: Byte | Null = compile -0x1;", b"outside the Byte range"),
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
            source.write_text("""
                let positive = +10;
                let byte: Byte = +0xFFu8;
                let hex = compile 0x10i32;
                let binary: Byte = 0b1010_1010u8;
                let decimal = 0128i32;
                let negative = -0x10i32;
                let minimum = compile -0x8000_0000i32;
                let plusByte: Byte | Null = compile +0x7Fu8;
                let chosen = compile match +10 { +10 then 3, otherwise 0, };
                let octet: Byte = 0x0A;
                let matched = match octet { +10u8 then 4, otherwise 0, };
                printLine(positive) handle quit 9;
                printLine(byte) handle quit 9;
                printLine(hex) handle quit 9;
                printLine(binary) handle quit 9;
                printLine(decimal) handle quit 9;
                printLine(negative) handle quit 9;
                printLine(minimum) handle quit 9;
                printLine(plusByte ?? 0) handle quit 9;
                printLine(chosen) handle quit 9;
                printLine(matched) handle quit 9;
                printLine(+1) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(
                self.run_checked(program),
                b"10\n255\n16\n170\n128\n-16\n-2147483648\n127\n3\n4\n1\n",
            )

            for invalid, diagnostic in (
                (b"let x: Integer32 = 1u8;", b"type mismatch"),
                (b"let x: Byte = 1i32;", b"type mismatch"),
                (b"let x = +true;", b"type mismatch"),
                (b"let x = 1i32 - 2u8;", b"type mismatch"),
                (b"let x = 1i64;", b"type mismatch"),
                (b"let x = match 1 { 1u8 then 2, otherwise 3, };", b"type mismatch"),
                (b"let x: Byte = 256u8;", b"outside the Byte range"),
                (b"let x = -1u8;", b"outside the Byte range"),
                (b"let x: Byte = -1;", b"outside the Byte range"),
                (b"let x = +0x8000_0000i32;", b"out of range"),
                (b"let x = 1u;", b"expected ';'"),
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
            source.write_text("""
                let max: Byte = 255;
                let two: Byte = 2;
                printLine(max + two) handle quit 9;
                printLine(two - max) handle quit 9;
                printLine(max * two) handle quit 9;
                printLine(max / two) handle quit 9;
                printLine(max % two) handle quit 9;
                printLine(max == 255) handle quit 9;
                printLine(two < max) handle quit 9;
                printLine(max > 300) handle quit 9;
                printLine(max !== -1) handle quit 9;
                let signed: Integer32 = 300;
                printLine(max < signed) handle quit 9;
                printLine(signed > max) handle quit 9;
                printLine(max == signed) handle quit 9;
                printLine(signed == max) handle quit 9;
                printLine(max + signed) handle quit 9;
                printLine(signed + max) handle quit 9;
                let negative: Integer32 = -1;
                printLine(max + negative) handle quit 9;
                printLine(negative + max) handle quit 9;
                printLine(max === 255) handle quit 9;
                printLine(max === 255u8) handle quit 9;
                let foldedByte = compile (255u8 + 2u8);
                let foldedMixed = compile (255u8 + 1i32);
                let foldedOrder = compile (1i32 + 255u8);
                let foldedCompare = compile (2u8 < 255i32);
                printLine(foldedByte) handle quit 9;
                printLine(foldedMixed) handle quit 9;
                printLine(foldedOrder) handle quit 9;
                printLine(foldedCompare) handle quit 9;
                if 2u8 < 255i32 {
                    printLine(1) handle quit 9;
                } else {
                    printLine(0) handle quit 9;
                };
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(
                self.run_checked(program),
                b"1\n3\n254\n127\n1\ntrue\ntrue\nfalse\ntrue\ntrue\ntrue\nfalse\nfalse\n"
                b"555\n555\n254\n254\nfalse\ntrue\n1\n256\n256\ntrue\n1\n",
            )

            for invalid, diagnostic in (
                (b"let x = 1i32 - 2u8;", b"type mismatch"),
                (b"let x = 1i32 * 2u8;", b"type mismatch"),
                (b"let x = 1i32 / 2u8;", b"type mismatch"),
                (b"let x: Byte = 1 + 2;", b"type mismatch"),
                (b"let x: Integer32 = 1u8 + 2u8;", b"type mismatch"),
                (b"let b: Byte = 1; let x = b == \"1\";", b"type mismatch"),
                (b"let b: Byte = 1; let x = b + true;", b"type mismatch"),
            ):
                with self.subTest(source=invalid):
                    result = subprocess.run([compiler], input=invalid, capture_output=True, timeout=30)
                    self.assertEqual((result.returncode, result.stdout), (1, b""))
                    self.assertIn(diagnostic, result.stderr)

    def test_core1_fixed_width_bitwise_and_shift_operations(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = directory / "fixed-width-bitwise.schepf"
            program = directory / "fixed-width-bitwise"
            source.write_text("""
                let b: Byte = 0xA5;
                let min: Integer32 = -2147483648;
                let max: Integer32 = 2147483647;
                let neg: Integer32 = -1;
                printLine(~b) handle quit 9;
                printLine(~0u8) handle quit 9;
                printLine(~neg) handle quit 9;
                printLine(~0i32) handle quit 9;
                printLine(~min) handle quit 9;
                printLine(b & 0x0Fu8) handle quit 9;
                printLine(b | 0x0Fu8) handle quit 9;
                printLine(b ^ 0xFFu8) handle quit 9;
                printLine(neg & 0xFFi32) handle quit 9;
                printLine(1u8 << 7u8) handle quit 9;
                printLine(255u8 << 1u8) handle quit 9;
                printLine(0x80u8 >> 1u8) handle quit 9;
                printLine(0x80u8 >>> 0u8) handle quit 9;
                printLine(-2i32 >> 1i32) handle quit 9;
                printLine(-2i32 >>> 1i32) handle quit 9;
                printLine(min >> 31i32) handle quit 9;
                printLine(min >>> 31i32) handle quit 9;
                printLine(min >>> 1i32) handle quit 9;
                printLine(max << 1i32) handle quit 9;
                printLine(1u8 << 8u8) handle quit 9;
                printLine(1u8 >>> 8u8) handle quit 9;
                printLine(neg >> 32i32) handle quit 9;
                printLine(0i32 >> 99i32) handle quit 9;
                printLine(neg >>> 32i32) handle quit 9;
                printLine(0x80u8 << neg) handle quit 9;
                printLine(-2i32 << (-8i32)) handle quit 9;
                printLine(16i32 >> (-2i32)) handle quit 9;
                printLine(16i32 >>> (-2i32)) handle quit 9;
                printLine(-2i32 << min) handle quit 9;
                printLine(1u8 << 2u8 + 1u8) handle quit 9;
                printLine(1u8 + 2u8 << 1u8) handle quit 9;
                printLine(1u8 << 2u8 << 1u8) handle quit 9;
                printLine(1u8 | 2u8 ^ 3u8 & 1u8) handle quit 9;
                printLine((0x80u8 & 0xFFu8) == 0x80u8) handle quit 9;
                let c1 = compile ~0xA5u8;
                let c2 = compile ~0i32;
                let c3 = compile (0xA5u8 & 0x0Fu8);
                let c4 = compile (-2i32 >> 1i32);
                let c5 = compile (-1i32 >>> 1i32);
                let c6 = compile (1u8 << 8u8);
                let c7 = compile (0x80u8 >> 1u8);
                let c8 = compile (-2i32 << (-8i32));
                let c9 = compile (0x80u8 << (-1i32));
                let c10 = compile (-2i32 >>> (-1i32));
                let c11 = compile (-0x8000_0000i32 >> 31i32);
                let c12 = compile (-0x8000_0000i32 >>> 31i32);
                let c13 = compile (~0x7FFFFFFFi32);
                printLine(c1) handle quit 9;
                printLine(c2) handle quit 9;
                printLine(c3) handle quit 9;
                printLine(c4) handle quit 9;
                printLine(c5) handle quit 9;
                printLine(c6) handle quit 9;
                printLine(c7) handle quit 9;
                printLine(c8) handle quit 9;
                printLine(c9) handle quit 9;
                printLine(c10) handle quit 9;
                printLine(c11) handle quit 9;
                printLine(c12) handle quit 9;
                printLine(c13) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(
                self.run_checked(program),
                b"90\n255\n0\n-1\n2147483647\n5\n175\n90\n255\n128\n254\n64\n"
                b"128\n-1\n2147483647\n-1\n1\n1073741824\n-2\n0\n0\n-1\n0\n0\n"
                b"64\n-1\n64\n64\n-1\n8\n6\n8\n3\ntrue\n90\n-1\n5\n-1\n2147483647\n"
                b"0\n64\n-1\n64\n-4\n-1\n1\n-2147483648\n",
            )

            for invalid, diagnostic in (
                (b"let x = 1u8 & 1i32;", b"type mismatch"),
                (b"let x = 1i32 | 2u8;", b"type mismatch"),
                (b"let x = 1i32 ^ 2u8;", b"type mismatch"),
                (b"let x = ~true;", b"type mismatch"),
                (b"let x = 1u8 << true;", b"type mismatch"),
                (b"let x = true >> 1u8;", b"type mismatch"),
                (b"let x = 1u8 & (2u8 == 2u8);", b"type mismatch"),
                (b"let x = 1u8 & 2u8 == 2u8;", b"type mismatch"),
                (b"let x: Integer32 = 1u8 << 2u8;", b"type mismatch"),
                (b"let x = compile (1u8 & 1i32);", b"type mismatch"),
                (b"let x = compile (~true);", b"type mismatch"),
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
                b"match true { true then, };",
                b"match false { 0 then, otherwise, };",
                b"let byte: Byte = 0; match byte { 256 then, otherwise, };",
                b"let byte: Byte = 0; match byte { -1 then, otherwise, };",
                b"let byte: Byte = 0; match byte { 0 then, };",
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
                b"match true { null then, otherwise, };",
                b"match null { true then, otherwise, };",
                b"let f = function(present: Boolean): Null { let flag = if present then false else null; "
                b"return match flag { false then, true then, }; };",
                b"let f = function(present: Boolean): Null { let flag = if present then false else null; "
                b"return match flag { true then, null then, }; };",
                b"let f = function(present: Boolean): Null { let value: Byte = 255; "
                b"let opt = if present then value else null; return match opt { 256 then, otherwise, }; };",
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
            source.write_text(r"""
                let byte = compile function(value: Byte | Null): Byte | Null { return value; };
                let present: Byte | Null = compile 0;
                let absent: Integer32 | Null = compile null;
                let text: String | Null = compile "한\0";
                let classify = function(): Integer32 {
                    let flag: Boolean | Null = compile false;
                    hold assigned: *Integer32;
                    match flag { true then, false { assigned = 8; }, null then, };
                    let fromNull: Integer32 = match absent { 0 then "unreachable", null then 3, otherwise false, };
                    let fromByte: Integer32 = match present { null then "unreachable", 0 then 4, otherwise false, };
                    let fallback: Integer32 = match (compile byte(255)) { 0 then false, null then "unreachable", otherwise 5, };
                    let decoded: Integer32 = match text {
                        "" then false, null then "unreachable", "\xED\x95\x9C\x00" then 6, otherwise false,
                    };
                    return assigned + fromNull + fromByte + fallback + decoded;
                };
                let classifyArgument = function(present: Byte | Null): Integer32 {
                    return match present { 0 then 1, null then 2, otherwise 3, };
                };
                printLine(classify()) handle quit 9;
                hold mutable: *Byte | Null = compile 0;
                mutable = null;
                printLine(match mutable { 0 then 1, null then 2, otherwise 3, }) handle quit 9;
                printLine(classifyArgument(255)) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"26\n2\n3\n")

            for invalid, diagnostic in (
                (b"let flag: Boolean | Null = compile false; match flag { false then, null then, };",
                 b"missing match branch"),
                (b"let byte: Byte | Null = compile null; match byte { null then, 256 then, otherwise, };",
                 b"outside the Byte range"),
                (b"let flag: Boolean | Null = compile false; hold value: *Integer32; "
                 b"match flag { false then, true { value = 1; }, null { value = 2; }, }; printLine(value);",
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
            source.write_text(r"""
                let classify = function(line: String): Integer32 {
                    return match line {
                        "" then 0,
                        "한\0😎\n" then 1,
                        "\xED\x95\x9C\x00😎\n" then "shadowed",
                        "한\0😏\n" then 2,
                        otherwise 3,
                    };
                };
                let line = inputLine() !! "fault";
                printLine(classify(line)) handle quit 9;
                printLine(compile match "한\x00" { "한\0" then 7, otherwise 8, }) handle quit 9;
            """)
            built = subprocess.run([compiler, "-o", program, source], capture_output=True, timeout=30)
            self.assertEqual((built.returncode, built.stdout), (0, b""), built.stderr)
            self.assertEqual(built.stderr.count(b"warning: unreachable match branch"), 1)
            self.assertEqual(self.run_checked(program, input=b""), b"0\n7\n")
            self.assertEqual(self.run_checked(program, input="한\0😎\n".encode()), b"1\n7\n")
            self.assertEqual(self.run_checked(program, input="한\0😏\n".encode()), b"2\n7\n")
            self.assertEqual(self.run_checked(program, input="한\0a\n".encode()), b"3\n7\n")

            for invalid in (
                b'match "x" { "x" then, };',
                b'match "x" { 1 then, otherwise, };',
                b'match 1 { "x" then, otherwise, };',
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
            source.write_text(r"""
                let line: String | Null = inputLine() handle;
                let absent: String | Null = null;
                let expected: String | Null = "한\0😎\n";
                printLine(line == expected) handle quit 9;
                printLine(line !== expected) handle quit 9;
                printLine(line == absent) handle quit 9;
                printLine(line == "") handle quit 9;
                printLine("한\x00😎" == "한\0😎") handle quit 9;
                printLine(compile ("한\x00😎" == "한\0😎")) handle quit 9;
                printLine(compile ("한\0😎" !== "한\0😏")) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input="한\0😎\n".encode()),
                             b"true\nfalse\nfalse\nfalse\ntrue\ntrue\ntrue\n")
            self.assertEqual(self.run_checked(program, input=b""),
                             b"false\ntrue\nfalse\ntrue\ntrue\ntrue\ntrue\n")
            self.assertEqual(self.run_checked(program, input=b"\xff\n"),
                             b"false\ntrue\ntrue\nfalse\ntrue\ntrue\ntrue\n")
            self.assertEqual(self.run_checked(program, input="한\0😏\n".encode()),
                             b"false\ntrue\nfalse\nfalse\ntrue\ntrue\ntrue\n")

            for invalid in (b'"x" == 1;', b'"x" < "y";', b'inputLine() == "x";'):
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
            source.write_text(r"""
                let narrow: Byte = 65;
                let wide: Integer32 = 65;
                let letter = io::stdin().readByte() handle quit 9;
                let line: String | Null = inputLine() handle;
                let absent: String | Null = null;
                printLine(narrow === wide) handle quit 9;
                printLine(narrow !=== wide) handle quit 9;
                printLine(letter === narrow) handle quit 9;
                printLine(letter === wide) handle quit 9;
                printLine(letter === absent) handle quit 9;
                printLine(line === absent) handle quit 9;
                printLine(line === "") handle quit 9;
                printLine(line === "한\0\n") handle quit 9;
                printLine(compile ("한\x00" === "한\0")) handle quit 9;
                printLine(compile (null === null && true !=== 1)) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input="A한\0\n".encode()),
                             b"false\ntrue\ntrue\nfalse\nfalse\nfalse\nfalse\ntrue\ntrue\ntrue\n")
            self.assertEqual(self.run_checked(program, input=b""),
                             b"false\ntrue\nfalse\nfalse\ntrue\nfalse\ntrue\nfalse\ntrue\ntrue\n")
            self.assertEqual(self.run_checked(program, input=b"A\xff\n"),
                             b"false\ntrue\ntrue\nfalse\nfalse\ntrue\nfalse\nfalse\ntrue\ntrue\n")

            for invalid in (b'inputLine() === "x";', b'1 ==== 1;', b'1 !==== 1;'):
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
            source.write_text(r"""
                let render = function(text: String): String { return text; };
                let showNull = function(value: Null): String { return "null;"; };
                let withByte = function(byte: Byte): Byte { return byte; };
                let byte = io::stdin().readByte() handle quit 9;
                let text: String | Null = inputLine() handle;
                if byte !=== null { printLine(withByte(byte)) handle quit 9; };
                if text !== null && render(text) == "ok\n" {
                    print(render(text)) handle quit 9;
                };
                if null === text then print(showNull(text)) handle quit 9
                    else print(render(text)) handle quit 9;
                if !(text == null) { print(render(text)) handle quit 9; };
                if text == null || render(text) == "ok\n" {
                    print("or;") handle quit 9;
                };
            """)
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
            source.write_text(r"""
                let asByte = function(value: Byte): Byte { return value; };
                let asText = function(value: String): String { return value; };
                let expected: Byte = 65;
                let byte = io::stdin().readByte() handle quit 9;
                let text: String | Null = inputLine() handle;
                if expected === byte { printLine(asByte(byte)) handle quit 9; };
                if byte !=== expected {} else { printLine(asByte(byte)) handle quit 9; };
                if text === "ok\n" && asText(text) == "ok\n" {
                    print(asText(text)) handle quit 9;
                };
                while null !== text {
                    print(asText(text)) handle quit 9;
                    break;
                };
                while text === "ok\n" {
                    print(asText(text)) handle quit 9;
                    break;
                };
            """)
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
            source.write_text("""
                let unwrap = function(value: String | Null): String {
                    if value === null { return "recovered;"; };
                    return value;
                };
                let reverse = function(value: String | Null): String {
                    if value !== null {} else { return "recovered;"; };
                    return value;
                };
                let text: String | Null = inputLine() handle;
                print(unwrap(text)) handle quit 8;
                print(reverse(text)) handle quit 8;
                let byte = io::stdin().readByte() handle quit 8;
                if byte === null { quit 7; };
                io::stdout().writeByte(byte) handle quit 8;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"hello\nX"), b"hello\nhello\nX")
            recovered = subprocess.run(
                [program], input=b"\xff\n", capture_output=True, timeout=30,
            )
            self.assertEqual((recovered.returncode, recovered.stdout, recovered.stderr),
                             (7, b"recovered;recovered;", b""))

            for invalid in (
                b'let f = function(v: String | Null): String { if v === null {} else {}; return v; };',
                b'let f = function(v: String | Null): String { '
                b'scope { if v === null { yield null; }; }; return v; };',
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
            source.write_text("""
                let byte: Byte = 7;
                let text: String | Null = inputLine() handle;
                let Person = record { number: Integer32; };
                let p = Person { number: 1 };
                printLine(byte is Byte && byte !is Integer32) handle quit 9;
                printLine(text is String | Null) handle quit 9;
                printLine(text is (String | Null)) handle quit 9;
                printLine(text is String) handle quit 9;
                printLine(text is Null) handle quit 9;
                if text !== null { printLine(text is String) handle quit 9; };
                printLine(p is Person) handle quit 9;
                printLine(compile (42 is Integer32 && true !is Byte)) handle quit 9;
                let result = inputLine();
                printLine(result is String ! InvalidUTF8Error, ReadError && result !is String) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"ok\n"),
                             b"true\ntrue\ntrue\nfalse\nfalse\ntrue\ntrue\ntrue\ntrue\n")
            self.assertEqual(self.run_checked(program, input=b"\xff\n"),
                             b"true\ntrue\ntrue\nfalse\nfalse\ntrue\ntrue\ntrue\n")

            for invalid in (
                b"let value = 1 isnot Boolean;",
                b"let value = 1 !isnot Boolean;",
                b"let value = 1 is null;",
                b"let value = 1 is MissingType;",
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
            source.write_text("""
                let Readable = interface { let read: Method<Self> = method(): Integer32; };
                let Counter = class @ Readable {
                    public let read = method(): Integer32 { return 7; };
                };
                let Left = record { value: Integer32; };
                let Right = record { value: Integer32; };
                let Choice = Left | Right;
                let pick = function(first: Boolean): Choice {
                    if first { return Left { value: 1 }; };
                    return Right { value: 2 };
                };
                let counter = Counter();
                let line: String | Null = inputLine() handle;
                let selected = pick(line !== null);
                printLine(counter !is Readable && getType(counter) is Readable) handle quit 9;
                printLine(getType(counter) is Counter) handle quit 9;
                printLine(getType(line) is String) handle quit 9;
                printLine(getType(line) is Null) handle quit 9;
                printLine(getType(line) is (String | Null)) handle quit 9;
                printLine(selected !is Left && getType(selected) is Left) handle quit 9;
                printLine(getType(selected) !is Right) handle quit 9;
                printLine(getType(selected) is Choice) handle quit 9;
                printLine(compile (getType(42) is Integer32)) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"line\n"),
                             b"true\ntrue\ntrue\nfalse\ntrue\ntrue\ntrue\ntrue\ntrue\n")
            self.assertEqual(self.run_checked(program, input=b"\xff\n"),
                             b"true\ntrue\nfalse\ntrue\ntrue\nfalse\nfalse\ntrue\ntrue\n")
            for invalid in (b'getType(42) + 1;', b'getType(inputLine()) is String;'):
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
            source.write_text("""
                let text: String | Null = inputLine() handle;
                let original = getType(text);
                let stringType = getType("");
                let nullType = getType(null);
                hold current = original;
                printLine(current == stringType) handle quit 9;
                printLine(current !== nullType) handle quit 9;
                printLine(current is String | Null) handle quit 9;
                current = nullType;
                printLine(current === getType(null)) handle quit 9;
                printLine(current !=== original) handle quit 9;
                printLine(compile (getType(42) == getType(7))) handle quit 9;
                printLine(compile (getType(42) !== getType(true))) handle quit 9;
            """)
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
            source.write_text("""
                let Readable = interface { let read: Method<Self> = method(): Integer32; };
                let Counter = class @ Readable {
                    public let read = method(): Integer32 { return 7; };
                };
                let Left = record { value: Integer32; };
                let Right = record { value: Integer32; };
                let Choice = Left | Right;
                let left = Left { value: 1 };
                let counter = Counter();
                let name = String;
                let input = inputLine() handle;
                printLine(getType(input) == String) handle quit 9;
                printLine(getType(input) == Null) handle quit 9;
                printLine(name === String) handle quit 9;
                printLine(getType(left) == Left && Left !== Right) handle quit 9;
                printLine(getType(left) is Choice && Left !== Choice) handle quit 9;
                printLine(getType(counter) is Readable && Counter !== Readable) handle quit 9;
                printLine(compile (getType(42) === Integer32 && Integer32 !is Byte)) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"line\n"),
                             b"true\nfalse\ntrue\ntrue\ntrue\ntrue\ntrue\n")
            self.assertEqual(self.run_checked(program, input=b"\xff\n"),
                             b"false\ntrue\ntrue\ntrue\ntrue\ntrue\ntrue\n")

            for invalid in (b"String + 1;", b"String == 1;", b"let name = MissingType;"):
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
            source.write_text("""
                let Readable = interface { let read: Method<Self> = method(): Integer32; };
                let Counter = class @ Readable {
                    public let read = method(): Integer32 { return 7; };
                };
                let Left = record { value: Integer32; };
                let Right = record { value: Integer32; };
                let Either = Left | Right;
                let contract = Readable;
                let unionType = Either;
                let counter = Counter();
                let line = inputLine() handle;
                hold target = String;
                if line == null { target = Null; };
                printLine(getType(line) is target) handle quit 9;
                printLine("name" is target) handle quit 9;
                printLine(getType(counter) is contract && counter !is contract) handle quit 9;
                printLine(Left is unionType && Left !== unionType) handle quit 9;
                let alias = compile Integer32;
                printLine(compile (7 is alias)) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"line\n"), b"true\ntrue\ntrue\ntrue\ntrue\n")
            self.assertEqual(self.run_checked(program, input=b"\xff\n"), b"true\nfalse\ntrue\ntrue\ntrue\n")

            rejected = subprocess.run(
                [compiler], input=b"let target = 7; 1 is target;", capture_output=True, timeout=30,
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
            source.write_text("""
                let left = function(): String {
                    print("L") handle quit 9;
                    return "text";
                };
                let right = function(): String {
                    print("R") handle quit 9;
                    return "another";
                };
                printLine((left()) !is (getType(right()))) handle quit 9;
                printLine("text" is getType("")) handle quit 9;
                let line = inputLine() handle;
                printLine(getType(line) is (if line == null then Null else String)) handle quit 9;
                printLine(compile (42 is (if true then Integer32 else Byte))) handle quit 9;
                printLine(line is (String | Null)) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            expected = b"LRfalse\ntrue\ntrue\ntrue\ntrue\n"
            self.assertEqual(self.run_checked(program, input=b"text\n"), expected)
            self.assertEqual(self.run_checked(program, input=b"\xff\n"), expected)

            for invalid in (b'1 is (1 + 2);', b'1 !is (if true then 1 else 2);'):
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
            source.write_text("""
                let unwrap = function(text: String | Null): String {
                    assert text !== null handle { return "fallback;"; };
                    return text;
                };
                let condition = function(value: Boolean): Boolean {
                    print("check;") handle quit 9;
                    return value;
                };
                let text = inputLine() handle;
                print(unwrap(text)) handle quit 9;
                assert condition(text !== null) handle quit 7;
                assert false handle { print("handled;") handle quit 9; };
                assert false handle quit;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"line\n"), b"line\ncheck;handled;")
            failed = subprocess.run([program], input=b"\xff\n", capture_output=True, timeout=30)
            self.assertEqual((failed.returncode, failed.stdout, failed.stderr),
                             (7, b"fallback;check;", b""))

            for invalid in (
                b"assert 1 handle quit 1;",
                b"assert false handle quit 256;",
                b"let f = function(text: String | Null): String { "
                b"assert text !== null handle {}; return text; };",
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
            source.write_text("""
                let ready = compile (3 == 3);
                let checked: Integer32 = scope {
                    if 1 > 2 { yield "unreachable"; };
                    if !(1 === 1) { yield "also unreachable"; };
                    if ready { yield 7; } else { yield "unreachable"; };
                };
                let selected: Integer32 = if compile (2 > 1) then 8 else "unreachable";
                let literal: Integer32 = if false then "unreachable" else 9;
                let initialized: *Integer32;
                if true { initialized = 10; };
                printLine(checked) handle quit 9;
                printLine(selected) handle quit 9;
                printLine(literal) handle quit 9;
                printLine(initialized) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"7\n8\n9\n10\n")

            invalid = b"let f = function(ready: Boolean): Integer32 { return if ready then 1 else null; };"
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
            source.write_text(r"""
                let subject = compile (1 + 1);
                let number: Integer32 = match subject {
                    1 then "unreachable",
                    2 then 7,
                    otherwise false,
                };
                let text: Integer32 = match "한\x00" {
                    "한" then "unreachable",
                    "한\0" { yield 8; },
                    otherwise false,
                };
                let fallback: Integer32 = match "other" {
                    "known" then "unreachable",
                    otherwise 9,
                };
                let boolean: Integer32 = match true {
                    true then 10,
                    false then "unreachable",
                };
                hold value: *Integer32;
                match 1 { 1 then value = 11, otherwise, };
                printLine(number) handle quit 9;
                printLine(text) handle quit 9;
                printLine(fallback) handle quit 9;
                printLine(boolean) handle quit 9;
                printLine(value) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"7\n8\n9\n10\n11\n")

            for invalid in (
                b'match 1 { 1 then, };',
                b'match 1 { 1 then, "wrong type" then, otherwise, };',
                b'let f = function(flag: Boolean): Integer32 { '
                b'return match flag { true then 1, false then "still reachable", }; };',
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
            source.write_text("""
                let result: Integer32 = while true {
                    let inner: Integer32 = while true { break 3; };
                    break inner + 4;
                };
                let line: String | Null = inputLine() handle;
                let recovered = while line !== null { break line; };
                let unreachable: Null = while 2 < 1 { break "unreachable"; };
                let empty = while true { break; };
                printLine(result) handle quit 9;
                print(recovered ?? "fallback;") handle quit 9;
                printLine(unreachable) handle quit 9;
                printLine(empty) handle quit 9;
                while true { break print("evaluated;") handle quit 9; };
                printLine(compile while true { break 11; }) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program, input=b"line\n"),
                             b"7\nline\nnull\nnull\nevaluated;11\n")
            self.assertEqual(self.run_checked(program, input=b"\xff\n"),
                             b"7\nfallback;null\nnull\nevaluated;11\n")

            for invalid in (b"break 7;", b"while true { continue 7; };"):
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
            source.write_text("""
                hold count = 0;
                let outer = 42;
                let result: Integer32 = while true named outer {
                    count = count + 1;
                    while true named inner {
                        if count < 3 { continue to outer; };
                        break outer to outer;
                    };
                };
                let empty = while true named outer {
                    while true { break to outer; };
                };
                printLine(result) handle quit 9;
                printLine(count) handle quit 9;
                printLine(empty) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"42\n3\nnull\n")

            for invalid in (
                b"while true named outer { break to unknown; };",
                b"while true named outer { while true named outer { break; }; break; };",
                b"while true named first { break; }; while true { continue to first; };",
                b"while true named outer { printLine(outer); break; };",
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
            source.write_text("""
                let result = compile scope {
                    hold count = 0;
                    let outer = 40;
                    let value = while true named outer {
                        count = count + 1;
                        while true named inner {
                            if count < 3 { continue to outer; };
                            break (count = count + 1) + outer to outer;
                        };
                    };
                    yield value + count * 100;
                };
                let empty = compile while true named outer {
                    while true { break to outer; };
                };
                let exhausted = compile while false named outer {};
                let countDown = compile function(n: Integer32): Integer32 {
                    let value = while true named outer {
                        while true named inner {
                            if n == 0 { break 1 to outer; };
                            let next = countDown(n - 1);
                            break next + 1 to outer;
                        };
                    };
                    return value;
                };
                printLine(result) handle quit 9;
                printLine(empty) handle quit 9;
                printLine(exhausted) handle quit 9;
                printLine(compile countDown(3)) handle quit 9;
            """)
            self.run_checked(compiler, "-o", program, source)
            self.assertEqual(self.run_checked(program), b"444\nnull\nnull\n4\n")

            for invalid in (
                b"let x = compile while true named outer { break to unknown; };",
                b"let x = compile while true named outer { while false named outer {}; break; };",
                b"let x = compile scope { while true named first { break; }; "
                b"while true { continue to first; }; };",
                b"let stop = compile function(): Null { break to outer; }; "
                b"let x = compile while true named outer { stop(); break; };",
                b"while true named outer { let x = compile scope { break to outer; }; break; };",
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
            probe.write_text(r"""
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

int observe_close(int fd) {
    char marker;
    if (read(fd, &marker, 1) != 1 || close(fd) != 0) _Exit(97);
    if (fcntl(fd, F_GETFD) != -1 || errno != EBADF) _Exit(98);
    printf("%c\n", marker);
    if (marker == 'B' && getenv("SCHEPFUNG_TEST_CLOSE_FAILURE")) {
        errno = EIO;
        return -1;
    }
    return 0;
}
""")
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
            probe.write_text("""
#include <errno.h>
#include <fcntl.h>
#include <stdlib.h>
#include <unistd.h>

int sch_file_open_error_reason(int code);

int observe_close(int fd) {
    if (sch_file_open_error_reason(EACCES) != 2 || sch_file_open_error_reason(EPERM) != 2 ||
        sch_file_open_error_reason(EEXIST) != 0)
        _Exit(96);
    char marker;
    if (read(fd, &marker, 1) != 1 || close(fd) != 0) _Exit(97);
    if (fcntl(fd, F_GETFD) != -1 || errno != EBADF) _Exit(98);
    if (!getenv("SCHEPFUNG_TEST_CLOSE_FAILURE")) return 0;
    errno = marker == 'B' ? EIO : ENOSPC;
    return -1;
}
""")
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
            probe.write_text("""
#include <errno.h>
#include <fcntl.h>
#include <stdlib.h>
#include <unistd.h>

ssize_t observe_read(int fd, void *byte, size_t count) {
    if (getenv("SCHEPFUNG_TEST_READ_FAILURE")) {
        errno = EIO;
        return -1;
    }
    return read(fd, byte, count);
}

int observe_close(int fd) {
    if (close(fd) != 0 || fcntl(fd, F_GETFD) != -1 || errno != EBADF) _Exit(98);
    if (getenv("SCHEPFUNG_TEST_CLOSE_FAILURE")) {
        errno = ENOSPC;
        return -1;
    }
    return 0;
}
""")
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
            probe.write_text("""
#include <errno.h>
#include <unistd.h>

ssize_t observe_write(int fd, const void *bytes, size_t length) {
    if (fd == STDOUT_FILENO || fd == STDERR_FILENO) return write(fd, bytes, length);
    errno = ENOSPC;
    return -1;
}
""")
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

            broken_pipe = b"""
let next = io::stdin().readByte();
match getType(next) {
    Byte {
        io::stdout().writeByte(next) handle (_: WriteError) {
            io::stderr().writeByte(next) handle quit 1;
        };
    },
    Null { quit 1; },
    ReadError { quit 1; },
};
"""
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

            relay = b"""
let relay = function(output: &Writable, byte: Byte): Null ! WriteError {
    return output.writeByte(byte);
};
"""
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
                (b"quit;", 0),
                (b"quit 0;", 0),
                (b"quit 1;", 1),
                (b"quit 255;", 255),
                (b"let status: Byte = 17; quit status;", 17),
                (b"let end = function(status: Byte): Null { quit status; }; end(19);", 19),
            ):
                with self.subTest(source=source):
                    ir.write_bytes(self.run_checked(compiler, input=source))
                    self.link(ir, program)
                    result = subprocess.run([program], capture_output=True, check=False, timeout=30)
                    self.assertEqual((result.returncode, result.stdout, result.stderr), (expected, b"", b""))

            for source, diagnostic in (
                (b"quit 256;", b"outside the Byte range"),
                (b"let status: Integer32 = 1; quit status;", b"type mismatch"),
                (b"fail();", b"unknown name"),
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
            source = b"""
let read = function(): (Integer32 | Null) ! ReadError {
    return readByte();
};
let next: (Integer32 | Null) ! ReadError = read();
match getType(next) {
    Integer32 { printLine(next); },
    Null { printLine(null); },
    ReadError { quit 1; },
};
"""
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
                b"let value: Integer32 = readByte();",
                b"let read = function(): Integer32 { return readByte(); };",
                b"printLine(readByte() + 1);",
                b"match getType(let value = readByte()) { Integer32 {}, Null {}, };",
                b"let Record = record { value: (Integer32 | Null) ! ReadError; };",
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
            source = b"""
                let describe = function(value: Integer32): Integer32 {
                    if value !> 0 {
                        return 0;
                    } else if value !>= 10 {
                        return 1;
                    } else {
                        return 2;
                    };
                };
                printLine(describe(-1));
                printLine(describe(5));
                printLine(describe(10));
                printLine(compile true !== false);
                let check = function(): Boolean { printLine(99); return false; };
                printLine(false !&& check());
                printLine(true !|| check());
                printLine(true !&& check());
                printLine(false !|| check());
                printLine(compile false !&& check());
                printLine(compile true !|| check());
                printLine(compile true !&& false);
                printLine(compile false !|| true);
                printLine(4 !< 3 && 3 !<= 2 && 1 !> 1 && 1 !>= 2);
                printLine(compile 4 !< 3 && 3 !<= 2 && 1 !> 1 && 1 !>= 2);
                printLine(3 < 5 !== false);
                printLine(true == false);
                printLine(true !&& true && false);
                printLine(false !|| true && false);
                printLine(if false 1 else if true 2 else 3);
            """
            ir.write_bytes(self.run_checked(compiler, input=source))
            self.link(ir, program)
            self.assertEqual(
                self.run_checked(program),
                b"0\n1\n2\ntrue\ntrue\nfalse\n99\ntrue\n99\ntrue\n"
                b"true\nfalse\ntrue\nfalse\ntrue\ntrue\ntrue\nfalse\nfalse\ntrue\n2\n",
            )
            for source in (b"printLine(1 != 2);", b"printLine(1 !!= 2);"):
                with self.subTest(source=source):
                    rejected = subprocess.run(
                        [compiler], input=source, capture_output=True, check=False, timeout=30,
                    )
                    self.assertEqual((rejected.returncode, rejected.stdout), (1, b""))
                    self.assertIn(b"invalid character", rejected.stderr)
            rejected = subprocess.run(
                [compiler], input=b"printLine(!!true);", capture_output=True, check=False, timeout=30,
            )
            self.assertEqual((rejected.returncode, rejected.stdout), (1, b""))
            self.assertIn(b"syntax error", rejected.stderr)

    def test_statement_termination_and_discard(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link_bootstrap(compiler)
            source = b"""
                hold counter = 0;
                let bump = function(value: Integer32): Integer32 {
                    printLine(value);
                    return value;
                };
                2 + bump(1);
                let cells = buffer(1);
                &cells;
                let result = (let added: Integer32 = if true 2 else 0);
                printLine(result + added);
                if false {
                    bump(99);
                } else if true {
                    scope {
                        if true { counter = counter + 1; };
                        yield 7;
                    };
                } else {
                    bump(98);
                };
                printLine(while counter < 4 {
                    counter = counter + 1;
                    if counter == 2 { continue; };
                    if counter == 3 { break; };
                });
                printLine(counter);
                let value = readByte();
                match getType(value) {
                    Integer32 { bump(value); },
                    Null { bump(0); },
                    ReadError { quit 1; },
                };
                printLine(if true { bump(5); } else { bump(6); });
                printLine(if false 9);
                printLine(compile (let folded = 6) + folded);
                printLine(compile while false {});
                printLine(compile scope {
                    let flag = true;
                    while (let flag = false) {};
                    yield flag;
                });
            """
            ir = directory / "statements.ll"
            ir.write_bytes(self.run_checked(compiler, input=source))
            program = directory / "statements"
            self.link(ir, program)
            self.assertEqual(
                self.run_checked(program, input=b"A"),
                b"1\n4\nnull\n3\n65\n5\nnull\nnull\n12\nnull\ntrue\n",
            )

            for invalid in (
                b"1 + 2",
                b"let x = 1",
                b"let x: *Integer32",
                b"if true { printLine(1); }",
                b"if true {} else {}",
                b"if false {} else if false {} else {}",
                b"if true { if false {} };",
                b"while false {}",
                b"while true { break };",
                b"while true { continue };",
                b"scope { yield 1 };",
                b"let f = function(): Null { return null };",
                b"scope {}",
                b"let x = readByte(); match getType(x) { Integer32 {}, Null {}, ReadError {}, }",
                b"quit",
                b"if true {}; else {};",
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
            source.write_text("""
                hold value = 1;
                if true then value = value + 2;
                printLine(value) handle quit 1;
            """)
            optimized_ir = directory / "optimized.ll"
            optimized_ir.write_bytes(self.run_checked("sh", driver, source))
            self.assertNotIn(b"alloca", optimized_ir.read_bytes())
            optimized_program = directory / "optimized"
            self.link(optimized_ir, optimized_program)
            self.assertEqual(self.run_checked(optimized_program), b"3\n")

            invalid_source = directory / "invalid.schepf"
            invalid_source.write_bytes(b"print(1)")
            rejected = subprocess.run(
                ["sh", driver, invalid_source], cwd=ROOT, capture_output=True, timeout=30, check=False,
            )
            self.assertEqual(rejected.returncode, 1)
            self.assertEqual(rejected.stdout, b"")
            self.assertEqual(rejected.stderr, b"1:9: error: expected ';'\n")

            invalid_strings = (
                (rb'let text = "\xC0\xAF";', b"invalid character"),
                (rb'let text = "\xED\xA0\x80";', b"invalid character"),
                (rb'let text = "\xF4\x90\x80\x80";', b"invalid character"),
                (b'let text = "\xf0\x9f";', b"invalid character"),
                (b'let text = "unfinished', b"invalid character"),
                (b'let text: Bytes = "text";', b"type mismatch"),
                (b'let text: String = b"text";', b"type mismatch"),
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
                b"let Counter = class { let count: Integer32 = 1; }; printLine(Counter().count);",
                b"let Counter = class { public let add: Method<*Self> = method(): Integer32 { return 1; }; }; printLine(Counter().add());",
                b"let Counter = class { public let count: Integer32 = 1; }; let c: *Counter = Counter(); c.count = 2;",
            )
            for program in invalid_objects:
                with self.subTest(program=program):
                    rejected = subprocess.run(
                        [compiler_two], input=program, capture_output=True, timeout=30, check=False,
                    )
                    self.assertEqual(rejected.returncode, 1)
                    self.assertEqual(rejected.stdout, b"")
                    self.assertIn(b"type mismatch", rejected.stderr)

            comparisons = b"""
                printLine(1 + 2 == 3);
                printLine(!(-2147483648 !== -2147483648));
                printLine(2147483647 !== -2147483648 && 0 == 0);
                printLine(2 == 3);
                printLine(3 !== 3);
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
                let end = copyBytes(&cells, 1, b'A');
            """
            # The third argument must be a byte sequence, even for one byte.
            literal_error = subprocess.run(
                [compiler_two], input=literals, capture_output=True, timeout=30, check=False,
            )
            self.assertEqual(literal_error.returncode, 1)
            self.assertEqual(literal_error.stdout, b"")
            self.assertRegex(literal_error.stderr, rb"^\d+:\d+: error: type mismatch or invalid operation: expected Bytes, got Integer32\n$")

            literals = rb"""
                let cells = buffer(6);
                cells[0] = b'X';
                cells[5] = b'Y';
                printLine(copyBytes(&cells, 1, b"A\xFF\0\n"));
                printLine(copyBytes(&cells, 6, b""));
                let index: *Integer32 = 0;
                while index < 6 {
                    writeByte(cells[index]);
                    index = index + 1;
                };
                printLine(-2147483648 / -1);
                printLine(-2147483648 % -1);
                printLine(20 / 3 % 4);
                printLine(27 % -10);
            """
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
                b"printLine(1 / 0);",
                b"printLine(1 % 0);",
                b'let cells = buffer(2); copyBytes(&cells, -1, b"A"); printLine(65);',
                b'let cells = buffer(2); copyBytes(&cells, 1, b"AB"); printLine(65);',
                b'let cells = buffer(2); copyBytes(&cells, 3, b""); printLine(65);',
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

            copy_order = b"""
                let overwrite = function(cells: &Buffer): Integer32 {
                    cells[0] = 42;
                    return 0;
                };
                let read = function(cells: Buffer, ignored: Integer32): Integer32 {
                    return cells[0];
                };
                let cells = buffer(65536);
                cells[0] = 7;
                printLine(read(cells, overwrite(&cells)));
                printLine(cells[0]);
                let iteration: *Integer32 = 0;
                while iteration < 100 {
                    read(cells, 0);
                    iteration = iteration + 1;
                };
            """
            copy_ir = directory / "copy_order.ll"
            copy_ir.write_bytes(self.run_checked(compiler_two, input=copy_order))
            copy_program = directory / "copy_order"
            self.link(copy_ir, copy_program)
            self.assertEqual(self.run_checked(copy_program), b"7\n42\n")

            grow_behavior = rb"""
                let expand = function(values: &GrowBuffer<Integer32>): Integer32 {
                    appendBytes(&values, b"0123456789\xff\0");
                    return 99;
                };
                let read = function(values: GrowBuffer<Integer32>, ignored: Integer32): Integer32 {
                    return values.length;
                };
                let values = growBuffer<Integer32>();
                printLine(values.length);
                printLine(appendBytes(&values, b""));
                printLine(append(&values, 7));
                printLine(read(values, expand(&values)));
                printLine(values.length);
                printLine(values[11]);
                printLine(values[12]);
                values[0] = expand(&values);
                printLine(values[0]);
                printLine(values.length);
                let index: *Integer32 = 0;
                while index < 1000 {
                    let local = growBuffer<Integer32>();
                    append(&local, index);
                    index = index + 1;
                    if index < 1000 { continue; };
                    break;
                };
                printLine(index);
            """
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

            for source in (b'printLine(b""[0]);', b'printLine(b"A"[-1]);', b'printLine(b"A"[1]);'):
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

            returns_source = rb"""
                let Value = record { count: Integer32; };
                let Empty = record { reserved: Integer32; };
                let Result = Value | Empty;
                let snapshot = function(value: &*Value): Value {
                    let saved = *value;
                    (*value).count = 42;
                    return saved;
                };
                let choose = function(count: Integer32): Result {
                    if count > 0 { return choose(count - 1); };
                    let result: Result = Value { count: 17 };
                    return result;
                };
                let bytes = function(): Bytes {
                    let payload = b"\0\xFF";
                    return payload;
                };
                let value: *Value = Value { count: 9 };
                printLine(snapshot(&value).count);
                printLine(value.count);
                match getType(let result = choose(1)) {
                    Value { printLine(result.count); },
                    Empty { printLine(result.reserved); },
                };
                printLine(bytes().length);
                printLine(bytes()[1]);
            """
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

            scope_values = b"""
                let select = function(firstFlag: Boolean, secondFlag: Boolean): Integer32 {
                    return if firstFlag 1 else if secondFlag scope {
                        yield 2;
                    } else 3;
                };
                printLine(select(true, true));
                printLine(select(false, true));
                printLine(select(false, false));
                let show = function(flag: Boolean): Integer32 {
                    let value = scope {
                        if flag { yield -3; };
                    };
                    printLine(value);
                    return 0;
                };
                show(true);
                show(false);
                let value = scope {
                    let inner = scope { yield 8; };
                    yield if true inner + 1 else 0;
                };
                printLine(value);
                while true {
                    scope { break; };
                };
                scope { yield 10; };
                if true 11 else 12;
                printLine(null);
            """
            scope_ir = directory / "scope_values.ll"
            scope_ir.write_bytes(self.run_checked(compiler_two, input=scope_values))
            scope_program = directory / "scope_values"
            self.link(scope_ir, scope_program)
            self.assertEqual(self.run_checked(scope_program), b"1\n2\n3\n-3\nnull\n9\nnull\n")

            constants = b"""
                let BUFFER_SIZE: Integer32 = compile 3;
                let OFFSET = compile -2;
                let read = function(): Integer32 {
                    let cells = buffer(BUFFER_SIZE);
                    cells[2] = OFFSET;
                    let BUFFER_SIZE = 10;
                    return BUFFER_SIZE + cells[2];
                };
                let items = buffer(BUFFER_SIZE);
                items[2] = BUFFER_SIZE;
                printLine(read());
                printLine(items[2]);
                let lowerCaseConstant = compile 5;
                let readLowerCase = function(): Integer32 { return lowerCaseConstant; };
                printLine(readLowerCase());
            """
            constants_ir = directory / "constants.ll"
            constants_ir.write_bytes(self.run_checked(compiler_two, input=constants))
            constants_program = directory / "constants"
            self.link(constants_ir, constants_program)
            self.assertEqual(self.run_checked(constants_program), b"8\n3\n5\n")

            compile_time = b"""
                let Empty = record { reserved: Integer32; };
                let Item = record { value: Integer32; };
                let Row = Empty | Item;
                let sum = compile function(count: Integer32): Integer32 {
                    if count == 0 { return 0; };
                    return count + sum(count - 1);
                };
                let change = compile function(row: &*Item): Integer32 {
                    (*row).value = (*row).value + 1;
                    return (*row).value;
                };
                let calculate = compile function(): Row {
                    hold item = Item { value: sum(5) };
                    change(&item);
                    let scratch = growBuffer<Integer32>();
                    append(&scratch, item.value);
                    appendBytes(&scratch, b"A");
                    let cells = buffer(2);
                    copyBytes(&cells, 0, b"B");
                    cells[1] = scratch[0];
                    hold i = 0;
                    hold total = 0;
                    while i < 2 {
                        total = total + cells[i];
                        i = i + 1;
                    };
                    return Item { value: total + scratch[1] };
                };
                let computed: Row = compile calculate();
                printLine(match getType(computed) {
                    Empty { yield computed.reserved; },
                    Item { yield computed.value; },
                });
                printLine(compile match getType(computed) {
                    Empty { yield readByte(); },
                    Item { yield computed.value + 1; },
                });
                let payload = compile scope { yield b"xyz"; };
                printLine(payload[1]);
                let local = compile 4;
                printLine(compile local * 2);
                printLine(compile scope {});
            """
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
                printLine(sum(if false mark(90) else mark(1), scope { yield mark(2); }));
                let choose = function(row: Row): Integer32 {
                    return match getType(row) {
                        Item { yield row.value; },
                        Empty { yield row.reserved; },
                    };
                };
                printLine(choose(if true Item { value: 4 } else Empty { reserved: 5 }));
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
                printLine(if true scope { initialized = 7; yield 0; }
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
                (b"print(1)", b"1:9: error: expected ';'\n"),
                (b"// heading\nprint(1)\nprint(2);\n", b"2:9: error: expected ';'\n"),
                (b"let value = 1;\r\n\tprint(value)\r\n", b"2:14: error: expected ';'\n"),
                (b"print((3);\n", b"1:10: error: expected ')'\n"),
                (b"print(scope { yield 2 });\n", b"1:22: error: expected ';'\n"),
                (b"// heading\nprint(missing);\n", b"2:7: error: unknown name 'missing'\n"),
                (b"hold count: *Integer32;\nprint(count);\n", b"2:7: error: variable may be uninitialized\n"),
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
                (b"let number: Integer32 = ;", rb"(?:syntax error|expected [^\n]+)"),
                (b"let number: Integer32 = true;", rb"type mismatch or invalid operation"),
                (b"printLine(missing);", rb"unknown name '[^'\n]+'"),
                (b"break;", rb"invalid control flow"),
                (b"let A = record { value: Integer32; }; let B = record { value: Integer32; }; "
                 b"let get = function(): A { return B { value: 1 }; };", rb"type mismatch or invalid operation"),
                (b"let A = record { value: Integer32; }; let B = record { value: Integer32; }; "
                 b"let C = record { value: Integer32; }; let AB = A | B; "
                 b"let get = function(): AB { return C { value: 1 }; };", rb"type mismatch or invalid operation"),
                (b"let Value = record { value: Integer32; }; "
                 b"let get = function(flag: Boolean): Value { if flag { return Value { value: 1 }; }; };", rb"invalid control flow"),
                (b"let get = function(): Bytes { return 1; };", rb"type mismatch or invalid operation"),
                (b'let get = function(): Integer32 { return b"x"; };', rb"type mismatch or invalid operation"),
                (b"let get = function(): Missing { return 0; };", rb"unknown name '[^'\n]+'"),
                (b"let get = function(): Buffer { let values = buffer(1); return values; };", rb"(?:syntax error|expected [^\n]+)"),
                (b"let values = growBuffer<Integer32>(); append(values, 1);", rb"type mismatch or invalid operation"),
                (b"let values = growBuffer<Integer32>(); append(&values, true);", rb"type mismatch or invalid operation"),
                (b"let values = growBuffer<Integer32>(); values.length = 1;", rb"type mismatch or invalid operation"),
                (b"let values = growBuffer<Integer32>(); printLine(values.capacity);", rb"type mismatch or invalid operation"),
                (b"let values = growBuffer<Integer32>(1);", rb"type mismatch or invalid operation"),
                (b"let Entry = record { count: Integer32; }; let values = growBuffer<Entry>(); "
                 b'appendBytes(&values, b"abc");', rb"type mismatch or invalid operation"),
                (b"let share = function(cells: &Buffer): Integer32 { return cells[0]; }; "
                 b"let cells = buffer(1); printLine(share(cells));", rb"type mismatch or invalid operation"),
                (b"let copy = function(cells: Buffer): Integer32 { return cells[0]; }; "
                 b"let cells = buffer(1); printLine(copy(&cells));", rb"type mismatch or invalid operation"),
                (b'let cells = buffer(1); copyBytes(cells, 0, b"A");', rb"type mismatch or invalid operation"),
                (b"let cells = buffer(1); let reference = &cells;", rb"type mismatch or invalid operation"),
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
                (b"let number: *Integer32 = 0; printLine(*number);", rb"type mismatch or invalid operation"),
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
                (b"yield 1;", rb"invalid control flow"),
                (b"let value: Integer32 = scope {};", rb"type mismatch or invalid operation"),
                (b"let ORDINARY = 3; let read = function(): Integer32 { return ORDINARY; };", rb"unknown name '[^'\n]+'"),
                (b"let ORDINARY = 3; let values = buffer(ORDINARY);", rb"type mismatch or invalid operation"),
                (b"let INPUT = compile readByte();", rb"compile expression depends on runtime data or I/O"),
                (b"let input = readByte(); let CAPACITY = compile input + 1;",
                 rb"compile expression depends on runtime data or I/O"),
                (b"let read = compile function(): Integer32 { return readByte(); }; "
                 b"let VALUE = compile read();", rb"compile expression depends on runtime data or I/O"),
                (b"let only = compile function(): Integer32 { return 2; }; printLine(only());",
                 rb"compile function must be called in a compile expression"),
                (b"let VALUE = compile 1 / 0;", rb"division by zero during compile-time evaluation"),
                (b"let VALUE = compile scope { while true {}; yield 0; };",
                 rb"compile-time evaluation limit exceeded"),
                (b"let SIZE = compile 3; let read = function(SIZE: Integer32): Integer32 { "
                 b"let values = buffer(SIZE); return 0; };", rb"type mismatch or invalid operation"),
                (b"let uninitialized: Integer32;", rb"(?:syntax error|expected [^\n]+)"),
                (b"hold rejected: Integer32 = 3;", rb"hold requires a mutable type annotation[^\n]+"),
                (b"let fixed = 3; fixed = 4;", rb"type mismatch or invalid operation"),
                (b"hold uninitialized: *Integer32; printLine(uninitialized);", rb"variable may be uninitialized"),
                (record + b"hold uninitialized: *Entry; printLine(uninitialized.count);", rb"variable may be uninitialized"),
                (b"hold maybe: *Boolean; let flag = false && (maybe = true); printLine(maybe);", rb"variable may be uninitialized"),
                (b"let result: *Integer32; let flag = false; "
                 b"if flag { result = 1; }; printLine(result);", rb"variable may be uninitialized"),
                (b"let result: *Integer32; let flag = false; "
                 b"if flag { hold result = 1; } else { result = 2; }; printLine(result);", rb"variable may be uninitialized"),
                (b"hold result: *Integer32; let flag = false; "
                 b"while flag { result = 1; }; printLine(result);", rb"variable may be uninitialized"),
                (union + b"let Bad = Item | Item;", rb"type mismatch or invalid operation"),
                (union + b"let Bad = Row | Item;", rb"type mismatch or invalid operation"),
                (b"let Empty = record {};", rb"type mismatch or invalid operation"),
                (b"let Entry = record { count: Integer32; count: Boolean; };", rb"type mismatch or invalid operation"),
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
                (b"let rows = buffer<Missing>(1);", rb"unknown name '[^'\n]+'"),
                (b"printLine(true < false);", rb"type mismatch or invalid operation"),
                (b"printLine(1 !== true);", rb"type mismatch or invalid operation"),
                (b"printLine(1 < 2 == 3);", rb"type mismatch or invalid operation"),
                (b"printLine(true / 2);", rb"type mismatch or invalid operation"),
                (b"printLine(2 % false);", rb"type mismatch or invalid operation"),
                (b"printLine(b'');", rb"invalid character or byte literal"),
                (b"printLine(b'AB');", rb"invalid character or byte literal"),
                (rb"printLine(b'\xG0');", rb"invalid character or byte literal"),
                (b'let bytes = b"unterminated;', rb"invalid character or byte literal"),
                (b'let bytes = b"standalone"; bytes[0] = 1;', rb"type mismatch or invalid operation"),
                (b'let bytes = b"abc"; printLine(bytes.capacity);', rb"type mismatch or invalid operation"),
                (b'let value: Bytes = 3;', rb"type mismatch or invalid operation"),
                (b'let get = function(value: Bytes): Integer32 { return value.length; }; printLine(get(3));', rb"type mismatch or invalid operation"),
                (b'let cells = growBuffer<Integer32>(); appendBytes(&cells, 3);', rb"type mismatch or invalid operation"),
                (b'let cells = buffer(2); copyBytes(&cells, true, b"A");', rb"type mismatch or invalid operation"),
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
