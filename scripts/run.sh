#!/bin/sh
set -eu

if [ "$#" -lt 1 ]; then
    printf 'Usage: %s SOURCE.schepf [PROGRAM_ARGUMENTS...]\n' "$0" >&2
    exit 2
fi

source_file=$1
shift
if [ ! -f "$source_file" ] || [ ! -r "$source_file" ]; then
    printf 'Cannot read source: %s\n' "$source_file" >&2
    exit 1
fi

root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
out=$(mktemp -d "${TMPDIR:-/tmp}/schepfung.XXXXXX")
trap 'rm -rf -- "$out"' EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

compiler="$root/build/schc"
if [ ! -f "$compiler" ] || [ ! -x "$compiler" ]; then
    compiler="$out/schc"
    clang -O0 -Wno-override-module "$root/bootstrap/schc.ll" -o "$compiler"
fi

"$compiler" < "$source_file" > "$out/program.ll"
clang -Wno-override-module "$out/program.ll" "$root/runtime/file.c" -o "$out/a.out"
"$out/a.out" "$@"
