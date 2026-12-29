"""Who speaks when in a recording: pyannote.audio behind POST /v1/diarize. README.md has the contract and the variables."""

from __future__ import annotations

import hmac
import importlib.metadata
import io
import logging
import os
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

import numpy as np
import soundfile
import soxr
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile

log = logging.getLogger("uvicorn.error")
MODEL = os.environ.get("MODEL", "pyannote/speaker-diarization-community-1")
REVISION = os.environ.get("REVISION", "3533c8cf8e369892e6b79ff1bf80f7b0286a54ee")
RATE = 16000


def _version() -> str:
    try:
        return importlib.metadata.version("pyannote-audio")
    except importlib.metadata.PackageNotFoundError:         # the tests, without the engine
        return "unknown"


VERSION = _version()


class Engine:
    """The model. One recording at a time: two at once in the same GPU do not end before."""

    def __init__(self):
        self.ready, self.error, self._pipeline, self._one = False, "", None, threading.Lock()

    def load(self) -> None:
        import torch
        from huggingface_hub import snapshot_download
        from pyannote.audio import Pipeline

        started = time.monotonic()
        folder = MODEL if Path(MODEL).is_dir() else snapshot_download(MODEL, revision=REVISION)
        self._pipeline = Pipeline.from_pretrained(folder)
        self._pipeline.to(torch.device(os.environ.get("DEVICE", "cuda")))
        self.ready = True
        log.info("%s loaded in %.1f s", MODEL, time.monotonic() - started)

    def turns(self, sound: np.ndarray, speakers: int | None) -> list[tuple[float, float, str]]:
        import torch

        wave = {"waveform": torch.from_numpy(sound).unsqueeze(0), "sample_rate": RATE}
        with self._one, torch.inference_mode():
            found = self._pipeline(wave, **({"num_speakers": speakers} if speakers else {}))
        return [(turn.start, turn.end, str(who)) for turn, _, who in found.speaker_diarization.itertracks(yield_label=True)]


def read(data: bytes) -> np.ndarray:
    """A recording that libsndfile reads (WAV, FLAC, MP3, Ogg), as mono at 16 kHz."""
    try:
        sound, rate = soundfile.read(io.BytesIO(data), dtype="float32", always_2d=True)
    except soundfile.LibsndfileError as e:
        raise HTTPException(400, f"The recording cannot be read. Send WAV, FLAC, MP3 or Ogg. {e}") from None
    if not len(sound):
        raise HTTPException(400, "The recording is empty.")
    mono = sound.mean(axis=1)
    return mono if rate == RATE else soxr.resample(mono, rate, RATE)


def segments(turns: list[tuple[float, float, str]]) -> list[dict]:
    """In order, with the speakers named S0, S1… as they appear."""
    names: dict[str, str] = {}
    return [{"start": round(start, 3), "end": round(end, 3), "speaker": names.setdefault(who, f"S{len(names)}")}
            for start, end, who in sorted(turns)]


engine = Engine()


def _load() -> None:
    try:
        engine.load()
    except Exception as e:  # noqa: BLE001 (/health says it, and the process stays for whoever looks)
        log.exception("the model was not loaded")
        engine.error = f"{type(e).__name__}: {e}"[:500]


@asynccontextmanager
async def _life(_: FastAPI):
    threading.Thread(target=_load, daemon=True).start()
    yield


app = FastAPI(title="diarization", version=VERSION, lifespan=_life)


def allowed(request: Request) -> None:
    key = os.environ.get("API_KEY", "")
    given = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    if key and not hmac.compare_digest(given.encode(), key.encode()):
        raise HTTPException(401, "The key is not valid.")


def ready() -> None:
    if not engine.ready:
        raise HTTPException(503, engine.error or "The model is being loaded.")


@app.get("/health")
def health() -> dict:
    ready()
    return {"status": "ok", "engine": "pyannote.audio", "version": VERSION, "model": MODEL, "revision": REVISION}


@app.get("/v1/models", dependencies=[Depends(allowed)])
def models() -> dict:
    return {"object": "list", "data": [{"id": MODEL, "object": "model", "owned_by": "pyannote"}]}


# Not async: it runs in a thread, and /health answers meanwhile.
@app.post("/v1/diarize", dependencies=[Depends(allowed), Depends(ready)])
def diarize(file: Annotated[UploadFile, File()], num_speakers: Annotated[int | None, Form(ge=1)] = None) -> dict:
    sound = read(file.file.read())
    started = time.monotonic()
    found = segments(engine.turns(sound, num_speakers))
    return {"model": MODEL, "duration": round(len(sound) / RATE, 3), "segments": found,
            "speakers": sorted({s["speaker"] for s in found}, key=lambda name: int(name[1:])),
            "seconds": round(time.monotonic() - started, 3)}
