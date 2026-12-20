#!/bin/sh
set -eu

if [ "$#" -gt 1 ]; then
    printf 'Usage: %s [INTERMEDIATE_SOURCE]\n' "$0" >&2
    exit 2
fi

root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
installed_compiler="$root/build/schc"

if [ ! -f "$installed_compiler" ] || [ ! -x "$installed_compiler" ]; then
    printf '%s\n' 'build/schc is missing or not executable. Run ./scripts/bootstrap.sh first.' >&2
    exit 1
fi

if [ "$#" -eq 1 ] && { [ ! -f "$1" ] || [ ! -r "$1" ]; }; then
    printf 'Cannot read intermediate source: %s\n' "$1" >&2
    exit 1
fi

out=$(mktemp -d "$root/build/selfhost.XXXXXX")
printf 'Build directory: %s\n' "$out"

compiler="$installed_compiler"
if [ "$#" -eq 1 ]; then
    "$compiler" < "$1" > "$out/intermediate.ll"
    compiler="$out/schc-intermediate"
    clang -O1 -Wno-override-module "$out/intermediate.ll" -o "$compiler"
fi

source="$root/bootstrap/schc.schepf"
"$compiler" < "$source" > "$out/schc1.ll"
# LLVM optimization keeps the recursive compiler within the default stack.
clang -O1 -Wno-override-module "$out/schc1.ll" -o "$out/schc1"

"$out/schc1" < "$source" > "$out/schc2.ll"
clang -O1 -Wno-override-module "$out/schc2.ll" -o "$out/schc"

"$out/schc" < "$source" > "$out/schc3.ll"
cmp "$out/schc2.ll" "$out/schc3.ll"

cp -p "$out/schc" "$out/schc-install"
mv -f "$out/schc-install" "$installed_compiler"
printf 'Self-hosting verified and compiler updated: %s\n' "$installed_compiler"
