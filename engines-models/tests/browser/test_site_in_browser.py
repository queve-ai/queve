"""The report of models, engines and GPUs (engines-models/site/) as whoever downloads it opens it: a file, without a server. It answers its
three questions without errors and without asking anything of any site."""

from __future__ import annotations

import json
import re
import runpy
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname

import pytest
from playwright.sync_api import Browser, Page, expect

SITE = Path(__file__).resolve().parents[2] / "site"

VIEWS = ("summary", "introduction", "introduction/pieces", "types", "types/rag", "types/voice_translation", "lessons", "models", "models/qwen4-35b-a3b", "gpus/gb10",
         "gpus/tesla-v100s/chat", "gpus", "gpus/gb10/run", "matrix", "compare", "problems", "sources")
NOWHERE = ("recipes/gb10/none/none", "nothing")


@pytest.fixture(scope="module")
def site(tmp_path_factory) -> dict:
    folder = tmp_path_factory.mktemp("engines-site")
    module = runpy.run_path(str(SITE / "build.py"))
    for name, content in module["files"]().items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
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


def test_the_menu_does_not_move(opened, site):
    """From one view to another, nor when the window is a little wider: a short view without a scroll bar moved it to another row."""
    page = opened()
    where = "() => ['.brand', '#theme', 'nav.views'].map(one => Math.round(document.querySelector(one).getBoundingClientRect().top))"
    first = page.evaluate(where)
    for width in (1000, 1280, 1313, 1328, 1345, 1700):
        page.set_viewport_size({"width": width, "height": 900})
        for view in ("summary", "introduction", "gpus"):
            page.goto(f"{site['url']}#{view}")
            assert page.evaluate(where) == first, (width, view)
    assert page.evaluate("getComputedStyle(document.documentElement).overflowY") == "scroll"


def test_the_summary_says_what_to_choose_for_each_use_case(opened, site):
    """Every use case in one table, by its type of model, with all its rows in sight; and each has a page of its own, where it can be chosen."""
    chosen = site["report"]["catalog"]["conclusions"]["services"]
    page = opened()
    table = page.locator("#choice")
    assert table.evaluate("t => { const box = t.parentElement; return box.scrollHeight <= box.clientHeight + 1; }")
    chat = table.locator("tbody").first
    assert chat.locator("th").all_inner_texts()[:4] == ["Chat", "Conversation", "RAG", "Agents"]
    for one, its in chosen.items():
        page.goto(f"{site['url']}#summary")
        row = table.locator("tr", has=page.locator(f'a[href="#types/{one}"]'))
        assert row.locator('td a[href^="#recipes/"]').count() == sum("first" in on_a_gpu for on_a_gpu in its.values()), one
        page.goto(f"{site['url']}#types/{one}")
        expect(page.locator(f'main .option-row a[href="#types/{one}"][aria-current="true"]').first).to_be_visible()
        expect(page.locator("main .grid .card.gpu")).to_have_count(len(its))
        expect(page.locator("main")).not_to_contain_text("bLEU")
    assert page.evaluate("""() => { const [chart, card, table] = [".chart", ".card.gpu", "table"].map(one => document.querySelector("main " + one).getBoundingClientRect().top);
        return chart < card && card < table; }""")


def test_it_begins_with_why_and_then_the_gpus(opened, site):
    """What the study is for, the GPUs, which decide the rest, and only then the models; and the whole reason, in a page of its own."""
    page = opened()
    gpus = page.locator("main a.card.gpu")
    assert gpus.evaluate_all("all => all.map(one => one.getAttribute('href'))") == [f"#gpus/{gpu}" for gpu in site["report"]["order"]]
    assert page.evaluate("""() => { const [why, gpu, choice] = [".intro", "a.card.gpu", "#choice"].map(one => document.querySelector("main " + one).getBoundingClientRect().top);
        return why < gpu && gpu < choice; }""")
    # Each GPU says its architecture and how old it is, and the one that is losing support, that too.
    for gpu, card in site["report"]["catalog"]["gpus"].items():
        its = page.locator(f'main a.card.gpu[href="#gpus/{gpu}"]')
        years = int(site["report"]["version"]["measured"][:4]) - card["released"]
        for words in (card["name"], f"{card['architecture']} ({card['architecture_year']})", f"{card['released']} ({years} year", card.get("support", "")):
            expect(its).to_contain_text(words)
    page.locator('main .intro a[href="#introduction"]').click()
    expect(page.locator("main h2").first).to_have_text("Introduction")
    expect(page.locator('nav.views a[aria-current="page"]')).to_have_attribute("href", "#introduction")
    # Its links lead to the guide: each GPU, the types of model and the rest, and all of them exist.
    links = set(page.locator("main a").evaluate_all("all => all.map(one => one.getAttribute('href'))"))
    assert {"#types", "#models", *(f"#gpus/{gpu}" for gpu in site["report"]["order"])} <= links
    for link in links:
        page.goto(f"{site['url']}{link}")
        expect(page.locator("main :is(h2, h3)").first).to_be_visible()
        expect(page.locator("main .empty")).to_have_count(0)


def test_the_introduction_names_the_views_in_the_order_of_the_menu(opened, site):
    """What is seen at a glance goes before the detail."""
    page = opened("introduction")
    menu = page.locator("nav.views a").evaluate_all("all => all.map(one => one.getAttribute('href'))")
    assert menu[:3] == ["#summary", "#introduction", "#matrix"]
    listed = page.locator("main ul", has=page.locator('a[href="#sources"]')).locator("li > a:first-child")
    assert listed.evaluate_all("all => all.map(one => one.getAttribute('href'))") == menu[2:]


def test_it_says_what_a_recipe_is_with_a_real_one(opened, site):
    """The model, its weights, the engine, its image and the options are parts of a recipe; and the page of a GPU leads there."""
    page = opened(f"gpus/{site['report']['order'][0]}")
    page.locator('main .strip a[href="#introduction/pieces"]').click()
    pieces = page.locator("#pieces")
    expect(pieces).to_be_focused()
    expect(pieces.locator(".piece.recipe .parts .piece")).to_have_count(3)
    # The example is the first one that has a figure of its own.
    chat = site["report"]["catalog"]["conclusions"]["services"]["chat"]
    gpu = next(gpu for gpu in site["report"]["order"] if any(its["recipe"] == chat[gpu]["first"] for its in chat[gpu]["evidence"]))
    name = chat[gpu]["first"]
    recipe = site["report"]["catalog"]["recipes"][gpu][name]
    for words in (recipe["model"], recipe["image"], recipe["engine"]):
        expect(pieces.locator(".piece.recipe")).to_contain_text(words)
    expect(pieces.locator(".piece.figures .example b")).to_have_text(re.compile(r"\d"))
    expect(pieces.locator(f'a[href="#recipes/{gpu}/{name}"]')).to_be_visible()


def test_it_says_what_each_type_of_model_does(opened, site):
    """The words of the tables: from the table to what they mean, and in the page of each one."""
    page = opened()
    page.locator('#choice thead a[href="#introduction/kinds"]').first.click()
    expect(page.locator("#kinds")).to_be_focused()
    texts = site["report"]["texts"]["uses_say"]
    shown = page.locator("#kinds .says dd")
    assert sorted(shown.all_text_contents()) == sorted(texts.values())
    page.locator('#kinds a[href="#types/diarization"]').click()
    for address in ("types/diarization", "gpus/gb10/diarization"):
        page.goto(f"{site['url']}#{address}")
        about = page.locator("main .about-use")
        expect(about).to_contain_text(texts["diarization"])
        expect(about.locator("details p").first).to_be_hidden()
        about.locator("summary").click()
        expect(about.locator("details p").first).to_contain_text("DER")


def test_the_types_of_model_are_the_same_in_every_view(opened, site):
    page = opened("types")
    types = page.locator("#type .chip").all_text_contents()
    assert "Chat" in types
    # In a GPU, only those that were measured on it, also with the use cases below
    uses = page.locator("#uses .chip").all_text_contents()
    page.goto(f"{site['url']}#gpus/h100-nvl/chat")
    its = page.locator("#type .chip").all_text_contents()
    assert its == ["All", *(name for name in types if name in its)] and len(its) > 10
    assert page.locator("#uses .chip").all_text_contents() == uses
    page.locator("#tests").get_by_text("Quality", exact=True).click()
    expect(page.locator(".about-use")).to_contain_text("Chat · Quality.")
    expect(page.locator(':is(#type, #uses, #tests) .chip[aria-current="true"]')).to_have_text(["Chat", "Quality"])
    for view in ("models", "matrix"):
        page.goto(f"{site['url']}#{view}")
        chips = page.locator("#type").get_by_role("button")
        assert chips.all_text_contents() == ["All", *types], view
        assert page.locator("main .chip[aria-pressed=true]").count() == 1, view
        for name in types:
            chips.get_by_text(name, exact=True).click()
            assert page.locator(".group" if view == "models" else "main tbody tr").count() > 0, (view, name)


def test_what_is_chosen_looks_the_same_everywhere(opened, site):
    """One look for the options and one for the chosen one, in a row with its name. What is not an option does not look like one."""
    page = opened()
    looks, rows = {True: set(), False: set()}, 0
    for view in VIEWS:
        page.goto(f"{site['url']}#{view}")
        page.mouse.move(0, 0)
        for row in page.locator("main .option-row").evaluate_all("""all => all.map(row => ({ name: row.querySelector(".name").textContent, many: row.classList.contains("many"),
              chips: [...row.querySelectorAll(".chip")].map(c => { const s = getComputedStyle(c);
                return { on: (c.ariaPressed ?? c.getAttribute("aria-current")) === "true", look: [s.backgroundColor, s.color, s.borderColor, s.borderRadius, s.fontSize, s.fontWeight, s.padding, c.offsetHeight].join(" ") }; }) }))"""):
            rows += 1
            assert row["name"], view
            chosen = [chip for chip in row["chips"] if chip["on"]]
            assert row["many"] or len(chosen) <= 1, (view, row["name"])
            for chip in row["chips"]:
                looks[chip["on"]].add(chip["look"])
        assert page.locator("main .chip").count() == page.locator("main .option-row .chip").count(), view
    assert rows > 15 and len(looks[True]) == len(looks[False]) == 1, looks


def test_every_cell_of_the_matrix_says_why(opened, site):
    """What nobody tried looks the same in every cell. What cannot run says what is missing."""
    page = opened("matrix")
    page.locator("#type").get_by_text("All", exact=True).click()
    cells = page.locator("main tbody td").evaluate_all("""all => all.map(one => { const its = one.querySelector("a.cell");
      return { state: one.querySelector(".st").textContent, tip: its?.dataset.tip ?? "", grey: !!its?.style.background }; })""")
    assert len(cells) == 4 * page.locator("main tbody tr").count()
    assert all(one["tip"] for one in cells)
    words = site["report"]["texts"]["states"]
    assert {one["grey"] for one in cells if one["state"] == words["untested"]} == {False}
    assert all("<i>" in one["tip"] for one in cells if one["state"] in (words["untested"], words["no_engine"], words["does_not_fit"]))
    assert not any("engine for" in one["tip"] for one in cells if one["state"] == words["untested"])


def test_an_icon_says_what_is_not_published(opened, site):
    """Beside the recipe, without words in the way: they come when it is pressed. Nothing recommended has it, as the introduction says."""
    catalog = site["report"]["catalog"]
    own = [(gpu, name) for gpu, its in catalog["recipes"].items() for name, recipe in its.items() if recipe.get("image_published") is False]
    for services in catalog["conclusions"]["services"].values():
        for gpu, its in services.items():
            for name in filter(None, (its.get("first"), its.get("public"), *(other["recipe"] for other in its.get("others", [])))):
                recipe = catalog["recipes"][gpu][name]
                assert recipe.get("image_published", True) and recipe.get("published", True), (gpu, name)
    page = opened(f"recipes/{own[0][0]}/{own[0][1]}")
    page.locator("main button.own").first.click()
    expect(page.locator("#tip")).to_be_visible()
    expect(page.locator("#tip")).to_contain_text("an image of our own")
    page = opened("introduction/pieces")
    expect(page.locator("#own svg")).to_be_visible()


def test_the_page_of_a_gpu_shows_the_models_at_once(opened, site):
    """What the GPU is, in little space, and then with which model to start: seen without moving the page. The engines, in a line."""
    for gpu in site["report"]["order"]:
        page = opened(f"gpus/{gpu}")
        choices = page.locator("main .choices li")
        wanted = [its for its in site["report"]["catalog"]["conclusions"]["services"].values() if gpu in its]
        expect(choices).to_have_count(len(wanted))
        assert choices.nth(2).bounding_box()["y"] < 600
        expect(page.locator(f'main .strip a[href="#gpus/{gpu}/run"]')).to_be_visible()


def test_how_to_run_something_on_a_gpu(opened, site):
    """All that is of a GPU is in its page, in two parts, and what the two would say is only in one."""
    page = opened("gpus")
    order, gpus = site["report"]["order"], site["report"]["catalog"]["gpus"]
    expect(page.locator("main table.four thead th")).to_have_text([re.compile(re.escape(gpus[gpu]["name"])) for gpu in order])
    page.locator(f'main table.four a[href="#gpus/{order[0]}"]').click()
    for gpu in order:
        page.locator(f'#one-gpu a[href^="#gpus/{gpu}"]').click()
        page.locator("#part").get_by_text("How to run it").click()
        expect(page.locator("main h4").first).to_have_text("What limits, and rules")
        titles = page.locator("main :is(h2, h4)").all_text_contents()
        for title in ("What limits, and rules", "Engines", "Lessons with figures of this GPU"):
            assert titles.count(title) == 1, (gpu, title)
        said = page.locator("main .card li").all_text_contents()
        assert len(set(said)) == len(said), gpu
        for known in gpus[gpu].get("to_know", []):
            assert known.split(" (")[0][:40] in page.locator("main").inner_text(), known
        expect(page.locator("main table").last.locator("tbody tr").first).to_be_visible()
        page.locator("#part").get_by_text("Which model").click()
        expect(page.locator("main .choices")).to_be_visible()
        assert not {"What limits, and rules", "Engines"} & set(page.locator("main :is(h2, h4)").all_text_contents())


def test_what_can_be_put_on_a_gpu(opened, site):
    """The first question, with the conclusion beside the figures."""
    page = opened("gpus/gb10/chat")
    first = site["report"]["catalog"]["conclusions"]["services"]["chat"]["gb10"]["first"]
    main = page.locator("main")
    expect(main.locator(f'a[href="#recipes/gb10/{first}"]').first).to_be_visible()
    # Together, without the rounds in which they were measured. The speed with an easy text is not that of a normal one: only in the table.
    expect(main.locator('a[href^="#sources/"]')).to_have_count(0)
    easy = site["report"]["texts"]["ui"]["test_easy"]
    assert not any(easy in chart for chart in main.locator(".chart").all_text_contents())
    main.locator("details[data-later] > summary").last.click()
    expect(main.locator("td", has_text=easy).first).to_be_visible()


@pytest.mark.parametrize("gpu", ["gb10", "h100-nvl", "rtx-pro-4000-blackwell", "tesla-v100s"])
def test_no_two_charts_look_the_same(opened, site, gpu):
    """Two charts of a use case have another name, unless they are of other recordings, which is said below."""
    page = opened()
    for service in site["report"]["texts"]["services"]:
        page.goto(f"{site['url']}#gpus/{gpu}/{service}")
        charts = page.locator("main .chart").evaluate_all("all => all.map(one => [one.querySelector('.title').textContent, one.querySelector('.sub').textContent])")
        names = [name for name, _ in charts]
        assert len(set(map(tuple, charts))) == len(charts), service
        if service not in ("stt", "tts", "diarization", "captions", "translation", "translated_captions", "voice_translation", "minutes", "live_minutes"):
            assert len(set(names)) == len(names), (service, sorted(name for name in names if names.count(name) > 1))


def test_the_chart_of_a_type_has_the_recipe_that_is_recommended(opened, site):
    """On the V100S, the recipe of VoxCPM2 that is recommended is five times faster than the first one that was measured."""
    first = site["report"]["catalog"]["conclusions"]["services"]["tts"]["tesla-v100s"]["first"]
    page = opened("types/tts")
    expect(page.locator(f'main .chart a.mark[href="#recipes/tesla-v100s/{first}"]').first).to_be_visible()


def test_one_very_bad_figure_does_not_hide_the_others(opened, site):
    """One model gets 688 % of its words wrong on one GPU: it is said below, and the rest use the whole height of the chart."""
    page = opened("types/stt")
    chart = page.locator("main .card.chart").first
    expect(chart).to_contain_text("Off the scale")
    heights = chart.locator("a.mark circle:nth-of-type(2)").evaluate_all("all => all.map(one => +one.getAttribute('cy'))")
    assert max(heights) <= 520 and sorted(heights)[len(heights) * 3 // 4] - min(heights) > 60
    assert not any(text.startswith("-") for text in chart.locator("text.label").all_text_contents())


def test_a_quality_is_that_of_the_same_recordings(opened, site):
    """Speech to text was measured with several sets of recordings: the two axes are of the same one, whichever is chosen."""
    page = opened("types/stt")
    names = [name for name in page.locator("#sx option").all_text_contents() if "real time" in name.lower()]
    assert len(names) > 1
    for name in names:
        page.locator("#sx").select_option(label=name)
        test = name.split(" · ", 2)[2]
        assert all(other.rsplit(" (", 1)[0].endswith(test) for other in page.locator("#sy option").all_text_contents()[1:]), name


def test_without_both_measures_the_quality_can_be_ignored(opened, site):
    """If no model has the two measures chosen, a button leaves only the speed, instead of an empty chart."""
    page = opened("types/chat")
    speed, quality, button = page.get_by_label("Speed or capacity (horizontal)"), page.get_by_label("Quality (vertical)"), page.get_by_role("button", name="Ignore quality")
    pairs = ((x, y) for x in range(speed.locator("option").count()) for y in range(1, quality.locator("option").count()))
    for x, y in pairs:
        speed.select_option(index=x)
        quality.select_option(index=y)
        if button.count():
            break
    chosen = speed.input_value()
    button.click()
    expect(button).to_have_count(0)
    expect(quality).to_have_value("")
    expect(quality).to_be_focused()
    assert speed.input_value() == chosen
    assert page.locator("main .chart a.mark").count() > 0
    # The bars say below what they are, with its unit and which end is better
    name = speed.locator("option:checked").text_content().split(" · ")
    expect(page.locator("main .chart .axis-name")).to_contain_text(f"{name[1]} ({name[2]})")
    expect(page.locator("main .chart .axis-name")).to_contain_text("is better")


def test_only_what_can_be_compared_is_offered(opened, site):
    """With any model or GPU first, the second list has only others with measures in common: as many charts as it says, with both in each one."""
    page = opened("compare")
    seen = page.evaluate("""() => {
      const choose = (id, value) => { const s = document.querySelector(id); s.value = value; s.onchange(); }, values = id => [...document.querySelector(id).options].map(o => o.value), seen = [];
      for (const [mode, one, two] of [["models", "#ca", "#cb"], ["gpus", "#cga", "#cgb"]]) { document.querySelector(`[data-cmode=${mode}]`).click();
        for (const a of values(one)) { choose(one, a); const others = values(two);
          for (const b of new Set([others[0], others.at(-1)])) { choose(two, b);
            const charts = [...document.querySelectorAll("main .chart")];
            seen.push({ a, b, others, first: document.querySelector(one).value, said: document.querySelector(two).selectedOptions[0].textContent, uses: values("#cs").length - 1, charts: charts.length,
              halves: charts.filter(c => !c.querySelector('path[fill^="var"]') || !c.querySelector('path[fill^="url"]')).length }); } } }
      return seen; }""")
    pairs = {one["a"]: one["others"] for one in seen}
    assert len(pairs) > 80
    for one in seen:
        assert one["first"] == one["a"] and one["a"] not in one["others"], one
        assert one["charts"] == int(re.search(r"\((\d+) in common\)$", one["said"])[1]) > 0 and one["uses"] > 0 and not one["halves"], one
        assert all(one["a"] in pairs[other] for other in one["others"]), one["a"]
    assert "whisper-large-v3" not in pairs["qwen4-35b-a3b"] and "qwen3.6-35b-a3b" in pairs["qwen4-35b-a3b"]
    assert not {"bge-m3", "bge-reranker-v2-m3"} & set(pairs)


def test_the_second_one_and_the_use_case_follow_the_first(opened, site):
    """They stay while they can be compared; if not, the page chooses others that can."""
    page = opened("compare")
    page.locator("#cs").select_option("rag")
    page.locator("#ca").select_option("gpt-oss-20b")
    expect(page.locator("#cb")).to_have_value("qwen3.6-35b-a3b")
    page.locator("#ca").select_option("whisper-large-v3")
    expect(page.locator("#cs")).to_have_value("all")
    assert page.locator("#cb").input_value() not in ("qwen3.6-35b-a3b", "whisper-large-v3")
    expect(page.locator("main .chart").first).to_be_visible()


def test_a_chart_compares_two_or_more(opened, site):
    """A model alone is said in a sentence, the list says how many models each quality has, and the marks of an axis are all different."""
    page = opened("types/chat")
    seen = page.evaluate("""() => {
      const choose = (id, i) => { const s = document.querySelector(id); s.selectedIndex = i; s.onchange(); }, all = what => [...document.querySelectorAll(what)], seen = [];
      for (let x = 0; x < document.querySelector("#sx").length; x++) { choose("#sx", x);
        for (let y = 1; y < document.querySelector("#sy").length; y++) { choose("#sy", y);
          seen.push({ x, name: document.querySelector("#sy").selectedOptions[0].textContent, points: all("main .chart svg a.mark").length, button: all("#ignore-quality").length,
            alone: document.querySelector("main .chart").textContent.includes("Only "), marks: all("main .chart svg text.label").map(m => m.textContent) }); } }
      return seen; }""")
    assert len(seen) > 100
    before = None
    for one in seen:
        models = int(re.search(r"\((\d+) models?\)$", one["name"])[1])
        assert before is None or before[0] != one["x"] or before[1] >= models, one["name"]
        before = (one["x"], models)
        assert one["points"] >= models if models > 1 else one["points"] != 1, one["name"]
        assert one["button"] == (one["points"] == 0), one["name"]
        assert not one["points"] or len(set(one["marks"][:5])) == len(set(one["marks"][5:10])) == 5, one["name"]
    assert any(one["alone"] for one in seen)


def test_with_what_command_a_model_is_started(opened, site):
    """The second one: the model, its recipe and its command; and of one that is not whole, what it lacks.

    A dated edition shows before them the address of the recipe, which a draft does not have.
    """
    report = site["report"]
    gpu, name = next((gpu, name) for gpu, names in report["commands"].items() for name in names)
    page = opened(f"models/{name.split('/')[0]}")
    link = page.locator(f'main a[href="#recipes/{gpu}/{name}"]').first
    page.locator("main details").evaluate_all("all => all.forEach(one => one.open = true)")
    link.click()
    boxes = page.locator("main .command:not(#address .command)")
    expect(boxes.locator("pre").first).to_contain_text(report["commands"][gpu][name].splitlines()[0])
    page.locator("main details").evaluate_all("all => all.forEach(one => one.open = true)")
    assert json.loads(boxes.locator("pre").nth(1).inner_text()) == report["recipe_files"][gpu][name]
    boxes.locator(".btn").nth(1).click()
    assert json.loads(page.evaluate("getSelection().toString()")) == report["recipe_files"][gpu][name]

    gpu, name, missing = next((gpu, name, its[0]) for gpu, names in report["lacks"].items() for name, its in names.items() if its != ["launch"])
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
    for view in ("gpus/gb10", "gpus/tesla-v100s", "gpus/h100-nvl", "gpus/rtx-pro-4000-blackwell", "types/chat", "compare"):
        page.goto(f"{site['url']}#{view}")
        names = page.locator("main svg text.label[text-anchor=end]")
        assert names.count() > 0, view
        assert names.evaluate_all("all => all.filter(one => one.textContent.includes('…') || one.getBBox().x < 0).map(one => one.textContent)") == [], view


@pytest.mark.parametrize("draft", [False, True])
def test_a_published_recipe_has_an_address_to_give_to_a_platform(opened, site, draft):
    gpu, name = next((gpu, name) for gpu, its in site["report"]["recipe_files"].items() for name in its)
    page = opened()
    page.add_init_script(f"""let data; Object.defineProperty(window, "DATA", {{ get: () => data, set: given => {{ data = given;
        Object.assign(data.version, {{ draft: {str(draft).lower()}, editions: [{{ version: "1.1", date: "2027-01-31", changes: "New", digest: "0" }}] }}); }} }});""")
    page.goto(page.url.split("#")[0] + f"#recipes/{gpu}/{name}")
    page.reload()
    address = page.locator("#address pre")
    if draft:
        expect(page.locator("main h3").first).to_be_visible()
        expect(address).to_have_count(0)
    else:
        expect(address).to_have_text(f"https://queve-ai.github.io/engines-models/1.1/recipes/{gpu}/{name}.json")


def test_the_summary_says_what_needs_several_gpus(opened, site):
    """A first choice of two GPUs is not for who has one."""
    services, recipes = site["report"]["catalog"]["conclusions"]["services"], site["report"]["catalog"]["recipes"]
    several = sum(recipes[gpu][its["first"]]["gpus"] > 1 for gpus in services.values() for gpu, its in gpus.items() if "first" in its)
    page = opened()
    page.goto(page.url.split("#")[0] + "#summary")
    assert several and page.locator("#choice td", has_text=" GPUs").count() == several


def test_the_introduction_says_what_happens_with_every_recipe(opened, site):
    recipes = [one for its in site["report"]["catalog"]["recipes"].values() for one in its.values()]
    whole = sum(len(its) for its in site["report"]["recipe_files"].values())
    own = sum(one.get("published") is False or one.get("image_published") is False for one in recipes)
    page = opened()
    page.goto(page.url.split("#")[0] + "#introduction")
    expect(page.locator("#whole")).to_contain_text(f"Of the {len(recipes)} recipes, {whole} are whole")
    expect(page.locator("#whole")).to_contain_text(f"another {len(recipes) - whole - own} something is not known")


def test_the_page_of_a_recipe_says_the_revision_of_its_draft(opened, site):
    """Its command takes the latest one: the page says which one was measured."""
    gpu, name, draft = next((gpu, name, its) for gpu, files in site["report"]["recipe_files"].items() for name, one in files.items()
                            for its in one["weights"] if its["role"] == "draft" and "file" not in its)
    page = opened()
    page.goto(page.url.split("#")[0] + f"#recipes/{gpu}/{name}")
    expect(page.locator("main")).to_contain_text(f"Those of the recipe are of {draft['revision']}.")


@pytest.mark.parametrize("draft, says", [(False, "Edition 1.1, published on 2027-01-31."), (True, "Draft: the data have changed since edition 1.1")])
def test_it_says_its_version_and_how_to_cite_it(opened, draft, says):
    page = opened()
    page.add_init_script(f"""let data; Object.defineProperty(window, "DATA", {{ get: () => data, set: given => {{ data = given; Object.assign(data.version,
        {{ draft: {str(draft).lower()}, editions: [["1.1", "2027-01-31", "New <models>"], ["1.0", "2026-12-30", "The first"]].map(([version, date, changes]) =>
          ({{ version, date, changes, digest: "0" }})) }}); }} }});""")
    page.reload()
    expect(page.locator("#edition")).to_contain_text(says)
    expect(page.locator("footer")).to_contain_text(says)
    page.locator("#edition a").click()
    main = page.locator("main")
    expect(page.locator("#version")).to_be_focused()
    expect(main).to_contain_text("Engines and models, edition 1.1, 2027-01-31. https://queve-ai.github.io/engines-models/1.1/")
    expect(main.get_by_role("cell", name="New <models>")).to_be_visible()
    expect(main.get_by_role("link", name="1.0", exact=True)).to_have_attribute("href", "https://queve-ai.github.io/engines-models/1.0/")


@pytest.mark.parametrize("last, newer", [("1.0", False), ("1.1", True)])
def test_an_old_edition_says_that_there_is_a_newer_one(browser, site, last, newer):
    """In the site, which here is answered from the folder: nothing leaves the machine."""
    address = "https://queve-ai.github.io/engines-models/"
    folder = Path(url2pathname(urlsplit(site["url"]).path)).parent

    def answer(route):
        name = route.request.url.removeprefix(address).split("#")[0]
        if name == "editions.json":
            route.fulfill(json={"editions": [{"version": last, "date": "2027-01-31"}]})
        elif name.startswith("1.0/"):
            route.fulfill(path=folder / (name.removeprefix("1.0/") or "index.html"))
        else:
            route.abort()

    context = browser.new_context()
    context.route("**/*", answer)
    context.add_init_script("""let data; Object.defineProperty(window, "DATA", { get: () => data, set: given => { data = given;
        Object.assign(data.version, { draft: false, editions: [{ version: "1.0", date: "2026-12-29", changes: "The first", digest: "0" }] }); } });""")
    page = context.new_page()
    with page.expect_response(f"{address}editions.json"):
        page.goto(f"{address}1.0/")
    if newer:
        expect(page.get_by_role("status")).to_have_text("There is a newer edition, 1.1, of 2027-01-31. See it")
        expect(page.locator(".newer a")).to_have_attribute("href", address)
    else:
        page.wait_for_timeout(300)
        expect(page.locator(".newer")).to_have_count(0)
    context.close()


def test_a_recipe_without_a_command_says_whether_it_can_be_started(opened):
    told, cannot = "Download its files, at the revision that is said above", "It cannot be repeated as it was"
    page = opened("recipes/tesla-v100s/voxcpm2/audio.cpp-0.9.9-gguf-q8_0")
    expect(page.locator("main")).to_contain_text(told)
    expect(page.locator("main")).not_to_contain_text(cannot)
    # That of the dialogues lacks its file, that names two recordings that are not published.
    page = opened("recipes/tesla-v100s/voxcpm2/audio.cpp-0.9.9-gguf-q8_0-dialogues")
    expect(page.locator("main")).to_contain_text(cannot)
    expect(page.locator("main")).not_to_contain_text(told)
