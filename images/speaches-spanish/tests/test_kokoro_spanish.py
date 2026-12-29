"""What a text becomes and how it is cut, with a stand-in of espeak-ng. The phonemes themselves, with the espeak-ng of the image, are checked
in its build (install.py)."""

import asyncio
import importlib
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import kokoro_spanish as spanish

VOCABULARY = set(';:,.!?¡¿—…"«» abcdefghijklmnopqrstuvwxyzáéíóúñˈˌːθɾ')


def run(coroutine):
    """In a thread of its own: the browser tests leave an event loop running in this one."""
    with ThreadPoolExecutor(1) as pool:
        return pool.submit(asyncio.run, coroutine).result()


def speak(texts: list[str]) -> list[str]:
    """As if each letter were its sound."""
    return [t.replace("kikukakú", "kˌikukakˈu") + " " for t in texts]


def said(text: str) -> list[str]:
    return spanish.phonemes(text, VOCABULARY, speak)


@pytest.mark.parametrize("text, read", [
    ("La UPM y el CSIC.", "La u pe eme y el cesic."),
    ("Los TFGs, las ONG y un PDF.", "Los te efe ges, las o ene ge y un pe de efe."),
    ("El TFG-TFM (UE).", "El te efe ge-te efe eme (u e)."),
    ("En la UC3M y en RR. HH. hay más.", "En la u ce tres eme y en recursos humanos hay más."),
    ("Vino de EE. UU. Luego se fue a EE.UU.", "Vino de Estados Unidos. Luego se fue a Estados Unidos."),
    ("El Sr. Pérez, la Dra. García y Ud. mismo", "El señor Pérez, la doctora García y usted mismo"),
    ("art. 12.3 del RD 123/2020, n.º 5", "artículo 12 punto 3 del real decreto 123 de 2020, número 5"),
    ("tablas, etc. y más, etc.", "tablas, etc y más, etc."), ("uno – dos - tres", "uno — dos — tres"),
    ("Escribe a isbn@example.org.", "Escribe a i ese be ene arroba example punto org."),
    ("(https://example.org/ayuda/)", "(example punto org barra ayuda)"),
    ("en www.example.org, ya", "en uve doble uve doble uve doble punto example punto org, ya"),
    ("en example.org/rgpd", "en example punto org barra RGPD"),       # its sounds are of SOUNDS
    # espeak-ng spells what is in capitals and short, inside a sentence.
    ("Paga el IVA con el NIE, en la ESO", "Paga el iva con el nie, en la eso"),
    ("Es MUY importante: NO se admite MÁS de UNA.", "Es muy importante: no se admite más de una."),
    # All in capitals: what an acronym becomes does not make the words beside it be spelled.
    ("LA UPM ABRE EL PLAZO DEL SIGLO XXI", "la u pe eme abre el plazo del siglo XXI"),
    ("PLAZO DE RR. HH. DE LA IA, YA", "plazo de recursos humanos de la IA, ya"),
    # The figures too, and the dot of the thousands is not said.
    ("Son 1.234 euros, el 68,4 %, el 15/10/2026 a las 9:30.", "Son 1234 euros, el 68 coma 4 %, el 15 de octubre de 2026 a las 9 y 30."),
    # Theirs are the sounds of SOUNDS.
    ("La IA, la I+D+i y las GPUs", "La IA, la I+D+i y las GPUs"),
])
def test_what_is_read_with_other_words(text, read):
    assert spanish.readable(text) == read


@pytest.mark.parametrize("text", [
    # A letter alone, what may be another acronym, and one that is a part of another word, a code or a name.
    "El grupo A y el apartado B, opción D o E", "La norma UGT del CIS, el OS y la IR", "NUNCA lo hagas y DEBE constar",
    "Una fibra, la FPGA, el IPC, la IPv6, un CVE, OCRE, la UEFA, IDEA, xURL, URL_BASE, DNI3, 3CV.",
    "la fp, el tic, una uva y un id", "Felipe II, siglo XXI, D. José, punto y aparte.Sigue", "el art. suyo y la pág. par", "3 - 2",
])
def test_what_is_not_an_acronym_stays(text):
    assert spanish.readable(text) == text.replace(" - ", " — ") and spanish._SOUNDS.sub("?", text) == text


@pytest.fixture
def acronyms(monkeypatch):
    """The module, as it is loaded with SPANISH_ACRONYMS; and as it was, at the end."""
    def load(value: str):
        monkeypatch.setenv("SPANISH_ACRONYMS", value)
        return importlib.reload(spanish)

    yield load
    monkeypatch.undo()
    importlib.reload(spanish)


def test_a_deployment_adds_its_acronyms_with_a_variable(acronyms):
    assert spanish.readable("La XYZ y ACME") == "La XYZ y ACME"
    own = acronyms(" XYZ, ACME = acme,A+B=a más be, IA=inteligencia artificial, SER=ese e erre,")
    assert own.readable("La XYZ, ACME y A+B; las XYZs.") == "La equis i griega zeta, acme y a más be; las equis i griega zetas."
    assert own.readable("LA XYZ ABRE EL PLAZO DE LA SER") == "la equis i griega zeta abre el plazo de la ese e erre"
    assert own.readable("info@xyz.example.org") == "info arroba equis i griega zeta punto example punto org"
    assert own.readable("La IA y la GPU") == "La inteligencia artificial y la GPU"          # its own wins; the others stay


@pytest.mark.parametrize("value", ["xyz", "3M", "=acme", "ACME=", "XYZ;ACME"])
def test_an_acronym_badly_written_is_said_at_the_start(acronyms, value):
    with pytest.raises(ValueError, match="SPANISH_ACRONYMS"):
        acronyms(value)


def test_a_title_in_capitals_has_no_acronyms():
    title = "NOTICIA: SI ME LO DICES, ES QUE TE LO DOY YO A TI Y SE VE EN EL DÍA DE HOY, NO POR LA TARDE."
    assert spanish.readable(title).lower() == title.lower()


def test_no_acronym_is_an_ordinary_word_nor_in_two_lists():
    more = "A ANTE E ESTE FE HACE IR LUZ MAL O OS PAR PAZ PIE RED SAL SOL TI TRES U VE VI VOZ Y".split()
    names = [*spanish.SPELLED, *spanish.SAID, *spanish.SOUNDS]
    assert not set(names) & {*more, *spanish.ORDINARY} and len(names) == len(set(names))
    assert all(len(word) <= 3 and word.isupper() for word in spanish.ORDINARY)


def test_the_sounds_of_an_acronym_go_as_they_are_in_their_place():
    assert said("la IA de «MEC» y las GPUs, IAN") == ['la ˌiˈaː de "mˈek" y las xˌepˌeˈuːs,']       # no capitals in this vocabulary


def test_the_acronyms_of_data_protection_have_the_sounds_chosen_by_ear():
    assert said("el RGPD, la LOPD y los DPDs.") == ["el ˌereˌxepˌedˈeː, la ˌele ˌo pˌe dˈeː y los dˌepˌedˈeːs."]


def test_what_kokoro_has_no_symbol_for_is_dropped():
    assert said("hola 🙂 你好 (sí) [no]") == ["hola «sí» «no»"]
    assert said("") == said(" \n\n ") == said("🙂") == []


def test_the_end_of_a_paragraph_is_heard_and_a_line_is_not_one():
    assert said("título\n\nuna\nlínea.\n\n\nun «fin.»\n\ny") == ["título.", "una línea.", 'un "fin."', "y"]


def test_a_long_text_goes_in_batches_of_whole_sentences():
    sentences = [f"{'palabra ' * n}fin." for n in (3, 20, 30, 45, 1, 48, 12, 40)]
    cut = spanish.batches([" ".join(sentences)])
    assert " ".join(cut) == " ".join(sentences) and len(cut) > 2
    assert all(b.endswith("fin.") and spanish.SHORT <= len(b) <= spanish.LIMIT + 2 * spanish.SHORT for b in cut)


def test_a_sentence_too_long_is_cut_at_a_comma_and_never_inside_a_word():
    clause = "una frase que no se acaba nunca"
    cut = spanish.batches([", ".join([clause] * 40) + "."])
    assert all(b.endswith((clause + ",", clause + ".")) for b in cut)
    words = " ".join(["palabra"] * 300)
    cut = spanish.batches([words])
    assert " ".join(cut) == words and all(len(b) <= spanish.LIMIT for b in cut)
    assert "".join(spanish.batches(["a" * 1000])) == "a" * 1000


def test_a_very_short_last_sentence_goes_with_the_one_before_it():
    long = "palabra " * 48 + "fin."
    assert spanish.batches([long, "sí."]) == [f"{long} sí."] and spanish.batches(["sí."]) == ["sí."]


@pytest.mark.parametrize("piece", ["La IA de la UPM, el Sr. Pérez y EE. UU. ", "a", "A", "NO ", "AB,", " ", "\n", "\n ", ".", "1.", "a.", "a@", "RR.", "I+", ". ", ", ",
                                   "www.", "a.es/", "https://"])
def test_a_long_text_takes_a_moment(piece):
    text = (piece * 200_000)[:200_000]
    started = time.process_time()
    spanish.batches(said(text))
    assert time.process_time() - started < 5


def test_any_text_goes_in_batches_that_kokoro_takes():
    pieces = [*spanish.SAID, *spanish.SOUNDS, "UPM", "1.234", ". ", ", ", " ", "\n\n", "palabra", "¿", "?", "»", "a@b.es", "sr.", "x" * 90, "…", "3"]
    dice = random.Random(27)
    for _ in range(3000):
        for batch in spanish.batches(said("".join(dice.choices(pieces, k=dice.randint(1, 60))))):
            assert 0 < len(batch) <= spanish.LIMIT + 2 * spanish.SHORT


class Kokoro:
    """It keeps what it is asked for, and fails from a batch on, as when the GPU has no memory left."""

    class tokenizer:        # an attribute of Kokoro
        @staticmethod
        def phonemize(text, lang):
            return f"{lang}: {text}"

    def __init__(self, good: int = 100):
        self.asked, self.good = [], good

    def _split_phonemes(self, phonemes):
        return phonemes.split("|")

    def get_voice_style(self, name):
        return f"style of {name}"

    def _create_audio(self, phonemes, style, speed):
        if len(self.asked) == self.good:
            raise RuntimeError("no memory")
        self.asked.append((phonemes, style, speed))
        return phonemes, 24000


@pytest.fixture
def engine_apart(monkeypatch):
    monkeypatch.setattr(spanish, "spoken", lambda text: text.split("|"))
    monkeypatch.setattr(spanish, "_trimmed", lambda audio: f"[{audio}]")


async def said_by(kokoro, text: str, lang: str, heard: list) -> None:
    """As the route does, with a time limit: what waited for ever has to end."""
    async with asyncio.timeout(5):
        async for audio, _ in await spanish.begun(spanish.create_stream(kokoro, text, "a_voice", lang=lang, speed=1.5)):
            heard.append(audio)


def test_each_batch_with_its_voice_and_its_speed(engine_apart):
    kokoro, heard = Kokoro(), []
    run(said_by(kokoro, "uno|dos", "es", heard))
    assert kokoro.asked == [("uno", "style of a_voice", 1.5), ("dos", "style of a_voice", 1.5)] and heard == ["[uno]", "[dos]"]
    kokoro, heard = Kokoro(), []
    run(said_by(kokoro, "IA, 2.5|two", "en-us", heard))                 # the other languages, as kokoro-onnx says them
    assert [a[0] for a in kokoro.asked] == ["en-us: IA, 2.5", "two"] and heard == ["[en-us: IA, 2.5]", "[two]"]


@pytest.mark.parametrize("lang", ["es", "en-us"])
def test_a_batch_that_fails_is_an_error_and_not_a_wait_without_end(engine_apart, lang):
    async def begin():
        await spanish.begun(spanish.create_stream(Kokoro(good=0), "uno|dos", "a_voice", lang=lang, speed=1.0))

    with pytest.raises(RuntimeError, match="no memory"):
        run(asyncio.wait_for(begin(), 5))                              # before the answer begins: a 500
    heard: list = []
    with pytest.raises(RuntimeError, match="no memory"):
        run(said_by(Kokoro(good=1), "uno|dos|tres", lang, heard))
    assert len(heard) == 1                                                      # with audio already sent: cut


def test_nothing_more_is_said_for_a_client_that_leaves(engine_apart):
    async def leave(kokoro):
        stream = await spanish.begun(spanish.create_stream(kokoro, "uno|dos|tres", "a_voice", lang="es", speed=1.0))
        await anext(stream)
        await stream.aclose()
        await asyncio.sleep(0.05)

    kokoro = Kokoro()
    run(leave(kokoro))
    assert [a[0] for a in kokoro.asked] == ["uno"]


def test_a_text_without_anything_to_say(engine_apart, monkeypatch):
    monkeypatch.setattr(spanish, "spoken", lambda text: [])
    heard: list = []
    run(said_by(Kokoro(), "", "es", heard))
    assert heard == []
