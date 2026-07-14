#!/bin/bash
set -eu

project_dir="$(cd "$(dirname "$0")" && pwd)"
mi4pd_dir="$project_dir/third_party/Mi4Pd"
build_dir="$project_dir/build/mi4pd"

if [ ! -f "$mi4pd_dir/CMakeLists.txt" ]; then
  printf 'Mi4Pd is missing; initializing git submodules\n' >&2
  git -C "$project_dir" submodule update --init --recursive
fi

command -v cmake >/dev/null 2>&1 || {
  printf 'cmake is required: sudo apt-get install cmake build-essential puredata-dev\n' >&2
  exit 1
}

cmake \
  -S "$mi4pd_dir" \
  -B "$build_dir" \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_POSITION_INDEPENDENT_CODE=ON
cmake --build "$build_dir" --target clds -j2

external="$build_dir/release/lib/clds~.pd_linux"
test -f "$external"
printf 'Built %s\n' "$external"
