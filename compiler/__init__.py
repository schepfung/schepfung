"""Compile Schepfung source to textual LLVM IR."""

from .llvm import emit_module
from .parser import Parser
from .typecheck import TypeChecker


VERSION = "Core 0.6"


def compile_source(source: str) -> str:
    statements = Parser(source).parse()
    functions, main = TypeChecker().check(statements)
    return emit_module(functions, main, VERSION)
