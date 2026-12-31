"""engines-models/ (engines-models/README.md): what is known of the models on each GPU is well written, and names nobody."""

from __future__ import annotations

import copy
import re
import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
ENGINES = ROOT / "engines-models"
TESTS = Path(__file__).resolve().parent

module = runpy.run_path(str(ENGINES / "catalog.py"))
CATALOG = module["load"](ENGINES)
AUDIO = "voxcpm2/audio.cpp-0.9.9-gguf-q8_0"
GPU, MODEL = "gb10", "qwen4-35b-a3b"

# No person, address nor path of a server; and nothing in Spanish. /root/.cache is that of a container, and 127.0.0.1 and 0.0.0.0 are of
# any machine.
PRIVATE = re.compile(r"(?<![\w.])/(home|srv|mnt|root(?!/\.cache\b))/|\b(?!127\.0\.0\.1\b|0\.0\.0\.0\b)\d{1,3}(\.\d{1,3}){3}\b"
                     r"|@[a-z]+\.[a-z]|ssh |[áéíóúñ¿¡]", re.IGNORECASE)


def test_engines_is_well_written():
    assert module["problems"](CATALOG) == []


def test_the_gpus_are_named_in_the_same_way():
    """All with their maker, and none came out before its architecture."""
    assert [gpu["name"] for gpu in CATALOG["gpus"].values() if not gpu["name"].startswith("NVIDIA ")] == []
    assert [gpu["name"] for gpu in CATALOG["gpus"].values() if gpu["released"] < gpu["architecture_year"]] == []


def test_engines_names_no_machine_nor_person():
    found = [f"{path.relative_to(ROOT)}:{i}: {match[0]}" for path in sorted(ENGINES.rglob("*"))
             if TESTS not in path.parents and path.suffix in (".yaml", ".jsonl", ".md", ".py", ".html")
             for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1) for match in PRIVATE.finditer(line)]
    assert found == []


def recipe(catalog: dict) -> dict:
    return next(iter(catalog["recipes"][GPU].values()))


def conclusion(catalog: dict, service: str = "chat", gpu: str = GPU) -> dict:
    return catalog["conclusions"]["services"][service][gpu]


def drafted(catalog):
    """A recipe whose draft is a whole repository."""
    return catalog["recipes"]["gb10"]["gemma-4-26b-a4b-it/vllm-0.34.0-mtp4-nano"]


@pytest.mark.parametrize("change, why", [
    (lambda c: c["measures"][GPU][0].update(recipe=f"{MODEL}/other"), "there is no recipe"),
    (lambda c: c["measures"][GPU][0].pop("method"), "lacks method"),
    (lambda c: c["measures"][GPU][0].update(metric="fast"), "is not in vocabulary.yaml"),
    (lambda c: c["measures"][GPU][0].update(value="44"), "is not of its type"),
    (lambda c: c["measures"][GPU][0].update(date="28/12/2026"), "date"),
    (lambda c: c["measures"][GPU].append(dict(c["measures"][GPU][0])), "twice"),
    (lambda c: c["states"][GPU].append({**c["states"][GPU][0], "state": "slow"}), "twice"),
    (lambda c: c["states"][GPU][0].update(state="does_not_fit", note=""), "why is expected"),
    (lambda c: c["states"].update({GPU: [one for one in c["states"][GPU] if one["model"] != MODEL]}), "was measured, and its state is not said"),
    (lambda c: recipe(c).update(port=8000), "port is not one of its fields"),
    (lambda c: recipe(c).update(digest="latest"), "digest"),
    (lambda c: c["models"][MODEL].update(kind="robot"), "is not in vocabulary.yaml"),
    (lambda c: c["rules"]["format-fp8"].update(type="sometimes"), "type: one of"),
    (lambda c: c["vocabulary"]["less_is_better"].append("slowness"), "is not one of the metrics"),
    (lambda c: c["models"]["mistral-5-nano"].pop("short"), "short is expected"),
    (lambda c: c["models"]["qwen3-tts-12hz-0.6b"].update(short="Qwen3 TTS-1.7B"), "its short name is that of"),
    (lambda c: recipe(c).update(image_published="no"), "is not of its type"),
    (lambda c: c["gpus"].pop(GPU), "there is no such GPU"),
    (lambda c: conclusion(c).update(first=f"{MODEL}/other"), "there is no recipe"),
    (lambda c: conclusion(c).update(evidence=[]), "evidence is expected"),
    (lambda c: conclusion(c)["evidence"][0].update(measure="chat/users_slow"), "0 measures, and one is expected"),
    (lambda c: conclusion(c, "agents", "tesla-v100s")["evidence"][0].pop("condition"), "measures, and one is expected"),
    (lambda c: c["recipes"]["rtx-pro-4000-blackwell"][conclusion(c, "agents", "rtx-pro-4000-blackwell")["first"]].update(published=False),
     "public is expected"),
    (lambda c: conclusion(c, "voice_translation").pop("others"), "without a first"),
    (lambda c: c["recipes"][GPU][conclusion(c, "ocr")["first"]].pop("parts"), "is expected in its parts"),
    (lambda c: c["recipes"]["tesla-v100s"][AUDIO]["files"]["server.json"]["models"][0].update(path="/models/other.gguf"), "is not a file of the recipe"),
    (lambda c: c["recipes"]["tesla-v100s"][AUDIO].update(options="server"), "an option that takes it"),
    (lambda c: drafted(c).pop("parts"), "is expected in its parts, with its revision"),
    (lambda c: drafted(c)["parts"][0].pop("revision"), "revision"),
    (lambda c: drafted(c)["parts"][0].update(revision="6e5aaaf"), "its whole revision is expected"),
    (lambda c: drafted(c)["parts"][0].update(role="vae"), "its file is expected"),
    (lambda c: c["recipes"][GPU][conclusion(c)["first"]].pop("digest"), "an image with its digest is expected"),
    (lambda c: c["recipes"][GPU][conclusion(c)["others"][0]["recipe"]].pop("image"), "an image with its digest is expected"),
    (lambda c: c["recipes"][GPU][conclusion(c)["first"]].update(image_published=False), "an image with its digest is expected"),
    (lambda c: conclusion(c, "video", "gb10").pop("none"), "without a first"),
    (lambda c: conclusion(c).update(none=True), "none, and it names a recipe"),
    (lambda c: c["conclusions"]["lessons"]["pairs"]["evidence"][0].pop("gpu"), "lacks gpu"),
])
def test_what_the_check_refuses(change, why):
    catalog = copy.deepcopy(CATALOG)
    change(catalog)
    found = module["problems"](catalog)
    assert found and any(why in problem for problem in found), found


def test_the_memory_of_a_service_is_not_that_of_its_weights():
    """memory_gb is what another model cannot use: with only the weights, one would be put beside one that leaves no room."""
    found = [(gpu, row["recipe"]) for gpu, rows in CATALOG["measures"].items() for row in rows
             if row["metric"] == "memory_gb" and row["condition"].startswith("weights")]
    assert found == []
