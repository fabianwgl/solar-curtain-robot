#!/bin/sh
# Builds and runs the host test of src/core.h (no board needed).
set -e
cd "$(dirname "$0")"
out="${TMPDIR:-/tmp}/curtain_test_core"
c++ -std=c++17 -Wall -Wextra -Werror -O1 -fsanitize=address,undefined -o "$out" test_core.cpp
"$out"
