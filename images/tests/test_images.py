"""Each image says its tag and its platforms, the workflow offers all of them, and their bases are fixed."""

import importlib.util
import re
from pathlib import Path

import yaml

IMAGES = Path(__file__).parents[1]
WORKFLOW = IMAGES.parent / ".github" / "workflows" / "image.yml"
spec = importlib.util.spec_from_file_location("plan", IMAGES / "plan.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

FOLDERS = sorted(p.parent.name for p in IMAGES.glob("*/Dockerfile"))


def test_every_image_has_its_tag_and_its_builds():
    assert sorted(yaml.safe_load((IMAGES / "images.yaml").read_text())) == FOLDERS
    for name in FOLDERS:
        tag, builds = module.plan(name)
        assert re.fullmatch(r"[0-9][\w.-]*", tag) and builds


def test_the_workflow_offers_every_image():
    # PyYAML reads the key `on` as true.
    inputs = yaml.safe_load(WORKFLOW.read_text())[True]["workflow_dispatch"]["inputs"]
    assert inputs["image"]["options"] == FOLDERS


def test_the_bases_and_the_actions_are_fixed():
    for name in FOLDERS:
        for base in re.findall(r"^FROM (\S+)", (IMAGES / name / "Dockerfile").read_text(), re.M):
            assert re.search(r"@sha256:[0-9a-f]{64}$", base), name
    for action in re.findall(r"uses: (\S+)", WORKFLOW.read_text()):
        assert re.search(r"@[0-9a-f]{40}$", action), action
