#!/usr/bin/env bash
# Rewrites locks/: every Python package of the image, for each CUDA and platform, with its hashes. It needs uv.
# The date fixes what the resolver can see: change it to take newer versions, and measure the image again.
set -euo pipefail
cd "$(dirname "$0")"
lock() {  # <what it reads> <platform> <its glibc> <what it writes>
  uv pip compile "$1" --quiet --python-version 3.12 --python-platform "$2-$3" --exclude-newer "${EXCLUDE_NEWER:-2026-12-23T00:00:00Z}" \
    --only-binary :all: --generate-hashes --no-header --no-annotate -o "locks/$4.txt"
}
lock cu130.in x86_64 manylinux_2_28 cu130-x86_64
lock cu130.in aarch64 manylinux_2_28 cu130-aarch64
lock cu129.in x86_64 manylinux_2_28 cu129-x86_64
lock build.in aarch64 manylinux_2_34 build-aarch64
