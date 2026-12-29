# sherpa-onnx

Live captions for many people at once: the streaming server of [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) 2.0.4, on an NVIDIA GPU.
Its authors publish no image, and for an Arm machine such as the GB10 no build that works on its GPU either: here it is built from their source.

| Tag | For |
|---|---|
| `queveai/sherpa-onnx:2.0.4` | The GPUs of today (amd64), and those with an Arm processor, such as the GB10 (arm64). CUDA 13.0 |
| `queveai/sherpa-onnx:2.0.4-volta` | V100 and V100S (amd64). CUDA 12.9, with cuDNN 9.10, the last one that works on them |

## Start it

The image does not have any model: it downloads it the first time. This one is Nemotron 3.5 ASR Streaming 0.6B, of NVIDIA, exported by the
author of sherpa-onnx:

```bash
docker run -d --gpus all -p 127.0.0.1:8000:8000 -v models:/models \
  -e MODEL=csukuangfj2/sherpa-onnx-nemotron-3.5-asr-streaming-0.6b-80ms-2026-06-11 \
  -e REVISION=88535ae65d52ba59d5234be261df60176ab848a3 \
  queveai/sherpa-onnx:2.0.4
```

How often it writes is of each export and cannot be changed: here, every 80 ms. There are others of the same model, of 160 and 560 ms.
[`engines-models/`](../../engines-models/README.md) says how each one did.

| Variable | What it is |
|---|---|
| `MODEL`, `REVISION` | A streaming transducer exported for sherpa-onnx: its repository in Hugging Face and its commit, or a folder |
| `DEVICE` | `cuda`, unless it says `cpu`. With `cuda` and without a GPU, it does not start |
| `HF_TOKEN` | Only if the repository of the model asks for it |

What you write after the image are options of [its server](https://github.com/k2-fsa/sherpa-onnx/blob/v2.0.4/python-api-examples/streaming_server.py),
in place of the ones that it has here: `--max-batch-size 64 --max-wait-ms 5 --max-active-connections 512`.

If you mount a folder in `/models`, the user 10050 has to be able to write in it. Once the model is there, it starts without the network with
`-e HF_HUB_OFFLINE=1`.

**The server has no key nor encryption:** whoever reaches the port can use it. Leave it in `127.0.0.1`, or behind something that asks who it is.

## Use it

A WebSocket for each person who speaks, in `ws://127.0.0.1:8000`:

1. Send the sound as it comes, in binary messages: mono at 16 kHz, each sample a little-endian `float32` from -1 to 1. The language is found by the model.
2. It answers with JSON messages. `text` is all that it has understood of the `segment` so far: write it in place of the previous one, until
   the next segment begins.
3. Send the text `Done` to end. It answers what was left, and closes.

Over `--max-active-connections`, it closes the connection without saying why. Its page to try it in a browser does not work here: use a client.

```json
{"text": "Buenos días a", "segment": 0}
```

The container is healthy when the port answers, once the model is loaded. The first words after starting can take longer, while the GPU gets ready.

## Build it

```bash
docker build -t queveai/sherpa-onnx:2.0.4 images/sherpa-onnx
docker build -t queveai/sherpa-onnx:2.0.4-volta --build-arg CUDA=cu129 images/sherpa-onnx
```

In arm64 it compiles sherpa-onnx, with `--build-arg JOBS=<n>` processes at once (4). `lock.sh` writes the lists of packages of `locks/`.

## Licenses

sherpa-onnx is Apache-2.0, and its license is in `/app/sherpa/LICENSE`. In the image too: ONNX Runtime (MIT), the CUDA and cuDNN libraries of NVIDIA under
their own terms, alsa-lib (LGPL-2.1-or-later), Bootstrap, jQuery and Popper (MIT) in the page of the server, and the packages of Ubuntu and Python.
Nemotron 3.5, that is not in the image, has the OpenMDW-1.1 license.
