"""What the workflow `image` builds: the tag of an image and one build per platform. It stops if the tag is already published."""

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

import yaml

RUNNERS = {"linux/amd64": "ubuntu-24.04", "linux/arm64": "ubuntu-24.04-arm"}
IMAGES = Path(__file__).with_name("images.yaml")


def plan(name: str) -> tuple[str, list[dict[str, str]]]:
    image = yaml.safe_load(IMAGES.read_text())[name]
    return str(image["tag"]), [{"platform": p, "arch": p.split("/")[1], "runner": RUNNERS[p]} for p in image["platforms"]]


def published(name: str, tag: str) -> bool:
    try:
        with urllib.request.urlopen(f"https://hub.docker.com/v2/repositories/queveai/{name}/tags/{tag}", timeout=30):
            return True
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return False
        raise


if __name__ == "__main__":
    name = sys.argv[1]
    tag, builds = plan(name)
    if published(name, tag):
        sys.exit(f"queveai/{name}:{tag} is already published, and a tag does not move: give images.yaml a new one")
    print(f"tag={tag}\nbuilds={json.dumps(builds)}")
