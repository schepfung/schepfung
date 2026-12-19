"""Check types and return paths before LLVM code generation."""

from __future__ import annotations

from dataclasses import dataclass

from .parser import CompileError, Expression, FunctionDeclaration, IfStatement, Parameter, Statement, Token


CORE_TYPES = {"Integer32", "Boolean"}
INTEGER_OPERATORS = {"+", "-", "*"}
COMPARISON_OPERATORS = {"<", "<=", ">", ">="}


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
class CheckedBlock:
    statements: tuple[CheckedStatement | CheckedIf, ...]
    returns: bool


@dataclass(frozen=True)
class CheckedIf:
    condition: TypedExpression
    then_body: CheckedBlock
    else_body: CheckedBlock | None


@dataclass(frozen=True)
class CheckedFunction:
    signature: FunctionSignature
    body: CheckedBlock


class TypeChecker:
    def __init__(self):
        self.names: dict[str, str | FunctionSignature] = {}

    def check(
        self, statements: list[Statement | IfStatement | FunctionDeclaration]
    ) -> tuple[list[CheckedFunction], list[CheckedStatement | CheckedIf]]:
        functions = []
        main = []
        for statement in statements:
            if isinstance(statement, FunctionDeclaration):
                functions.append(self.function(statement, f"sch.fn.{len(functions)}"))
            else:
                main.append(self.statement(statement))
        return functions, main

    def type_name(self, annotation: Token) -> str:
        if annotation.text not in CORE_TYPES:
            raise CompileError(annotation, f"unsupported type {annotation.text!r}")
        return annotation.text

    def statement(
        self, statement: Statement | IfStatement, result: str | None = None
    ) -> CheckedStatement | CheckedIf:
        if isinstance(statement, IfStatement):
            condition = self.require(self.expression(statement.condition, "Boolean"), "Boolean")
            then_body = self.block(statement.then_body, result)
            else_body = (self.block(statement.else_body, result)
                         if statement.else_body is not None else None)
            return CheckedIf(condition, then_body, else_body)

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

    def block(self, statements: tuple[Statement | IfStatement, ...], result: str | None) -> CheckedBlock:
        outer = self.names
        self.names = outer.copy()
        checked = []
        returns = False
        try:
            for statement in statements:
                if returns:
                    token = (statement.token if isinstance(statement, IfStatement)
                             else statement.name or statement.expression.token)
                    raise CompileError(token, "unreachable statement after return")
                item = self.statement(statement, result)
                checked.append(item)
                if isinstance(item, CheckedIf):
                    returns = (item.then_body.returns and item.else_body is not None
                               and item.else_body.returns)
                else:
                    returns = item.kind == "return"
            return CheckedBlock(tuple(checked), returns)
        finally:
            self.names = outer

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

            body = self.block(declaration.body, result)
            if not body.returns:
                raise CompileError(declaration.name, f"function must return {result}")
            return CheckedFunction(signature, body)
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
        if (kind in INTEGER_OPERATORS and expected != "Integer32"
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
        result_type = "Boolean" if kind in COMPARISON_OPERATORS else "Integer32"
        return TypedExpression(token, result_type, operands)
