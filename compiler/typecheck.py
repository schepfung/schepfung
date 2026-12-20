"""Check types and return paths before LLVM code generation."""

from __future__ import annotations

from dataclasses import dataclass

from .parser import (
    BlockStatement, CompileError, Expression, FunctionDeclaration, IfStatement, LoopControl, Parameter,
    IO_ARITY, Statement, Token, WhileStatement,
)


CORE_TYPES = {"Integer32", "Boolean"}
BUFFER_TYPE = "Buffer"
MAX_BUFFER_CAPACITY = 1_048_576
INTEGER_OPERATORS = {"+", "-", "*"}
COMPARISON_OPERATORS = {"<", "<=", ">", ">="}


@dataclass(frozen=True)
class TypedExpression:
    token: Token
    type_name: str
    operands: tuple[TypedExpression, ...] = ()
    constant: int | bool | None = None
    callee: str | None = None
    capacity: int | None = None


@dataclass(frozen=True)
class FunctionSignature:
    symbol: str
    parameters: tuple[Parameter, ...]
    result: str


@dataclass(frozen=True)
class Variable:
    type_name: str
    mutable: bool = False


@dataclass(frozen=True)
class CheckedStatement:
    kind: str
    expression: TypedExpression
    name: Token | None
    mutable: bool


@dataclass(frozen=True)
class CheckedBlock:
    statements: tuple[CheckedNode, ...]
    falls_through: bool
    breaks_loop: bool = False


@dataclass(frozen=True)
class CheckedIf:
    condition: TypedExpression
    then_body: CheckedBlock
    else_body: CheckedBlock | None


@dataclass(frozen=True)
class CheckedWhile:
    condition: TypedExpression
    body: CheckedBlock


CheckedNode = CheckedStatement | CheckedIf | CheckedWhile | LoopControl


def falls_through(statement: CheckedNode) -> bool:
    if isinstance(statement, CheckedIf):
        return (statement.then_body.falls_through or statement.else_body is None
                or statement.else_body.falls_through)
    if isinstance(statement, CheckedWhile):
        return statement.condition.constant is not True or statement.body.breaks_loop
    if isinstance(statement, LoopControl):
        return False
    return statement.kind not in ("return", "fail")


def breaks_current_loop(statement: CheckedNode) -> bool:
    if isinstance(statement, CheckedIf):
        return (statement.then_body.breaks_loop
                or (statement.else_body is not None and statement.else_body.breaks_loop))
    # A nested while consumes its own breaks.
    return isinstance(statement, LoopControl) and statement.token.kind == "break"


@dataclass(frozen=True)
class CheckedFunction:
    signature: FunctionSignature
    body: CheckedBlock


class TypeChecker:
    def __init__(self):
        self.names: dict[str, Variable | FunctionSignature] = {}

    def check(
        self, statements: list[BlockStatement | FunctionDeclaration]
    ) -> tuple[list[CheckedFunction], CheckedBlock]:
        functions = []
        main = []
        reachable = True
        for statement in statements:
            if isinstance(statement, FunctionDeclaration):
                functions.append(self.function(statement, f"sch.fn.{len(functions)}"))
            else:
                item = self.reachable_statement(statement, reachable, None)
                main.append(item)
                reachable = falls_through(item)
        return functions, CheckedBlock(tuple(main), reachable)

    def reachable_statement(
        self, statement: BlockStatement, reachable: bool, result: str | None, in_loop: bool = False
    ) -> CheckedNode:
        if not reachable:
            token = (statement.name or statement.expression.token
                     if isinstance(statement, Statement) else statement.token)
            raise CompileError(token, "unreachable statement")
        return self.statement(statement, result, in_loop)

    def type_name(self, annotation: Token) -> str:
        if annotation.text not in CORE_TYPES:
            raise CompileError(annotation, f"unsupported type {annotation.text!r}")
        return annotation.text

    def statement(self, statement: BlockStatement, result: str | None, in_loop: bool) -> CheckedNode:
        if isinstance(statement, LoopControl):
            if not in_loop:
                raise CompileError(statement.token, f"{statement.token.text} is only allowed inside a loop")
            return statement
        if isinstance(statement, IfStatement):
            condition = self.require(self.expression(statement.condition, "Boolean"), "Boolean")
            then_body = self.block(statement.then_body, result, in_loop)
            else_body = (self.block(statement.else_body, result, in_loop)
                         if statement.else_body is not None else None)
            return CheckedIf(condition, then_body, else_body)
        if isinstance(statement, WhileStatement):
            condition = self.require(self.expression(statement.condition, "Boolean"), "Boolean")
            return CheckedWhile(condition, self.block(statement.body, result, in_loop=True))

        if statement.kind == "fail":
            value = self.io_call(statement.expression)
            return CheckedStatement("fail", value, None, False)

        expected = result if statement.kind == "return" else None
        if statement.annotation:
            expected = self.type_name(statement.annotation)
            if statement.mutable and expected != "Integer32":
                raise CompileError(statement.annotation, "only Integer32 bindings can be mutable")
        expression = statement.expression
        allocates_buffer = (statement.kind == "let" and statement.annotation is None
                            and expression.is_call and expression.token.text == "buffer")
        if allocates_buffer:
            value = self.buffer_allocation(expression)
        else:
            value = self.expression(expression, expected)
            if value.type_name == BUFFER_TYPE:
                raise CompileError(value.token, "buffers can only be indexed or borrowed in a call")
        if expected:
            value = self.require(value, expected)
        if value.type_name == "LiteralNumber":
            raise CompileError(value.token, "numeric literals need an Integer32 context")
        if statement.kind == "let":
            self.names[statement.name.text] = Variable(value.type_name, statement.mutable)
        return CheckedStatement(statement.kind, value, statement.name, statement.mutable)

    def block(
        self, statements: tuple[BlockStatement, ...], result: str | None, in_loop: bool = False
    ) -> CheckedBlock:
        outer = self.names
        self.names = outer.copy()
        checked = []
        reachable = True
        breaks_loop = False
        try:
            for statement in statements:
                item = self.reachable_statement(statement, reachable, result, in_loop)
                checked.append(item)
                reachable = falls_through(item)
                breaks_loop = breaks_loop or breaks_current_loop(item)
            return CheckedBlock(tuple(checked), reachable, breaks_loop)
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
                annotation = parameter.annotation
                parameter_type = BUFFER_TYPE if annotation.text == BUFFER_TYPE else self.type_name(annotation)
                self.names[name] = Variable(parameter_type)

            body = self.block(declaration.body, result)
            if body.falls_through:
                raise CompileError(declaration.name, f"function must return {result}")
            return CheckedFunction(signature, body)
        finally:
            self.names = outer

    def buffer_allocation(self, expression: Expression) -> TypedExpression:
        if len(expression.operands) != 1 or expression.operands[0].token.kind != "number":
            raise CompileError(expression.token, "buffer expects one positive integer literal capacity")
        size = expression.operands[0].token
        digits = size.text.lstrip("0")
        if len(digits) > len(str(MAX_BUFFER_CAPACITY)):
            raise CompileError(size, f"buffer capacity must be between 1 and {MAX_BUFFER_CAPACITY}")
        capacity = int(digits or "0")
        if not 1 <= capacity <= MAX_BUFFER_CAPACITY:
            raise CompileError(size, f"buffer capacity must be between 1 and {MAX_BUFFER_CAPACITY}")
        return TypedExpression(expression.token, BUFFER_TYPE, capacity=capacity)

    def index(self, expression: Expression) -> TypedExpression:
        base, index = expression.operands
        buffer = self.require(self.expression(base), BUFFER_TYPE)
        offset = self.require(self.expression(index, "Integer32"), "Integer32")
        return TypedExpression(expression.token, "Integer32", (buffer, offset))

    def io_call(self, expression: Expression) -> TypedExpression:
        token = expression.token
        required = IO_ARITY[token.text]
        supplied = len(expression.operands)
        if supplied != required:
            raise CompileError(token, f"{token.text!r}: expected {required} arguments, got {supplied}")
        arguments = tuple(self.require(self.expression(operand, "Integer32"), "Integer32")
                          for operand in expression.operands)
        return TypedExpression(token, "Integer32", arguments, callee=f"sch.io.{token.text}")

    def call(self, expression: Expression) -> TypedExpression:
        token = expression.token
        if token.text == "fail":
            raise CompileError(token, "fail can only be used as a statement")
        if token.text in IO_ARITY:
            return self.io_call(expression)
        if token.text == "print":
            raise CompileError(token, "print can only be used as a statement")
        if token.text == "buffer":
            raise CompileError(token, "buffer allocation requires an unannotated let binding")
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

    def assignment(self, expression: Expression) -> TypedExpression:
        target, source = expression.operands
        if target.token.kind == "[":
            destination = self.index(target)
            value = self.require(self.expression(source, "Integer32"), "Integer32")
            return TypedExpression(expression.token, "Integer32", (destination, value))
        name = target.token.text
        if target.token.kind != "name" or target.is_call:
            raise CompileError(target.token, "assignment requires a mutable binding")
        binding = self.names.get(name)
        if binding is None:
            raise CompileError(target.token, f"undefined name {name!r}")
        if not isinstance(binding, Variable) or not binding.mutable:
            raise CompileError(target.token, f"{name!r} is not a mutable binding")
        value = self.require(self.expression(source, binding.type_name), binding.type_name)
        destination = TypedExpression(target.token, binding.type_name)
        return TypedExpression(expression.token, binding.type_name, (destination, value))

    def expression(self, expression: Expression, expected: str | None = None) -> TypedExpression:
        token = expression.token
        kind = token.kind
        if expression.is_call:
            return self.call(expression)
        if kind == "[":
            return self.index(expression)
        if kind == "=":
            return self.assignment(expression)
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
            return TypedExpression(token, binding.type_name)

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
