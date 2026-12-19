"""Compile Schepfung Core 0 source to textual LLVM IR."""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path


LEXEME = re.compile(
    r"(?P<skip>\s+|//[^\n]*)|(?P<number>[0-9]+)"
    r"|(?P<name>[A-Za-z_][A-Za-z_0-9]*)"
    r"|(?P<symbol>&&|\|\||<=|>=|[()+*!\-<>=:;])"
)
KEYWORDS = {"let", "true", "false"}
INTEGER_OPS = {"+": "add", "-": "sub", "*": "mul"}
COMPARISONS = {"<": "slt", "<=": "sle", ">": "sgt", ">=": "sge"}
PRECEDENCE = {
    "||": 1, "&&": 2, "<": 3, "<=": 3, ">": 3, ">=": 3,
    "+": 4, "-": 4, "*": 5,
}
CORE_TYPES = {"Integer32", "Boolean"}


@dataclass(frozen=True)
class Token:
    kind: str
    text: str
    offset: int


class CompileError(Exception):
    def __init__(self, token: Token, message: str):
        super().__init__(message)
        self.token = token


def tokenize(source: str) -> list[Token]:
    tokens = []
    offset = 0
    while offset < len(source):
        lexeme = LEXEME.match(source, offset)
        if lexeme is None:
            text = source[offset]
            raise CompileError(Token("invalid", text, offset),
                               f"unexpected character {text!r}")
        kind = lexeme.lastgroup
        text = lexeme[0]
        if kind != "skip":
            if kind == "symbol" or text in KEYWORDS:
                kind = text
            tokens.append(Token(kind, text, offset))
        offset = lexeme.end()
    tokens.append(Token("eof", "", offset))
    return tokens


@dataclass(frozen=True)
class Expression:
    token: Token
    operands: tuple[Expression, ...] = ()


@dataclass(frozen=True)
class Statement:
    expression: Expression
    name: Token | None = None
    annotation: Token | None = None


class Parser:
    def __init__(self, source: str):
        self.tokens = tokenize(source)
        self.index = 0

    @property
    def current(self) -> Token:
        return self.tokens[self.index]

    def accept(self, kind: str) -> Token | None:
        if self.current.kind != kind:
            return None
        token = self.current
        self.index += 1
        return token

    def expect(self, kind: str) -> Token:
        token = self.accept(kind)
        if token is None:
            actual = repr(self.current.text) if self.current.text else "end of file"
            raise CompileError(self.current, f"expected {kind!r}, found {actual}")
        return token

    def parse(self) -> list[Statement]:
        statements = []
        while self.current.kind != "eof":
            if self.accept("let"):
                name = self.expect("name")
                if name.text == "print":
                    raise CompileError(name, "print is a reserved Core 0 built-in")
                annotation = self.expect("name") if self.accept(":") else None
                self.expect("=")
                statement = Statement(self.expression(), name, annotation)
            else:
                builtin = self.expect("name")
                if builtin.text != "print":
                    raise CompileError(builtin, "expected a let declaration or print(...)")
                self.expect("(")
                statement = Statement(self.expression())
                self.expect(")")
            self.expect(";")
            statements.append(statement)
        return statements

    def expression(self, minimum: int = 1) -> Expression:
        left = self.prefix()
        while PRECEDENCE.get(self.current.kind, 0) >= minimum:
            operator = self.current
            self.index += 1
            right = self.expression(PRECEDENCE[operator.kind] + 1)
            left = Expression(operator, (left, right))
        return left

    def prefix(self) -> Expression:
        if token := self.accept("!") or self.accept("-"):
            return Expression(token, (self.prefix(),))
        if self.accept("("):
            inner = self.expression()
            self.expect(")")
            return inner
        token = self.current
        if token.kind in ("number", "name", "true", "false"):
            self.index += 1
            return Expression(token)
        actual = repr(token.text) if token.text else "end of file"
        raise CompileError(token, f"expected an expression, found {actual}")


@dataclass(frozen=True)
class TypedExpression:
    token: Token
    type_name: str
    operands: tuple[TypedExpression, ...] = ()
    constant: int | bool | None = None


class TypeChecker:
    def __init__(self):
        self.names: dict[str, str] = {}

    def check(self, statements: list[Statement]) -> list[tuple[Statement, TypedExpression]]:
        checked = []
        for statement in statements:
            if statement.annotation:
                expected = statement.annotation.text
                if expected not in CORE_TYPES:
                    raise CompileError(statement.annotation, f"unsupported type {expected!r}")
            else:
                expected = None

            value = self.expression(statement.expression, expected)
            if expected:
                value = self.require(value, expected)
            if value.type_name == "LiteralNumber":
                raise CompileError(value.token, "numeric literals need an Integer32 context")
            if statement.name:
                self.names[statement.name.text] = value.type_name
            checked.append((statement, value))
        return checked

    def require(self, value: TypedExpression, expected: str) -> TypedExpression:
        if value.type_name == expected:
            return value
        if value.type_name == "LiteralNumber" and expected == "Integer32":
            if not -(1 << 31) <= value.constant < (1 << 31):
                raise CompileError(value.token, "integer literal is outside Integer32 range")
            return TypedExpression(value.token, expected, constant=value.constant)
        raise CompileError(value.token, f"expected {expected}, got {value.type_name}")

    def expression(self, expression: Expression, expected: str | None = None) -> TypedExpression:
        token = expression.token
        kind = token.kind
        if kind == "number":
            return TypedExpression(token, "LiteralNumber", constant=int(token.text))
        if kind in ("true", "false"):
            return TypedExpression(token, "Boolean", constant=(kind == "true"))
        if kind == "name":
            if token.text not in self.names:
                raise CompileError(token, f"undefined name {token.text!r}")
            return TypedExpression(token, self.names[token.text])

        if kind in ("!", "&&", "||"):
            operands = tuple(self.require(self.expression(item, "Boolean"), "Boolean")
                             for item in expression.operands)
            return TypedExpression(token, "Boolean", operands)
        if len(expression.operands) == 1:
            operand = self.expression(expression.operands[0], expected)
            if operand.type_name == "LiteralNumber":
                return TypedExpression(token, "LiteralNumber", constant=-operand.constant)
            return TypedExpression(token, "Integer32", (self.require(operand, "Integer32"),))

        left, right = (self.expression(item, expected) for item in expression.operands)
        if (kind in INTEGER_OPS and expected != "Integer32"
                and left.type_name == right.type_name == "LiteralNumber"):
            # Preserve an untyped literal expression until a fixed-width context uses it.
            match kind:
                case "+":
                    result = left.constant + right.constant
                case "-":
                    result = left.constant - right.constant
                case "*":
                    result = left.constant * right.constant
            return TypedExpression(token, "LiteralNumber", constant=result)

        operands = (self.require(left, "Integer32"), self.require(right, "Integer32"))
        result_type = "Boolean" if kind in COMPARISONS else "Integer32"
        return TypedExpression(token, result_type, operands)


class LLVMEmitter:
    def __init__(self):
        self.lines = []
        self.names: dict[str, str] = {}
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

    def expression(self, expression: TypedExpression) -> str:
        if expression.constant is not None:
            if expression.type_name == "Boolean":
                return "true" if expression.constant else "false"
            return str(expression.constant)

        kind = expression.token.kind
        if kind == "name":
            return self.names[expression.token.text]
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

    def emit(self, statements: list[tuple[Statement, TypedExpression]]) -> str:
        self.lines.extend([
            '; Schepfung Core 0',
            r'@.int_format = private unnamed_addr constant [4 x i8] c"%d\0A\00"',
            r'@.true = private unnamed_addr constant [5 x i8] c"true\00"',
            r'@.false = private unnamed_addr constant [6 x i8] c"false\00"',
            '',
            'declare i32 @printf(ptr, ...)',
            'declare i32 @puts(ptr)',
            '',
            'define i32 @main() {',
        ])
        self.block("entry")
        for statement, expression in statements:
            value = self.expression(expression)
            if statement.name:
                self.names[statement.name.text] = value
            elif expression.type_name == "Integer32":
                self.lines.append(f"  call i32 (ptr, ...) @printf(ptr @.int_format, i32 {value})")
            else:
                text = self.instruction(f"select i1 {value}, ptr @.true, ptr @.false")
                self.lines.append(f"  call i32 @puts(ptr {text})")
        self.lines.extend(["  ret i32 0", "}"])
        return "\n".join(self.lines) + "\n"


def compile_source(source: str) -> str:
    statements = Parser(source).parse()
    checked = TypeChecker().check(statements)
    return LLVMEmitter().emit(checked)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="a UTF-8 .sch file")
    parser.add_argument("-o", "--output", type=Path, help="write LLVM IR to a file")
    args = parser.parse_args()
    if args.output and args.output.resolve() == args.source.resolve():
        parser.error("output must be different from the source file")
    try:
        source = args.source.read_text(encoding="utf-8")
        llvm_ir = compile_source(source)
        if args.output:
            args.output.write_text(llvm_ir, encoding="utf-8")
        else:
            sys.stdout.write(llvm_ir)
    except CompileError as error:
        offset = error.token.offset
        line = source.count("\n", 0, offset) + 1
        column = offset - source.rfind("\n", 0, offset)
        print(f"{args.source}:{line}:{column}: {error}", file=sys.stderr)
        return 1
    except (OSError, UnicodeError, ValueError, RecursionError) as error:
        print(f"{args.source}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
