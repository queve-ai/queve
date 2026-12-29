# speaches-spanish

[Speaches](https://github.com/speaches-ai/speaches) 0.8.3 that says Spanish well with [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M), a
small voice model. The official image reads Spanish with the rules of English: «trabajo» sounds «trabako», and «68,4» sounds «684».
This one is the official image with two small modules more. The API and the options are the same.

| Tag | For |
|---|---|
| `queveai/speaches-spanish:0.8.3` | NVIDIA GPUs (amd64), CUDA 12.9. In arm64 Kokoro runs on the processor: Speaches has no ONNX Runtime with CUDA there |

In arm64, the build and the sounds that it gives to Kokoro were checked, with an emulator, but no audio was made yet.

## Start it

The image does not have the model. Download it once to a volume, in this exact revision (340 MB):

```bash
docker run --rm -v speaches-models:/home/ubuntu/.cache/huggingface/hub --entrypoint huggingface-cli queveai/speaches-spanish:0.8.3 \
  download speaches-ai/Kokoro-82M-v1.0-ONNX --revision dc196c76d64fed9203906231372bcb98135815df
```

And start it:

```bash
docker run -d --gpus all -p 127.0.0.1:8000:8000 -v speaches-models:/home/ubuntu/.cache/huggingface/hub queveai/speaches-spanish:0.8.3
```

| Variable | What it is |
|---|---|
| `API_KEY` | If it has a value, each request has to say it: `Authorization: Bearer <key>`, `/health` too. **Without it, anyone who reaches the port can use it** |
| `SPANISH_ACRONYMS` | Your acronyms, with commas: `ACME=acme,XYZ`. With `=`, how it is said, in Spanish; without it, letter by letter. If one is badly written, it does not start |

The rest are those of [Speaches](https://speaches.ai/configuration/).

Without a GPU, in amd64, the official image and this one stop at the first request. Add this to use the processor, which is much slower:
`-e UNSTABLE_ORT_OPTS__EXCLUDE_PROVIDERS='["TensorrtExecutionProvider","CUDAExecutionProvider"]'`

## Use it

```bash
curl http://127.0.0.1:8000/v1/audio/speech -H 'Content-Type: application/json' -o speech.wav -d '{
  "model": "speaches-ai/Kokoro-82M-v1.0-ONNX", "voice": "ef_dora", "response_format": "wav",
  "input": "La matrícula cuesta 1.234,50 €, y el plazo acaba el 15/10/2026 a las 14:30."}'
```

The voices in Spanish are `ef_dora` (a woman), `em_alex` and `em_santa` (men). `response_format` is `mp3` (the default), `wav`, `flac` or `pcm`.

With those three voices, it changes how these are said:

- the sounds: those of espeak-ng in Spanish, as they are;
- figures: thousands, decimals, amounts in euros, percentages, dates (`15/10/2026`), hours, ordinals and telephone numbers;
- acronyms common in Spain («IVA», «DNI», «IA», «GPU»), and words and titles in capital letters;
- abbreviations («Sr.», «art. 12.3»), and web and mail addresses.

And with every voice, if the engine fails, the request ends with an error. In the official image it waits for ever.

## What it does not do

- The other languages, and the transcription, are those of the official image.
- It is the Spanish of Spain. A date is read with the day first.
- Thousands with a space («12 345»), most units («kg», «km») and other currencies stay as espeak-ng reads them.
- A voice that does not exist is an error 422. But a name of OpenAI, such as `alloy`, is said with a voice in English: Speaches does it.

## Build it

```bash
docker build -t queveai/speaches-spanish:0.8.3 images/speaches-spanish
```

`install.py` puts the modules in their place, and stops the build if Speaches is another version or if some sentences do not give the
expected sounds. `kokoro_spanish.py` has the lists of acronyms, and `spanish_figures.py`, the figures.

## Licenses

What we add is Apache-2.0. Speaches and kokoro-onnx are MIT. phonemizer and espeak-ng, which give the sounds, are GPL-3.0-or-later, and our module
imports phonemizer: Apache-2.0 is compatible with GPL-3.0. In the image too: FFmpeg with x264 (GPL), libsndfile (LGPL-2.1-or-later), the CUDA
libraries of NVIDIA under their own terms, and the packages of Ubuntu and Python. [`NOTICE`](NOTICE) says the versions and where their source code
is; it is also in the image, in `/usr/share/doc/speaches-spanish/`. Kokoro, that is not in the image, is Apache-2.0.
