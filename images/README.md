# Images

What we publish in [Docker Hub](https://hub.docker.com/u/queveai) because a recipe of [`engines-models/`](../engines-models/README.md)
needs it and nobody else does: an official image, with the packages that it lacks. When the official one has them, ours stops.

| Image | From | What it adds | Platforms |
|---|---|---|---|
| `queveai/vllm-audio:0.35.0` | `vllm/vllm-openai:v0.35.0` | librosa, soundfile and soxr, to read audio | amd64, arm64 |
| `queveai/vllm-omni-voxcpm:0.34.0` | `vllm/vllm-omni:v0.34.0` | voxcpm 2.0.3 and librosa, for VoxCPM2 | amd64, arm64 |
| [`queveai/vllm-volta:1.6.1-audio`](vllm-volta/README.md) | `ubuntu:24.04` | 1Cat-vLLM 1.6.1, for V100 and V100S, that has no image of its own, and what it needs to read audio | amd64 |

In the first two, nothing that the official image already has changes its version, and they start as it does, with its options. The base is fixed by its
digest. To make one:

```bash
docker build -t queveai/vllm-audio:0.35.0 images/vllm-audio
```

The workflow [`image`](../.github/workflows/image.yml) builds them for each platform and publishes them, one by one and by hand, with the
tag that [`images.yaml`](images.yaml) says. A published tag never moves.

**Licenses.** vLLM, vLLM-Omni and voxcpm are Apache-2.0; librosa, ISC; soundfile, BSD-3-Clause, with libsndfile (LGPL-2.1-or-later) in
its package; soxr, LGPL-2.1-or-later. The packages are those of PyPI, without changes, and their source code is there. The official images also carry CUDA,
of NVIDIA, with its own terms.
