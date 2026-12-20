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
equality_revision=1b4e22e939a3ecf2479701c2c0ec67ce9b72f26b
# This implementation of arithmetic and byte literals is written in Core 0.7.
byte_revision=597fef851481dcd3d38dbf3467f78233aeed895f
# The record implementation is written in Core 0.8.
record_revision=bf2e46fa32d441c0b70cbf20acc6e2e268d8f4c3

git show core-0.6-bootstrap:bootstrap/schc.sch > "$build/seed.sch"
"${PYTHON:-python3}" -B -m compiler "$build/seed.sch" -o "$build/seed.ll"
clang -O0 -Wno-override-module "$build/seed.ll" -o "$build/schc-seed"

git show "$equality_revision:bootstrap/schc.sch" > "$build/bridge.sch"
"$build/schc-seed" < "$build/bridge.sch" > "$build/bridge.ll"
clang -O0 -Wno-override-module "$build/bridge.ll" -o "$build/schc-bridge"

git show "$byte_revision:bootstrap/schc.sch" > "$build/byte-bridge.sch"
"$build/schc-bridge" < "$build/byte-bridge.sch" > "$build/byte-bridge.ll"
clang -O0 -Wno-override-module "$build/byte-bridge.ll" -o "$build/schc-byte-bridge"

git show "$record_revision:bootstrap/schc.sch" > "$build/record-bridge.sch"
"$build/schc-byte-bridge" < "$build/record-bridge.sch" > "$build/record-bridge.ll"
clang -O0 -Wno-override-module "$build/record-bridge.ll" -o "$build/schc-record-bridge"

"$build/schc-record-bridge" < bootstrap/schc.sch > "$build/schc1.ll"
clang -O0 -Wno-override-module "$build/schc1.ll" -o "$build/schc1"
"$build/schc1" < bootstrap/schc.sch > "$build/schc2.ll"
cmp "$build/schc1.ll" "$build/schc2.ll"
clang -O0 -Wno-override-module "$build/schc2.ll" -o "$build/schc"
"$build/schc" < bootstrap/schc.sch > "$build/schc3.ll"
cmp "$build/schc2.ll" "$build/schc3.ll"
