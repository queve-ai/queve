"""The server of the diarization, with an engine that is false: no GPU, no model, no pyannote."""

import importlib.util
import io
from pathlib import Path

import numpy as np
import pytest
import soundfile
from fastapi.testclient import TestClient

spec = importlib.util.spec_from_file_location("diarization_server", Path(__file__).parents[1] / "server.py")
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)


class Fake:
    ready, error = True, ""

    def __init__(self):
        self.asked = []

    def turns(self, sound, speakers):
        self.asked.append((sound, speakers))
        return [(4.0, 9.72, "SPEAKER_00"), (0.5312, 4.1, "SPEAKER_01"), (12, 13, "SPEAKER_01")]


@pytest.fixture
def engine(monkeypatch):
    monkeypatch.setattr(server, "engine", fake := Fake())
    monkeypatch.delenv("API_KEY", raising=False)
    return fake


@pytest.fixture
def client(engine):
    return TestClient(server.app)                # without `with`: nothing is loaded


def recording(rate=16000, channels=1, kind="WAV", seconds=2):
    out = io.BytesIO()
    soundfile.write(out, np.zeros((rate * seconds, channels), dtype="float32"), rate, format=kind)
    return {"file": ("meeting", out.getvalue())}


def test_the_speakers_are_named_as_they_appear(client):
    said = client.post("/v1/diarize", files=recording()).json()
    assert said["segments"] == [{"start": 0.531, "end": 4.1, "speaker": "S0"}, {"start": 4.0, "end": 9.72, "speaker": "S1"},
                                {"start": 12, "end": 13, "speaker": "S0"}]
    assert (said["speakers"], said["duration"], said["model"]) == (["S0", "S1"], 2.0, server.MODEL)


@pytest.mark.parametrize("rate, channels, kind", [(16000, 1, "WAV"), (44100, 2, "FLAC"), (48000, 1, "OGG"), (8000, 2, "MP3")])
def test_the_engine_gets_mono_at_16_khz(client, engine, rate, channels, kind):
    assert client.post("/v1/diarize", files=recording(rate, channels, kind)).status_code == 200
    sound, speakers = engine.asked[0]
    assert sound.dtype == np.float32 and sound.ndim == 1 and abs(len(sound) - 32000) < 2000 and speakers is None


def test_how_many_speak_is_passed_on(client, engine):
    client.post("/v1/diarize", files=recording(), data={"num_speakers": "3"})
    assert engine.asked[0][1] == 3
    assert client.post("/v1/diarize", files=recording(), data={"num_speakers": "0"}).status_code == 422


@pytest.mark.parametrize("data", [b"not a recording", b""])
def test_what_is_not_a_recording_is_refused(client, engine, data):
    assert client.post("/v1/diarize", files={"file": ("a.wav", data)}).status_code == 400
    assert client.post("/v1/diarize", files=recording(seconds=0)).status_code == 400
    assert not engine.asked


def test_until_the_model_is_there_it_says_why_not(client, engine):
    assert client.get("/health").json()["model"] == server.MODEL
    engine.ready, engine.error = False, "GatedRepoError: accept the conditions"
    for answer in (client.get("/health"), client.post("/v1/diarize", files=recording())):
        assert answer.status_code == 503 and "accept the conditions" in answer.json()["detail"]


def test_with_a_key_nobody_enters_without_it(client, monkeypatch):
    monkeypatch.setenv("API_KEY", "a-key")
    assert client.post("/v1/diarize", files=recording()).status_code == 401
    assert client.get("/v1/models", headers={"Authorization": "Bearer other"}).status_code == 401
    assert client.post("/v1/diarize", files=recording(), headers={"Authorization": "Bearer a-key"}).status_code == 200
    assert client.get("/health").status_code == 200


def test_a_model_that_does_not_load_does_not_end_the_server(engine):
    def load():
        raise OSError("no disk")
    engine.load, engine.ready = load, False
    server._load()
    assert engine.error == "OSError: no disk"


def test_the_order_of_the_speakers_is_that_of_their_numbers(client, engine):
    engine.turns = lambda sound, speakers: [(i, i + 1, f"p{i}") for i in range(12)]
    assert client.post("/v1/diarize", files=recording()).json()["speakers"] == [f"S{i}" for i in range(12)]
