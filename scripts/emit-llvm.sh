#!/bin/sh
set -eu

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s SOURCE.schepf\n' "$0" >&2
    exit 2
fi

source_file=$1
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

"$compiler" < "$source_file" > "$out/program.raw.ll"
clang -O3 -S -emit-llvm -Wno-override-module -x ir - -o - < "$out/program.raw.ll"
