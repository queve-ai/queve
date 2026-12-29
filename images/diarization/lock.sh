#!/usr/bin/env bash
# Rewrites locks/: everything that the image installs, for each CUDA and platform, with its hashes. It needs uv.
# The date fixes what the resolver can see: change it to take newer versions, and measure the image again.
set -euo pipefail
cd "$(dirname "$0")"
lock() {  # <cuda> <platform>
  uv pip compile requirements.in --quiet --override overrides.txt --python-version 3.12 --python-platform "$2-manylinux_2_28" \
    --index-url "https://download.pytorch.org/whl/$1" --extra-index-url https://pypi.org/simple --index-strategy unsafe-best-match \
    --exclude-newer "${EXCLUDE_NEWER:-2026-12-12T23:59:59Z}" --generate-hashes --no-header --no-annotate -o "locks/$1-$2.txt"
}
lock cu130 x86_64
lock cu130 aarch64
lock cu126 x86_64
