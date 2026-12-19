"""Compile Schepfung source to textual LLVM IR."""

import argparse
import sys
from pathlib import Path

from . import VERSION, compile_source
from .parser import CompileError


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
