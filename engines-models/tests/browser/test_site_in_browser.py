"""The report of models, engines and GPUs (engines-models/site/) as whoever downloads it opens it: a file, without a server. It answers its
three questions without errors and without asking anything of any site."""

from __future__ import annotations

import runpy
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

SITE = Path(__file__).resolve().parents[2] / "site"

VIEWS = ("summary", "conclusions", "conclusions/chat", "services", "services/translation", "models", "models/qwen4-35b-a3b", "gpus/gb10",
         "gpus/tesla-v100s/chat", "matrix", "compare", "environments", "problems", "sources")
NOWHERE = ("recipes/gb10/none/none", "nothing")


@pytest.fixture(scope="module")
def site(tmp_path_factory) -> dict:
    folder = tmp_path_factory.mktemp("engines-site")
    module = runpy.run_path(str(SITE / "build.py"))
    for name, content in module["files"]().items():
        (folder / name).write_bytes(content)
    catalog = module["CATALOG"]["load"](SITE.parent)
    return {"url": (folder / "index.html").as_uri(), "report": module["report"](catalog, module["read_texts"]())}


@pytest.fixture
def opened(browser: Browser, site):
    """opened(<address>, <width>): the page there. At the end, nothing has failed nor left the folder."""
    contexts, wrong = [], []

    def make(address: str = "", width: int = 1280) -> Page:
        contexts.append(browser.new_context(viewport={"width": width, "height": 900}))
        page = contexts[-1].new_page()
        page.on("pageerror", lambda error: wrong.append(str(error)))
        page.on("console", lambda message: wrong.append(message.text) if message.type in ("error", "warning") else None)
        page.on("request", lambda asked: wrong.append(asked.url) if not asked.url.startswith(("file:", "data:")) else None)
        page.goto(f"{site['url']}#{address}")
        return page

    yield make
    for context in contexts:
        context.close()
    assert wrong == []


@pytest.mark.parametrize("width", [1280, 390])
def test_every_view_opens_and_fits(opened, site, width):
    page = opened(width=width)
    for view in (*VIEWS, *NOWHERE):
        page.goto(f"{site['url']}#{view}")
        expect(page.locator("main :is(h1, h2, h3)" if view in VIEWS else "main .empty").first).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), view


def test_what_can_be_put_on_a_gpu(opened, site):
    """The first question, with the conclusion beside the figures, and each method in a part of its own."""
    page = opened("gpus/gb10/chat")
    first = site["report"]["catalog"]["conclusions"]["services"]["chat"]["gb10"]["first"]
    main = page.locator("main")
    expect(main.locator(f'a[href="#recipes/gb10/{first}"]').first).to_be_visible()
    for method in ("study-2026-12", "nano-2026-12"):
        expect(main.locator(f'a[href="#sources/{method}"]').first).to_be_visible()


def test_with_what_command_a_model_is_started(opened, site):
    """The second one: the model, its recipe and its command; and of one that is not whole, what it lacks."""
    report = site["report"]
    gpu, name = next((gpu, name) for gpu, names in report["commands"].items() for name in names)
    page = opened(f"models/{name.split('/')[0]}")
    link = page.locator(f'main a[href="#recipes/{gpu}/{name}"]').first
    page.locator("main details").evaluate_all("all => all.forEach(one => one.open = true)")
    link.click()
    expect(page.locator("main pre")).to_contain_text(report["commands"][gpu][name].splitlines()[0])

    gpu, name, missing = next((gpu, name, its[0]) for gpu, names in report["lacks"].items() for name, its in names.items())
    page = opened(f"recipes/{gpu}/{name}")
    expect(page.locator("main")).to_contain_text(report["texts"]["lacks"][missing])
    expect(page.locator("main pre")).to_have_count(0)


def test_what_does_not_work_and_why(opened, site):
    """The third one, and the number of a fault leads to what is known of it."""
    page = opened("problems")
    for rule in site["report"]["catalog"]["rules"].values():
        expect(page.locator("main")).to_contain_text(rule["reason"])
    page.locator('main a[href="#problems/11"]').first.click()
    expect(page.locator("main #fault-11")).to_be_in_viewport()


@pytest.mark.parametrize("width", [1280, 390])
def test_the_names_in_the_charts_are_whole(opened, site, width):
    """The names beside the bars fit: none is cut, neither with «…» nor by the edge. That no two are the same, engines-models/catalog.py."""
    page = opened(width=width)
    for view in ("gpus/gb10", "gpus/tesla-v100s", "gpus/h100-nvl", "gpus/rtx-pro-4000-blackwell", "services/chat", "compare"):
        page.goto(f"{site['url']}#{view}")
        names = page.locator("main svg text.label[text-anchor=end]")
        assert names.count() > 0, view
        assert names.evaluate_all("all => all.filter(one => one.textContent.includes('…') || one.getBBox().x < 0).map(one => one.textContent)") == [], view
