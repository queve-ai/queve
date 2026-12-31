#!/usr/bin/env python3
"""What is in this folder, read and checked: the GPUs, the models, the recipes, the measures, the states, the rules and the
conclusions. README.md says what each one is.

    python3 engines-models/catalog.py     what is wrong, one line each; nothing if all is well

    load(root) -> dict             gpus, models, recipes {gpu: {"model/name": recipe}}, measures and states {gpu: [row]},
                                   rules, conclusions and vocabulary, as they are written
    problems(catalog) -> [str]     what is wrong

It needs Python 3 with PyYAML."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
NUMBER, WHOLE, TEXT, YES = (int, float), int, str, bool

# The fields of each thing: the ones it must have, and the ones it may have. One that is not there is not known.
GPU = ({"name": TEXT, "architecture": TEXT, "architecture_year": WHOLE, "released": WHOLE, "sm": TEXT, "memory_gb": NUMBER, "bandwidth_gb_s": NUMBER, "unified": YES},
       {"support": TEXT, "note": TEXT, "to_know": list})
MODEL = ({"name": TEXT, "kind": TEXT},
         {"short": TEXT, "parameters_b": NUMBER, "active_b": NUMBER, "license": TEXT, "note": TEXT, "weights": list})
SHORT = 20      # The letters of a name that fits beside a bar of a chart
WEIGHTS = ({}, {"repository": TEXT, "revision": TEXT, "format": TEXT, "variant": TEXT, "official": YES, "size_gb": NUMBER})
RECIPE = ({"engine": TEXT, "gpus": WHOLE},
          {"version": TEXT, "image": TEXT, "digest": TEXT, "model": TEXT, "revision": TEXT, "file": TEXT, "sha256": TEXT, "parts": list, "published": YES,
           "image_published": YES, "format": TEXT, "quantization": TEXT, "options": TEXT, "partial": YES, "environment": dict,
           "files": dict, "request": dict, "note": TEXT})
PART = ({"role": TEXT, "repository": TEXT, "revision": TEXT}, {"file": TEXT, "sha256": TEXT, "format": TEXT})
MEASURE = ({"recipe": TEXT, "service": TEXT, "metric": TEXT, "value": NUMBER, "unit": TEXT, "condition": TEXT,
            "method": TEXT, "date": TEXT, "source": TEXT}, {"bound": TEXT, "best": YES, "note": TEXT})
STATE = ({"model": TEXT, "state": TEXT, "gpus": WHOLE, "method": TEXT, "source": TEXT},
         {"choice": TEXT, "engine": TEXT, "version": TEXT, "format": TEXT, "note": TEXT})
CONCLUSION = ({"why": TEXT, "evidence": list, "date": TEXT},
              {"first": TEXT, "public": TEXT, "none": YES, "others": list, "not_measured": TEXT})
OTHER = ({"recipe": TEXT, "when": TEXT}, {})
LESSON = ({"lesson": TEXT, "evidence": list, "date": TEXT}, {})
EVIDENCE = ({"recipe": TEXT, "measure": TEXT}, {"condition": TEXT})
RULES = {"format": ({"format": TEXT, "min_sm": WHOLE}, {"except_engines": list}), "never": ({"when": dict}, {}),
         "discouraged": ({"when": dict}, {}),
         "limit": ({"when": dict, "option": TEXT, "max": NUMBER}, {}), "coexistence": ({"when": dict, "with": list}, {})}
WHEN = {"model": TEXT, "engine": TEXT, "format": TEXT, "sm": TEXT, "memory_max_gb": NUMBER, "options": dict, "option_value": TEXT}

NAME = re.compile(r"[a-z0-9][a-z0-9._-]*")
# The model that an option takes as its draft, when it is a repository.
DRAFT = re.compile(r'(?:"model": ?"|--spec-draft-model[ =]|--speculative-draft-model-path[ =])([\w.-]+/[\w.-]+)')
PATTERNS = {"sm": r"sm_\d{2,3}", "digest": r"sha256:[0-9a-f]{8,64}", "revision": r"[0-9a-f]{7,40}", "engine": NAME.pattern,
            "date": r"\d{4}-(0[1-9]|1[0-2])(-(0[1-9]|[12]\d|3[01]))?", "bound": r"[<>]",
            "sha256": r"[0-9a-f]{64}", "role": r"text_encoder|vae|projector|draft"}
WORDS = {"kind": "kinds", "format": "formats", "service": "services", "unit": "units", "metric": "metrics",
         "method": "methods", "state": "states", "choice": "choices"}


def _yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _lines(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load(root: Path = ROOT) -> dict:
    recipes: dict[str, dict] = {}
    for path in sorted((root / "recipes").glob("*/*.yaml")):
        its = recipes.setdefault(path.parent.name, {})
        its.update({f"{path.stem}/{name}": recipe for name, recipe in _yaml(path).items()})
    return {"gpus": {p.stem: _yaml(p) for p in sorted((root / "gpus").glob("*.yaml"))},
            "models": {p.stem: _yaml(p) for p in sorted((root / "models").glob("*.yaml"))},
            "recipes": recipes,
            "measures": {p.stem: _lines(p) for p in sorted((root / "measures").glob("*.jsonl"))},
            "states": {p.stem: _lines(p) for p in sorted((root / "states").glob("*.jsonl"))},
            "rules": _yaml(root / "rules.yaml"), "conclusions": _yaml(root / "conclusions.yaml"),
            "vocabulary": _yaml(root / "vocabulary.yaml")}


def generic(word: str) -> str:
    """A metric or a unit as the vocabulary writes it: with N instead of its number."""
    return re.sub(r"\d+(?=k(_|$)|_sessions)|(?<=^solved/)\d+", "N", word)


def _fields(row, schema: tuple[dict, dict], where: str, words: dict) -> list[str]:
    must, may = schema
    if not isinstance(row, dict):
        return [f"{where}: its fields are expected"]
    wrong = [f"{where}: lacks {name}" for name in must if name not in row]
    for name, value in row.items():
        kind = must.get(name) or may.get(name)
        if kind is None:
            wrong.append(f"{where}: {name} is not one of its fields")
        elif not isinstance(value, kind) or (isinstance(value, bool) and kind is not YES):
            wrong.append(f"{where}: {name}: {value!r} is not of its type")
        elif name in PATTERNS and not re.fullmatch(PATTERNS[name], value):
            wrong.append(f"{where}: {name}: {value!r}")
        elif name in WORDS and not {value, generic(value)} & set(words[WORDS[name]]):
            wrong.append(f"{where}: {name}: {value!r} is not in vocabulary.yaml")
    return wrong


def _things(catalog: dict, words: dict) -> list[str]:
    """The GPUs, the models and the rules."""
    wrong = []
    for name, gpu in catalog["gpus"].items():
        wrong += _fields(gpu, GPU, f"gpus/{name}", words)
    for name, model in catalog["models"].items():
        wrong += _fields(model, MODEL, f"models/{name}", words)
        for i, weights in enumerate(model.get("weights") or []):
            wrong += _fields(weights, WEIGHTS, f"models/{name}: weights {i + 1}", words)
    wrong += _names(catalog["models"])
    for name, rule in catalog["rules"].items():
        where = f"rules: {name}"
        if rule.get("type") not in RULES:
            wrong.append(f"{where}: type: one of {', '.join(RULES)}")
            continue
        must, may = RULES[rule["type"]]
        wrong += _fields(rule, ({"type": TEXT, "reason": TEXT, **must}, {"fault": WHOLE, **may}), where, words)
        wrong += _fields(rule.get("when", {}), ({}, WHEN), f"{where}: when", words)
        if rule.get("when", {}).get("model", "") not in {"", *catalog["models"]}:
            wrong.append(f"{where}: there is no such model")
    return wrong


def _names(models: dict) -> list[str]:
    """Each model has a name that fits in a chart, `short` or its own if it is one, and no other model has it."""
    wrong, seen = [], {}
    for model, its in models.items():
        shown = str(its.get("short", its.get("name", "")))
        if len(shown) > SHORT:
            wrong.append(f"models/{model}: short is expected, of {SHORT} letters at most: {shown}")
        if (other := seen.setdefault(re.sub(r"[\W_]", "", shown).lower(), model)) != model:
            wrong.append(f"models/{model}: its short name is that of {other}: {shown}")
    return wrong


def _recipes(catalog: dict, words: dict) -> list[str]:
    wrong = []
    for gpu, recipes in catalog["recipes"].items():
        for name, recipe in recipes.items():
            where = f"recipes/{gpu}/{name}"
            for number, part in enumerate(recipe.get("parts", []) if isinstance(recipe, dict) else [], 1):
                wrong += _fields(part, PART, f"{where}: parts {number}", words)
                if len(str(part.get("revision", ""))) != 40:
                    wrong.append(f"{where}: parts {number}: its whole revision is expected, of 40 digits")
                # Only a draft can be a whole repository.
                if "file" not in part and part.get("role") != "draft":
                    wrong.append(f"{where}: parts {number}: its file is expected")
            wrong += _fields(recipe, RECIPE, where, words)
            if name.split("/")[0] not in catalog["models"] or not NAME.fullmatch(name.split("/")[1]):
                wrong.append(f"{where}: <a model of models/>/<lower case, digits, dots and hyphens> is expected")
            if "revision" in recipe and "model" not in recipe or "digest" in recipe and "image" not in recipe and len(recipe["digest"]) == 71:
                wrong.append(f"{where}: a revision without its model, or a digest without its image")
            # A program can only download what the recipe lists.
            listed = {its.get("file", "").rpartition("/")[2] for its in (recipe, *recipe.get("parts", []))}
            wrong += [f"{where}: {word} is expected in its parts" for word in str(recipe.get("options", "")).split()
                      if "digest" in recipe and word.endswith((".gguf", ".safetensors")) and word not in listed]
            for file, its in recipe.get("files", {}).items():
                if file not in str(recipe.get("options", "")).split() or not isinstance(its, dict):
                    wrong.append(f"{where}: files: {file}: its fields are expected, and an option that takes it")
                    continue
                wrong += [f"{where}: files: {file}: {one.get('path')} is not a file of the recipe" for one in its.get("models", [])
                          if one.get("path") not in {part.get("file") for part in (recipe, *recipe.get("parts", []))}]
            repositories = {recipe.get("model"), *(its.get("repository") for its in recipe.get("parts", []))}
            wrong += [f"{where}: the draft {draft} is expected in its parts, with its revision" for draft in DRAFT.findall(str(recipe.get("options", "")))
                      if "digest" in recipe and "revision" in recipe and draft not in repositories]
    return wrong


def _points(what: str, row: dict, gpu: str, catalog: dict) -> list[str]:
    """What a measure or a state names, and does not exist; and what it does not say."""
    wrong = []
    if what == "measures" and row.get("recipe") not in catalog["recipes"].get(gpu, {}):
        wrong.append(f"there is no recipe {row.get('recipe')}")
    if what == "states" and row.get("model") not in catalog["models"]:
        wrong.append(f"there is no model {row.get('model')}")
    if row.get("state") in ("does_not_fit", "does_not_start", "no_engine") and not row.get("note"):
        wrong.append("why is expected, in its note")
    return wrong


def _rows(what: str, schema: tuple[dict, dict], catalog: dict, words: dict) -> list[str]:
    """The measures or the states: each line, and that none says again what another one does."""
    wrong = []
    for gpu, rows in catalog[what].items():
        seen = set()
        for i, row in enumerate(rows, 1):
            where = f"{what}/{gpu}, line {i}"
            wrong += _fields(row, schema, where, words) + [f"{where}: {said}" for said in _points(what, row, gpu, catalog)]
            same = json.dumps({k: v for k, v in row.items() if k not in ("best", "note", "source", "state", "choice")}, sort_keys=True)
            if same in seen:
                wrong.append(f"{where}: twice")
            seen.add(same)
    return wrong


def cited(evidence: dict, gpu: str, catalog: dict) -> list[dict]:
    """The measures that a piece of evidence names: those of its recipe, with its service and its metric, and with its words in
    their condition. Only one is expected."""
    service, _, metric = evidence["measure"].partition("/")
    return [row for row in catalog["measures"].get(gpu, []) if evidence.get("condition", "") in row["condition"]
            and (row["recipe"], row["service"], row["metric"]) == (evidence["recipe"], service, metric)]


def _evidence(rows: list, gpu: str | None, where: str, catalog: dict, words: dict) -> list[str]:
    """That each piece names one measure. A lesson has no GPU: each of its pieces says its own."""
    must, may = EVIDENCE
    schema = (must, may) if gpu else ({"gpu": TEXT, **must}, may)
    wrong = [] if rows else [f"{where}: evidence is expected"]
    for i, row in enumerate(rows, 1):
        its = f"{where}: evidence {i}"
        if bad := _fields(row, schema, its, words):
            wrong += bad
        elif (n := len(cited(row, gpu or row["gpu"], catalog))) != 1:
            wrong.append(f"{its}: {row['measure']} of {row['recipe']}: {n} measures, and one is expected")
    return wrong


def _conclusion(its: dict, gpu: str, where: str, catalog: dict, words: dict) -> list[str]:
    wrong = _fields(its, CONCLUSION, where, words)
    if wrong:
        return wrong
    for i, other in enumerate(its.get("others", []), 1):
        wrong += _fields(other, OTHER, f"{where}: others {i}", words)
    recipes = catalog["recipes"].get(gpu, {})
    named = [its.get("first"), its.get("public"), *(o.get("recipe") for o in its.get("others", []) if isinstance(o, dict))]
    wrong += [f"{where}: there is no recipe {name}" for name in named if name is not None and name not in recipes]
    if its.get("none") and any(name is not None for name in named):
        wrong.append(f"{where}: none, and it names a recipe")
    if "first" not in its and not any(its.get(name) for name in ("none", "others", "not_measured")):
        wrong.append(f"{where}: without a first, none, others or what is not measured is expected")
    wrong += [f"{where}: nobody else can start {name}: an image with its digest is expected" for name in named
              if name in recipes and not (recipes[name].get("image") and recipes[name].get("digest") and recipes[name].get("image_published") is not False)]
    if recipes.get(its.get("first"), {}).get("published") is False and "public" not in its:
        wrong.append(f"{where}: nobody else can download the weights of its first: public is expected")
    if recipes.get(its.get("public"), {}).get("published") is False:
        wrong.append(f"{where}: nobody else can download the weights of its public")
    return wrong + _evidence(its["evidence"], gpu, where, catalog, words)


def _conclusions(catalog: dict, words: dict) -> list[str]:
    """Which model for what, and the lessons: what they name exists, and each one has its measures."""
    wrong = []
    for service, gpus in catalog["conclusions"].get("services", {}).items():
        if service not in words["services"]:
            wrong.append(f"conclusions/{service}: is not in vocabulary.yaml")
        for gpu, its in gpus.items():
            where = f"conclusions/{service}/{gpu}"
            wrong += [] if gpu in catalog["gpus"] else [f"{where}: there is no such GPU in gpus/"]
            wrong += _conclusion(its, gpu, where, catalog, words)
    for name, lesson in catalog["conclusions"].get("lessons", {}).items():
        where = f"conclusions/lessons/{name}"
        bad = _fields(lesson, LESSON, where, words)
        wrong += bad or _evidence(lesson["evidence"], None, where, catalog, words)
    return wrong


def problems(catalog: dict) -> list[str]:
    words = catalog["vocabulary"]
    wrong = [f"vocabulary: less_is_better: {name} is not one of the metrics" for name in words["less_is_better"] if name not in words["metrics"]]
    wrong += [f"vocabulary: conditions_vary: {name} is not one of the metrics" for name in words["conditions_vary"] if name not in words["metrics"]]
    wrong += _things(catalog, words) + _recipes(catalog, words)
    wrong += _rows("measures", MEASURE, catalog, words) + _rows("states", STATE, catalog, words)
    wrong += _conclusions(catalog, words)
    for gpu, rows in catalog["measures"].items():
        with_state = {row.get("model") for row in catalog["states"].get(gpu, []) if row.get("state") != "untested"}
        measured = {str(row.get("recipe")).split("/")[0] for row in rows}
        wrong += [f"states/{gpu}: {model} was measured, and its state is not said" for model in sorted(measured - with_state)]
    for what in ("recipes", "measures", "states"):
        wrong += [f"{what}/{gpu}: there is no such GPU in gpus/" for gpu in catalog[what] if gpu not in catalog["gpus"]]
    return wrong


if __name__ == "__main__":
    found = problems(load())
    print("\n".join(found), end="\n" if found else "", file=sys.stderr)
    sys.exit(1 if found else 0)
