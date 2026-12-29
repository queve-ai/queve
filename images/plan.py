"""What the workflow `image` builds: an image, its tag, the arguments of its build and one build per platform. It stops if the tag is already published."""

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

import yaml

RUNNERS = {"linux/amd64": "ubuntu-24.04", "linux/arm64": "ubuntu-24.04-arm"}
IMAGES = Path(__file__).with_name("images.yaml")


def plan(name: str) -> tuple[dict[str, str], list[dict[str, str]]]:
    image = yaml.safe_load(IMAGES.read_text())[name]
    said = {"image": image.get("image", name), "tag": str(image["tag"]), "args": image.get("args", "")}
    return said, [{"platform": p, "arch": p.split("/")[1], "runner": RUNNERS[p]} for p in image["platforms"]]


def published(name: str, tag: str) -> bool:
    try:
        with urllib.request.urlopen(f"https://hub.docker.com/v2/repositories/queveai/{name}/tags/{tag}", timeout=30):
            return True
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return False
        raise


if __name__ == "__main__":
    said, builds = plan(sys.argv[1])
    if published(said["image"], said["tag"]):
        sys.exit(f"queveai/{said['image']}:{said['tag']} is already published, and a tag does not move: give images.yaml a new one")
    print("\n".join(f"{key}={value}" for key, value in said.items()))
    print(f"builds={json.dumps(builds)}")
