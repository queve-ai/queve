"""What starts the server of sherpa-onnx, without it, nor a GPU, nor a model."""

import importlib.util
import sys
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("sherpa_start", Path(__file__).parents[1] / "start.py")
start = importlib.util.module_from_spec(spec)
spec.loader.exec_module(start)


@pytest.fixture
def ran(monkeypatch):
    said = []
    monkeypatch.setattr(start.os, "chdir", lambda _: None)
    monkeypatch.setattr(start.os, "execv", lambda _, words: said.extend(words))
    monkeypatch.setattr(start.shutil, "which", lambda _: "/usr/bin/nvidia-smi")
    for name in ("MODEL", "REVISION", "DEVICE"):
        monkeypatch.delenv(name, raising=False)
    return said


@pytest.fixture
def model(tmp_path, monkeypatch, ran):
    for name in ("encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt"):
        (tmp_path / name).touch()
    monkeypatch.setenv("MODEL", str(tmp_path))
    return tmp_path


def test_the_server_starts_with_the_files_of_the_model_and_the_options_given(model, ran):
    start.main(["--max-batch-size", "64"])
    said = dict(zip(ran[2::2], ran[3::2]))
    assert ran[:2] == [sys.executable, "/app/sherpa/streaming_server.py"]
    assert said["--encoder"] == str(model / "encoder.int8.onnx") and said["--tokens"] == str(model / "tokens.txt")
    assert (said["--provider"], said["--port"], said["--max-batch-size"]) == ("cuda", "8000", "64")


def test_a_model_of_another_kind_is_said(model, ran):
    (model / "joiner.int8.onnx").unlink()
    with pytest.raises(SystemExit, match="no joiner"):
        start.main([])
    assert not ran


def test_without_a_gpu_it_does_not_go_on_in_the_processor_in_silence(model, ran, monkeypatch):
    monkeypatch.setattr(start.shutil, "which", lambda _: None)
    with pytest.raises(SystemExit, match="no GPU"):
        start.main([])
    monkeypatch.setenv("DEVICE", "cpu")
    start.main([])
    assert ran[ran.index("--provider") + 1] == "cpu"


def test_the_model_has_to_be_said(ran):
    with pytest.raises(SystemExit, match="MODEL"):
        start.main([])
