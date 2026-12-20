#!/bin/sh
# Build and verify the current compiler from the Core 0.6 seed.
set -eu

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s BUILD_DIRECTORY\n' "$0" >&2
    exit 2
fi

mkdir -p -- "$1"
build=$(cd -- "$1" && pwd)
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$root"

# This first implementation of equality is itself written in Core 0.6.
bridge_revision=1b4e22e939a3ecf2479701c2c0ec67ce9b72f26b

git show core-0.6-bootstrap:bootstrap/schc.sch > "$build/seed.sch"
"${PYTHON:-python3}" -B -m compiler "$build/seed.sch" -o "$build/seed.ll"
clang -O0 -Wno-override-module "$build/seed.ll" -o "$build/schc-seed"

git show "$bridge_revision:bootstrap/schc.sch" > "$build/bridge.sch"
"$build/schc-seed" < "$build/bridge.sch" > "$build/bridge.ll"
clang -O0 -Wno-override-module "$build/bridge.ll" -o "$build/schc-bridge"

"$build/schc-bridge" < bootstrap/schc.sch > "$build/schc1.ll"
clang -O0 -Wno-override-module "$build/schc1.ll" -o "$build/schc1"
"$build/schc1" < bootstrap/schc.sch > "$build/schc2.ll"
cmp "$build/schc1.ll" "$build/schc2.ll"
clang -O0 -Wno-override-module "$build/schc2.ll" -o "$build/schc"
"$build/schc" < bootstrap/schc.sch > "$build/schc3.ll"
cmp "$build/schc2.ll" "$build/schc3.ll"
