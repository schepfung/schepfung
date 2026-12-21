"""Exercise the Schepfung compiler after rebuilding it with itself."""

import errno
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

    def test_file_open_reads_and_closes_in_reverse_order(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link(ROOT / "bootstrap" / "schc.ll", compiler)
            first = directory / "첫 파일"
            second = directory / "second"
            first.write_bytes(b"ZA")
            second.write_bytes(b"QB")
            source = f"""
let printFirst = function(file: &File): Null {{
    let next = file.readByte();
    match getType(next) {{
        Byte {{ print(next); }},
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
        Byte {{ print(nextSecond); }},
        Null {{ quit 1; }},
        ReadError {{ quit 1; }},
    }};
}} handle (_: ScopeExit<CloseError>) quit 1;
print(999);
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
            self.link(ROOT / "bootstrap" / "schc.ll", compiler)
            first = directory / "first"
            second = directory / "second"
            first.write_bytes(b"A")
            second.write_bytes(b"B")
            source = f"""
let closeFiles = function(): Null ! ScopeExit<CloseError> {{
    return scope {{
        let first = File::open("{first}") handle (error: OpenError) {{
            print(error.code);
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
result handle (failure: ScopeExit<CloseError>) {{
    print(failure.errors.length);
    print(failure.errors[0].code);
    let last = failure.errors[1];
    print(last.code);
}};
print(999);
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

int observe_close(int fd) {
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
        print(error.code);
    }};
    match getType(file) {{
        File {{ quit 1; }},
        Null {{ print(777); }},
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
            self.link(ROOT / "bootstrap" / "schc.ll", compiler)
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
let a = forward();
let b: Integer32 ! ReadError = a handle (error: ScopeExit<CloseError>) {{
    print(error.errors.length);
    yield 7;
}};
let c: Integer32 = b handle (_: ReadError) {{
    print(102);
    yield 9;
}};
print(c);
""".encode()
            ir = directory / "effects.ll"
            generated = self.run_checked(compiler, input=source)
            ir.write_bytes(generated.replace(b"@read(", b"@observe_read("))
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
            self.run_checked("clang", "-Dclose=observe_close", "-c", ROOT / "runtime" / "file.c", "-o", runtime)
            program = directory / "effects"
            self.run_checked("clang", "-Wno-override-module", ir, runtime, probe, "-o", program)
            for fail_read, fail_close, expected in (
                (False, False, b"5\n"),
                (False, True, b"1\n7\n"),
                (True, False, b"102\n9\n"),
                (True, True, b"1\n102\n9\n"),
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
            ir.write_bytes(self.run_checked(compiler, input=keeping).replace(b"@read(", b"@observe_read("))
            keep_program = directory / "keep"
            self.run_checked("clang", "-Wno-override-module", ir, runtime, probe, "-o", keep_program)
            failed_close = dict(os.environ, SCHEPFUNG_TEST_CLOSE_FAILURE="1")
            self.assertEqual(self.run_checked(keep_program, env=failed_close), b"1\n5\n")
            failed_both = dict(failed_close, SCHEPFUNG_TEST_READ_FAILURE="1")
            self.assertEqual(self.run_checked(keep_program, env=failed_both), b"1\n102\n0\n")

            unsafe_keep = keeping.replace(b"keep else 0;", b"keep;")
            rejected = subprocess.run([compiler], input=unsafe_keep, capture_output=True, check=False, timeout=30)
            self.assertEqual(rejected.returncode, 1)
            self.assertIn(b"use keep else", rejected.stderr)

            fallback = b"let fallback = function(): Integer32 { print(123); return 0; };\n"
            lazy_keep = fallback + keeping.replace(b"keep;\n};", b"keep else fallback();\n};", 1)
            ir.write_bytes(self.run_checked(compiler, input=lazy_keep).replace(b"@read(", b"@observe_read("))
            self.run_checked("clang", "-Wno-override-module", ir, runtime, probe, "-o", keep_program)
            self.assertEqual(self.run_checked(keep_program, env=failed_close), b"1\n5\n")
            self.assertEqual(self.run_checked(keep_program, env=failed_both), b"1\n102\n0\n")

            unreadable = source[:source.index(b"let c:")] + b"print(b);"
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
print(result);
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
            self.link(ROOT / "bootstrap" / "schc.ll", compiler)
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
    Byte { print(before); },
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
    (void)fd;
    (void)bytes;
    (void)length;
    errno = ENOSPC;
    return -1;
}
""")
            runtime = directory / "write-error.o"
            self.run_checked("clang", "-Dwrite=observe_write", "-c", runtime_file, "-o", runtime)
            caught = """
let written: Null ! WriteError = output.writeByte(next);
written handle (_: WriteError) { print(77); };
"""
            compile_program(source(f'openWrite("{destination}")', action=caught), runtime, probe)
            self.assertEqual(self.run_checked(program), b"77\n")
            self.assertEqual(destination.read_bytes(), b"")

    def test_copy_borrows_files_and_standard_streams(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link(ROOT / "bootstrap" / "schc.ll", compiler)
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
print(9);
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

            example = ROOT / "examples" / "core0_25_2.schepf"
            ir.write_bytes(self.run_checked(compiler, input=example.read_bytes()))
            self.run_checked("clang", "-Wno-override-module", ir, runtime, "-o", program)
            self.assertEqual(self.run_checked(program, input=standard_bytes), standard_bytes)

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
            self.link(ROOT / "bootstrap" / "schc.ll", compiler)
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
            self.link(ROOT / "bootstrap" / "schc.ll", compiler)
            ir = directory / "read.ll"
            program = directory / "read"
            source = b"""
let read = function(): (Integer32 | Null) ! ReadError {
    return readByte();
};
let next: (Integer32 | Null) ! ReadError = read();
match getType(next) {
    Integer32 { print(next); },
    Null { print(null); },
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
                b"print(readByte() + 1);",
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
            self.link(ROOT / "bootstrap" / "schc.ll", compiler)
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
                print(describe(-1));
                print(describe(5));
                print(describe(10));
                print(compile true !== false);
                let check = function(): Boolean { print(99); return false; };
                print(false !&& check());
                print(true !|| check());
                print(true !&& check());
                print(false !|| check());
                print(compile false !&& check());
                print(compile true !|| check());
                print(compile true !&& false);
                print(compile false !|| true);
                print(4 !< 3 && 3 !<= 2 && 1 !> 1 && 1 !>= 2);
                print(compile 4 !< 3 && 3 !<= 2 && 1 !> 1 && 1 !>= 2);
                print(3 < 5 !== false);
                print(true == false);
                print(true !&& true && false);
                print(false !|| true && false);
                print(if false 1 else if true 2 else 3);
            """
            ir.write_bytes(self.run_checked(compiler, input=source))
            self.link(ir, program)
            self.assertEqual(
                self.run_checked(program),
                b"0\n1\n2\ntrue\ntrue\nfalse\n99\ntrue\n99\ntrue\n"
                b"true\nfalse\ntrue\nfalse\ntrue\ntrue\ntrue\nfalse\nfalse\ntrue\n2\n",
            )
            for source in (b"print(1 != 2);", b"print(!!true);", b"print(1 !!= 2);"):
                with self.subTest(source=source):
                    rejected = subprocess.run(
                        [compiler], input=source, capture_output=True, check=False, timeout=30,
                    )
                    self.assertEqual((rejected.returncode, rejected.stdout), (1, b""))
                    self.assertIn(b"invalid character", rejected.stderr)

    def test_statement_termination_and_discard(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link(ROOT / "bootstrap" / "schc.ll", compiler)
            source = b"""
                hold counter = 0;
                let bump = function(value: Integer32): Integer32 {
                    print(value);
                    return value;
                };
                2 + bump(1);
                let cells = buffer(1);
                &cells;
                let result = (let added: Integer32 = if true 2 else 0);
                print(result + added);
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
                print(while counter < 4 {
                    counter = counter + 1;
                    if counter == 2 { continue; };
                    if counter == 3 { break; };
                });
                print(counter);
                let value = readByte();
                match getType(value) {
                    Integer32 { bump(value); },
                    Null { bump(0); },
                    ReadError { quit 1; },
                };
                print(if true { bump(5); } else { bump(6); });
                print(if false 9);
                print(compile (let folded = 6) + folded);
                print(compile while false {});
                print(compile scope {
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
                b"if true { print(1); }",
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

    def test_self_hosting_and_core_examples(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            self.run_checked(
                BUILD_SCRIPT, directory, timeout=90, env={**os.environ, "PYTHON": sys.executable},
            )
            compiler_two = directory / "schc"
            previous_ir = directory / "core0_22.ll"
            previous_ir.write_bytes(self.run_checked("git", "show", "core-0.22:bootstrap/schc.ll"))
            previous_compiler = directory / "schc-core0_22"
            self.link(previous_ir, previous_compiler)

            pre_semicolon_ir = directory / "core0_25_1.ll"
            pre_semicolon_ir.write_bytes(self.run_checked("git", "show", "core-0.25.1:bootstrap/schc.ll"))
            pre_semicolon_compiler = directory / "schc-core0_25_1"
            self.link(pre_semicolon_ir, pre_semicolon_compiler)

            driver_root = directory / "driver"
            driver_scripts = driver_root / "scripts"
            driver_scripts.mkdir(parents=True)
            (driver_root / "build").symlink_to(directory, target_is_directory=True)
            driver = driver_scripts / "emit-llvm.sh"
            driver.write_bytes((ROOT / "scripts" / driver.name).read_bytes())
            source = ROOT / "examples" / "core0_19.schepf"
            optimized_ir = directory / "optimized.ll"
            optimized_ir.write_bytes(self.run_checked("sh", driver, source))
            self.assertNotIn(b"alloca", optimized_ir.read_bytes())
            optimized_program = directory / "optimized"
            self.link(optimized_ir, optimized_program)
            self.assertEqual(self.run_checked(optimized_program), b"3\n22\n6\n12\n")

            invalid_source = directory / "invalid.schepf"
            invalid_source.write_bytes(b"print(1)")
            rejected = subprocess.run(
                ["sh", driver, invalid_source], cwd=ROOT, capture_output=True, timeout=30, check=False,
            )
            self.assertEqual(rejected.returncode, 1)
            self.assertEqual(rejected.stdout, b"")
            self.assertEqual(rejected.stderr, b"1:9: error: expected ';'\n")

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
                ("core0_9", b"", b"42\ntrue\n41\n"),
                ("core0_10", b"", b"0\n42\n"),
                ("core0_11", b"", b"42\ntrue\n41\n"),
                ("value_arguments", b"", b"22\n77\n21\n42\n42\n"),
                ("core0_12", b"", b"40\n41\n40\n1\n40\ngrown\n"),
                ("core0_13", b"", b"2\n0\n255\n\x00\xff"),
                ("core0_14", b"", b"7\n42\nfound\n"),
                ("core0_15", b"", b"7\n42\n0\nfound\n"),
                ("core0_16", b"", b"a = 2\nb = 2\na = null\n"),
                ("core0_17", b"", b"3\n6\n9\n6\n"),
                ("core0_19", b"", b"3\n22\n6\n12\n"),
                ("core0_20", b"", b"65\n64\nfalse\n"),
                ("core0_21", b"", b"5\n0\n2\n1\n1\n3\n"),
                ("core0_22", b"", b"20\n21\n20\n42\n14\n"),
                ("core0_24", b"", b"0\n1\n2\ntrue\n"),
            )
            historical_failures = {
                "core0_10": rb"expected 'getType'",
                "core0_14": rb"expected ';'",
                "core0_15": rb"expected ';'",
                "core0_16": rb"hold requires a mutable type annotation[^\n]*",
            }
            for example, data, expected in examples:
                with self.subTest(example=example):
                    example_ir = directory / "example.ll"
                    executable = directory / "example"
                    extension = "schepf" if example in {"core0_15", "core0_16", "core0_17", "core0_19", "core0_20", "core0_21", "core0_22", "core0_24"} else "sch"
                    program = (ROOT / "examples" / f"{example}.{extension}").read_bytes()
                    compiler = pre_semicolon_compiler
                    if example in {"core0_6", "core0_7", "core0_20"}:
                        compiler = previous_compiler
                    if example in {"core0_5", "core0_8", "core0_9"}:
                        # The historical examples use the original implicit buffer borrowing rule.
                        compiler = directory / "schc-borrow-bridge"
                    if example in historical_failures:
                        rejected = subprocess.run(
                            [compiler_two], input=program, capture_output=True, timeout=30, check=False,
                        )
                        self.assertEqual((rejected.returncode, rejected.stdout), (1, b""))
                        self.assertRegex(
                            rejected.stderr, rb"^\d+:\d+: error: " + historical_failures[example] + rb"\n$",
                        )
                        version = "0_14" if example in {"core0_10", "core0_14"} else "0_16"
                        compiler = directory / f"schc-core{version}"
                    example_ir.write_bytes(self.run_checked(compiler, input=program))
                    self.link(example_ir, executable)
                    self.assertEqual(self.run_checked(executable, input=data), expected)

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
                b"let Counter = class { let count: Integer32 = 1; }; print(Counter().count);",
                b"let Counter = class { public let add: Method<*Self> = method(): Integer32 { return 1; }; }; print(Counter().add());",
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
                print(1 + 2 == 3);
                print(!(-2147483648 !== -2147483648));
                print(2147483647 !== -2147483648 && 0 == 0);
                print(2 == 3);
                print(3 !== 3);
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
            self.assertRegex(literal_error.stderr, rb"^\d+:\d+: error: type mismatch or invalid operation\n$")

            literals = rb"""
                let cells = buffer(6);
                cells[0] = b'X';
                cells[5] = b'Y';
                print(copyBytes(&cells, 1, b"A\xFF\0\n"));
                print(copyBytes(&cells, 6, b""));
                let index: *Integer32 = 0;
                while index < 6 {
                    writeByte(cells[index]);
                    index = index + 1;
                };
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

            record = b"let Entry = record { count: Integer32; readyFlag: Boolean; }; "
            record_cases = (
                (b"let rows = buffer<Entry>(1); print(rows[0].count); print(rows[0].readyFlag);",
                 b"0\nfalse\n", 0),
                (b"let rows = buffer<Entry>(1); print(rows[-1].count);", b"", 1),
                (b"let rows = buffer<Entry>(1); rows[1] = Entry { count: 1, readyFlag: true };",
                 b"", 1),
                (b"let rows = buffer<Entry>(1); let index: *Integer32 = 0; "
                 b"while index < 2 { let local = buffer<Entry>(1); print(local[0].count); "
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
                b"print(1 / 0);",
                b"print(1 % 0);",
                b'let cells = buffer(2); copyBytes(&cells, -1, b"A"); print(65);',
                b'let cells = buffer(2); copyBytes(&cells, 1, b"AB"); print(65);',
                b'let cells = buffer(2); copyBytes(&cells, 3, b""); print(65);',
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
                let create = function(): Integer32 { print(99); return 7; };
                let set = function(rows: &Buffer<Row>): Integer32 {
                    rows[0] = Empty { reserved: 13 };
                    return 0;
                };
                let rows = buffer<Row>(2, Item { value: create() });
                let snapshot: Row = rows[0];
                set(&rows);
                match getType(let row = rows[0]) {
                    Empty { print(row.reserved); },
                    Item { print(row.value); },
                };
                match getType(snapshot) {
                    Item { print(snapshot.value); },
                    Empty { print(snapshot.reserved); },
                };
                rows[1] = snapshot;
                match getType(let row = rows[1]) {
                    Empty { print(row.reserved); },
                    Item { print(row.value); },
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
                    print(inspect(&value));
                    print(value.count);
                    print(value.readyFlag = false);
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
                print(read(cells, overwrite(&cells)));
                print(cells[0]);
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
                print(values.length);
                print(appendBytes(&values, b""));
                print(append(&values, 7));
                print(read(values, expand(&values)));
                print(values.length);
                print(values[11]);
                print(values[12]);
                values[0] = expand(&values);
                print(values[0]);
                print(values.length);
                let index: *Integer32 = 0;
                while index < 1000 {
                    let local = growBuffer<Integer32>();
                    append(&local, index);
                    index = index + 1;
                    if index < 1000 { continue; };
                    break;
                };
                print(index);
            """
            grow_ir = directory / "grow.ll"
            grow_ir.write_bytes(self.run_checked(compiler_two, input=grow_behavior))
            grow_program = directory / "grow"
            self.link(grow_ir, grow_program)
            self.assertEqual(
                self.run_checked(grow_program), b"0\n0\n0\n1\n13\n255\n0\n99\n25\n1000\n",
            )

            for access in (b"print(values[-1]);", b"print(values[1]);", b"values[1] = 2;"):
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
                print(lengthOf(letter));
                print(lengthOf(EmptyBytes));
                print(appendBytes(&output, b"\0\xFF"));
                print(appendBytes(&output, letter));
                print(output[0]);
                print(output[1]);
                print(output[2]);
            """
            bytes_ir = directory / "bytes.ll"
            bytes_ir.write_bytes(self.run_checked(compiler_two, input=byte_values))
            bytes_program = directory / "bytes"
            self.link(bytes_ir, bytes_program)
            self.assertEqual(self.run_checked(bytes_program), b"3\n0\n0\n2\n0\n255\n108\n")

            for source in (b'print(b""[0]);', b'print(b"A"[-1]);', b'print(b"A"[1]);'):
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
                print(snapshot(&value).count);
                print(value.count);
                match getType(let result = choose(1)) {
                    Value { print(result.count); },
                    Empty { print(result.reserved); },
                };
                print(bytes().length);
                print(bytes()[1]);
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
                print(read(Empty { reserved: 7 }, true));
                print(read(Item { value: 40 }, true));
                print(read(Item { value: 40 }, false));
                let row: Row = Item { value: 99 };
                match getType(row) { Empty { yield row.reserved; }, Item { yield row.value; }, };
                print(43);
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
                print(select(true, true));
                print(select(false, true));
                print(select(false, false));
                let show = function(flag: Boolean): Integer32 {
                    let value = scope {
                        if flag { yield -3; };
                    };
                    print(value);
                    return 0;
                };
                show(true);
                show(false);
                let value = scope {
                    let inner = scope { yield 8; };
                    yield if true inner + 1 else 0;
                };
                print(value);
                while true {
                    scope { break; };
                };
                scope { yield 10; };
                if true 11 else 12;
                print(null);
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
                print(read());
                print(items[2]);
                let lowerCaseConstant = compile 5;
                let readLowerCase = function(): Integer32 { return lowerCaseConstant; };
                print(readLowerCase());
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
                print(match getType(computed) {
                    Empty { yield computed.reserved; },
                    Item { yield computed.value; },
                });
                print(compile match getType(computed) {
                    Empty { yield readByte(); },
                    Item { yield computed.value + 1; },
                });
                let payload = compile scope { yield b"xyz"; };
                print(payload[1]);
                let local = compile 4;
                print(compile local * 2);
                print(compile scope {});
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
                print(choose(true));
                print(choose(false));
                print(afterLoop(true));
                print(afterLoop(false));
                print(afterScope(true));
                print(afterScope(false));
                print(afterMatch(Item { value: 9 }));
                hold entry = Item { value: 10 };
                entry = Item { value: 11 };
                print(entry.value);
                hold bytes: *Bytes;
                bytes = b"ok";
                print(bytes.length);
            """
            assignment_ir = directory / "assignment_paths.ll"
            assignment_ir.write_bytes(self.run_checked(compiler_two, input=assignment_paths))
            assignment_program = directory / "assignment_paths"
            self.link(assignment_ir, assignment_program)
            self.assertEqual(self.run_checked(assignment_program), b"3\n4\n5\n6\n7\n8\n9\n11\n2\n")

            embedded_controls = union + b"""
                let mark = function(value: Integer32): Integer32 { print(value); return value; };
                let sum = function(left: Integer32, right: Integer32): Integer32 { return left + right; };
                print(sum(if false mark(90) else mark(1), scope { yield mark(2); }));
                let choose = function(row: Row): Integer32 {
                    return match getType(row) {
                        Item { yield row.value; },
                        Empty { yield row.reserved; },
                    };
                };
                print(choose(if true Item { value: 4 } else Empty { reserved: 5 }));
                print((scope { yield Item { value: 5 }; }).value);
                let take = function(flag: Boolean): Integer32 {
                    return 100 + (if flag { return 8; } else 3);
                };
                print(take(true));
                print(take(false));
                let escaped = scope {
                    print(1 + (if true { yield 7; } else 0));
                    yield 99;
                };
                print(escaped);
                let shortcut = scope {
                    let choice = true || (if true { yield 98; } else { yield 99; });
                    if choice { yield 6; };
                    yield 0;
                };
                print(shortcut);
                hold initialized: *Integer32;
                print(if true scope { initialized = 7; yield 0; }
                      else scope { initialized = 9; yield 0; });
                print(initialized);
                while true { print(scope { break; }); };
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
                print(total);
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
                (b"print(missing);", rb"unknown name '[^'\n]+'"),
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
                (b"let values = growBuffer<Integer32>(); print(values.capacity);", rb"type mismatch or invalid operation"),
                (b"let values = growBuffer<Integer32>(1);", rb"type mismatch or invalid operation"),
                (b"let Entry = record { count: Integer32; }; let values = growBuffer<Entry>(); "
                 b'appendBytes(&values, b"abc");', rb"type mismatch or invalid operation"),
                (b"let share = function(cells: &Buffer): Integer32 { return cells[0]; }; "
                 b"let cells = buffer(1); print(share(cells));", rb"type mismatch or invalid operation"),
                (b"let copy = function(cells: Buffer): Integer32 { return cells[0]; }; "
                 b"let cells = buffer(1); print(copy(&cells));", rb"type mismatch or invalid operation"),
                (b'let cells = buffer(1); copyBytes(cells, 0, b"A");', rb"type mismatch or invalid operation"),
                (b"let cells = buffer(1); let reference = &cells;", rb"type mismatch or invalid operation"),
                (borrow + b"let state = State { count: 1, readyFlag: false }; state.count = 2;", rb"type mismatch or invalid operation"),
                (borrow + b"let state: *State = State { count: 1, readyFlag: false }; state.count = true;", rb"type mismatch or invalid operation"),
                (borrow + b"let state: *State = State { count: 1, readyFlag: false }; state.missing = 2;", rb"type mismatch or invalid operation"),
                (borrow + b"let state: *State = State { count: 1, readyFlag: false }; let reference = &state;", rb"type mismatch or invalid operation"),
                (borrow + b"let read = function(state: &*State): Integer32 { return (*state).count; }; "
                 b"let state = State { count: 1, readyFlag: false }; print(read(&state));", rb"type mismatch or invalid operation"),
                (borrow + b"let read = function(state: &*State): Integer32 { return (*state).count; }; "
                 b"print(read(&State { count: 1, readyFlag: false }));", rb"type mismatch or invalid operation"),
                (borrow + b"let Other = record { count: Integer32; readyFlag: Boolean; }; "
                 b"let read = function(state: &*State): Integer32 { return (*state).count; }; "
                 b"let other: *Other = Other { count: 1, readyFlag: false }; print(read(&other));", rb"type mismatch or invalid operation"),
                (borrow + b"let escape = function(state: &*State): Integer32 { return state; };", rb"type mismatch or invalid operation"),
                (borrow + b"let value = buffer<State>(1); value[0].count = 2;", rb"type mismatch or invalid operation"),
                (b"let number: *Integer32 = 0; print(*number);", rb"type mismatch or invalid operation"),
                (union + b"let rows = buffer<Row>(1);", rb"type mismatch or invalid operation"),
                (union + b"let rows = buffer<Row>(1, 42);", rb"type mismatch or invalid operation"),
                (union + b"let rows = buffer<Row>(1, Item { value: 1 }, Item { value: 2 });", rb"type mismatch or invalid operation"),
                (union + b"let rows = buffer<Row>(1, Item { value: 1 }); "
                 b"match getType(let row = rows[0]) { Item { print(row.value); }, };", rb"missing match branch"),
                (union + b"let value: Row = Item { value: 1 }; "
                 b"match getType(value) { Item {}, Item {}, };", rb"type mismatch or invalid operation"),
                (union + b"let Extra = record { value: Integer32; }; "
                 b"let rows = buffer<Row>(1, Extra { value: 1 });", rb"type mismatch or invalid operation"),
                (union + b"let item: Row = Item { value: 1 }; print(item.value);", rb"type mismatch or invalid operation"),
                (union + b"let item: Row = Item { value: 1 }; "
                 b"match getType(item) { Item {}, Empty {}, } print(item.value);", rb"(?:syntax error|expected [^\n]+)"),
                (union + b"let row: Row = Item { value: 1 }; "
                 b"match getType(let inner = row) { Item {} , Empty {} , }; print(inner.value);", rb"unknown name '[^'\n]+'"),
                (union + b"let row: Row = Item { value: 1 }; "
                 b"match getType(row) { Item {} , };", rb"missing match branch"),
                (union + b"let row: Row = Item { value: 1 }; "
                 b"let result = match getType(row) { Item { yield row.value; }, Empty {}, };", rb"invalid control flow"),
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
                (b"let only = compile function(): Integer32 { return 2; }; print(only());",
                 rb"compile function must be called in a compile expression"),
                (b"let VALUE = compile 1 / 0;", rb"division by zero during compile-time evaluation"),
                (b"let VALUE = compile scope { while true {}; yield 0; };",
                 rb"compile-time evaluation limit exceeded"),
                (b"let SIZE = compile 3; let read = function(SIZE: Integer32): Integer32 { "
                 b"let values = buffer(SIZE); return 0; };", rb"type mismatch or invalid operation"),
                (b"let uninitialized: Integer32;", rb"(?:syntax error|expected [^\n]+)"),
                (b"hold rejected: Integer32 = 3;", rb"hold requires a mutable type annotation[^\n]+"),
                (b"let fixed = 3; fixed = 4;", rb"type mismatch or invalid operation"),
                (b"hold uninitialized: *Integer32; print(uninitialized);", rb"variable may be uninitialized"),
                (record + b"hold uninitialized: *Entry; print(uninitialized.count);", rb"variable may be uninitialized"),
                (b"hold maybe: *Boolean; let flag = false && (maybe = true); print(maybe);", rb"variable may be uninitialized"),
                (b"let result: *Integer32; let flag = false; "
                 b"if flag { result = 1; }; print(result);", rb"variable may be uninitialized"),
                (b"let result: *Integer32; let flag = false; "
                 b"if flag { hold result = 1; } else { result = 2; }; print(result);", rb"variable may be uninitialized"),
                (b"hold result: *Integer32; let flag = false; "
                 b"while flag { result = 1; }; print(result);", rb"variable may be uninitialized"),
                (union + b"let Bad = Item | Item;", rb"type mismatch or invalid operation"),
                (union + b"let Bad = Row | Item;", rb"type mismatch or invalid operation"),
                (b"let Empty = record {};", rb"type mismatch or invalid operation"),
                (b"let Entry = record { count: Integer32; count: Boolean; };", rb"type mismatch or invalid operation"),
                (record + b"let row = Entry { count: 1 };", rb"type mismatch or invalid operation"),
                (record + b"let row = Entry { count: 1, count: 2 };", rb"type mismatch or invalid operation"),
                (record + b"let row = Entry { count: true, readyFlag: false };", rb"type mismatch or invalid operation"),
                (record + b"let row = Entry { count: 1, readyFlag: false }; print(row.missing);", rb"type mismatch or invalid operation"),
                (record + b"let rows = buffer<Entry>(524289);", rb"integer or buffer capacity is out of range"),
                (record + b"let rows = buffer<Entry>(1); rows[0] = 42;", rb"type mismatch or invalid operation"),
                (record + b"let rows = buffer<Entry>(1); let alias = rows;", rb"type mismatch or invalid operation"),
                (record + b"let Other = record { count: Integer32; readyFlag: Boolean; }; "
                 b"let rows = buffer<Entry>(1); let other = buffer<Other>(1); rows[0] = other[0];", rb"type mismatch or invalid operation"),
                (record + b"let Other = record { count: Integer32; readyFlag: Boolean; }; "
                 b"let read = function(rows: Buffer<Entry>): Integer32 { return rows[0].count; }; "
                 b"let other = buffer<Other>(1); print(read(other));", rb"type mismatch or invalid operation"),
                (b"let rows = buffer<Missing>(1);", rb"unknown name '[^'\n]+'"),
                (b"print(true < false);", rb"type mismatch or invalid operation"),
                (b"print(1 !== true);", rb"type mismatch or invalid operation"),
                (b"print(1 < 2 == 3);", rb"type mismatch or invalid operation"),
                (b"print(true / 2);", rb"type mismatch or invalid operation"),
                (b"print(2 % false);", rb"type mismatch or invalid operation"),
                (b"print(b'');", rb"invalid character or byte literal"),
                (b"print(b'AB');", rb"invalid character or byte literal"),
                (rb"print(b'\xG0');", rb"invalid character or byte literal"),
                (b'let bytes = b"unterminated;', rb"invalid character or byte literal"),
                (b'let bytes = b"standalone"; bytes[0] = 1;', rb"type mismatch or invalid operation"),
                (b'let bytes = b"abc"; print(bytes.capacity);', rb"type mismatch or invalid operation"),
                (b'let value: Bytes = 3;', rb"type mismatch or invalid operation"),
                (b'let get = function(value: Bytes): Integer32 { return value.length; }; print(get(3));', rb"type mismatch or invalid operation"),
                (b'let cells = growBuffer<Integer32>(); appendBytes(&cells, 3);', rb"type mismatch or invalid operation"),
                (b'let cells = buffer(2); copyBytes(&cells, true, b"A");', rb"type mismatch or invalid operation"),
            ):
                with self.subTest(invalid=invalid):
                    result = subprocess.run(
                        [compiler_two], input=invalid, capture_output=True, timeout=30, check=False,
                    )
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, b"")
                    self.assertRegex(result.stderr, rb"^[1-9]\d*:[1-9]\d*: error: " + diagnostic + rb"\n$")
