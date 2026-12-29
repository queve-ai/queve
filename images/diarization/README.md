# diarization

Says who speaks when in a recording, with [pyannote.audio](https://github.com/pyannote/pyannote-audio) 4.2.0 and its model
[community-1](https://huggingface.co/pyannote/speaker-diarization-community-1). pyannote has no server nor image of its own: this is
a small one.

| Tag | For |
|---|---|
| `queveai/diarization:4.2.0` | NVIDIA GPUs of compute capability 7.5 or later (amd64), and those with an Arm processor, such as the GB10 (arm64). CUDA 13.0 |
| `queveai/diarization:4.2.0-volta` | V100 and V100S (amd64). CUDA 12.6 |

## Start it

**The image does not have the model.** Its authors ask who downloads it to accept some conditions: do it in
[its page](https://huggingface.co/pyannote/speaker-diarization-community-1) with your account, and give a read token of that account the
first time.

```bash
docker run -d --gpus all -p 127.0.0.1:8000:8000 -v models:/models -e HF_TOKEN queveai/diarization:4.2.0
```

Afterwards it is in the volume, and it can start without the token nor the network: `-e HF_HUB_OFFLINE=1`.

| Variable | What it is |
|---|---|
| `HF_TOKEN` | To download the model the first time |
| `API_KEY` | If it has a value, each request has to say it: `Authorization: Bearer <key>`. Without it, anyone who reaches the port can use it |
| `MODEL`, `REVISION` | Another model of pyannote (a repository or a folder), and its commit |
| `DEVICE` | `cuda`, unless it says another one, such as `cpu` |

If you mount a folder in `/models`, the user 10050 has to be able to write in it, or only read it if the model is already there.
pyannote sends statistics of use to its authors by default: here they are off (`PYANNOTE_METRICS_ENABLED=0`).

## Use it

```bash
curl http://127.0.0.1:8000/v1/diarize -F file=@meeting.wav -F num_speakers=3
```

```json
{"model": "pyannote/speaker-diarization-community-1", "duration": 61.2, "seconds": 1.4, "speakers": ["S0", "S1"],
 "segments": [{"start": 0.53, "end": 4.1, "speaker": "S0"}, {"start": 4.0, "end": 9.72, "speaker": "S1"}]}
```

- `file`: WAV, FLAC, MP3 or Ogg, of any rate and channels. Convert the others before (M4A, WebM, video).
- `num_speakers`: how many speak, if you know it. Without it, it decides.
- `segments`, in seconds and in order. Two can overlap: two people who speak at once. The names, `S0`, `S1`…, are in order of appearance,
  and mean nothing from one recording to another.

It does one recording at a time, and the others wait. `GET /health` answers 200 when the model is loaded, with the version of the engine, and
503 with the reason until then. `GET /v1/models` says the model.

## Build it

```bash
docker build -t queveai/diarization:4.2.0 images/diarization
docker build -t queveai/diarization:4.2.0-volta --build-arg CUDA=cu126 images/diarization
```

`lock.sh` writes the lists of packages of `locks/`.

## Licenses

The server is Apache-2.0. The model, that is not in the image, is CC-BY-4.0, with the conditions of its page. In the image: pyannote.audio
(MIT), PyTorch (BSD-3-Clause), soundfile (BSD-3-Clause) with libsndfile (LGPL-2.1-or-later), soxr (LGPL-2.1-or-later), the CUDA libraries of
NVIDIA under its own terms, and the packages of Ubuntu. It does not have FFmpeg.
