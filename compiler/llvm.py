"""Lower checked Schepfung programs to textual LLVM IR."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from .parser import LoopControl
from .typecheck import (
    BUFFER_TYPE, CheckedBlock, CheckedFunction, CheckedIf, CheckedNode, CheckedWhile, TypedExpression,
    falls_through,
)


LLVM_TYPES = {"Integer32": "i32", "Boolean": "i1", BUFFER_TYPE: "ptr"}
INTEGER_OPS = {"+": "add", "-": "sub", "*": "mul"}
COMPARISONS = {"<": "slt", "<=": "sle", ">": "sgt", ">=": "sge"}


@dataclass(frozen=True)
class StackSlot:
    pointer: str


@dataclass(frozen=True)
class LoopTargets:
    test: str
    exit: str


class LLVMEmitter:
    def __init__(self):
        self.lines = []
        self.names: dict[str, str | StackSlot] = {}
        self.allocations: list[str] = []
        self.serial = 0
        self.current_block = "entry"

    def unique(self, prefix: str) -> str:
        self.serial += 1
        return f"{prefix}{self.serial}"

    def instruction(self, operation: str) -> str:
        result = "%" + self.unique("v")
        self.lines.append(f"  {result} = {operation}")
        return result

    def block(self, label: str) -> None:
        self.current_block = label
        self.lines.append(f"{label}:")

    def logical(self, expression: TypedExpression) -> str:
        left, right = expression.operands
        left_value = self.expression(left)
        left_block = self.current_block
        right_block = self.unique("logic_rhs")
        end_block = self.unique("logic_end")
        if expression.token.kind == "&&":
            yes, no, short_value = right_block, end_block, "false"
        else:
            yes, no, short_value = end_block, right_block, "true"
        self.lines.append(f"  br i1 {left_value}, label %{yes}, label %{no}")

        self.block(right_block)
        right_value = self.expression(right)
        right_exit = self.current_block
        self.lines.append(f"  br label %{end_block}")

        self.block(end_block)
        return self.instruction(
            f"phi i1 [ {short_value}, %{left_block} ], [ {right_value}, %{right_exit} ]"
        )

    def buffer_address(self, expression: TypedExpression) -> str:
        buffer, index = (self.expression(operand) for operand in expression.operands)
        return self.instruction(f"call ptr @sch.buffer.address(ptr {buffer}, i32 {index})")

    def expression(self, expression: TypedExpression) -> str:
        if expression.capacity is not None:
            storage_type = f"[{expression.capacity + 1} x i32]"
            pointer = "%" + self.unique("buffer")
            self.allocations.append(f"  {pointer} = alloca {storage_type}")
            self.lines.append(f"  store {storage_type} zeroinitializer, ptr {pointer}")
            self.lines.append(f"  store i32 {expression.capacity}, ptr {pointer}")
            return pointer
        if expression.constant is not None:
            if expression.type_name == "Boolean":
                return "true" if expression.constant else "false"
            return str(expression.constant)

        if expression.callee is not None:
            arguments = []
            for argument in expression.operands:
                value = self.expression(argument)
                arguments.append(f"{LLVM_TYPES[argument.type_name]} {value}")
            result = LLVM_TYPES[expression.type_name]
            return self.instruction(f"call {result} @{expression.callee}({', '.join(arguments)})")

        kind = expression.token.kind
        if kind == "[":
            pointer = self.buffer_address(expression)
            return self.instruction(f"load i32, ptr {pointer}")
        if kind == "=":
            target, source = expression.operands
            if target.token.kind == "[":
                pointer = self.buffer_address(target)
            else:
                slot = self.names[target.token.text]
                assert isinstance(slot, StackSlot)
                pointer = slot.pointer
            value = self.expression(source)
            self.lines.append(f"  store i32 {value}, ptr {pointer}")
            return value
        if kind == "name":
            binding = self.names[expression.token.text]
            if isinstance(binding, StackSlot):
                return self.instruction(f"load i32, ptr {binding.pointer}")
            return binding
        if kind in ("&&", "||"):
            return self.logical(expression)

        operands = [self.expression(item) for item in expression.operands]
        if kind == "!":
            return self.instruction(f"xor i1 {operands[0]}, true")
        if len(operands) == 1:
            return self.instruction(f"sub i32 0, {operands[0]}")
        left, right = operands
        if kind in COMPARISONS:
            return self.instruction(f"icmp {COMPARISONS[kind]} i32 {left}, {right}")
        return self.instruction(f"{INTEGER_OPS[kind]} i32 {left}, {right}")

    def branch(self, statement: CheckedIf, loop_targets: LoopTargets | None) -> None:
        condition = self.expression(statement.condition)
        then_label = self.unique("if_then")
        else_label = self.unique("if_else") if statement.else_body is not None else None
        end_label = None
        if (statement.then_body.falls_through or statement.else_body is None
                or statement.else_body.falls_through):
            end_label = self.unique("if_end")
        self.lines.append(f"  br i1 {condition}, label %{then_label}, label %{else_label or end_label}")

        self.branch_body(then_label, statement.then_body, end_label, loop_targets)
        if statement.else_body is not None:
            self.branch_body(else_label, statement.else_body, end_label, loop_targets)
        if end_label is not None:
            self.block(end_label)

    def branch_body(
        self, label: str, body: CheckedBlock, end_label: str | None, loop_targets: LoopTargets | None
    ) -> None:
        outer = self.names
        self.names = outer.copy()
        self.block(label)
        self.body(body.statements, loop_targets)
        self.names = outer
        if body.falls_through:
            assert end_label is not None
            self.lines.append(f"  br label %{end_label}")

    def loop(self, statement: CheckedWhile) -> None:
        targets = LoopTargets(self.unique("while_test"), self.unique("while_end"))
        body = self.unique("while_body")
        self.lines.append(f"  br label %{targets.test}")
        self.block(targets.test)
        condition = self.expression(statement.condition)
        if statement.condition.constant is True:
            self.lines.append(f"  br label %{body}")
        else:
            self.lines.append(f"  br i1 {condition}, label %{body}, label %{targets.exit}")
        self.branch_body(body, statement.body, targets.test, targets)
        if falls_through(statement):
            self.block(targets.exit)

    def body(self, statements: Sequence[CheckedNode], loop_targets: LoopTargets | None = None) -> None:
        for statement in statements:
            if isinstance(statement, CheckedIf):
                self.branch(statement, loop_targets)
                continue
            if isinstance(statement, CheckedWhile):
                self.loop(statement)
                continue
            if isinstance(statement, LoopControl):
                assert loop_targets is not None
                target = loop_targets.exit if statement.token.kind == "break" else loop_targets.test
                self.lines.append(f"  br label %{target}")
                continue
            if statement.kind == "fail":
                self.lines.extend(["  call void @exit(i32 1)", "  unreachable"])
                continue
            expression = statement.expression
            value = self.expression(expression)
            if statement.kind == "let":
                if statement.mutable:
                    pointer = "%" + self.unique("slot")
                    self.allocations.append(f"  {pointer} = alloca i32")
                    self.lines.append(f"  store i32 {value}, ptr {pointer}")
                    self.names[statement.name.text] = StackSlot(pointer)
                else:
                    self.names[statement.name.text] = value
            elif statement.kind == "return":
                self.lines.append(f"  ret {LLVM_TYPES[expression.type_name]} {value}")
            elif statement.kind == "print":
                if expression.type_name == "Integer32":
                    self.lines.append(f"  call i32 (ptr, ...) @printf(ptr @.int_format, i32 {value})")
                else:
                    text = self.instruction(f"select i1 {value}, ptr @.true, ptr @.false")
                    self.lines.append(f"  call i32 @puts(ptr {text})")

    def entry(self, statements: Sequence[CheckedNode]) -> None:
        self.block("entry")
        insertion = len(self.lines)
        self.body(statements)
        # Reserve slots once per call, including for declarations inside loops.
        self.lines[insertion:insertion] = self.allocations

    def function(self, function: CheckedFunction) -> list[str]:
        signature = function.signature
        parameters = []
        for index, parameter in enumerate(signature.parameters):
            register = f"%arg{index}"
            self.names[parameter.name.text] = register
            parameters.append(f"{LLVM_TYPES[parameter.annotation.text]} {register}")
        result = LLVM_TYPES[signature.result]
        self.lines.append(f"define internal {result} @{signature.symbol}({', '.join(parameters)}) {{")
        self.entry(function.body.statements)
        self.lines.extend(["}", ""])
        return self.lines

    def main(self, body: CheckedBlock) -> list[str]:
        self.lines.append("define i32 @main() {")
        self.entry(body.statements)
        if body.falls_through:
            self.lines.append("  ret i32 0")
        self.lines.append("}")
        return self.lines


# POSIX read/write use 64-bit size_t and ssize_t on the supported hosts.
BYTE_IO_IR = """declare i64 @read(i32, ptr, i64)
declare i64 @write(i32, ptr, i64)
declare i32 @fflush(ptr)

define internal i32 @sch.io.readByte() {
entry:
  %storage = alloca i8
  %count = call i64 @read(i32 0, ptr %storage, i64 1)
  %read = icmp eq i64 %count, 1
  br i1 %read, label %success, label %no_byte
success:
  %byte = load i8, ptr %storage
  %value = zext i8 %byte to i32
  ret i32 %value
no_byte:
  %eof = icmp eq i64 %count, 0
  %status = select i1 %eof, i32 -1, i32 -2
  ret i32 %status
}

define internal i32 @sch.io.write(i32 %fd, i32 %value) {
entry:
  %valid = icmp ult i32 %value, 256
  br i1 %valid, label %flush, label %failure
flush:
  %flushed = call i32 @fflush(ptr null)
  %ready = icmp eq i32 %flushed, 0
  br i1 %ready, label %output, label %failure
output:
  %storage = alloca i8
  %byte = trunc i32 %value to i8
  store i8 %byte, ptr %storage
  %count = call i64 @write(i32 %fd, ptr %storage, i64 1)
  %written = icmp eq i64 %count, 1
  %status = select i1 %written, i32 0, i32 -2
  ret i32 %status
failure:
  ret i32 -2
}

define internal i32 @sch.io.writeByte(i32 %value) {
entry:
  %status = call i32 @sch.io.write(i32 1, i32 %value)
  ret i32 %status
}

define internal i32 @sch.io.writeErrorByte(i32 %value) {
entry:
  %status = call i32 @sch.io.write(i32 2, i32 %value)
  ret i32 %status
}
"""


def emit_module(
    functions: list[CheckedFunction], main: CheckedBlock, version: str
) -> str:
    lines = [
        f'; Schepfung {version}',
        r'@.int_format = private unnamed_addr constant [4 x i8] c"%d\0A\00"',
        r'@.true = private unnamed_addr constant [5 x i8] c"true\00"',
        r'@.false = private unnamed_addr constant [6 x i8] c"false\00"',
        '',
        'declare i32 @printf(ptr, ...)',
        'declare i32 @puts(ptr)',
        'declare void @exit(i32) noreturn',
        '',
        'define internal ptr @sch.buffer.address(ptr %buffer, i32 %index) {',
        'entry:',
        '  %capacity = load i32, ptr %buffer',
        '  %valid = icmp ult i32 %index, %capacity',
        '  br i1 %valid, label %access, label %failure',
        'access:',
        '  %offset = add i32 %index, 1',
        '  %address = getelementptr inbounds i32, ptr %buffer, i32 %offset',
        '  ret ptr %address',
        'failure:',
        '  call void @exit(i32 1)',
        '  unreachable',
        '}',
        '',
    ]
    for function in functions:
        lines.extend(LLVMEmitter().function(function))
    lines.extend(LLVMEmitter().main(main))
    if any("call i32 @sch.io." in line for line in lines):
        lines.extend(["", BYTE_IO_IR.rstrip()])
    return "\n".join(lines) + "\n"
