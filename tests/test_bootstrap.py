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
            )
            for example, data, expected in examples:
                with self.subTest(example=example):
                    example_ir = directory / "example.ll"
                    executable = directory / "example"
                    extension = "schepf" if example in {"core0_15", "core0_16", "core0_17"} else "sch"
                    program = (ROOT / "examples" / f"{example}.{extension}").read_bytes()
                    compiler = compiler_two
                    if example in {"core0_5", "core0_8", "core0_9"}:
                        # The historical examples use the original implicit buffer borrowing rule.
                        compiler = directory / "schc-borrow-bridge"
                    if example in {"core0_10", "core0_14"}:
                        rejected = subprocess.run(
                            [compiler_two], input=program, capture_output=True, timeout=30, check=False,
                        )
                        self.assertEqual(rejected.returncode, 1)
                        self.assertEqual(rejected.stdout, b"")
                        self.assertTrue(rejected.stderr.endswith(b":4\n"), rejected.stderr)
                        compiler = directory / "schc-core0_14"
                    if example in {"core0_15", "core0_16"}:
                        rejected = subprocess.run(
                            [compiler_two], input=program, capture_output=True, timeout=30, check=False,
                        )
                        self.assertEqual(rejected.returncode, 1)
                        self.assertEqual(rejected.stdout, b"")
                        self.assertTrue(rejected.stderr.endswith(b":6\n"), rejected.stderr)
                        compiler = directory / "schc-core0_16"
                    example_ir.write_bytes(self.run_checked(compiler, input=program))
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
                let end = copyBytes(&cells, 1, b'A');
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

            for invalid, diagnostic in (
                (b"let number: Integer32 = ;", b":4\n"),
                (b"let number: Integer32 = true;", b":6\n"),
                (b"print(missing);", b":7\n"),
                (b"break;", b":8\n"),
                (b"let A = record { value: Integer32; }; let B = record { value: Integer32; }; "
                 b"let get = function(): A { return B { value: 1 }; };", b":6\n"),
                (b"let A = record { value: Integer32; }; let B = record { value: Integer32; }; "
                 b"let C = record { value: Integer32; }; let AB = A | B; "
                 b"let get = function(): AB { return C { value: 1 }; };", b":6\n"),
                (b"let Value = record { value: Integer32; }; "
                 b"let get = function(flag: Boolean): Value { if flag { return Value { value: 1 }; } };", b":8\n"),
                (b"let get = function(): Bytes { return 1; };", b":6\n"),
                (b'let get = function(): Integer32 { return b"x"; };', b":6\n"),
                (b"let get = function(): Missing { return 0; };", b":7\n"),
                (b"let get = function(): Buffer { let values = buffer(1); return values; };", b":4\n"),
                (b"let values = growBuffer<Integer32>(); append(values, 1);", b":6\n"),
                (b"let values = growBuffer<Integer32>(); append(&values, true);", b":6\n"),
                (b"let values = growBuffer<Integer32>(); values.length = 1;", b":6\n"),
                (b"let values = growBuffer<Integer32>(); print(values.capacity);", b":6\n"),
                (b"let values = growBuffer<Integer32>(1);", b":6\n"),
                (b"let Entry = record { count: Integer32; }; let values = growBuffer<Entry>(); "
                 b'appendBytes(&values, b"abc");', b":6\n"),
                (b"let share = function(cells: &Buffer): Integer32 { return cells[0]; }; "
                 b"let cells = buffer(1); print(share(cells));", b":6\n"),
                (b"let copy = function(cells: Buffer): Integer32 { return cells[0]; }; "
                 b"let cells = buffer(1); print(copy(&cells));", b":6\n"),
                (b'let cells = buffer(1); copyBytes(cells, 0, b"A");', b":6\n"),
                (b"let cells = buffer(1); let reference = &cells;", b":6\n"),
                (borrow + b"let state = State { count: 1, readyFlag: false }; state.count = 2;", b":6\n"),
                (borrow + b"let state: *State = State { count: 1, readyFlag: false }; state.count = true;", b":6\n"),
                (borrow + b"let state: *State = State { count: 1, readyFlag: false }; state.missing = 2;", b":6\n"),
                (borrow + b"let state: *State = State { count: 1, readyFlag: false }; let reference = &state;", b":6\n"),
                (borrow + b"let read = function(state: &*State): Integer32 { return (*state).count; }; "
                 b"let state = State { count: 1, readyFlag: false }; print(read(&state));", b":6\n"),
                (borrow + b"let read = function(state: &*State): Integer32 { return (*state).count; }; "
                 b"print(read(&State { count: 1, readyFlag: false }));", b":6\n"),
                (borrow + b"let Other = record { count: Integer32; readyFlag: Boolean; }; "
                 b"let read = function(state: &*State): Integer32 { return (*state).count; }; "
                 b"let other: *Other = Other { count: 1, readyFlag: false }; print(read(&other));", b":6\n"),
                (borrow + b"let escape = function(state: &*State): Integer32 { return state; };", b":6\n"),
                (borrow + b"let value = buffer<State>(1); value[0].count = 2;", b":6\n"),
                (b"let number: *Integer32 = 0; print(*number);", b":6\n"),
                (union + b"let rows = buffer<Row>(1);", b":6\n"),
                (union + b"let rows = buffer<Row>(1, 42);", b":6\n"),
                (union + b"let rows = buffer<Row>(1, Item { value: 1 }, Item { value: 2 });", b":6\n"),
                (union + b"let rows = buffer<Row>(1, Item { value: 1 }); "
                 b"match getType(let row = rows[0]) { Item { print(row.value); }, };", b":9\n"),
                (union + b"let value: Row = Item { value: 1 }; "
                 b"match getType(value) { Item {}, Item {}, };", b":6\n"),
                (union + b"let Extra = record { value: Integer32; }; "
                 b"let rows = buffer<Row>(1, Extra { value: 1 });", b":6\n"),
                (union + b"let item: Row = Item { value: 1 }; print(item.value);", b":6\n"),
                (union + b"let item: Row = Item { value: 1 }; "
                 b"match getType(item) { Item {}, Empty {}, } print(item.value);", b":4\n"),
                (union + b"let row: Row = Item { value: 1 }; "
                 b"match getType(let inner = row) { Item {} , Empty {} , }; print(inner.value);", b":7\n"),
                (union + b"let row: Row = Item { value: 1 }; "
                 b"match getType(row) { Item {} , };", b":9\n"),
                (union + b"let row: Row = Item { value: 1 }; "
                 b"let result = match getType(row) { Item { yield row.value; }, Empty {}, };", b":8\n"),
                (union + b"let row: Row = Item { value: 1 }; "
                 b"let result = match getType(row) { Item { yield row.value; }, Empty { yield false; }, };", b":6\n"),
                (b"yield 1;", b":8\n"),
                (b"let value = if true { print(1); } else 2;", b":8\n"),
                (b"let value = if true 1;", b":4\n"),
                (b"let value: Integer32 = scope {};", b":6\n"),
                (b"let ORDINARY = 3; let read = function(): Integer32 { return ORDINARY; };", b":7\n"),
                (b"let ORDINARY = 3; let values = buffer(ORDINARY);", b":6\n"),
                (b"let SIZE = compile 3; let read = function(SIZE: Integer32): Integer32 { "
                 b"let values = buffer(SIZE); return 0; };", b":6\n"),
                (b"let uninitialized: Integer32;", b":4\n"),
                (b"hold rejected: Integer32 = 3;", b":6\n"),
                (b"let fixed = 3; fixed = 4;", b":6\n"),
                (b"hold uninitialized: *Integer32; print(uninitialized);", b":6\n"),
                (record + b"hold uninitialized: *Entry; print(uninitialized.count);", b":6\n"),
                (b"hold maybe: *Boolean; let flag = false && (maybe = true); print(maybe);", b":6\n"),
                (b"let result: *Integer32; let flag = false; "
                 b"if flag { result = 1; } print(result);", b":6\n"),
                (b"let result: *Integer32; let flag = false; "
                 b"if flag { hold result = 1; } else { result = 2; } print(result);", b":6\n"),
                (b"hold result: *Integer32; let flag = false; "
                 b"while flag { result = 1; } print(result);", b":6\n"),
                (union + b"let Bad = Item | Item;", b":6\n"),
                (union + b"let Bad = Row | Item;", b":6\n"),
                (b"let Empty = record {};", b":6\n"),
                (b"let Entry = record { count: Integer32; count: Boolean; };", b":6\n"),
                (record + b"let row = Entry { count: 1 };", b":6\n"),
                (record + b"let row = Entry { count: 1, count: 2 };", b":6\n"),
                (record + b"let row = Entry { count: true, readyFlag: false };", b":6\n"),
                (record + b"let row = Entry { count: 1, readyFlag: false }; print(row.missing);", b":6\n"),
                (record + b"let rows = buffer<Entry>(524289);", b":5\n"),
                (record + b"let rows = buffer<Entry>(1); rows[0] = 42;", b":6\n"),
                (record + b"let rows = buffer<Entry>(1); let alias = rows;", b":6\n"),
                (record + b"let Other = record { count: Integer32; readyFlag: Boolean; }; "
                 b"let rows = buffer<Entry>(1); let other = buffer<Other>(1); rows[0] = other[0];", b":6\n"),
                (record + b"let Other = record { count: Integer32; readyFlag: Boolean; }; "
                 b"let read = function(rows: Buffer<Entry>): Integer32 { return rows[0].count; }; "
                 b"let other = buffer<Other>(1); print(read(other));", b":6\n"),
                (b"let rows = buffer<Missing>(1);", b":7\n"),
                (b"print(true == false);", b":6\n"),
                (b"print(1 != true);", b":6\n"),
                (b"print(1 < 2 == 3);", b":6\n"),
                (b"print(true / 2);", b":6\n"),
                (b"print(2 % false);", b":6\n"),
                (b"print(b'');", b":3\n"),
                (b"print(b'AB');", b":3\n"),
                (rb"print(b'\xG0');", b":3\n"),
                (b'let bytes = b"unterminated;', b":3\n"),
                (b'let bytes = b"standalone"; bytes[0] = 1;', b":6\n"),
                (b'let bytes = b"abc"; print(bytes.capacity);', b":6\n"),
                (b'let value: Bytes = 3;', b":6\n"),
                (b'let get = function(value: Bytes): Integer32 { return value.length; }; print(get(3));', b":6\n"),
                (b'let cells = growBuffer<Integer32>(); appendBytes(&cells, 3);', b":6\n"),
                (b'let cells = buffer(2); copyBytes(&cells, true, b"A");', b":6\n"),
            ):
                with self.subTest(invalid=invalid):
                    result = subprocess.run(
                        [compiler_two], input=invalid, capture_output=True, timeout=30, check=False,
                    )
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, b"")
                    self.assertTrue(result.stderr.endswith(diagnostic), result.stderr)
