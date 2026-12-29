"""Downloads the model if it is not there, finds its files and starts the streaming server of sherpa-onnx with them. README.md has the variables."""

import os
import shutil
import sys
from pathlib import Path

MODELS = Path("/models")
SERVER = Path("/app/sherpa")


def fetch(model: str, revision: str | None) -> Path:
    """A folder of its own, and not the cache of Hugging Face: its links would leave the big files outside the folder of the model."""
    if Path(model).is_dir():
        return Path(model)
    from huggingface_hub import snapshot_download

    folder = MODELS / model.replace("/", "--") / (revision or "main")
    return Path(snapshot_download(model, revision=revision, local_dir=folder, ignore_patterns=["test_wavs/*"]))


def options(folder: Path) -> list[str]:
    found = {name: next(iter(sorted(folder.rglob(pattern))), None)
             for name, pattern in (("encoder", "encoder*.onnx"), ("decoder", "decoder*.onnx"), ("joiner", "joiner*.onnx"), ("tokens", "tokens.txt"))}
    missing = [name for name, path in found.items() if path is None]
    if missing:
        sys.exit(f"The model has no {', '.join(missing)}: it has to be a streaming transducer exported for sherpa-onnx")
    return [word for name, path in found.items() for word in (f"--{name}", str(path))]


def main(given: list[str]) -> None:
    model = os.environ.get("MODEL", "")
    if not model:
        sys.exit("Say the model in MODEL: a repository of Hugging Face, or a folder")
    device = os.environ.get("DEVICE", "cuda")
    # Without a GPU, sherpa-onnx would go on in the processor, and only its log would say it.
    if device == "cuda" and not shutil.which("nvidia-smi"):
        sys.exit("The container has no GPU. Start it with --gpus, or with DEVICE=cpu")
    words = [sys.executable, str(SERVER / "streaming_server.py"), *options(fetch(model, os.environ.get("REVISION") or None)),
             "--port", "8000", "--provider", device, "--doc-root", str(SERVER / "web"), *given]
    os.chdir("/tmp")                # it writes its log in a folder too, wherever it is
    os.execv(words[0], words)


if __name__ == "__main__":
    main(sys.argv[1:])
