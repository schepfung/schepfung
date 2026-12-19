"""Tokenize and parse Schepfung source."""

from __future__ import annotations

import re
from dataclasses import dataclass


LEXEME = re.compile(
    r"(?P<skip>\s+|//[^\n]*)|(?P<number>[0-9]+)"
    r"|(?P<name>[A-Za-z_][A-Za-z_0-9]*)"
    r"|(?P<symbol>&&|\|\||<=|>=|[(){}+*!\-<>=:;,])"
)
KEYWORDS = {"let", "function", "return", "if", "else", "true", "false"}
PRECEDENCE = {
    "||": 1, "&&": 2, "<": 3, "<=": 3, ">": 3, ">=": 3,
    "+": 4, "-": 4, "*": 5,
}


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
class IfStatement:
    token: Token
    condition: Expression
    then_body: tuple[Statement | IfStatement, ...]
    else_body: tuple[Statement | IfStatement, ...] | None


@dataclass(frozen=True)
class Parameter:
    name: Token
    annotation: Token


@dataclass(frozen=True)
class FunctionDeclaration:
    name: Token
    parameters: tuple[Parameter, ...]
    result: Token
    body: tuple[Statement | IfStatement, ...]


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

    def parse(self) -> list[Statement | IfStatement | FunctionDeclaration]:
        statements = []
        while self.current.kind != "eof":
            statements.append(self.statement())
        return statements

    def binding_name(self) -> Token:
        name = self.expect("name")
        if name.text == "print":
            raise CompileError(name, "print is a reserved Core built-in")
        return name

    def statement(
        self, in_function: bool = False, top_level: bool = True
    ) -> Statement | IfStatement | FunctionDeclaration:
        if token := self.accept("if"):
            condition = self.expression()
            then_body = self.block(in_function)
            else_body = self.block(in_function) if self.accept("else") else None
            return IfStatement(token, condition, then_body, else_body)
        if self.accept("let"):
            name = self.binding_name()
            annotation = self.expect("name") if self.accept(":") else None
            self.expect("=")
            if token := self.accept("function"):
                if not top_level or annotation:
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

    def block(self, in_function: bool) -> tuple[Statement | IfStatement, ...]:
        self.expect("{")
        statements = []
        while self.current.kind not in ("}", "eof"):
            statements.append(self.statement(in_function, top_level=False))
        self.expect("}")
        return tuple(statements)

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
        return FunctionDeclaration(name, tuple(parameters), result, self.block(in_function=True))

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
