"""Compile Schepfung Core 0.1 source to textual LLVM IR."""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path


LEXEME = re.compile(
    r"(?P<skip>\s+|//[^\n]*)|(?P<number>[0-9]+)"
    r"|(?P<name>[A-Za-z_][A-Za-z_0-9]*)"
    r"|(?P<symbol>&&|\|\||<=|>=|[(){}+*!\-<>=:;,])"
)
KEYWORDS = {"let", "function", "return", "true", "false"}
INTEGER_OPS = {"+": "add", "-": "sub", "*": "mul"}
COMPARISONS = {"<": "slt", "<=": "sle", ">": "sgt", ">=": "sge"}
PRECEDENCE = {
    "||": 1, "&&": 2, "<": 3, "<=": 3, ">": 3, ">=": 3,
    "+": 4, "-": 4, "*": 5,
}
LLVM_TYPES = {"Integer32": "i32", "Boolean": "i1"}
VERSION = "Core 0.1"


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
    is_call: bool = False


@dataclass(frozen=True)
class Statement:
    kind: str
    expression: Expression
    name: Token | None = None
    annotation: Token | None = None


@dataclass(frozen=True)
class Parameter:
    name: Token
    annotation: Token


@dataclass(frozen=True)
class FunctionDeclaration:
    name: Token
    parameters: tuple[Parameter, ...]
    result: Token
    body: tuple[Statement, ...]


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

    def parse(self) -> list[Statement | FunctionDeclaration]:
        statements: list[Statement | FunctionDeclaration] = []
        while self.current.kind != "eof":
            statements.append(self.statement())
        return statements

    def binding_name(self) -> Token:
        name = self.expect("name")
        if name.text == "print":
            raise CompileError(name, "print is a reserved Core built-in")
        return name

    def statement(self, in_function: bool = False) -> Statement | FunctionDeclaration:
        if self.accept("let"):
            name = self.binding_name()
            annotation = self.expect("name") if self.accept(":") else None
            self.expect("=")
            if token := self.accept("function"):
                if in_function or annotation:
                    raise CompileError(
                        token, "function declarations require a top-level let without a binding annotation"
                    )
                statement = self.function(name)
            else:
                statement = Statement("let", self.expression(), name, annotation)
        elif token := self.accept("return"):
            if not in_function:
                raise CompileError(token, "return is only allowed inside a function")
            statement = Statement("return", self.expression(), token)
        else:
            expression = self.expression()
            if not expression.is_call:
                raise CompileError(expression.token, "expected a let declaration or direct call")
            if expression.token.text == "print":
                if len(expression.operands) != 1:
                    raise CompileError(expression.token, "print expects one argument")
                statement = Statement("print", expression.operands[0])
            else:
                statement = Statement("call", expression)
        self.expect(";")
        return statement

    def function(self, name: Token) -> FunctionDeclaration:
        self.expect("(")
        parameters = []
        if not self.accept(")"):
            while True:
                parameter = self.binding_name()
                self.expect(":")
                parameters.append(Parameter(parameter, self.expect("name")))
                if not self.accept(","):
                    break
            self.expect(")")
        self.expect(":")
        result = self.expect("name")
        self.expect("{")
        body = []
        while self.current.kind not in ("}", "eof"):
            body.append(self.statement(in_function=True))
        self.expect("}")
        return FunctionDeclaration(name, tuple(parameters), result, tuple(body))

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
            if token.kind == "name" and self.accept("("):
                arguments = []
                if not self.accept(")"):
                    while True:
                        arguments.append(self.expression())
                        if not self.accept(","):
                            break
                    self.expect(")")
                return Expression(token, tuple(arguments), is_call=True)
            return Expression(token)
        actual = repr(token.text) if token.text else "end of file"
        raise CompileError(token, f"expected an expression, found {actual}")


@dataclass(frozen=True)
class TypedExpression:
    token: Token
    type_name: str
    operands: tuple[TypedExpression, ...] = ()
    constant: int | bool | None = None
    callee: str | None = None


@dataclass(frozen=True)
class FunctionSignature:
    symbol: str
    parameters: tuple[Parameter, ...]
    result: str


@dataclass(frozen=True)
class CheckedStatement:
    kind: str
    expression: TypedExpression
    name: Token | None


@dataclass(frozen=True)
class CheckedFunction:
    signature: FunctionSignature
    body: tuple[CheckedStatement, ...]


class TypeChecker:
    def __init__(self):
        self.names: dict[str, str | FunctionSignature] = {}

    def check(
        self, statements: list[Statement | FunctionDeclaration]
    ) -> tuple[list[CheckedFunction], list[CheckedStatement]]:
        functions = []
        main = []
        for statement in statements:
            if isinstance(statement, FunctionDeclaration):
                functions.append(self.function(statement, f"sch.fn.{len(functions)}"))
            else:
                main.append(self.statement(statement))
        return functions, main

    def type_name(self, annotation: Token) -> str:
        if annotation.text not in LLVM_TYPES:
            raise CompileError(annotation, f"unsupported type {annotation.text!r}")
        return annotation.text

    def statement(self, statement: Statement, result: str | None = None) -> CheckedStatement:
        expected = result if statement.kind == "return" else None
        if statement.annotation:
            expected = self.type_name(statement.annotation)
        value = self.expression(statement.expression, expected)
        if expected:
            value = self.require(value, expected)
        if value.type_name == "LiteralNumber":
            raise CompileError(value.token, "numeric literals need an Integer32 context")
        if statement.kind == "let":
            self.names[statement.name.text] = value.type_name
        return CheckedStatement(statement.kind, value, statement.name)

    def function(self, declaration: FunctionDeclaration, symbol: str) -> CheckedFunction:
        result = self.type_name(declaration.result)
        signature = FunctionSignature(symbol, declaration.parameters, result)
        outer = self.names
        outer[declaration.name.text] = signature
        self.names = {name: binding for name, binding in outer.items()
                      if isinstance(binding, FunctionSignature)}

        try:
            parameter_names = set()
            for parameter in signature.parameters:
                name = parameter.name.text
                if name in parameter_names:
                    raise CompileError(parameter.name, f"duplicate parameter {name!r}")
                parameter_names.add(name)
                self.names[name] = self.type_name(parameter.annotation)

            body = []
            for statement in declaration.body:
                if body and body[-1].kind == "return":
                    raise CompileError(statement.name or statement.expression.token,
                                       "unreachable statement after return")
                body.append(self.statement(statement, result))
            if not body or body[-1].kind != "return":
                raise CompileError(declaration.name, f"function must return {result}")
            return CheckedFunction(signature, tuple(body))
        finally:
            self.names = outer

    def call(self, expression: Expression) -> TypedExpression:
        token = expression.token
        if token.text == "print":
            raise CompileError(token, "print can only be used as a statement")
        if token.text not in self.names:
            raise CompileError(token, f"undefined function {token.text!r}")
        signature = self.names[token.text]
        if not isinstance(signature, FunctionSignature):
            raise CompileError(token, f"{token.text!r} is not a function")
        required = len(signature.parameters)
        supplied = len(expression.operands)
        if supplied != required:
            raise CompileError(token, f"{token.text!r}: expected {required} arguments, got {supplied}")
        arguments = []
        for operand, parameter in zip(expression.operands, signature.parameters):
            expected = parameter.annotation.text
            arguments.append(self.require(self.expression(operand, expected), expected))
        return TypedExpression(token, signature.result, tuple(arguments), callee=signature.symbol)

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
        if expression.is_call:
            return self.call(expression)
        if kind == "number":
            return TypedExpression(token, "LiteralNumber", constant=int(token.text))
        if kind in ("true", "false"):
            return TypedExpression(token, "Boolean", constant=(kind == "true"))
        if kind == "name":
            if token.text not in self.names:
                raise CompileError(token, f"undefined name {token.text!r}")
            binding = self.names[token.text]
            if isinstance(binding, FunctionSignature):
                raise CompileError(token, "function names may only be used in direct calls")
            return TypedExpression(token, binding)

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

        if expression.callee is not None:
            arguments = []
            for argument in expression.operands:
                value = self.expression(argument)
                arguments.append(f"{LLVM_TYPES[argument.type_name]} {value}")
            result = LLVM_TYPES[expression.type_name]
            return self.instruction(f"call {result} @{expression.callee}({', '.join(arguments)})")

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

    def body(self, statements: list[CheckedStatement] | tuple[CheckedStatement, ...]) -> None:
        self.block("entry")
        for statement in statements:
            expression = statement.expression
            value = self.expression(expression)
            if statement.kind == "let":
                self.names[statement.name.text] = value
            elif statement.kind == "return":
                self.lines.append(f"  ret {LLVM_TYPES[expression.type_name]} {value}")
            elif statement.kind == "print":
                if expression.type_name == "Integer32":
                    self.lines.append(f"  call i32 (ptr, ...) @printf(ptr @.int_format, i32 {value})")
                else:
                    text = self.instruction(f"select i1 {value}, ptr @.true, ptr @.false")
                    self.lines.append(f"  call i32 @puts(ptr {text})")

    def function(self, function: CheckedFunction) -> list[str]:
        signature = function.signature
        parameters = []
        for index, parameter in enumerate(signature.parameters):
            register = f"%arg{index}"
            self.names[parameter.name.text] = register
            parameters.append(f"{LLVM_TYPES[parameter.annotation.text]} {register}")
        result = LLVM_TYPES[signature.result]
        self.lines.append(f"define internal {result} @{signature.symbol}({', '.join(parameters)}) {{")
        self.body(function.body)
        self.lines.extend(["}", ""])
        return self.lines

    def main(self, statements: list[CheckedStatement]) -> list[str]:
        self.lines.append("define i32 @main() {")
        self.body(statements)
        self.lines.extend(["  ret i32 0", "}"])
        return self.lines


def compile_source(source: str) -> str:
    statements = Parser(source).parse()
    functions, main = TypeChecker().check(statements)
    lines = [
        f'; Schepfung {VERSION}',
        r'@.int_format = private unnamed_addr constant [4 x i8] c"%d\0A\00"',
        r'@.true = private unnamed_addr constant [5 x i8] c"true\00"',
        r'@.false = private unnamed_addr constant [6 x i8] c"false\00"',
        '',
        'declare i32 @printf(ptr, ...)',
        'declare i32 @puts(ptr)',
        '',
    ]
    for function in functions:
        lines.extend(LLVMEmitter().function(function))
    lines.extend(LLVMEmitter().main(main))
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=f"Schepfung {VERSION}")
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
