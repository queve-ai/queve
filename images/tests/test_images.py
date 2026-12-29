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
NAMES = sorted(yaml.safe_load((IMAGES / "images.yaml").read_text()))


def test_every_image_has_its_tag_and_its_builds():
    plans = [module.plan(name) for name in NAMES]
    assert sorted({said["image"] for said, _ in plans}) == FOLDERS
    assert len({(said["image"], said["tag"]) for said, _ in plans}) == len(plans)
    for said, builds in plans:
        assert re.fullmatch(r"[0-9][\w.-]*", said["tag"]) and builds


def test_the_same_folder_can_give_two_images():
    said, builds = module.plan("diarization-volta")
    assert said == {"image": "diarization", "tag": "4.2.0-volta", "args": "CUDA=cu126"}
    assert [build["platform"] for build in builds] == ["linux/amd64"]


def test_the_workflow_offers_every_image():
    # PyYAML reads the key `on` as true.
    inputs = yaml.safe_load(WORKFLOW.read_text())[True]["workflow_dispatch"]["inputs"]
    assert inputs["image"]["options"] == NAMES


def test_the_bases_and_the_actions_are_fixed():
    for name in FOLDERS:
        text = (IMAGES / name / "Dockerfile").read_text()
        stages = re.findall(r"^FROM \S+ AS (\S+)", text, re.M)
        for base in re.findall(r"^FROM (\S+)", text, re.M):
            if base in stages or base.replace("${TARGETARCH}", "amd64") in stages:
                continue
            assert re.search(r"@sha256:[0-9a-f]{64}$", base), name
    for action in re.findall(r"uses: (\S+)", WORKFLOW.read_text()):
        assert re.search(r"@[0-9a-f]{40}$", action), action
