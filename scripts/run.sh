#!/bin/sh
set -eu

if [ "$#" -lt 1 ]; then
    printf 'Usage: %s SOURCE.schepf [PROGRAM_ARGUMENTS...]\n' "$0" >&2
    exit 2
fi

source_file=$1
shift

root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
out=$(mktemp -d "${TMPDIR:-/tmp}/schepfung.XXXXXX")
trap 'rm -rf -- "$out"' EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

"$root/scripts/emit-llvm.sh" "$source_file" > "$out/program.ll"
clang -Wno-override-module "$out/program.ll" -o "$out/a.out"
"$out/a.out" "$@"
