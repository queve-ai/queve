"""Spanish for Kokoro, and its errors. kokoro-onnx treats every language with rules of English: it
skips the comma of a decimal, says «10 o'clock», and changes the phonemes (x into k: «trabako»; r). For the voices in Spanish
this module takes the text instead, and gives Kokoro the phonemes of espeak-ng in Spanish as they are. The other languages go
on as they came. install.py puts it in the image of Speaches and calls it where Speaches called kokoro-onnx.

    create_stream(kokoro, text, voice, lang, speed)     as Kokoro.create_stream: the audio of each batch, as it is made; what
                                                        fails is raised, and not lost as there
    await begun(stream)                                 the same stream, with its first piece made: what fails is still a 500

What it changes of the text is only what espeak-ng does not read well: the figures (spanish_figures.py), the acronyms (the lists
below, and those that the variable SPANISH_ACRONYMS adds), some abbreviations and the addresses.

A text goes in batches of whole sentences, neither long nor very short; what Kokoro has no symbol for is dropped. The standard
library, and what the image already has (phonemizer and espeak-ng, both GPL-3.0; imported only to speak)."""

from __future__ import annotations

import asyncio
import contextlib
import os
import re
from collections.abc import AsyncGenerator, Callable, Iterable

import spanish_figures

# -- The acronyms ---------------------------------------------------------------------------------------------------
# Chosen by ear. In a sentence in lower case, espeak-ng spells every word in capitals of up to
# three letters; the longer ones it reads if they can be pronounced. So one of three letters that is a word is in SAID, and those that
# are in no list are left to it. Checked inside a sentence, and right without help: UNED USAL UNIR EVAU EBAU ANECA SEPE SICUE LOSU
# LOMLOE OTAN INEF. Each acronym in one list, as it is written.

LETTERS = dict(A="a", B="be", C="ce", D="de", E="e", F="efe", G="ge", H="hache", I="i", J="jota", K="ka", L="ele", M="eme",
               N="ene", Ñ="eñe", O="o", P="pe", Q="cu", R="erre", S="ese", T="te", U="u", V="uve", W="uve doble", X="equis",
               Y="i griega", Z="zeta")
SPELLED = """UCM UPM UAH UGR UPC UPV TFG TFM PDI ECTS EEES FPI AEI ERC JCR SJR ISBN ISSN DNI CV RD UE FP
IRPF SMI CPD LLM PDF URL USB HTML SQL VPN OCR IP ID GPT CSV XML HTTP TTS STT EPS ETS ONG BOCM""".split()
# Read as a word, which espeak-ng needs help with; or said with other words.
SAID = {"FAQ": "fac", "UCI": "uci", "IES": "íes", "UAM": "úam", "PTGAS": "petegás",
        "CSIC": "cesic", "CNEAI": "ceneái", "FECYT": "fecit", "SGAE": "esgae", "STEM": "estem", "ORCID": "órcid",
        "PEVAU": "pevau", "UOC": "úoc", "WIFI": "wifi", "WiFi": "wifi", "Wi-Fi": "wifi", "IBAN": "ibán", "UVA": "uva",
        "CRUE": "crúe", "SPSS": "ese pe ese ese", "JSON": "yeison", "UC3M": "u ce tres eme", "RRHH": "recursos humanos",
        "RR.HH.": "recursos humanos", "RR. HH.": "recursos humanos", "BBDD": "bases de datos", "EEUU": "Estados Unidos",
        "EE.UU.": "Estados Unidos", "EE. UU.": "Estados Unidos", "Erasmus+": "Erasmus plus",
        **{word: word.lower() for word in "PAS PAU NIE NIF TIC ONU ESO DOI ADE IVA PIN NIU API RAG SAI".split()}}
# The sounds that were chosen by ear: the letters together, and the last vowel long.
SOUNDS = {"MEC": "mˈek", "IA": "ˌiˈaː", "TFE": "tˌeˌefeˈeː", "BOE": "bˈoeː", "I+D": "ˈi mas dˈeː", "I+D+i": "ˈi mas dˈe mas ˈiː",
          "CPU": "θˌepˌeˈuː", "GPU": "xˌepˌeˈuː", "FPU": "ˌefepˌeˈuː", "RGPD": "ˌereˌxepˌedˈeː", "LOPD": "ˌele ˌo pˌe dˈeː", "DPD": "dˌepˌedˈeː"}


def _spelled(name: str) -> str:
    return " ".join(LETTERS[c] for c in name)


def added(asked: str) -> dict[str, str]:
    """Those of SPANISH_ACRONYMS, «ACME=acme, XYZ»: each one as it is written, and how it is said; alone, letter by letter."""
    out = {}
    for item in filter(None, map(str.strip, asked.split(","))):
        name, given, said = (part.strip() for part in item.partition("="))
        if not name or given and not said or not given and not set(name) <= set(LETTERS):
            raise ValueError(f"SPANISH_ACRONYMS: {item!r} is neither NAME=how it is said nor a NAME in capital letters")
        out[name] = said or _spelled(name)
    return out


ADDED = added(os.environ.get("SPANISH_ACRONYMS", ""))
SOUNDS = {name: sounds for name, sounds in SOUNDS.items() if name not in ADDED}
WORDS = {**{name: _spelled(name) for name in SPELLED}, **SAID, **ADDED}


def _whole(names: Iterable[str]) -> re.Pattern:
    """Any of them as a whole word, never a part of another; with the s of a plural («las GPUs»)."""
    longest = sorted(names, key=len, reverse=True)
    return re.compile(rf"(?<![\w+])({'|'.join(map(re.escape, longest))})(s?)(?![\w+])")


_WORDS, _SOUNDS = _whole(WORDS), _whole(SOUNDS)

# -- The words in capitals --------------------------------------------------------------------------------------------
# «Es MUY importante: NO se admite»: the ordinary words that espeak-ng would spell, by their short length. A closed list: any other
# short one in capitals may be an acronym. Left out, because they are acronyms that are spelled too: OS, IR, SAL, CE; and VI, a number.

ORDINARY = set("""AL DE DEL EL EN LA LAS LE LES LO LOS UN UNA UNO DOS MIL NO SÍ SI NI YA YO TÚ ÉL ME TE SE NOS MI MIS TU TUS SU SUS QUE QUÉ
CON SIN POR MUY MÁS MAS TAN TAL AÚN AUN ASÍ AHÍ HOY ESA ESE ES SON SER SEA ERA FUE HA HAN HAY HE DA DAR VA VAN VER VEZ DÍA MES AÑO FIN USO LEY VÍA
WEB""".split())
_CAPITALS = re.compile(r"(?<![\w+])[A-ZÁÉÍÓÚÜÑ]{2,}(?![\w+])")
_ROMAN = re.compile(r"M{0,3}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})")
# phonemizer gives espeak-ng what is between two marks, and it counts the capitals of each of those.
_CLAUSE = re.compile(r"[^;:,.!?¡¿—…\"«»“”(){}\[\]]+")
_PARTS = {part for name in (*WORDS, *SOUNDS) for part in re.findall(r"\w+", name)}


def _lowered(found: re.Match) -> str:
    """A clause without its ordinary words in capitals; and one that is all in capitals (a title), in lower case, since what an acronym
    becomes would make espeak-ng spell the short words around it. The acronyms and the Roman numbers stay."""
    clause = found[0]
    title = sum(map(str.isupper, clause)) > sum(map(str.islower, clause)) and len(_CAPITALS.findall(clause)) > 2

    def word(found: re.Match) -> str:
        said = found[0]
        if said not in _PARTS and (said in ORDINARY or title and not _ROMAN.fullmatch(said)):
            return said.lower()
        return said

    return _CAPITALS.sub(word, clause)


# -- What espeak-ng does not read well --------------------------------------------------------------------------------
# phonemizer cuts the text at each mark, so the dot of an abbreviation or of an address is heard as the end of a sentence.

ABBREVIATIONS = {"sr.": "señor", "sra.": "señora", "srta.": "señorita", "sres.": "señores", "dr.": "doctor", "dra.": "doctora",
                 "ud.": "usted", "uds.": "ustedes", "p. ej.": "por ejemplo", "p.ej.": "por ejemplo"}
BEFORE_A_NUMBER = {"art.": "artículo", "arts.": "artículos", "n.º": "número", "nº": "número", "núm.": "número", "pág.": "página",
                   "págs.": "páginas", "tel.": "teléfono"}
_ABBREVIATION = re.compile(rf"(?<![\w.])({'|'.join(map(re.escape, ABBREVIATIONS))})(?= \w)", re.I)
_BEFORE_A_NUMBER = re.compile(rf"(?<![\w.])({'|'.join(map(re.escape, BEFORE_A_NUMBER))}) ?(?=\d)", re.I)
_DECREE = re.compile(r"(?<!\w)RD (\d{1,5})/(\d{4})(?!\w)")
# A word with an address of the web or of the mail, without the marks around it.
_ADDRESS = re.compile(r"(?<![\w@./-])(?:https?://[^\s«»<>\"]+|www\.[^\s«»<>\"]+|[\w.+-]{1,64}@[\w.-]{1,255}|"
                      r"(?:[a-z0-9-]{1,63}\.){1,5}(?:es|com|org|net|eu|edu)(?![\w@-]|\.\w)(?:/[^\s«»<>\"]*)?)")
_IN_ADDRESS = {"@": " arroba ", ".": " punto ", "/": " barra ", "-": " guion ", "_": " guion bajo "}


def _address(found: re.Match) -> str:
    whole = found[0].rstrip(".,;:!?)]}'…")
    said = re.sub(r"^https?://", "", whole).rstrip("/")
    said = re.sub(r"^www\.", "uve doble uve doble uve doble punto ", said)
    said = re.sub(r"[^\w\s]|_", lambda m: _IN_ADDRESS.get(m[0], " "), said)

    def word(w: str) -> str:
        up = w.upper()
        return WORDS[up] if up in SPELLED or up in ADDED else up if up in SOUNDS else w

    return " ".join(map(word, said.split())) + found[0][len(whole):]


def _acronym(found: re.Match) -> str:
    name, plural = found[1], found[2]
    said = WORDS[name]
    if name.endswith("."):              # «EE. UU.» may be the end of a sentence too
        after = found.string[found.end():].lstrip(" »”\")")[:1]
        return said + "." * (not after or after.isupper() or after in "¿¡")
    return said + plural * (not said.endswith("s"))


def readable(text: str) -> str:
    """A paragraph as espeak-ng reads it well; what has sounds of its own (SOUNDS) stays."""
    text = _ADDRESS.sub(_address, spanish_figures.readable(text))
    text = _DECREE.sub(r"real decreto \1 de \2", text)
    text = _BEFORE_A_NUMBER.sub(lambda m: BEFORE_A_NUMBER[m[1].lower()] + " ", text)
    text = _ABBREVIATION.sub(lambda m: ABBREVIATIONS[m[1].lower()], text)
    text = re.sub(r"\betc\.(?= [a-záéíóúñ(])", "etc", text)
    text = re.sub(r"(?<=\d)\.(?=\d)", " punto ", text)
    text = re.sub(r" [-–] ", " — ", text)
    return _WORDS.sub(_acronym, _CLAUSE.sub(_lowered, text))


# -- The phonemes ---------------------------------------------------------------------------------------------------

# Quotes and brackets, by the symbols that Kokoro learnt for them, as its own code does.
_MARKS = str.maketrans({"«": '"', "»": '"', "“": '"', "”": '"', "(": "«", ")": "»", "[": "«", "]": "»", "‘": "'", "’": "'"})


def paragraphs(text: str) -> list[str]:
    """The paragraphs of a text, each in a line; the end of each one is heard also without its full stop (a title)."""
    found = [" ".join(p.split()) for p in re.split(r"\n\s*\n", text)]
    found = [p for p in found if p]
    return [p if p[-1] in ".,;:!?…" or p[-2:-1] and p[-2] in ".!?…" else p + "." for p in found[:-1]] + found[-1:]


# Stands for a sound of SOUNDS while espeak-ng reads the sentence, so that the words around it sound as in one («la» without
# stress before «IA»): a word that nobody writes, and the phonemes that it always has.
_HOLE, _HOLE_SOUNDS = "kikukakú", "kˌikukakˈu"


def phonemes(text: str, vocabulary, speak: Callable[[list[str]], list[str]]) -> list[str]:
    """The phonemes of each paragraph. `speak` gives those of some texts (espeak-ng); `vocabulary`, the symbols of Kokoro."""
    sounds: list[str] = []

    def hole(found: re.Match) -> str:
        sounds.append(SOUNDS[found[1]] + found[2])
        return _HOLE

    asked = [_SOUNDS.sub(hole, readable(p)).translate(_MARKS) for p in paragraphs(text)]
    waiting, out = iter(sounds), []
    for said in speak(asked) if asked else []:
        said = re.sub(_HOLE_SOUNDS, lambda _: next(waiting, ""), said)
        said = "".join(c for c in said if c in vocabulary)
        if said := re.sub(r"  +", " ", said).strip():
            out.append(said)
    return out


# -- The batches ----------------------------------------------------------------------------------------------------

LIMIT = 400         # of 510 at most: with more, Kokoro hurries
SHORT = 20          # with less, it makes sounds up: it goes with its neighbour


def _cut(sentence: str) -> list[str]:
    """A sentence in pieces of up to LIMIT: at a comma or the like; if there is none, between two words."""
    pieces = []
    while len(sentence) > LIMIT:
        at = max(sentence.rfind(mark, 0, LIMIT) for mark in (", ", "; ", ": ", "— ")) + 1
        if at <= LIMIT // 3:
            at = sentence.rfind(" ", 1, LIMIT + 1)
        at = at if at > 0 else LIMIT
        pieces.append(sentence[:at].strip())
        sentence = sentence[at:].strip()
    return [*pieces, sentence] if sentence else pieces


def _sentences(paragraph: str) -> list[str]:
    return re.sub(r"([.!?…][\"»”]*) ", "\\1\n", paragraph).split("\n")


def batches(said: list[str]) -> list[str]:
    """What Kokoro says at once: whole sentences, as many as go in LIMIT, and a very short one with its neighbour."""
    out: list[str] = []
    for piece in (piece for paragraph in said for sentence in _sentences(paragraph) for piece in _cut(sentence)):
        last = out[-1] if out else ""
        most = LIMIT + 2 * SHORT if min(len(last), len(piece)) < SHORT else LIMIT
        if last and len(last) + 1 + len(piece) <= most:
            out[-1] = f"{last} {piece}"
        else:
            out.append(piece)
    return out


# -- The engine -----------------------------------------------------------------------------------------------------

_espeak = None


def _speak(texts: list[str]) -> list[str]:
    """espeak-ng in Spanish, with the library that kokoro-onnx has already chosen. One, kept: making it takes longer than using it."""
    global _espeak
    if _espeak is None:
        from phonemizer.backend import EspeakBackend

        _espeak = EspeakBackend("es", preserve_punctuation=True, with_stress=True, language_switch="remove-flags")
    return _espeak.phonemize(texts)


def spoken(text: str) -> list[str]:
    """The batches of phonemes of a text in Spanish."""
    from kokoro_onnx.config import VOCAB

    return batches(phonemes(text, VOCAB, _speak))


# kokoro-onnx makes the audio of a stream in a task apart and hands it over in a queue: if a batch fails (no memory left in the GPU),
# the error stays in the task and who waits for the queue waits for ever. So each batch is made here, when it is asked for, in every
# language: the error comes out, and nothing goes on being made for a client that has gone.

async def create_stream(kokoro, text: str, voice: str, *, lang: str, speed: float) -> AsyncGenerator:
    said = spoken(text) if lang == "es" else kokoro._split_phonemes(kokoro.tokenizer.phonemize(text, lang))
    style, loop = kokoro.get_voice_style(voice), asyncio.get_running_loop()
    for batch in said:
        audio, rate = await loop.run_in_executor(None, kokoro._create_audio, batch, style, speed)
        yield _trimmed(audio), rate


def _trimmed(audio):
    """Without the silence at its ends, as kokoro-onnx leaves each batch."""
    from kokoro_onnx.trim import trim

    return trim(audio)[0]


async def begun(stream: AsyncGenerator) -> AsyncGenerator:
    """A stream whose first piece is already made, for the answer to begin after it: if that one fails, the answer is still an
    error (500). If a later one fails, the answer is cut, without its end."""
    first = await anext(stream, None)

    async def whole() -> AsyncGenerator:
        async with contextlib.aclosing(stream):
            if first is not None:
                yield first
            async for piece in stream:
                yield piece

    return whole()
