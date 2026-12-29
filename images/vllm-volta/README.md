# vllm-volta

A ready-made container image of [1Cat-vLLM](https://github.com/1CatAI/1CatRT) **1.6.1** for NVIDIA **Volta** GPUs
(V100 and V100S, compute capability 7.0), which the official images of vLLM no longer support.

1Cat-vLLM is a fork of vLLM for Volta by 1CatAI, under the Apache License 2.0. Its project publishes the wheel and a
Dockerfile, but no image. This folder only builds and tests that image. The code of the engine is that of
its authors, except for three lines in the tag with audio (below).

```
docker pull queveai/vllm-volta:1.6.1
```

The image of the tests below is `queveai/vllm-volta:1.6.1@sha256:6ad419db071add51827a92cf2fe72b05ef830190f455418861fb719cac6ccfa3`
(linux/amd64, 5.5 GB compressed, 17.4 GB on disk). Pin that digest if you need exactly what was tested.
The next tag, `1.6.1-audio`, is the same with the libraries that read audio (av, soundfile, soxr and scipy) and with
[three lines](voxtral.py.append) that Voxtral needs to start with this version of Transformers.

## Why 1.6.1, and not 2.x

From 2.0.0 (December 2026), the upstream repository holds a different engine, 1CatRT, under a licence that is not open
source (`MITNC-1.0`, which excludes some companies). 1.6.1 (tag `v1.6.1`, commit `2e4c0605`) is the last
Apache-2.0 release. A copy of its wheel, its Docker files and its source code, with the full git history, is kept in
the release [`upstream-1.6.1`](https://github.com/queve-ai/vllm-volta/releases/tag/upstream-1.6.1), in case the originals disappear.

## What is pinned

Rebuilding gives the same software, not a newer one:

- the base image (`ubuntu:24.04`), by digest;
- the Ubuntu packages, at fixed versions, from a dated snapshot of the archive (`snapshot.ubuntu.com`);
- the 1Cat-vLLM wheel and every Python package, with their SHA-256 (`requirements.txt`, installed with
  `--require-hashes --no-deps`).

The versions are those of an image built from the upstream Dockerfile on 2026-12-09, which had already been
tested on V100S GPUs. Main pieces: Python 3.12, PyTorch 2.10.0 for CUDA 12.8, Triton 3.6.0, Transformers 5.27.0.

Differences from the upstream Dockerfile: official mirrors instead of mirrors in China; `vllm serve` as the
entrypoint instead of its `serve.sh` (pass every option yourself); no `VOLUME` (it left an anonymous volume at
every start) and no `HEALTHCHECK` (define yours); usage statistics off (`VLLM_NO_USAGE_STATS=1`); and no CUDA
compiler (below).

## Use

Requirements: an NVIDIA driver for CUDA 12.8 or later and the NVIDIA Container Toolkit.

```bash
docker run -d --gpus '"device=0,1"' --ipc=host --ulimit memlock=-1 --shm-size 8g \
  -p 127.0.0.1:8000:8000 -e VLLM_API_KEY \
  -v ~/.cache/huggingface:/root/.cache/huggingface -v vllm-compiled:/root/.cache/vllm \
  queveai/vllm-volta:1.6.1 \
  --model RadixArk/Qwen4-35B-A3B-NVFP4 -tp 2 --dtype half --trust-remote-code \
  --max-model-len 262144 --gpu-memory-utilization 0.90 --max-num-seqs 16 --max-num-batched-tokens 4096 \
  --reasoning-parser qwen3 --enable-auto-tool-choice --tool-call-parser qwen3_coder \
  --speculative-config '{"method":"mtp","num_speculative_tokens":4}' \
  --default-chat-template-kwargs '{"enable_thinking":true}'
```

- **`--ulimit memlock=-1` is required** by 1.6.1 (in Compose, `ulimits: {memlock: -1}`): without it, Qwen4 reads a table of its
  weights from the disk instead of from pinned memory. Nothing fails: it is only several times slower, 32 tokens/s instead
  of 178 for one person with an image, and 6.5 instead of 50 for each of eight. The log says which it is: `Enabled
  full pinned-host PLE` is right, and `Enabled disk-mmap PLE` is the slow one.
- Keep `/root/.cache/vllm` in a volume: the first start compiles kernels for some minutes; later starts reuse them.

### With queve-nano

In [queve-nano](https://github.com/queve-ai/queve-nano), pass the image with `--image queveai/vllm-volta:1.6.1`
(by digest, better) and the options of the model with `--args`. The tested commands for each model are in its
[language models](https://github.com/queve-ai/queve-nano/blob/main/docs/product/administrators/language-models.md)
("V100S, 32 GB").

### Known problems of the engine, and how to avoid them

They are avoided with options.

| Problem | What to do |
|---|---|
| Without `--max-num-seqs`, Qwen4 serves only 8 requests at once | Always set `--max-num-seqs` |
| It turns reasoning off by default for some models, without saying so | `--default-chat-template-kwargs '{"enable_thinking":true}'` |
| On two GPUs, it sometimes fails to start with `CUDA error: invalid argument` | Start it again (a restart policy does it) |
| Qwen3.5 9B hangs | `-e VLLM_1CAT_DISABLE_SM70_MTP_DEFAULTS=1` |
| No LoRA adapters on MoE models | Merge the adapter into the weights |
| The tag `1.6.1` cannot transcribe: Whisper starts, but answers 400 «Invalid or unsupported audio file», because the audio libraries are missing | Use the tag `1.6.1-audio` |

## Build

```bash
docker build -t vllm-volta:1.6.1-audio images/vllm-volta
```

The workflow [`image`](../../.github/workflows/image.yml) builds it on GitHub Actions and pushes it to Docker Hub.

## What was tested

On V100S GPUs (32 GB), with the image built from this Dockerfile, started as queve-nano starts it (`vllm serve`,
`--scheduling-policy priority`, no capabilities, `no-new-privileges`, unlimited memlock, 8 GB of shared memory),
with the two models that its guide recommends: Qwen3.6 35B NVFP4 on one GPU and Qwen4 35B NVFP4 on two, with MTP.

| Check | Qwen3.6, 1 GPU | Qwen4, 2 GPUs |
|---|---|---|
| Chat, tool calls, reasoning (asked for and by default), a fact at the start of 18,000 tokens | Pass | Pass |
| Images | — (started text-only, as in the guide) | Pass |
| Priority: urgent requests (priority 0) in front of 32 queued normal ones (priority 10) | First token 0.24–0.25 s instead of 2.03 s | 9.6–11.5 s instead of 44–47 s |
| 22 requests of 45,000 tokens, normal and urgent: errors, incomplete answers, fact found | 0, 0, 22 of 22 | 0, 0, 22 of 22 |
| Reading speed (prefill), one request, 6,000 / 24,000 / 72,000 tokens | 2,750 / 971 / 358 tokens/s | 4,780 / 5,030 / 4,970 tokens/s |
| Writing speed, one request | 122 tokens/s | 118 tokens/s |
| Start until healthy (first start, compiling) | 190–280 s | 370–600 s |

### Long test: 6 hours of agents and chat at the same time

The published image, pulled by its digest, ran Qwen4 35B on two V100S for 6 hours and 2 minutes, with
`--scheduling-policy priority`. At the same time it served:

- four coding-agent sessions (opencode), which worked through 36 programming tasks six times over (216 sessions);
- 16 simulated people chatting and asking questions about a document, in one-hour blocks.

The test was planned for 8 hours, but the harness stops the engine when the last agent session ends, and that came
after 6 hours.

| Result | Value |
|---|---|
| Engine restarts, engine errors, preemptions | 0, 0, 0 |
| Agent sessions solved | 207 of 216 (95.8 %); 31 of the 36 tasks solved all six times; median 260 s per session |
| Chat, each hour: time to first token p90, writing speed p10 | 1.0–1.4 s, 38.7–51.1 tokens/s (target: at most 3 s and at least 20 tokens/s): met in all 6 hours |
| Document questions, each hour: time to first token p90 | 2.1–2.8 s |
| Failed chat requests while the engine was running | 0 (about 2,200 chat and 900 document requests) |
| GPU memory | 29.6 GB after loading, at most 32.1 GB, flat after the first 40 minutes |

The longest pause without new tokens was about 30–45 s: one long agent context being read, with a few requests
waiting behind it. That is where the worst times to first token (p99 7–14 s) come from.

### Without the CUDA compiler

Unlike the upstream Dockerfile, the image does not install the CUDA compiler (`cuda-nvcc`, a developer tool that the
CUDA licence does not list as redistributable). On Volta, the engine can compile its TileLang kernels with NVRTC,
from the Python packages, instead: the image sets `VLLM_SM70_FLASHQLA_ORIGINAL_PREFILL=1` for that. Without the
variable and without `nvcc`, the engine falls back to a prebuilt kernel for the prefill of the GDN layers, and Qwen4
reads 16–18 % slower. With it, the speeds are those of an image with `nvcc` (with `nvcc`: Qwen4 4,750 / 5,040 /
4,965 tokens/s; Qwen3.6 2,750 / 971 / 358).

## Licences

This folder is under the Apache License 2.0, like 1Cat-vLLM. The image also contains software under other
licences, among them NVIDIA libraries and tools under the NVIDIA CUDA Toolkit End User License Agreement and other
NVIDIA licences (their texts are in the image, in `/usr/share/doc/` and in the `*.dist-info` folders of the Python
packages). By using the image you accept them.

The tag with audio adds the wheels of PyPI, without changes: av (BSD-3-Clause), whose FFmpeg (LGPL-3.0-or-later) comes with x264 and x265
(GPL-2.0-or-later); soundfile (BSD-3-Clause), with libsndfile (LGPL-2.1-or-later); soxr (LGPL-2.1-or-later) and scipy (BSD-3-Clause).
Where the source code of each one is: [`NOTICE`](NOTICE), also in the image, in `/usr/share/doc/vllm-volta/`.
