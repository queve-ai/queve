# Images

What we publish in [Docker Hub](https://hub.docker.com/u/queveai) because a recipe of [`engines-models/`](../engines-models/README.md)
needs it and nobody else does. When there is an official one that does the same, ours stops.

| Image | From | What it adds | Platforms |
|---|---|---|---|
| [`queveai/diarization:4.2.0`](diarization/README.md), and `4.2.0-volta` | `ubuntu:24.04` | pyannote.audio 4.2.0, that has no server, behind a small one | amd64, arm64; volta, amd64 |
| [`queveai/sherpa-onnx:2.0.4`](sherpa-onnx/README.md), and `2.0.4-volta` | `ubuntu:24.04` | The streaming server of sherpa-onnx 2.0.4 with CUDA, for live captions | amd64, arm64; volta, amd64 |
| [`queveai/speaches-spanish:0.8.3`](speaches-spanish/README.md) | `ghcr.io/speaches-ai/speaches:0.8.3-cuda` | The rules of Spanish for the voices of Kokoro, which it reads as English | amd64, arm64 (Kokoro, on the processor) |
| `queveai/vllm-audio:0.35.0` | `vllm/vllm-openai:v0.35.0` | librosa, soundfile and soxr, to read audio | amd64, arm64 |
| `queveai/vllm-omni-voxcpm:0.34.0` | `vllm/vllm-omni:v0.34.0` | voxcpm 2.0.3 and librosa, for VoxCPM2 | amd64, arm64 |
| [`queveai/vllm-volta:1.6.1-audio`](vllm-volta/README.md) | `ubuntu:24.04` | 1Cat-vLLM 1.6.1, for V100 and V100S, that has no image of its own, and what it needs to read audio | amd64 |

In those of vLLM and vLLM-Omni, nothing that the official image already has changes its version, and they start as it does, with its options. The base is fixed by its
digest. To make one:

```bash
docker build -t queveai/vllm-audio:0.35.0 images/vllm-audio
```

The workflow [`image`](../.github/workflows/image.yml) builds them for each platform and publishes them, one by one and by hand, with the
tag that [`images.yaml`](images.yaml) says. A published tag never moves.

**Licenses.** vLLM, vLLM-Omni and voxcpm are Apache-2.0; librosa, ISC; soundfile, BSD-3-Clause, with libsndfile (LGPL-2.1-or-later) in
its package; soxr, LGPL-2.1-or-later. The packages are those of PyPI, without changes, and their source code is there. The official images also carry CUDA,
of NVIDIA, with its own terms. Those of the diarization, sherpa-onnx, speaches-spanish (with phonemizer and espeak-ng,
GPL-3.0-or-later) and vllm-volta are in their README.
