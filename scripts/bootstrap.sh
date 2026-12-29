#!/bin/sh
# Reproduce the historical compiler and verify the current compiler.
set -eu

if [ "$#" -gt 1 ]; then
    printf 'Usage: %s [BUILD_DIRECTORY]\n' "$0" >&2
    exit 2
fi

root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
build_dir=${1:-"$root/build"}
mkdir -p -- "$build_dir"
build=$(cd -- "$build_dir" && pwd)
cd "$root"

# This first implementation of equality is itself written in Core 0.6.
equality_revision=1b4e22e939a3ecf2479701c2c0ec67ce9b72f26b
# This implementation of arithmetic and byte literals is written in Core 0.7.
byte_revision=597fef851481dcd3d38dbf3467f78233aeed895f
# The record implementation is written in Core 0.8.
record_revision=bf2e46fa32d441c0b70cbf20acc6e2e268d8f4c3
# The union implementation is written in Core 0.9.
union_revision=25e73e5736acd4ec1ea68901d429b8526c340d11
# The mutable record implementation is written in Core 0.10.
borrow_revision=1cb9576efa735b34041a7af8238be40bd096f1aa
# Value arguments and explicit buffer borrows use Core 0.11 to seed the compiler.
value_revision=291d9351a119c9132b7e437ec2d6f52fa042d94d
# Growable buffers are first implemented using the fixed-buffer compiler.
grow_revision=f869508dd9e820381d6ddb3f13473381edaf90a3
# Bytes support before the compiler starts using Bytes in its own lexer.
bytes_revision=b5cd96e464b9e4f752f0844a5c5e65f81c9ce13d
# Return-value support, written before the compiler returns EmittedValue.
returns_revision=c5e3e6b01686b4839ac30631472fe8786a9693a2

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

git show "$union_revision:bootstrap/schc.sch" > "$build/union-bridge.sch"
"$build/schc-record-bridge" < "$build/union-bridge.sch" > "$build/union-bridge.ll"
clang -O0 -Wno-override-module "$build/union-bridge.ll" -o "$build/schc-union-bridge"

git show "$borrow_revision:bootstrap/schc.sch" > "$build/borrow-bridge.sch"
"$build/schc-union-bridge" < "$build/borrow-bridge.sch" > "$build/borrow-bridge.ll"
clang -O0 -Wno-override-module "$build/borrow-bridge.ll" -o "$build/schc-borrow-bridge"

git show "$value_revision:bootstrap/schc.sch" > "$build/value-bridge.sch"
"$build/schc-borrow-bridge" < "$build/value-bridge.sch" > "$build/value-bridge.ll"
clang -O0 -Wno-override-module "$build/value-bridge.ll" -o "$build/schc-value-bridge"

git show "$grow_revision:bootstrap/schc.sch" > "$build/grow-bridge.sch"
"$build/schc-value-bridge" < "$build/grow-bridge.sch" > "$build/grow-bridge.ll"
clang -O0 -Wno-override-module "$build/grow-bridge.ll" -o "$build/schc-grow-bridge"

git show "$bytes_revision:bootstrap/schc.sch" > "$build/bytes-bridge.sch"
"$build/schc-grow-bridge" < "$build/bytes-bridge.sch" > "$build/bytes-bridge.ll"
clang -O0 -Wno-override-module "$build/bytes-bridge.ll" -o "$build/schc-bytes-bridge"

git show "$returns_revision:bootstrap/schc.sch" > "$build/returns-bridge.sch"
"$build/schc-bytes-bridge" < "$build/returns-bridge.sch" > "$build/returns-bridge.ll"
clang -O0 -Wno-override-module "$build/returns-bridge.ll" -o "$build/schc-returns-bridge"

git show core-0.14:bootstrap/schc.sch > "$build/core0_14.sch"
"$build/schc-returns-bridge" < "$build/core0_14.sch" > "$build/core0_14.ll"
clang -O0 -Wno-override-module "$build/core0_14.ll" -o "$build/schc-core0_14"

# Preserve a compiler for the released Core 0.15–0.16 hold spelling.
git show core-0.16:bootstrap/schc.ll > "$build/core0_16.ll"
clang -O0 -Wno-override-module "$build/core0_16.ll" -o "$build/schc-core0_16"

# Since Core 0.15 the current source uses the new match syntax.
# LLVM optimization keeps the recursive compiler within the default stack.
clang -O1 -Wno-override-module bootstrap/schc.ll "$root/runtime/compiler_driver.c" -o "$build/schc-current-seed"
"$build/schc-current-seed" < bootstrap/schc.schepf > "$build/schc1.ll"
# LLVM optimization keeps the recursive compiler within the default stack.
clang -O1 -Wno-override-module "$build/schc1.ll" "$root/runtime/compiler_driver.c" -o "$build/schc1"
"$build/schc1" < bootstrap/schc.schepf > "$build/schc2.ll"
cmp "$build/schc1.ll" "$build/schc2.ll"
clang -O1 -Wno-override-module "$build/schc2.ll" "$root/runtime/compiler_driver.c" -o "$build/schc"
"$build/schc" < bootstrap/schc.schepf > "$build/schc3.ll"
cmp "$build/schc2.ll" "$build/schc3.ll"
