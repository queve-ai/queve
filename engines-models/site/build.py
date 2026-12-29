#!/usr/bin/env python3
"""The report of models, engines and GPUs, made from the data of engines-models/: a page without a server, that opens as a file.

    python3 engines-models/site/build.py [<folder>]   writes it there; by default, ~/.cache/queve/engines-site
    python3 engines-models/site/build.py --digest     the digest of the data, that the page says
    python3 engines-models/site/build.py --edition <version> "<what changes>"     a new edition, of today, in editions.yaml

The folder is all that it needs: it can be copied to any place, alone. index.html is the page as it is here; data.js has the catalog
as it is written, its derived tables (below) and the texts of the interface (texts.en.yaml). recipes/<gpu>/<model>/<recipe>.json is each
whole recipe, for a program to read it, and recipes.json, the list of them.

It needs Python 3 with PyYAML."""

from __future__ import annotations

import datetime
import hashlib
import itertools
import json
import re
import runpy
import shlex
import sys
from collections.abc import Iterator
from pathlib import Path

import yaml

SITE = Path(__file__).resolve().parent
ENGINES = SITE.parent
EDITIONS = ENGINES / "editions.yaml"
CATALOG = runpy.run_path(str(ENGINES / "catalog.py"))
# The order of the GPUs in every view, with their short names; the color of each one is that of its place. Another one goes after them.
SHORT = {"rtx-pro-4000-blackwell": "RTX PRO 4000", "gb10": "GB10", "tesla-v100s": "V100S", "h100-nvl": "H100"}
ARM = {"gb10"}
# Who makes this report: a program that reads several lists says of whom each recipe is.
PUBLISHER = {"name": "queve-ai", "url": "https://github.com/queve-ai/queve"}
# Where each published edition is, in a folder of its own that never changes: a recipe has an address for ever.
ADDRESS = "https://queve-ai.github.io/engines-models/"
DATA = ("gpus/*.yaml", "models/*.yaml", "recipes/*/*.yaml", "measures/*.jsonl", "states/*.jsonl", "rules.yaml", "conclusions.yaml",
        "vocabulary.yaml")
FAULT = re.compile(r"\bfaults? (\d+)(?: and (\d+))?", re.IGNORECASE)


# -- The command of a recipe ----------------------------------------------------------------------------------------------------

# How each image is started, up to the options of the recipe: what goes before the image, and what goes after it.
VLLM = (["--shm-size 8g", "-p 127.0.0.1:8000:8000", "-v models:/root/.cache/huggingface", "--entrypoint vllm"],
        ["serve", "--model {model}", "--revision {revision}"])
LAUNCH = {
    # Without memlock, 1Cat reads some tables of the weights from the disk, and it is several times slower.
    "vllm": VLLM, "1cat-vllm": (["--ulimit memlock=-1", *VLLM[0]], VLLM[1]), "vllm-omni": VLLM,
    "sglang": ([*VLLM[0][:-1], "--entrypoint python3"],
               ["-m sglang.launch_server", "--model-path {model}", "--revision {revision}", "--host 0.0.0.0", "--port 8000"]),
    "llama.cpp": (["-p 127.0.0.1:8000:8080", "-v models:/root/.cache"],
                  ["--hf-repo {model}:{quantization}", "--host 0.0.0.0", "--port 8080"]),
    "infinity": (["-p 127.0.0.1:8000:7997", "-v models:/app/.cache"], ["v2", "--model-id {model}", "--revision {revision}"]),
    "pyannote": (["-p 127.0.0.1:8000:8000", "-v models:/models", "-e HF_TOKEN", "-e MODEL={model}", "-e REVISION={revision}"], []),
    "sherpa-onnx": (["-p 127.0.0.1:8000:8000", "-v models:/models", "-e MODEL={model}", "-e REVISION={revision}"], []),
}


def lacks(recipe: dict) -> list[str]:
    """What a recipe does not say, and nobody can start it the same without it: nothing if it is whole."""
    gguf = recipe.get("format") == "gguf"
    missing = {
        "image_published": recipe.get("image_published") is False,
        "image": "image" not in recipe and recipe.get("image_published") is not False,
        "digest": "image" in recipe and len(recipe.get("digest", "")) != 71,
        "weights_published": recipe.get("published") is False,
        "model": "model" not in recipe,
        "revision": "model" in recipe and len(recipe.get("revision", "")) != 40,
        "file": gguf and not {"file", "quantization"} <= set(recipe),
        "options": "options" not in recipe,
        "more_options": recipe.get("partial") is True,
        "launch": recipe["engine"] not in LAUNCH,
    }
    return [name for name, yes in missing.items() if yes]


def _options(text: str) -> list[str]:
    """The options, each one with its values."""
    lines: list[str] = []
    for word in shlex.split(text):
        if re.match(r"--?[A-Za-z]", word) or not lines:
            lines.append(shlex.quote(word))
        else:
            lines[-1] += f" {shlex.quote(word)}"
    return lines


def command(recipe: dict) -> str:
    """The `docker run` of a whole recipe. What is not of the recipe is only how its image is started: the port, open only to the same
    machine, and the volume of the weights."""
    before, after = LAUNCH[recipe["engine"]]
    image = f"{recipe['image']}@{recipe['digest']}"
    lines = [f"docker run --gpus {recipe['gpus']}", *(line.format(**recipe) for line in before),
             *(f"-e {name}={shlex.quote(str(value))}" for name, value in recipe.get("environment", {}).items()),
             image, *(line.format(**{"quantization": "", **recipe}) for line in after), *_options(recipe["options"])]
    return " \\\n  ".join(lines)


# The short options that the recipes use, with their long names: whoever reads the file knows each option by one name.
LONG = {
    "llama.cpp": {"-c": "--ctx-size", "-np": "--parallel", "-no-kvu": "--no-kv-unified", "-fa": "--flash-attn", "-ngl": "--gpu-layers",
                  "-ctk": "--cache-type-k", "-ctv": "--cache-type-v", "-ub": "--ubatch-size", "-b": "--batch-size"},
    "1cat-vllm": {"-tp": "--tensor-parallel-size"}, "vllm": {"-tp": "--tensor-parallel-size"},
}


def _value(options: list[str], *names: str) -> str | None:
    """The value of the first of those options that is given, as `--name value` or `--name=value`."""
    for word, following in itertools.zip_longest(options, options[1:], fillvalue=""):
        name, equals, value = word.partition("=")
        if name in names:
            return value if equals else following
    return None


def _limits(engine: str, options: list[str]) -> dict:
    """What the options say of it: the tokens of each request, and the requests at once."""
    context, requests = (_value(options, *names) for names in (("--max-model-len", "--context-length", "--ctx-size"),
                                                               ("--max-num-seqs", "--max-running-requests", "--parallel")))
    found = {name: int(value) for name, value in (("context", context), ("requests", requests)) if value and value.isdigit()}
    # llama.cpp shares its context out among its requests, unless its cache is one for all of them.
    if engine == "llama.cpp" and len(found) == 2 and "--no-kv-unified" in options:
        found["context"] //= found["requests"]
    return found


def _weights(recipe: dict, model: dict, options: list[str]) -> list[dict]:
    """Each repository that the engine loads, with its role. The first one is the model."""
    main = {"role": "model", "repository": recipe["model"], **{key: recipe[key] for key in ("revision", "file", "sha256", "format", "quantization") if key in recipe}}
    size = next((its["size_gb"] for its in model.get("weights", []) if its["repository"] == recipe["model"] and "size_gb" in its), None)
    found = [main if size is None or "file" in recipe else {**main, "size_gb": size}, *recipe.get("parts", [])]
    speculative = _value(options, "--speculative-config")
    draft = json.loads(speculative).get("model") if speculative else _value(options, "--spec-draft-model", "--speculative-draft-model-path")
    if not draft or draft == recipe["model"] or any(part["role"] == "draft" for part in found):
        return found
    return [*found, {"role": "draft", "repository": draft}]


def capability(card: dict) -> str:
    """The generation of a GPU as nvidia-smi says it (compute_cap): sm_121 is 12.1."""
    digits = card["sm"].removeprefix("sm_")
    return f"{digits[:-1]}.{digits[-1]}"


def _container(engine: str) -> dict:
    """The limits that the container of an engine needs, those of its command: without them it is slower, or it stops."""
    before = " ".join(LAUNCH.get(engine, ([],))[0])
    memlock, shared = re.search(r"--ulimit memlock=(-?\d+)", before), re.search(r"--shm-size (\d+)g", before)
    return {**({"memlock": int(memlock[1])} if memlock else {}), **({"shared_memory_gb": int(shared[1])} if shared else {})}


def recipe_file(gpu: str, name: str, catalog: dict) -> dict:
    """A whole recipe with what a program needs to offer it and to start it, without reading anything else. What is not known is not in it."""
    recipe, model, card = catalog["recipes"][gpu][name], catalog["models"][name.split("/")[0]], catalog["gpus"][gpu]
    said, engine = version(catalog), recipe["engine"]
    options = [LONG.get(engine, {}).get(word, word) for word in shlex.split(recipe["options"])]
    rows = [row for row in catalog["measures"].get(gpu, []) if row["recipe"] == name]
    memory = [row["value"] for row in rows if row["metric"] == "memory_gb"]
    can = [what for what, option in (("reasoning", "--reasoning-parser"), ("tools", "--tool-call-parser")) if _value(options, option)]
    if engine == "llama.cpp" and "--jinja" in options:
        can.append("tools")
    return {
        "format": "queve-recipe/1",
        "id": f"{gpu}/{name}",
        "report": {"publisher": PUBLISHER, "edition": None if said["draft"] else said["editions"][0]["version"], "digest": said["digest"]},
        "model": {**{key: model[key] for key in ("name", "kind", "license", "parameters_b", "active_b") if key in model}, **({"can": can} if can else {})},
        "gpu": {"id": gpu, "name": card["name"], "memory_gb": card["memory_gb"], "compute_capability": capability(card), "count": recipe["gpus"]},
        "engine": {"name": engine, **{key: recipe[key] for key in ("version", "image", "digest") if key in recipe},
                   "platform": "linux/arm64" if gpu in ARM else "linux/amd64"},
        "weights": _weights(recipe, model, options),
        "options": options,
        "environment": {key: str(value) for key, value in recipe.get("environment", {}).items()},
        **({"container": container} if (container := _container(engine)) else {}),
        **({"request": recipe["request"]} if "request" in recipe else {}),
        "runs_code_of_the_model": "--trust-remote-code" in options,
        **({"limits": limits} if (limits := _limits(engine, options)) else {}),
        "measured": {"figures": len(rows), **({"date": max(row["date"] for row in rows)} if rows else {}),
                     **({"memory_gb": max(memory)} if memory else {})},
        **({"note": recipe["note"]} if "note" in recipe else {}),
    }


def index(whole: dict) -> dict:
    """What a program reads first: which whole recipes there are, for which GPU, and in which services each one is chosen. The rest is in the
    file of each recipe."""
    chosen: dict[tuple, dict] = {}
    for service, gpus in whole["catalog"]["conclusions"]["services"].items():
        for gpu, its in gpus.items():
            chosen.setdefault((gpu, its.get("first")), {}).setdefault("first", []).append(service)
            for other in its.get("others", []):
                chosen.setdefault((gpu, other["recipe"]), {}).setdefault("others", []).append({"service": service, "when": other["when"]})
    said = whole["version"]
    return {
        "format": "queve-recipes/1",
        "report": {"publisher": PUBLISHER, "edition": None if said["draft"] else said["editions"][0]["version"],
                   "date": None if said["draft"] else said["editions"][0]["date"], "digest": said["digest"]},
        "gpus": {gpu: {"name": card["name"], "memory_gb": card["memory_gb"], "compute_capability": capability(card)}
                 for gpu, card in whole["catalog"]["gpus"].items()},
        "recipes": [{"id": one["id"], "file": f"recipes/{gpu}/{name}.json", "gpu": gpu, "gpus": one["gpu"]["count"], "model": one["model"]["name"],
                     "kind": one["model"]["kind"], "engine": one["engine"]["name"], "weights": one["weights"][0]["repository"],
                     **({"chosen": chosen[gpu, name]} if (gpu, name) in chosen else {})}
                    for gpu, its in whole["recipe_files"].items() for name, one in its.items()],
    }


# -- The data -------------------------------------------------------------------------------------------------------------------

def digest(root: Path = ENGINES) -> str:
    """Of the files of data: the same one, the same data."""
    total = hashlib.sha256()
    for path in sorted(path for pattern in DATA for path in root.glob(pattern)):
        total.update(f"{path.relative_to(root).as_posix()}\0".encode() + path.read_bytes() + b"\0")
    return total.hexdigest()


def editions() -> list[dict]:
    """The published editions of the report, the last one first (editions.yaml)."""
    return yaml.safe_load(EDITIONS.read_text(encoding="utf-8")) or []


def version(catalog: dict) -> dict:
    """What the page says of itself: its edition, whether the data are still those of that edition, and its digest."""
    published, now = editions(), digest()
    return {"digest": now, "measured": max(row["date"] for rows in catalog["measures"].values() for row in rows),
            "editions": published, "draft": not published or published[0]["digest"] != now, "site": ADDRESS}


def new_edition(number: str, changes: str, today: str) -> None:
    published = editions()
    if not re.fullmatch(r"\d+\.\d+", number) or not changes.strip():
        raise SystemExit('Say its version, like 1.2, and what changes: --edition 1.2 "The models of January"')
    if published and tuple(map(int, number.split("."))) <= tuple(map(int, published[0]["version"].split("."))):
        raise SystemExit(f"The last edition is {published[0]['version']}: the new one needs a higher number")
    if published and published[0]["digest"] == digest():
        raise SystemExit(f"The data are the same as those of the edition {published[0]['version']}")
    head = "".join(line for line in EDITIONS.read_text(encoding="utf-8").splitlines(keepends=True) if line.startswith("#"))
    entry = {"version": number, "date": today, "digest": digest(), "changes": changes.strip()}
    EDITIONS.write_text(head + yaml.safe_dump([entry, *published], sort_keys=False, allow_unicode=True, width=130), encoding="utf-8")


def _metrics(catalog: dict, texts: dict) -> dict:
    """The name of each metric, what it is, whether less is better, and what changes in its conditions. One without a name of its own takes what it is."""
    words, less, vary = (catalog["vocabulary"][name] for name in ("metrics", "less_is_better", "conditions_vary"))
    found = {}
    for metric in sorted({row["metric"] for rows in catalog["measures"].values() for row in rows}):
        key = metric if metric in words else CATALOG["generic"](metric)
        number = next((n for n in re.findall(r"\d+", metric) if key != metric), "")
        what = re.sub(r"\bN\b", number, words[key])
        found[metric] = {"name": texts["metrics"].get(key, what).replace("{n}", number), "what": what, "less": key in less,
                         "varies": vary.get(key, "")}
    return found


def _said(catalog: dict) -> Iterator[tuple[str, str, str]]:
    """Each GPU, model and text that the data say of it: the notes, and the conditions of the measures. A GPU or a model alone, the other empty."""
    for gpu, card in catalog["gpus"].items():
        yield from ((gpu, "", text) for text in card.get("to_know", []))
    for name, model in catalog["models"].items():
        yield "", name, model.get("note", "")
    for gpu in catalog["gpus"]:
        for name, recipe in catalog["recipes"].get(gpu, {}).items():
            yield gpu, name.split("/")[0], recipe.get("note", "")
        for row in catalog["measures"].get(gpu, []):
            yield gpu, row["recipe"].split("/")[0], row["condition"]
            yield gpu, row["recipe"].split("/")[0], row.get("note", "")
        for row in catalog["states"].get(gpu, []):
            yield gpu, row["model"], row.get("note", "")


def _faults(catalog: dict) -> dict:
    """{number: what is said of it here}. The numbers are of a register that is not published, so each one leads to this."""
    found: dict[int, dict] = {}
    for name, rule in catalog["rules"].items():
        if "fault" in rule:
            found.setdefault(rule["fault"], {"rules": [], "said": []})["rules"].append(name)
    for gpu, model, text in _said(catalog):
        one = {"gpu": gpu, "model": model, "text": text}
        for number in (int(number) for match in FAULT.finditer(text) for number in match.groups() if number):
            said = found.setdefault(number, {"rules": [], "said": []})["said"]
            if one not in said:
                said.append(one)
    return dict(sorted(found.items()))


def _applies(rule: dict, gpu: str, catalog: dict) -> bool:
    """Whether a rule says something of a GPU: it meets its conditions, and its model was tried there with its engine."""
    card, when = catalog["gpus"][gpu], rule.get("when", {})
    if rule["type"] == "format":
        return int(card["sm"][3:]) < rule["min_sm"]
    if when.get("sm", card["sm"]) != card["sm"] or card["memory_gb"] > when.get("memory_max_gb", card["memory_gb"]):
        return False
    if when == {"engine": when.get("engine"), "sm": card["sm"]}:
        return True             # an engine that does not run there has no recipes
    tried = [(name.split("/")[0], recipe["engine"]) for name, recipe in catalog["recipes"].get(gpu, {}).items()]
    tried += [(state["model"], state.get("engine")) for state in catalog["states"].get(gpu, [])]
    return any(when.get("model", model) == model and when.get("engine", engine) == engine for model, engine in tried)


def _evidence(catalog: dict) -> dict:
    """{service/gpu, or lesson: [[gpu, the place of its measure in measures/<gpu>.jsonl]]}."""
    def places(pieces: list, gpu: str | None = None) -> list:
        found = []
        for piece in pieces:
            its = gpu or piece["gpu"]
            row = CATALOG["cited"](piece, its, catalog)[0]
            found.append([its, next(i for i, one in enumerate(catalog["measures"][its]) if one is row)])
        return found

    conclusions = catalog["conclusions"]
    return {**{f"{service}/{gpu}": places(its["evidence"], gpu) for service, gpus in conclusions["services"].items() for gpu, its in gpus.items()},
            **{name: places(lesson["evidence"]) for name, lesson in conclusions["lessons"].items()}}


def read_texts() -> dict:
    return yaml.safe_load((SITE / "texts.en.yaml").read_text(encoding="utf-8"))


def report(catalog: dict, texts: dict) -> dict:
    """All that the page loads: the catalog as it is written, and what is made of it."""
    recipes = {gpu: {name: lacks(recipe) for name, recipe in its.items()} for gpu, its in catalog["recipes"].items()}
    return {
        "catalog": catalog,
        "order": [*(gpu for gpu in SHORT if gpu in catalog["gpus"]), *(gpu for gpu in catalog["gpus"] if gpu not in SHORT)],
        "short": {gpu: SHORT.get(gpu, card["name"]) for gpu, card in catalog["gpus"].items()},
        "lacks": {gpu: {name: missing for name, missing in its.items() if missing} for gpu, its in recipes.items()},
        "commands": {gpu: {name: command(catalog["recipes"][gpu][name]) for name, missing in its.items() if not missing} for gpu, its in recipes.items()},
        "recipe_files": {gpu: {name: recipe_file(gpu, name, catalog) for name, missing in its.items() if set(missing) <= {"launch"}}
                         for gpu, its in recipes.items()},
        "evidence": _evidence(catalog),
        "metrics": _metrics(catalog, texts),
        "faults": _faults(catalog),
        "rules": {gpu: [name for name, rule in catalog["rules"].items() if _applies(rule, gpu, catalog)] for gpu in catalog["gpus"]},
        "version": version(catalog),
        "texts": texts,
    }


def files() -> dict[str, bytes]:
    """The files of the site, by their names. The same data, the same bytes."""
    catalog = CATALOG["load"](ENGINES)
    if wrong := CATALOG["problems"](catalog):
        raise SystemExit("\n".join([*wrong, "The data are wrong (engines-models/catalog.py): the report is not made"]))
    whole = report(catalog, read_texts())
    data = json.dumps(whole, ensure_ascii=False, separators=(",", ":"))
    made = {"index.html": (SITE / "index.html").read_bytes(), "data.js": f"window.DATA = {data};\n".encode()}
    made["recipes.json"] = (json.dumps(index(whole), ensure_ascii=False, indent=2) + "\n").encode()
    made |= {f"recipes/{gpu}/{name}.json": (json.dumps(one, ensure_ascii=False, indent=2) + "\n").encode()
             for gpu, its in whole["recipe_files"].items() for name, one in its.items()}
    its_license = ENGINES.parent / "LICENSE"
    return {**made, "LICENSE": its_license.read_bytes()} if its_license.is_file() else made


def main(arguments: list[str]) -> None:
    if arguments == ["--digest"]:
        print(digest())
        return
    if arguments[:1] == ["--edition"]:
        if len(arguments) != 3:
            raise SystemExit('--edition <version> "<what changes>"')
        new_edition(arguments[1], arguments[2], datetime.datetime.now(datetime.UTC).date().isoformat())
        return
    folder = Path(arguments[0]) if arguments else Path.home() / ".cache" / "queve" / "engines-site"
    if folder.resolve().is_relative_to(ENGINES):
        raise SystemExit(f"{folder}: the report is not kept beside its sources, choose a folder out of {ENGINES.name}/")
    folder.mkdir(parents=True, exist_ok=True)
    for name, content in files().items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(content)
    print(folder / "index.html")


if __name__ == "__main__":
    main(sys.argv[1:])
