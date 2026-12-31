"""engines-models/site/ (the report of models, engines and GPUs): it is made of the data of engines-models/, all of them and nothing else, always the
same, and asks nothing of other sites. What it does in a browser, browser/test_site_in_browser.py."""

from __future__ import annotations

import copy
import json
import re
import runpy
import shlex
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "engines-models" / "site"

site = runpy.run_path(str(SITE / "build.py"))
CATALOG = site["CATALOG"]["load"](ROOT / "engines-models")
TEXTS = site["read_texts"]()
REPORT = site["report"](CATALOG, TEXTS)
PAGE = (SITE / "index.html").read_text(encoding="utf-8")
RECIPES = [(gpu, name) for gpu, recipes in CATALOG["recipes"].items() for name in recipes]


def build(*arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SITE / "build.py"), *arguments], capture_output=True, text=True, timeout=60)


def test_it_is_built_whole_and_always_the_same(tmp_path, capsys):
    done = build(str(tmp_path / "made"))
    assert done.returncode == 0, done.stderr
    one = {path.relative_to(tmp_path / "made").as_posix(): path.read_bytes() for path in (tmp_path / "made").rglob("*") if path.is_file()}
    its_recipes = {f"recipes/{gpu}/{name}.json" for gpu, names in REPORT["recipe_files"].items() for name in names}
    assert one == site["files"]() and set(one) == {"index.html", "data.js", "LICENSE", "recipes.json", *its_recipes}
    script = one["data.js"].decode()
    made = json.loads(script.removeprefix("window.DATA = ").removesuffix(";\n"))
    # Every measure, state, recipe, rule and conclusion, as they are written.
    assert made["catalog"] == json.loads(json.dumps(CATALOG))
    assert sum(map(len, made["catalog"]["measures"].values())) == sum(
        len(path.read_text(encoding="utf-8").splitlines()) for path in (ROOT / "engines-models" / "measures").glob("*.jsonl"))
    site["main"](["--digest"])
    assert capsys.readouterr().out.strip() == made["version"]["digest"]


def test_it_is_not_left_beside_its_sources():
    done = build(str(SITE / "made"))
    assert done.returncode != 0 and "out of engines-models/" in done.stderr and not (SITE / "made").exists()


def test_it_asks_nothing_of_other_sites():
    """The only addresses are links that a person follows: to the weights of a model and to its license. An edition that is read in the
    site asks it, and nobody else, for the list of editions; as a file, it asks nothing (tests/browser/)."""
    own = "fetch(`${D.version.site}editions.json`)"
    assert PAGE.count(own) == 1
    assert re.findall(r"""<(?:script|img|iframe|source|video|audio)[^>]+src=["']([^"']+)""", PAGE) == ["data.js"]
    assert not re.search(r"<link\b[^>]*href=(?![\"']?data:)|@import|@font-face|url\((?!#|[\"']?data:)|\bfetch\(|XMLHttpRequest|sendBeacon|WebSocket|import\(", PAGE.replace(own, ""))
    assert {re.match(r"https?://[^/\"'`$]+", found)[0] for found in re.findall(r"https?://\S+", PAGE)} <= {"https://huggingface.co", "https://github.com", "http://www.w3.org"}


# -- The texts ----------------------------------------------------------------------------------------------------------------

def test_every_word_of_the_data_has_its_name():
    vocabulary = CATALOG["vocabulary"]
    assert set(vocabulary["metrics"]) == set(TEXTS["metrics"])
    assert all(isinstance(text, str) and text for texts in TEXTS.values() for text in texts.values())
    assert set(vocabulary["methods"]) <= set(TEXTS["methods"])
    used = {row["service"] for rows in CATALOG["measures"].values() for row in rows} | set(CATALOG["conclusions"]["services"])
    assert used <= set(TEXTS["services"])
    # And what each one is, for whoever does not know the word.
    assert set(CATALOG["conclusions"]["services"]) == set(TEXTS["uses_say"]) == set(TEXTS["uses_more"])
    assert set(TEXTS["uses_say"]) | set(TEXTS["tests_say"]) == set(TEXTS["services"])
    assert {model["kind"] for model in CATALOG["models"].values()} <= set(TEXTS["kinds"])
    assert {row.get(field) for rows in CATALOG["states"].values() for row in rows for field in ("state", "choice")} - {None} <= set(TEXTS["states"])
    assert {missing for recipes in REPORT["lacks"].values() for its in recipes.values() for missing in its} <= set(TEXTS["lacks"])


def test_the_page_uses_the_texts_that_there_are():
    used = set(re.findall(r"""\bT\("(\w+)\"""", PAGE)) | set(re.findall(r"""data-t(?:-\w+)?="(\w+)\"""", PAGE))
    known = set(TEXTS["ui"])
    # One that ends in «_» is the beginning of several, and the page puts the rest.
    assert used and [key for key in used - known if not (key.endswith("_") and any(name.startswith(key) for name in known))] == []


# -- The editions -------------------------------------------------------------------------------------------------------------

def test_the_published_editions_are_in_order_and_whole():
    published = site["editions"]()
    numbers = [tuple(map(int, one["version"].split("."))) for one in published]
    assert numbers == sorted(set(numbers), reverse=True)
    assert [one["date"] for one in published] == sorted((one["date"] for one in published), reverse=True)
    for one in published:
        assert set(one) == {"version", "date", "digest", "changes"} and all(isinstance(text, str) and text for text in one.values()), one
        assert re.fullmatch(r"[0-9a-f]{64}", one["digest"]) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", one["date"]), one


@pytest.fixture
def its_editions(tmp_path):
    """The editions in a file apart, empty."""
    names = site["new_edition"].__globals__
    before, names["EDITIONS"] = names["EDITIONS"], tmp_path / "editions.yaml"
    names["EDITIONS"].write_text("# What it is\n[]\n", encoding="utf-8")
    yield names["EDITIONS"]
    names["EDITIONS"] = before


def test_a_new_edition_says_its_data_and_what_changes(its_editions):
    assert site["version"](CATALOG)["draft"]
    site["new_edition"]("1.0", "The first: one", "2026-12-30")
    said = site["version"](CATALOG)
    assert not said["draft"] and said["editions"] == [{"version": "1.0", "date": "2026-12-30", "digest": said["digest"], "changes": "The first: one"}]
    assert its_editions.read_text(encoding="utf-8").startswith("# What it is\n")
    with pytest.raises(SystemExit, match="the same as those of the edition 1.0"):
        site["new_edition"]("1.1", "Nothing", "2026-12-31")
    # With other data, the page is a draft until the next one.
    its_editions.write_text(its_editions.read_text(encoding="utf-8").replace(said["digest"], "0" * 64), encoding="utf-8")
    assert site["version"](CATALOG)["draft"]
    for wrong in ("1.0", "0.9", "2", "v2.0"):
        with pytest.raises(SystemExit):
            site["new_edition"](wrong, "Another", "2027-01-31")
    site["new_edition"]("1.10", "Another", "2027-01-31")
    site["new_edition"].__globals__["EDITIONS"].write_text(its_editions.read_text(encoding="utf-8").replace(said["digest"], "1" * 64), encoding="utf-8")
    assert [one["version"] for one in site["editions"]()] == ["1.10", "1.0"]


# -- What is made of the data --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("gpu, name", [(gpu, name) for gpu, names in REPORT["commands"].items() for name in names])
def test_a_command_is_that_of_its_recipe(gpu, name):
    recipe, words = CATALOG["recipes"][gpu][name], shlex.split(REPORT["commands"][gpu][name].replace("\\\n", ""))
    assert words[:2] == ["docker", "run"] and f"{recipe['image']}@{recipe['digest']}" in words
    options = shlex.split(recipe["options"])
    assert words[len(words) - len(options):] == options
    assert any(word.removeprefix("MODEL=").split(":")[0] == recipe["model"] for word in words)
    assert {f"{key}={value}" for key, value in recipe.get("environment", {}).items()} <= set(words)
    assert ("memlock=-1" in words[:words.index(f"{recipe['image']}@{recipe['digest']}")]) == (recipe["engine"] == "1cat-vllm")


def test_a_program_reads_what_each_request_has_to_carry():
    made = site["files"]()
    for gpu, recipes in CATALOG["recipes"].items():
        for name, recipe in recipes.items():
            if f"recipes/{gpu}/{name}.json" in made:
                assert json.loads(made[f"recipes/{gpu}/{name}.json"]).get("request") == recipe.get("request")
    assert json.loads(made["recipes/rtx-pro-4000-blackwell/ace-step-1.5-xl-turbo/audio.cpp-0.9.9-gguf-bf16.json"])["request"] == {
        "options": {"shift": "3.0", "use_cot_caption": "false"}}


def test_a_program_reads_the_files_that_the_options_name():
    without = set()
    for recipes in REPORT["recipe_files"].values():
        for name, one in recipes.items():
            named = {word for word in one["options"] if word.endswith(".json")}
            assert set(one.get("files", {})) <= named
            if named - set(one.get("files", {})):
                without.add(name)
            for its in one.get("files", {}).values():
                assert {model["path"] for model in its["models"]} <= {weights["file"] for weights in one["weights"]}
    # Its two recordings are not published, and its file names them.
    assert without == {"voxcpm2/audio.cpp-0.9.9-gguf-q8_0-dialogues"}


def test_a_draft_in_its_own_file_is_said_once():
    weights = json.loads(site["files"]()["recipes/tesla-v100s/qwen4-35b-a3b/llama.cpp-v1.1.1-gguf-q4_k_m-mtp-official.json"])["weights"]
    assert [its["role"] for its in weights] == ["model", "draft"] and weights[1]["file"] == "mtp-Qwen4-35B-A3B-Q8_0.gguf"


def test_a_program_finds_every_whole_recipe_and_starts_it_from_its_file():
    made = site["files"]()
    listed = json.loads(made["recipes.json"])
    assert listed["report"]["publisher"]["name"] and listed["format"] == "queve-recipes/1" and len({one["file"] for one in listed["recipes"]}) == sum(map(len, REPORT["recipe_files"].values()))
    for its in listed["recipes"]:
        one, name = json.loads(made[its["file"]]), its["file"].removeprefix(f"recipes/{its['gpu']}/").removesuffix(".json")
        recipe = CATALOG["recipes"][its["gpu"]][name]
        assert one["format"] == "queve-recipe/1" and its["gpu"] in listed["gpus"]
        names = {word: name for name, word in site["LONG"].get(recipe["engine"], {}).items()}
        given = shlex.split(recipe["options"])
        assert len(one["options"]) == len(given) and all(word in (had, names.get(word)) or names.get(word) == had for word, had in zip(one["options"], given, strict=True))
        assert not [word for word in one["options"] if re.match(r"-[a-z]", word)], name
        assert (one["weights"][0]["role"], one["weights"][0]["repository"], one["weights"][0]["revision"]) == ("model", recipe["model"], recipe["revision"])
        assert (one["engine"]["image"], one["engine"]["digest"]) == (recipe["image"], recipe["digest"])
    first = {(gpu, its["first"]) for gpus in CATALOG["conclusions"]["services"].values() for gpu, its in gpus.items() if "first" in its}
    marked = {(its["gpu"], its["file"].split("/", 2)[2].removesuffix(".json")) for its in listed["recipes"] if "first" in its.get("chosen", {})}
    assert marked and marked == {(gpu, name) for gpu, name in first if name in REPORT["recipe_files"][gpu]}


@pytest.mark.parametrize("gpu, name", [(gpu, name) for gpu, names in REPORT["commands"].items() for name in names])
def test_the_file_of_a_recipe_asks_for_the_same_limits_of_the_container_as_its_command(gpu, name):
    words, asked = shlex.split(REPORT["commands"][gpu][name].replace("\\\n", "")), REPORT["recipe_files"][gpu][name].get("container", {})
    given = {option: words[words.index(option) + 1] for option in ("--ulimit", "--shm-size") if option in words}
    assert given == {**({"--ulimit": f"memlock={asked['memlock']}"} if "memlock" in asked else {}),
                     **({"--shm-size": f"{asked['shared_memory_gb']}g"} if "shared_memory_gb" in asked else {})}


def test_the_file_of_a_recipe_says_its_limits_and_its_draft():
    file = lambda gpu, name: REPORT["recipe_files"][gpu][name]  # noqa: E731
    one = file("rtx-pro-4000-blackwell", "qwen4-35b-a3b/llama.cpp-b13642-gguf-ud-iq4_xs-multilingual")
    assert one["limits"] == {"context": 40960, "requests": 4} and one["model"]["can"] == ["tools"] and not one["runs_code_of_the_model"]
    one = file("gb10", "qwen4-35b-a3b/vllm-qwen4-nvfp4-multilingual-service")
    assert one["limits"] == {"context": 131072} and one["engine"]["platform"] == "linux/arm64" and one["runs_code_of_the_model"]
    others = [its for names in REPORT["recipe_files"].values() for one in names.values() for its in one["weights"][1:]]
    assert {its["role"] for its in others} >= {"draft", "text_encoder", "vae"} and all("/" in its["repository"] for its in others)


def test_each_weight_of_a_recipe_says_its_revision():
    """A program downloads what the recipe lists: without its revision, it could be another one tomorrow."""
    lacking = [(one["id"], its["repository"]) for names in REPORT["recipe_files"].values() for one in names.values() for its in one["weights"]
               if len(its.get("revision", "")) != 40]
    assert lacking == []


def test_a_program_compares_its_gpu_with_that_of_a_recipe():
    listed = site["index"](REPORT)["gpus"]
    said = {gpu: its["compute_capability"] for gpu, its in listed.items()}
    assert said["tesla-v100s"] == "7.0" and said["gb10"] == "12.1" and said["rtx-pro-4000-blackwell"] == "12.0"
    assert all(one["gpu"]["compute_capability"] == said[gpu] for gpu, names in REPORT["recipe_files"].items() for one in names.values())


def test_a_recipe_of_several_files_gives_them_all_with_their_roles():
    wrong = copy.deepcopy(CATALOG)
    gpu, name = next((gpu, name) for gpu, names in REPORT["recipe_files"].items() for name in names)
    part = {"role": "vae", "repository": "owner/vae", "revision": "a" * 40, "file": "vae.safetensors", "sha256": "b" * 64}
    wrong["recipes"][gpu][name].update(parts=[part], sha256="c" * 64)
    assert not site["CATALOG"]["problems"](wrong)
    weights = site["recipe_file"](gpu, name, wrong)["weights"]
    assert weights[0]["sha256"] == "c" * 64 and part in weights
    part["role"] = "other"
    assert any("parts 1: role" in problem for problem in site["CATALOG"]["problems"](wrong))


def test_a_recipe_without_options_has_no_limits():
    catalog = copy.deepcopy(CATALOG)
    gpu, name = next((gpu, name) for gpu, its in catalog["recipes"].items() for name, recipe in its.items() if not site["lacks"](recipe))
    catalog["recipes"][gpu][name]["options"] = ""
    assert "limits" not in site["recipe_file"](gpu, name, catalog)


def test_a_recipe_has_its_command_or_what_it_lacks():
    for gpu, name in RECIPES:
        assert (name in REPORT["commands"][gpu]) != bool(REPORT["lacks"][gpu].get(name)), (gpu, name)
    assert sum(map(len, REPORT["commands"].values())) > 50


@pytest.mark.parametrize("change, missing", [
    ({"image": None}, "image"), ({"digest": "sha256:63a160"}, "digest"), ({"model": None}, "model"), ({"revision": None}, "revision"),
    ({"options": None}, "options"), ({"partial": True}, "more_options"), ({"published": False}, "weights_published"),
    ({"image_published": False}, "image_published"), ({"engine": "other"}, "launch"), ({"format": "gguf"}, "file"),
])
def test_what_a_recipe_lacks_is_said(change, missing):
    gpu, name = next((gpu, name) for gpu, name in RECIPES if name in REPORT["commands"][gpu] and CATALOG["recipes"][gpu][name]["engine"] == "vllm")
    recipe = {key: value for key, value in {**CATALOG["recipes"][gpu][name], **change}.items() if value is not None}
    assert missing in site["lacks"](recipe)


def test_every_fault_that_is_named_leads_to_what_is_said_of_it():
    named = {int(number) for number in re.findall(r"\bfaults? (\d+)", json.dumps(CATALOG), re.IGNORECASE)}
    named |= {rule["fault"] for rule in CATALOG["rules"].values() if "fault" in rule}
    assert named and named <= set(REPORT["faults"])
    assert all(fault["rules"] or fault["said"] for fault in REPORT["faults"].values())


def test_the_evidence_is_the_measure_that_the_conclusion_cites():
    conclusions = CATALOG["conclusions"]
    for key, places in REPORT["evidence"].items():
        service, _, gpu = key.partition("/")
        pieces = (conclusions["services"][service][gpu] if gpu else conclusions["lessons"][key])["evidence"]
        assert len(places) == len(pieces) > 0, key
        for piece, (its, place) in zip(pieces, places, strict=True):
            row = CATALOG["measures"][its][place]
            assert piece["recipe"] == row["recipe"] and piece["measure"] == f"{row['service']}/{row['metric']}", key


def test_a_metric_has_one_unit():
    """Its figures are in one chart. Of the real-time factor, which percentile it is; of the tasks solved, how many there were."""
    units: dict[str, set] = {}
    for row in (row for rows in CATALOG["measures"].values() for row in rows):
        units.setdefault(row["metric"], set()).add(row["unit"])
    assert {metric: its for metric, its in units.items() if len(its) > 1 and not all(unit.startswith(("RTF", "solved/", "% F1")) or unit == "%" for unit in its)} == {}


def test_what_the_conclusions_choose_was_seen_to_work():
    """The page marks it in the states: one that works, or slowly, with that engine, for each choice."""
    for service, gpus in CATALOG["conclusions"]["services"].items():
        for gpu, its in gpus.items():
            for name in filter(None, (its.get("first"), its.get("public"))):
                recipe, model = CATALOG["recipes"][gpu][name], name.split("/")[0]
                assert any(state["model"] == model and state["state"] in ("works", "slow") and "choice" not in state
                           and state.get("engine") == recipe["engine"] and len({state.get("format"), recipe.get("format")} - {None}) <= 1
                           for state in CATALOG["states"][gpu]), (service, gpu, name)


def test_each_rule_is_said_in_some_gpu():
    assert {name for names in REPORT["rules"].values() for name in names} == set(CATALOG["rules"])


def test_a_catalog_with_a_fault_is_not_published(monkeypatch):
    wrong = copy.deepcopy(CATALOG)
    wrong["measures"]["gb10"][0].pop("method")
    monkeypatch.setitem(site["files"].__globals__["CATALOG"], "load", lambda root: wrong)
    with pytest.raises(SystemExit, match="lacks method"):
        site["files"]()


def test_the_name_of_a_measure_is_understood_alone():
    """In a list of axes or over a chart there is nothing before it that says what "the same" is."""
    here = Path(__file__).resolve().parents[1]
    names = yaml.safe_load((here / "site/texts.en.yaml").read_text())["metrics"]
    explained = yaml.safe_load((here / "vocabulary.yaml").read_text())["metrics"]
    assert [name for name, text in [*names.items(), *explained.items()] if str(text).lower().startswith("the same")] == []


def test_no_memory_nor_time_is_better_for_being_more():
    """The charts say which end is better: what a model takes, in GB, seconds or minutes, is better if it is less."""
    here = Path(__file__).resolve().parents[1]
    less = yaml.safe_load((here / "vocabulary.yaml").read_text())["less_is_better"]
    measures = [json.loads(line) for file in (here / "measures").glob("*.jsonl") for line in file.read_text().splitlines()]
    assert {re.sub(r"_\d+(k?)(?=_)", r"_N\1", one["metric"]) for one in measures if one["unit"] in ("GB", "s", "min", "ms")} - set(less) == set()
