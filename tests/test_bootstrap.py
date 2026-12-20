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

    def test_read_byte_result(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            compiler = directory / "schc"
            self.link(ROOT / "bootstrap" / "schc.ll", compiler)
            ir = directory / "read.ll"
            program = directory / "read"
            source = (ROOT / "examples" / "core0_23.schepf").read_bytes()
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
            source = (ROOT / "examples" / "core0_24.schepf").read_bytes()
            source += b"""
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
            )
            for example, data, expected in examples:
                with self.subTest(example=example):
                    example_ir = directory / "example.ll"
                    executable = directory / "example"
                    extension = "schepf" if example in {"core0_15", "core0_16", "core0_17", "core0_19", "core0_20", "core0_21", "core0_22"} else "sch"
                    program = (ROOT / "examples" / f"{example}.{extension}").read_bytes()
                    compiler = compiler_two
                    if example in {"core0_6", "core0_7", "core0_20"}:
                        compiler = previous_compiler
                    if example in {"core0_5", "core0_8", "core0_9"}:
                        # The historical examples use the original implicit buffer borrowing rule.
                        compiler = directory / "schc-borrow-bridge"
                    if example in {"core0_10", "core0_14"}:
                        rejected = subprocess.run(
                            [compiler_two], input=program, capture_output=True, timeout=30, check=False,
                        )
                        self.assertEqual(rejected.returncode, 1)
                        self.assertEqual(rejected.stdout, b"")
                        self.assertRegex(rejected.stderr, rb"^\d+:\d+: error: expected 'getType'\n$")
                        compiler = directory / "schc-core0_14"
                    if example in {"core0_15", "core0_16"}:
                        rejected = subprocess.run(
                            [compiler_two], input=program, capture_output=True, timeout=30, check=False,
                        )
                        self.assertEqual(rejected.returncode, 1)
                        self.assertEqual(rejected.stdout, b"")
                        self.assertRegex(rejected.stderr, rb"^\d+:\d+: error: hold requires a mutable type annotation")
                        compiler = directory / "schc-core0_16"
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

            record = b"let Entry = record { count: Integer32; readyFlag: Boolean; }; "
            record_cases = (
                (b"let rows = buffer<Entry>(1); print(rows[0].count); print(rows[0].readyFlag);",
                 b"0\nfalse\n", 0),
                (b"let rows = buffer<Entry>(1); print(rows[-1].count);", b"", 1),
                (b"let rows = buffer<Entry>(1); rows[1] = Entry { count: 1, readyFlag: true };",
                 b"", 1),
                (b"let rows = buffer<Entry>(1); let index: *Integer32 = 0; "
                 b"while index < 2 { let local = buffer<Entry>(1); print(local[0].count); "
                 b"local[0] = Entry { count: 7, readyFlag: false }; index = index + 1; }",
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
                }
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
                }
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
                    if index < 1000 { continue; }
                    break;
                }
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
                    if count > 0 { return choose(count - 1); }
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
                            }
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
                        if flag { yield -3; }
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
                }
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
                    if count == 0 { return 0; }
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
                    }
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
                    if flag { return 3; } else { result = 4; }
                    return result;
                };
                let afterLoop = function(flag: Boolean): Integer32 {
                    hold result: *Integer32;
                    while true {
                        if flag { result = 5; break; }
                        result = 6;
                        break;
                    }
                    return result;
                };
                let afterScope = function(flag: Boolean): Integer32 {
                    hold result: *Integer32;
                    scope {
                        if flag { result = 7; yield 0; }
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
                    if choice { yield 6; }
                    yield 0;
                };
                print(shortcut);
                hold initialized: *Integer32;
                print(if true scope { initialized = 7; yield 0; }
                      else scope { initialized = 9; yield 0; });
                print(initialized);
                while true { print(scope { break; }); }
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
                }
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
                 b"let get = function(flag: Boolean): Value { if flag { return Value { value: 1 }; } };", rb"invalid control flow"),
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
                (b"let value = if true { print(1); } else 2;", rb"invalid control flow"),
                (b"let value = if true 1;", rb"(?:syntax error|expected [^\n]+)"),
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
                (b"let VALUE = compile scope { while true {} yield 0; };",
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
                 b"if flag { result = 1; } print(result);", rb"variable may be uninitialized"),
                (b"let result: *Integer32; let flag = false; "
                 b"if flag { hold result = 1; } else { result = 2; } print(result);", rb"variable may be uninitialized"),
                (b"hold result: *Integer32; let flag = false; "
                 b"while flag { result = 1; } print(result);", rb"variable may be uninitialized"),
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
